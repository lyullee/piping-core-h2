"""Build an indexed SQLite database from the published extraction files."""
import argparse
import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import NamedTemporaryFile
from copy import deepcopy
import sys

JSON_DATA = {
    "manifest": lambda value: [value],
    "appendix_iv_symbols": lambda value: [entry for page in value for entry in page["entries"]],
    "appendix_iv_symbol_pages": lambda value: value,
    "ip32_transcription": lambda value: [value],
    "ip36_blank_transcription": lambda value: [value],
    "appendix_d_transcription": lambda value: [value],
    "gr56_repair_transcription": lambda value: [value],
    "appendix_ii_standards": lambda value: value,
    "ix_stress_notes": lambda value: value,
    "ix5_factors": lambda value: value,
}
SCHEMA = """
PRAGMA foreign_keys=ON;
CREATE TABLE source_file (
 name TEXT PRIMARY KEY, sha256 TEXT NOT NULL, byte_count INTEGER NOT NULL
);
CREATE TABLE dataset (
 name TEXT PRIMARY KEY, file_name TEXT NOT NULL REFERENCES source_file, row_count INTEGER NOT NULL
);
CREATE TABLE record (
 dataset TEXT NOT NULL REFERENCES dataset,
 ordinal INTEGER NOT NULL,
 payload TEXT NOT NULL CHECK(json_valid(payload)),
 PRIMARY KEY(dataset, ordinal)
) WITHOUT ROWID;
"""
INDEX_KEYS = (
    "pdf_page", "section", "clause_id", "table_label", "module",
    "spec_token", "organization", "symbol", "status", "figure_id", "designation", "category", "term_key", "id",
)


def sources(folder):
    for path in sorted(folder.glob("*.jsonl")):
        yield path.stem, path, None
    for dataset, convert in JSON_DATA.items():
        filename = "appendix_iv_symbols" if dataset == "appendix_iv_symbol_pages" else dataset
        yield dataset, folder / f"{filename}.json", convert


def records(data, convert):
    decoded = data.decode("utf-8-sig")
    if convert:
        yield from convert(json.loads(decoded))
    else:
        for line in decoded.splitlines():
            if line.strip():
                yield json.loads(line)


class _PendingCatalog:
    """Metadata-only read adapter for the unpublished temporary catalog."""
    def __init__(self,path):
        from b3112.snapshot import Snapshot
        self._snapshot_type=Snapshot
        self._db=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)
        self._cache={}
        try:
            manifests=list(self._records('manifest'))
            if len(manifests)!=1:raise ValueError('Draft catalog requires one document manifest')
            self.page_count=manifests[0]['document']['page_count']
        except BaseException:
            self.close();raise

    def _records(self,dataset,**filters):
        if dataset not in self._cache:
            if not self._db.execute('SELECT 1 FROM dataset WHERE name=?',(dataset,)).fetchone():
                raise FileNotFoundError(dataset)
            self._cache[dataset]=[json.loads(row[0]) for row in self._db.execute(
                'SELECT payload FROM record WHERE dataset=? ORDER BY ordinal',(dataset,))]
        for row in self._cache[dataset]:
            if all(row.get(key)==value for key,value in filters.items()):yield deepcopy(row)

    def __getattr__(self,name):
        method=getattr(self._snapshot_type,name,None)
        if name.startswith('_') or not callable(method):raise AttributeError(name)
        return method.__get__(self,type(self))

    def close(self):self._db.close()


def build(folder,*,validate_api=True):
    if type(validate_api) is not bool:raise ValueError('validate_api requires explicit bool')
    output = folder / "catalog.sqlite"
    with NamedTemporaryFile(dir=folder, prefix="catalog-", suffix=".tmp", delete=False) as temp:
        pending = Path(temp.name)
    try:
        with closing(sqlite3.connect(pending)) as db, db:
            db.executescript(SCHEMA)
            for dataset, path, convert in sources(folder):
                data = path.read_bytes()
                digest = hashlib.sha256(data).hexdigest()
                db.execute("INSERT OR IGNORE INTO source_file VALUES (?,?,?)",
                           (path.name, digest, len(data)))
                db.execute("INSERT INTO dataset VALUES (?,?,0)", (dataset, path.name))
                cursor = db.executemany("INSERT INTO record VALUES (?,?,?)",
                                        ((dataset, i, json.dumps(row, ensure_ascii=False, separators=(",", ":")))
                                         for i, row in enumerate(records(data, convert), 1)))
                db.execute("UPDATE dataset SET row_count=? WHERE name=?", (cursor.rowcount, dataset))
            for key in INDEX_KEYS:
                db.execute(f"CREATE INDEX by_{key} ON record(dataset,json_extract(payload,'$.{key}'),ordinal)")
            db.execute("ANALYZE record")
            if db.execute("PRAGMA integrity_check").fetchone() != ("ok",):
                raise RuntimeError("Catalog integrity check failed")
            if db.execute("PRAGMA foreign_key_check").fetchone():
                raise RuntimeError("Catalog foreign key check failed")
            if db.execute("""SELECT 1 FROM dataset d WHERE row_count <>
                           (SELECT COUNT(*) FROM record r WHERE r.dataset=d.name)""").fetchone():
                raise RuntimeError("Catalog record counts do not match")
        if validate_api:
            
            
            if __package__ in (None,''):
                sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
            from b3112.catalog import validate_catalog
            with closing(_PendingCatalog(pending)) as draft:
                validate_catalog(draft).require_valid()
        pending.replace(output)
    finally:
        pending.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument('--archive-only',action='store_true',help='Build a data archive without publication route/source validation')
    options=parser.parse_args()
    build(options.folder,validate_api=not options.archive_only)
