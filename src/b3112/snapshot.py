"""Read-only Python access to a B31.12 extraction snapshot."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import json
import hashlib
import re
import sqlite3
import math
from collections.abc import Mapping
from bisect import bisect_left
from contextlib import contextmanager
from dataclasses import asdict
from datetime import date
from fractions import Fraction
from decimal import Decimal, InvalidOperation
from pathlib import Path
from .enum_contracts import coerce_enum
from threading import RLock
from weakref import finalize
from .case186_validation import assessed
from .material_runtime import material_review, current_material
from .joining_sources import joining_review, current_joining
RULE_API_LINK_DATASETS = _piping_reference('b3112.snapshot:23:25')

def _record_query_filters(name, filters):
    """Own JSON-valued filters; None selects null/missing, omission adds no filter."""
    if not isinstance(name, str) or not name.isidentifier():
        raise ValueError('Dataset name must be a nonempty identifier')
    active = set()

    def own(value):
        if value is None or type(value) is bool:
            return value
        if isinstance(value, str):
            value = value[:]
            try:
                value.encode('utf8')
            except UnicodeError as error:
                raise ValueError('Query strings require valid Unicode') from error
            return value
        if isinstance(value, int):
            return int(value)
        if isinstance(value, float):
            if not math.isfinite(value):
                raise ValueError('Query numbers must be finite')
            return float(value)
        if not isinstance(value, (list, Mapping)):
            raise ValueError('Query filters require JSON scalar, list or string-keyed object values')
        identity = id(value)
        if identity in active:
            raise ValueError('Query filters cannot contain cycles')
        active.add(identity)
        try:
            if isinstance(value, list):
                return [own(item) for item in value]
            if any((not isinstance(key, str) for key in value)):
                raise ValueError('Query object keys must be strings')
            return {own(key): own(item) for key, item in value.items()}
        finally:
            active.remove(identity)
    if any((not isinstance(key, str) or not key.isidentifier() for key in filters)):
        raise ValueError('Query filter names must be identifiers')
    try:
        return {key: own(value) for key, value in filters.items()}
    except RecursionError as error:
        raise ValueError('Query filter nesting exceeds the supported Python depth') from error

def _record_matches(row, filters):
    return all((row.get(key) == value for key, value in filters.items()))

class Snapshot:
    """Read a stable source view. Close it before republishing its SQLite files.

    Read transactions pin catalog/staging versions for this object's lifetime.
    Publish new versions into a fresh directory; use a new Snapshot to read them.
    """

    def __init__(self, folder, *, expected_edition=None, expected_document_sha256=None, expected_catalog_sha256=None, expected_staging_sha256=None):
        self._folder = Path(folder).resolve()
        self._database = self.folder / 'staging.sqlite'
        self._catalog = self.folder / 'catalog.sqlite'
        self._verified_catalog_sha256 = None
        self._verified_staging_sha256 = None
        self._catalog_required = expected_catalog_sha256 is not None
        self._lock = RLock()
        self._connections = {}
        self._file_leases = {}
        self._database_versions = {}
        self._closed = False
        self._finalizer = finalize(self, self._close_connections, self._connections, self._file_leases)
        self._source_versions = {path.name: self._file_version(path) for path in self.folder.iterdir() if path.suffix in {'.json', '.jsonl'} and path.is_file()} if self.folder.is_dir() else {}
        self._source_text = {}
        try:
            self._open_database('staging', self.database, expected_staging_sha256)
            self._verified_staging_sha256 = expected_staging_sha256
            with self._connect() as db:
                identities = db.execute('SELECT edition,sha256,page_count FROM document').fetchall()
                if len(identities) != 1:
                    raise ValueError('A snapshot requires exactly one source document')
                self._edition, self._sha256, self._page_count = identities[0]
            if expected_edition is not None and self.edition != expected_edition:
                raise ValueError(f'Expected edition {expected_edition!r}, found {self.edition!r}')
            if expected_document_sha256 is not None and self.sha256 != expected_document_sha256:
                raise ValueError('Unexpected source document SHA-256')
            if self.catalog.is_file() or self._catalog_required:
                self._open_database('catalog', self.catalog, expected_catalog_sha256)
            if self._catalog_required:
                self._verified_catalog_sha256 = expected_catalog_sha256
                manifest, = self._records('manifest')
                document = manifest['document']
                if (document['edition'], document['sha256'], document['page_count']) != (self.edition, self.sha256, self.page_count):
                    raise ValueError('Catalog and staging document identities differ')
        except BaseException:
            self.close()
            raise

    @property
    def folder(self):
        return self._folder

    @property
    def database(self):
        return self._database

    @property
    def catalog(self):
        return self._catalog

    @property
    def edition(self):
        return self._edition

    @property
    def sha256(self):
        return self._sha256

    @property
    def page_count(self):
        return self._page_count

    @property
    def verified_catalog_sha256(self):
        return self._verified_catalog_sha256

    @property
    def verified_staging_sha256(self):
        return self._verified_staging_sha256

    @staticmethod
    def _file_version(path):
        stat = path.stat()
        return (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns)

    @classmethod
    def _pin_database(cls, path, expected_sha256=None, *, kind='catalog'):
        if expected_sha256 is not None and any((Path(str(path) + suffix).exists() and Path(str(path) + suffix).stat().st_size for suffix in ('-wal', '-journal'))):
            raise ValueError(f'Checkpoint and close the {kind} before publishing its hash')
        before = cls._file_version(path) if path.exists() else None
        db = sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, check_same_thread=False)
        try:
            db.row_factory = sqlite3.Row
            db.execute('PRAGMA query_only=ON')
            db.execute('BEGIN')
            db.execute('SELECT name FROM sqlite_master LIMIT 1').fetchall()
            if expected_sha256 is not None and db.execute('PRAGMA journal_mode').fetchone()[0] == 'wal':
                raise ValueError(f'Publish a checkpointed {kind} in rollback journal mode')
            if before != cls._file_version(path):
                raise ValueError('Snapshot database changed while opening')
            if expected_sha256 is not None:
                with path.open('rb') as stream:
                    actual = hashlib.file_digest(stream, 'sha256').hexdigest()
                if actual != expected_sha256 or before != cls._file_version(path):
                    raise ValueError(f'Unexpected {kind} SHA-256 or changed database')
            return db
        except BaseException:
            db.close()
            raise

    @staticmethod
    def _close_connections(connections, leases=None):
        try:
            for db in connections.values():
                db.close()
        finally:
            connections.clear()
            if leases is not None:
                for lease in leases.values():
                    lease.close()
                leases.clear()

    def _open_database(self, name, path, expected):
        version = self._file_version(path) if path.exists() else None
        self._connections[name] = self._pin_database(path, expected, kind=name)
        if self._connections[name].execute('PRAGMA journal_mode').fetchone()[0] != 'wal':
            from .reader_lease import acquire_read_lease
            lease = acquire_read_lease(path)
            if lease is not None:
                self._file_leases[name] = lease
                self._connections[name].close()
                self._connections[name] = self._pin_database(path, expected, kind=name)
        self._database_versions[name] = (path, version)
        self._assert_databases_current()

    def _assert_databases_current(self):
        for name, (path, version) in self._database_versions.items():
            try:
                current = self._file_version(path)
            except OSError as exc:
                raise ValueError(f'Snapshot {name} file is unavailable') from exc
            if current != version:
                raise ValueError(f'Snapshot {name} file changed after opening')

    def validate_integrity(self):
        """See the public API and extraction documentation."""
        with self._lock:
            if self._closed:
                raise ValueError('Snapshot is closed')
            self._assert_databases_current()
            for path, expected in ((self.catalog, self.verified_catalog_sha256), (self.database, self.verified_staging_sha256)):
                if expected is not None:
                    with path.open('rb') as stream:
                        actual = hashlib.file_digest(stream, 'sha256').hexdigest()
                    if actual != expected:
                        raise ValueError('Snapshot database no longer matches its verified SHA-256')
            self._assert_databases_current()

    def close(self):
        """Release pinned read versions; further reads are rejected."""
        with self._lock:
            self._closed = True
            self._finalizer()

    def __enter__(self):
        if self._closed:
            raise ValueError('Snapshot is closed')
        return self

    def __exit__(self, *exc):
        self.close()

    @contextmanager
    def _connect(self, name='staging'):
        with self._lock:
            if self._closed:
                raise ValueError('Snapshot is closed')
            if name not in self._connections:
                raise FileNotFoundError(f'Snapshot has no {name} database')
            self._assert_databases_current()
            try:
                yield self._connections[name]
            except BaseException as exc:
                try:
                    self._assert_databases_current()
                except Exception as changed:
                    exc.add_note(str(changed))
                raise
            else:
                self._assert_databases_current()

    def _read_source(self, name):
        with self._lock:
            if self._closed:
                raise ValueError('Snapshot is closed')
            if name not in self._source_text:
                path = self.folder / name
                if name not in self._source_versions:
                    raise FileNotFoundError(f'Source {name!r} was not present when Snapshot opened')
                before = self._source_versions[name]
                if before != self._file_version(path):
                    raise ValueError(f'Snapshot source changed: {name}')
                text = path.read_text(encoding='utf-8-sig')
                if before != self._file_version(path):
                    raise ValueError(f'Snapshot source changed while reading: {name}')
                self._source_text[name] = text
            return self._source_text[name]

    def _records(self, name, **filters):
        filters = _record_query_filters(name, filters)
        if self._closed:
            raise ValueError('Snapshot is closed')
        if 'catalog' in self._connections:
            payloads = None
            with self._connect('catalog') as db:
                available = db.execute('SELECT 1 FROM dataset WHERE name=?', (name,)).fetchone()
                if available:
                    query = 'SELECT payload FROM record WHERE dataset=?'
                    params = [name]
                    for key, value in filters.items():
                        if isinstance(value, (list, dict)) or (isinstance(value, int) and (not -2 ** 63 <= value < 2 ** 63)):
                            continue
                        if isinstance(value, str) and '\x00' in value:
                            continue
                        query += f" AND json_extract(payload,'$.{key}') IS ?"
                        params.append(value)
                    payloads = db.execute(query + ' ORDER BY ordinal', params).fetchall()
            if payloads is not None:
                for payload, in payloads:
                    if self._closed:
                        raise ValueError('Snapshot is closed')
                    row = json.loads(payload)
                    if _record_matches(row, filters):
                        yield row
                return
        if self._catalog_required:
            raise FileNotFoundError(f'Dataset {name!r} unavailable in {self.catalog}')
        if name in {'ix_stress_notes', 'appendix_iv_symbols', 'appendix_ii_standards', 'ix5_factors'}:
            rows = json.loads(self._read_source(f'{name}.json'))
            if name == 'appendix_iv_symbols':
                rows = [entry for page in rows for entry in page['entries']]
            for row in rows:
                if self._closed:
                    raise ValueError('Snapshot is closed')
                if _record_matches(row, filters):
                    yield row
            return
        for line in self._read_source(f'{name}.jsonl').splitlines():
            if self._closed:
                raise ValueError('Snapshot is closed')
            row = json.loads(line)
            if _record_matches(row, filters):
                yield row

    def _optional_transcription(self, name):
        if 'catalog' in self._connections:
            with self._connect('catalog') as db:
                available = db.execute('SELECT 1 FROM dataset WHERE name=?', (name,)).fetchone()
            if available:
                records = list(self._records(name))
                if len(records) != 1 or not isinstance(records[0], dict):
                    raise ValueError(f'Transcription {name} requires exactly one object')
                return records[0]
        if self._catalog_required:
            raise FileNotFoundError(f'Required catalog transcription {name} is unavailable')
        filename = f'{name}.json'
        return json.loads(self._read_source(filename)) if filename in self._source_versions else None

    def page(self, pdf_page):
        with self._connect() as db:
            row = db.execute('SELECT pdf_page,printed_label,status,image_path,image_sha256,text_stream,\n                          text_positioned,width,height,rotation FROM page WHERE pdf_page=?', (pdf_page,)).fetchone()
        if row is None:
            raise KeyError(pdf_page)
        return dict(row)

    def datasets(self):
        """List published datasets with row counts and source-file provenance."""
        with self._connect('catalog') as db:
            db.row_factory = sqlite3.Row
            return [dict(row) for row in db.execute('SELECT d.name,d.file_name,d.row_count,s.sha256,s.byte_count\n                   FROM dataset d JOIN source_file s ON s.name=d.file_name ORDER BY d.name')]

    def dataset_records(self, name, *, after_ordinal=0, limit=100):
        """Read an ordered batch of catalog records after an exclusive ordinal."""
        if type(after_ordinal) is not int or after_ordinal < 0 or type(limit) is not int or (limit < 1):
            raise ValueError('Provide a nonnegative integer cursor and a positive integer limit')
        with self._connect('catalog') as db:
            if db.execute('SELECT 1 FROM dataset WHERE name=?', (name,)).fetchone() is None:
                raise KeyError(name)
            return [{'ordinal': ordinal, 'payload': json.loads(payload)} for ordinal, payload in db.execute('SELECT ordinal,payload FROM record WHERE dataset=? AND ordinal>?\n                   ORDER BY ordinal LIMIT ?', (name, after_ordinal, limit))]

    def page_geometry(self, pdf_page, *, kind=None):
        """Return raw PDF geometry in kind and original ordinal order."""
        with self._connect() as db:
            if db.execute('SELECT 1 FROM page WHERE pdf_page=?', (pdf_page,)).fetchone() is None:
                raise KeyError(pdf_page)
            sql = 'SELECT kind,ordinal,x0,top,x1,bottom,content_json FROM geometry WHERE pdf_page=?'
            params = (pdf_page,)
            if kind is not None:
                sql += ' AND kind=?'
                params = (pdf_page, kind)
            return [{'kind': row['kind'], 'ordinal': row['ordinal'], 'bbox': [row[key] for key in ('x0', 'top', 'x1', 'bottom')], 'payload': json.loads(row['content_json'])} for row in db.execute(sql + ' ORDER BY kind,ordinal', params)]

    def embedded_images(self, pdf_page=None):
        """Return metadata for extracted PDF image resources, optionally by page."""
        filters = {} if pdf_page is None else {'pdf_page': pdf_page}
        return list(self._records('embedded_images', **filters))

    def _embedded_image_placement(self, pdf_page, ordinal):
        record = next((item for item in self.embedded_images(pdf_page) if item['ordinal'] == ordinal), None)
        if record is None or 'pixel_to_page_affine' not in record:
            raise KeyError((pdf_page, ordinal))
        return record

    def embedded_image_page_point(self, pdf_page, *, ordinal, x_px, y_px):
        """See the public API and extraction documentation."""
        from math import isfinite
        record = self._embedded_image_placement(pdf_page, ordinal)
        if not (isfinite(x_px) and isfinite(y_px) and (0 <= x_px <= record['width_px']) and (0 <= y_px <= record['height_px'])):
            raise ValueError('Image point is outside the raster')
        a, b, c, d, e, f = record['pixel_to_page_affine']
        return (a * x_px + b * y_px + c, d * x_px + e * y_px + f)

    def embedded_image_pixel_point(self, pdf_page, *, ordinal, x, top):
        """Map a PDF page point into top-left raster edge coordinates."""
        from math import isfinite
        record = self._embedded_image_placement(pdf_page, ordinal)
        if not (isfinite(x) and isfinite(top)):
            raise ValueError('Page coordinates must be finite')
        a, b, c, d, e, f = record['pixel_to_page_affine']
        determinant = a * e - b * d
        if determinant == 0:
            raise ValueError('Image placement is singular')
        dx, dy = (x - c, top - f)
        x_px = (e * dx - b * dy) / determinant
        y_px = (a * dy - d * dx) / determinant
        width, height = (record['width_px'], record['height_px'])
        tolerance = 1e-08
        if not (-tolerance <= x_px <= width + tolerance and -tolerance <= y_px <= height + tolerance):
            raise ValueError('Page point is outside the placed image')
        return (min(width, max(_piping_reference_rc3('rc3:b3112.snapshot:426:30'), x_px)), min(height, max(_piping_reference_rc3('rc3:b3112.snapshot:426:59'), y_px)))

    def search(self, text, *, limit=20):
        """Search for a phrase using SQLite's Unicode tokenizer."""
        if not text.strip() or not 1 <= limit <= self.page_count:
            raise ValueError(f'Provide a nonempty phrase and limit between 1 and {self.page_count}')
        phrase = '"' + text.replace('"', '""') + '"'
        with self._connect() as db:
            return [dict(row) for row in db.execute('SELECT p.pdf_page,p.printed_label,p.image_path\n                   FROM page_search JOIN page p ON p.pdf_page=page_search.rowid\n                   WHERE page_search MATCH ? ORDER BY rank,p.pdf_page LIMIT ?', (phrase, limit))]

    def clause(self, label):
        """Return a body clause or a numbered appendix clause by its printed label."""
        if re.fullmatch('(?:[A-F]|[IVX]+)-\\d+(?:\\.\\d+)*', label):
            return self.appendix_clause(label)
        root = '.'.join(label.split('.')[:2])
        for clause in self._records('clause_spans', clause_id=root):
            if root == label:
                return clause
            lines = [line for line in clause['lines'] if line['clause_label'] == label]
            if lines:
                return {'clause_id': label, 'toc_clause_id': root, 'module': clause['module'], 'heading_source': next((line for line in lines if line['is_heading'])), 'lines': lines}
        raise KeyError(label)

    def clause_review_index(self, *, clause_id=None, module=None, has_requirements=None):
        """Return body-clause evidence counts and requirement candidate IDs."""
        filters = {key: value for key, value in {'clause_id': clause_id, 'module': module}.items() if value is not None}
        return [row for row in self._records('clause_review_index', **filters) if has_requirements is None or bool(row['requirement_candidate_ids']) == has_requirements]

    def appendix_review_index(self, *, section=None, clause_id=None):
        """Return supplement headings, publication status, requirement IDs, and citation counts."""
        filters = {key: value for key, value in {'section': section, 'clause_id': clause_id}.items() if value is not None}
        return list(self._records('appendix_review_index', **filters))

    def clauses_without_rule_links(self, *, module=None):
        """Return body clauses with candidate IDs missing an explicit rule-result link."""
        linked = {row['id'] for row in self._records('requirement_rule_links')}
        result = []
        for clause in self.clause_review_index(module=module, has_requirements=True):
            unlinked = [candidate for candidate in clause['requirement_candidate_ids'] if candidate not in linked]
            if unlinked:
                result.append({**clause, 'unlinked_candidate_ids': unlinked})
        return result

    def appendix_iv_stress_on_pressure_basis(self, value, *, stress_unit):
        """Convert Appendix IV stress to the companion pressure unit."""
        from b3112.pl1_scope import _measurement
        pressure_units = {'ksi': 'psi', 'MPa': 'kPa'}
        if stress_unit not in pressure_units:
            raise ValueError('Select ksi or MPa')
        stress = _measurement(value, 'stress')
        if stress is None:
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:488:29'))
        return {'value': stress * _piping_reference_rc3('rc3:b3112.snapshot:489:34'), 'unit': pressure_units[stress_unit], 'requirement': self.requirements(section='IV', candidate_id=_piping_reference_rc3('rc3:b3112.snapshot:490:76'))}

    def appendix_candidates_without_rule_links(self, *, section=None):
        """Return unlinked supplement candidates, including table and figure text."""
        return [candidate for candidate in self.requirements(section=section, has_rule_links=False) if candidate.get('section') is not None]

    def definition_requirement_candidates(self, *, clause_id='GR-1.5'):
        """Identify candidates that share positioned source lines with glossary entries."""
        terms_by_line = {}
        for entry in self.definitions(clause_id=clause_id):
            for line in entry['source_lines']:
                anchor = (line['pdf_page'], tuple(line['word_ordinals']))
                terms_by_line.setdefault(anchor, set()).add(entry['term'])
        matches = []
        for candidate in self.requirements(clause_id=clause_id):
            terms = set()
            for line in candidate['sources']:
                anchor = (line['pdf_page'], tuple(line['word_ordinals']))
                terms.update(terms_by_line.get(anchor, ()))
            if terms:
                matches.append({**candidate, 'definition_terms': sorted(terms)})
        return matches

    def review_gr_scope(self, *, scope_context=None, **evidence):
        """Return the GR-1.1 boundary assessment and positioned text."""
        from b3112.gr11_scope import review_general_scope
        from .gr_scope_contract import ScopeSources, source_identity
        from .gr_scope_project import validate_context
        validate_context(scope_context, source_release=source_identity(self))
        review = review_general_scope(**evidence)
        return ScopeSources(self, 'review_gr_scope', {'review': review, 'scope_context': scope_context}).bind_gr('GR-1.1', evidence, scope_context)

    def review_gr_design_intent(self, *, scope_context=None, **evidence):
        """See the public API and extraction documentation."""
        from b3112.gr13_design_intent import review_design_intent
        from .gr_scope_contract import ScopeSources, source_identity
        from .gr_scope_project import validate_context
        validate_context(scope_context, source_release=source_identity(self))
        findings = review_design_intent(**evidence)
        return ScopeSources(self, 'review_gr_design_intent', {'findings': findings, 'scope_context': scope_context}).bind_gr('GR-1.3', evidence, scope_context)

    def rule_api_links(self, clause_id=None):
        """Return published execution links and the dataset declaring each link."""
        filters = {} if clause_id is None else {'clause_id': clause_id}
        links = []
        for dataset in RULE_API_LINK_DATASETS:
            try:
                links.extend(({'link_dataset': dataset, **row} for row in self._records(dataset, **filters)))
            except FileNotFoundError:
                if dataset not in _piping_reference('b3112.snapshot:546:34'):
                    raise
        return links

    def clause_execution_index(self, *, module=None, has_requirements=None, has_exact_api_links=None, include_referral_links=False, has_unmapped_requirements=None, has_unresolved_requirements=None):
        """See the public API and extraction documentation."""
        links_by_clause = {}
        for row in self.rule_api_links():
            if row.get('clause_id') is not None:
                links_by_clause.setdefault(row['clause_id'], []).append(row)
        try:
            mapped_candidates = {row['id'] for row in self._records('requirement_rule_links')}
        except FileNotFoundError:
            mapped_candidates = set()
        try:
            dispositions = {row['id']: row['kind'] for row in self._records('requirement_candidate_dispositions')}
        except FileNotFoundError:
            dispositions = {}
        referrals_by_clause = {}
        if include_referral_links:
            for referral in self.ip_construction_referrals():
                target = referral['target_label']
                related = list(links_by_clause.get(target, ()))
                whole_target = referral['printed_reference'] == target or referral['target_kind'] == 'appendix'
                if whole_target:
                    prefix = target.removeprefix('Appendix ') + ('-' if referral['target_kind'] == 'appendix' else '.')
                    related.extend((link for label, links in links_by_clause.items() if label.startswith(prefix) for link in links))
                referrals_by_clause.setdefault(referral['clause_id'], []).append({**referral, 'target_api_links': related})
            for number in range(1, 5):
                clause = f'IP-1.2.{number}'
                target = f'GR-1.2.{number}'
                for citation in self.clause_citations(clause, include_clauses=True)['clauses']:
                    if citation['native_label'] == 'GR-1.2':
                        referrals_by_clause.setdefault(clause, []).append({**citation, 'printed_reference': citation['native_label'], 'target_label': target, 'target_kind': 'clause', 'target_api_links': links_by_clause.get(target, [])})
        rows = []
        for row in self.clause_review_index(module=module) + self.appendix_review_index():
            if module is not None and row['module'] != module:
                continue
            links = links_by_clause.get(row['clause_id'], [])
            if has_requirements is not None and bool(row['requirement_candidate_ids']) != has_requirements:
                continue
            if has_exact_api_links is not None and bool(links) != has_exact_api_links:
                continue
            candidate_ids = row['requirement_candidate_ids']
            unmapped = [item for item in candidate_ids if item not in mapped_candidates]
            if has_unmapped_requirements is not None and bool(unmapped) != has_unmapped_requirements:
                continue
            unresolved = [item for item in unmapped if item not in dispositions]
            if has_unresolved_requirements is not None and bool(unresolved) != has_unresolved_requirements:
                continue
            result = {**row, 'exact_api_links': links, 'mapped_requirement_candidate_ids': [item for item in candidate_ids if item in mapped_candidates], 'unmapped_requirement_candidate_ids': unmapped, 'unresolved_requirement_candidate_ids': unresolved, 'requirement_candidate_dispositions': {item: dispositions[item] for item in unmapped if item in dispositions}}
            if include_referral_links:
                result['referral_links'] = referrals_by_clause.get(row['clause_id'], [])
            rows.append(result)
        return rows

    def requirement_execution_index(self, *, module=None, clause_id=None, candidate_id=None, include_referral_links=False, has_reviewed_rule_links=None, table_label=None):
        """See the public API and extraction documentation."""
        execution = self.clause_execution_index(module=module, include_referral_links=include_referral_links)
        by_candidate = {candidate: row for row in execution for candidate in row['requirement_candidate_ids']}
        reviewed_by_candidate = {}
        links_by_clause = {}
        try:
            mappings = list(self._records('requirement_rule_links'))
        except FileNotFoundError:
            mappings = []
        for mapping in mappings:
            target = mapping['clause_id']
            if target not in links_by_clause:
                links_by_clause[target] = self.rule_api_links(target)
            link, = (link for link in links_by_clause[target] if link.get('entry_point') == mapping['entry_point'] and ('wrapper' not in mapping or link.get('wrapper') == mapping['wrapper']) and ('kind' not in mapping or link.get('kind') == mapping['kind']))
            reviewed_by_candidate.setdefault(mapping['id'], []).append({**link, **({'wrapper_inputs': {**link.get('wrapper_inputs', {}), **mapping['wrapper_inputs']}} if 'wrapper_inputs' in mapping else {}), 'result_group': mapping['result_group'], 'result_fields': tuple(mapping['result_fields']), **({'check_clause': mapping['check_clause']} if 'check_clause' in mapping else {})})
        try:
            dispositions = {item['id']: item['kind'] for item in self._records('requirement_candidate_dispositions')}
        except FileNotFoundError:
            dispositions = {}
        results = []
        for candidate in self.requirements(module=module, clause_id=clause_id, candidate_id=candidate_id, table_label=table_label):
            row = by_candidate.get(candidate['id'])
            reviewed_links = reviewed_by_candidate.get(candidate['id'], [])
            if has_reviewed_rule_links is not None and bool(reviewed_links) != has_reviewed_rule_links:
                continue
            result = {'candidate': candidate, 'indexed_clause': None if row is None else row['clause_id'], 'clause_api_links': [] if row is None else row['exact_api_links'], 'reviewed_rule_links': reviewed_links}
            if candidate['id'] in dispositions:
                result['candidate_disposition'] = dispositions[candidate['id']]
            if include_referral_links:
                result['referral_links'] = [] if row is None else self._citations_in_requirement(candidate['sources'], {'referrals': row['referral_links']})['referrals']
            results.append(result)
        return results

    def requirement_execution_summary(self, *, module=None, clause_id=None, table_label=None):
        """Count extracted candidates and explicit rule links by source clause, optionally for one table."""
        summaries = {}
        for row in self.requirement_execution_index(module=module, clause_id=clause_id, table_label=table_label):
            candidate = row['candidate']
            key = (candidate.get('module'), candidate.get('section'), candidate.get('clause_id'))
            summary = summaries.setdefault(key, {'module': key[_piping_reference_rc3('rc3:b3112.snapshot:685:30')], 'section': key[_piping_reference_rc3('rc3:b3112.snapshot:685:49')], 'clause_id': key[_piping_reference_rc3('rc3:b3112.snapshot:685:70')], **({'table_label': table_label} if table_label is not None else {}), 'candidates': _piping_reference_rc3('rc3:b3112.snapshot:687:30'), 'candidates_with_reviewed_rule_links': _piping_reference_rc3('rc3:b3112.snapshot:687:72'), 'candidates_without_reviewed_rule_links': _piping_reference_rc3('rc3:b3112.snapshot:688:58'), 'candidates_with_disposition': _piping_reference_rc3('rc3:b3112.snapshot:689:47'), 'candidates_pending_review': _piping_reference_rc3('rc3:b3112.snapshot:690:45')})
            summary['candidates'] += 1
            if row['reviewed_rule_links']:
                summary['candidates_with_reviewed_rule_links'] += 1
            else:
                summary['candidates_without_reviewed_rule_links'] += 1
                if 'candidate_disposition' in row:
                    summary['candidates_with_disposition'] += 1
                else:
                    summary['candidates_pending_review'] += 1
        return list(summaries.values())

    def clause_execution_summary(self, *, module=None, include_referral_links=False):
        """Count indexed clauses and exact links by module, including requirement-bearing gaps."""
        summaries = {}
        for row in self.clause_execution_index(module=module, include_referral_links=include_referral_links):
            name = row['module']
            summary = summaries.setdefault(name, {'module': name, 'clauses': _piping_reference_rc3('rc3:b3112.snapshot:709:43'), 'clauses_with_requirements': _piping_reference_rc3('rc3:b3112.snapshot:709:75'), 'clauses_with_exact_api_links': _piping_reference_rc3('rc3:b3112.snapshot:710:48'), 'requirement_clauses_without_exact_api_links': _piping_reference_rc3('rc3:b3112.snapshot:710:98')})
            required = bool(row['requirement_candidate_ids'])
            linked = bool(row['exact_api_links'])
            summary['clauses'] += 1
            summary['clauses_with_requirements'] += required
            summary['clauses_with_exact_api_links'] += linked
            summary['requirement_clauses_without_exact_api_links'] += required and (not linked)
            if include_referral_links:
                key = 'requirement_clauses_with_referral_links_only'
                referral_linked = any((referral['target_api_links'] for referral in row['referral_links']))
                summary[key] = summary.get(key, 0) + (required and (not linked) and referral_linked)
        return list(summaries.values())

    def supplement(self, section):
        rows = list(self._records('supplement_spans', section=section))
        if not rows:
            raise KeyError(section)
        if len(rows) != 1:
            from b3112.catalog import CatalogDataError
            raise CatalogDataError('DUPLICATE_SUPPLEMENT', dataset='supplement_spans', scope=section, detail=f'Expected one supplement span, found {len(rows)}')
        return rows[0]

    def appendix(self, section, *, include_references=False):
        """Return an appendix by its identifier or citation label, with optional incoming references."""
        label = ' '.join(section.upper().split())
        section = label.removeprefix('APPENDIX ')
        appendix = self.supplement(section)
        if appendix['section_kind'] not in {'mandatory_appendix', 'nonmandatory_appendix'}:
            raise KeyError(section)
        if include_references:
            appendix['incoming_references'] = self.references_to(f'Appendix {section}', target_kind='appendix')
        return appendix

    def appendix_clause(self, label, *, include_descendants=False):
        """Return the source lines for a numbered appendix heading and optionally its descendants."""
        label = label.strip().upper()
        if '-' not in label:
            raise KeyError(label)
        matches = self.appendix_review_index(clause_id=label)
        if not matches:
            raise KeyError(label)
        if len(matches) != 1:
            from b3112.catalog import CatalogDataError
            raise CatalogDataError('DUPLICATE_APPENDIX_CLAUSE', dataset='appendix_review_index', scope=label, detail=f'Expected one index entry, found {len(matches)}')
        section = matches[0]['section']
        appendix = self.appendix(section)
        heading = next((line for line in appendix['lines'] if line['is_heading'] and line['clause_label'] == label), None)
        if heading is None:
            from b3112.catalog import CatalogDataError
            raise CatalogDataError('MISSING_APPENDIX_HEADING', dataset='supplement_spans', scope=label, detail='Indexed clause has no positioned heading', field='lines')
        lines = [line for line in appendix['lines'] if line['clause_label'] == label or (include_descendants and (line['clause_label'] or '').startswith(label + '.'))]
        return {'clause_id': label, 'section': section, 'section_kind': appendix['section_kind'], 'publication_status': appendix['publication_status'], 'module': appendix['module'], 'heading_source': heading, 'lines': lines}

    def case186_paragraphs(self, clause_id=None):
        """Return positioned source lines for Case 186 paragraphs (a) through (j)."""
        filters = {} if clause_id is None else {'clause_id': clause_id}
        return list(self._records('case186_paragraphs', **filters))

    def case186_api_links(self, clause_id=None):
        """Return Case 186 source paragraphs and their Python wrapper entry points."""
        filters = {} if clause_id is None else {'clause_id': clause_id}
        return list(self._records('case186_api_links', **filters))

    def case186_child_paragraphs(self, clause_id=None):
        """Return positioned source lines for numbered Case 186 subparagraphs."""
        filters = {} if clause_id is None else {'clause_id': clause_id}
        return list(self._records('case186_child_paragraphs', **filters))

    def case186_clause_wrappers(self, clause_id=None):
        """Return the published wrapper and its scope for each positioned clause."""
        filters = {} if clause_id is None else {'clause_id': clause_id}
        return list(self._records('case186_clause_wrappers', **filters))

    def case186_clause_requirements(self, clause_id):
        """Return candidates and overlapping lines for a Case 186 source ID."""
        return list(self._records('case186_clause_requirements', clause_id=clause_id))

    def case186_additional_sources(self, source_id=None):
        """Return positioned Case 186 introduction, reply lead-in, footnote, and tables."""
        filters = {} if source_id is None else {'clause_id': source_id}
        return list(self._records('case186_additional_sources', **filters))

    def case186_inquiry(self):
        """Return the positioned applicability question, reply, and reply conditions."""
        from b3112.catalog import CatalogDataError
        sources = []
        for label, marker in _piping_reference('b3112.snapshot:812:28'):
            rows = self.case186_additional_sources(label)
            if len(rows) != 1 or not rows[0].get('lines'):
                raise CatalogDataError('MISSING_CASE_SOURCE', dataset='case186_additional_sources', scope=label, detail=f'Expected one nonempty source, found {len(rows)}')
            if not any((line.get('search_text', '').lstrip().startswith(marker) for line in rows[0]['lines'])):
                raise CatalogDataError('MISSING_CASE_SOURCE_MARKER', dataset='case186_additional_sources', scope=label, detail=f'No {marker} source marker', field='lines')
            sources.append(rows[0])
        inquiry, reply = sources
        return {'inquiry': inquiry, 'reply': reply, 'conditions': self.case186_paragraphs()}

    def review_case186_sectorial_scan(self, *, weld_thickness, unit, demonstration_met=None, multiple_linear_passes=None, full_volume_detectability=None):
        """Review the demonstration and recommendations for a proposed S-scan."""
        from b3112.ip34_design_evidence import Finding
        from b3112.pl231_reinforcement import _dimension
        thresholds = _piping_reference('b3112.snapshot:830:21')
        if unit not in thresholds:
            raise ValueError('Select mm or in')
        thick_section = _dimension(weld_thickness, _piping_reference_rc3('rc3:b3112.snapshot:828:51')) > thresholds[unit]
        clause = 'Case 186 footnote 1'
        checks = (('demonstration_met', True, False, demonstration_met), ('multiple_linear_passes', thick_section, True, multiple_linear_passes), ('full_volume_detectability', True, True, full_volume_detectability))
        findings = []
        for field, applies, recommended, value in checks:
            if value is not None and type(value) is not bool:
                raise ValueError(f'{field} must be boolean or unknown')
            statuses = {None: 'needs_evidence', True: 'met', False: 'recommendation_not_met' if recommended else 'not_met'}
            findings.append(Finding(field, clause, statuses[value] if applies else 'not_applicable', 260))
        source, = self.case186_additional_sources(clause)
        return {'findings': tuple(findings), 'source_lines': source['lines']}

    def leak_test_api_links(self, clause_id=None):
        """Return published clause-to-callable links, optionally for an exact clause ID."""
        filters = {} if clause_id is None else {'clause_id': clause_id}
        return list(self._records('leak_test_api_links', **filters))

    def execution_support_matrix(self):
        """Describe direct, Snapshot and generic support without rewriting catalog rows."""
        from .direct_routes import support_matrix
        return support_matrix(self)

    def evaluate_registered_function(self, *, clause_id, python_module, entry_point, call_args=(), call_inputs=None):
        """Run an explicitly registered direct function with owned input/source evidence."""
        from .direct_routes import evaluate
        return evaluate(self, clause_id=clause_id, python_module=python_module, entry_point=entry_point, call_args=call_args, call_inputs=call_inputs)

    def review_ip_alternative_leak_test(self, **inputs):
        """Review IP-10.10 eligibility, weld evidence, and supplemental checks."""
        from b3112.ip1010_alternative import review_alternative_test
        return review_alternative_test(**inputs)

    def review_ip_positioned_alternative_leak_test(self, **inputs):
        """Return the alternative test review with eligibility and source evidence."""
        result = self.evaluate_ip_leak_test('review_alternative_test', **inputs)
        result['rule_links'] = [link for link in result['rule_links'] if link.get('wrapper') == 'review_ip_positioned_alternative_leak_test']
        result['source_lines']['IP-10.10'] = [line for line in self.clause('IP-10.10')['lines'] if line['clause_label'] == 'IP-10.10']
        result['source_lines']['IP-10.5.1'] = self.clause('IP-10.5.1')['lines']
        result['system_findings'] = result['review'].system_findings
        result['rule_evidence'] = self._linked_rule_evidence('review_ip_positioned_alternative_leak_test', 'review_alternative_test', result, {})
        result['weld_rule_evidence'] = {weld.id: self._linked_rule_evidence('review_ip_positioned_alternative_leak_test', 'review_alternative_test', {'findings': weld.findings, 'source_lines': {'IP-10.10.1': ()}}, {}) for weld in result['review'].weld_reviews}
        return result

    def review_ip_positioned_leak_test_preparation(self, operation, /, **inputs):
        """Return common leak test preparation checks and calculations with sources."""
        if operation not in _piping_reference('b3112.snapshot:898:28'):
            raise ValueError(f'Unknown leak test preparation operation: {operation}')
        result = self.evaluate_ip_leak_test(operation, **inputs)
        review = result['review']
        if operation == 'external_pressure_test_minimum':
            result['pressure'] = {'minimum_internal_gage_pressure': review}
        elif operation != 'calculate_yield_limited_test_pressure':
            if operation == 'review_route':
                findings = review.findings
            elif operation in ('review_post_test_change', 'review_flanged_joint_exemption'):
                findings = (review,)
            else:
                findings = review
            result.update(self._ip_joint_findings(findings))
        result['rule_evidence'] = self._linked_rule_evidence('review_ip_positioned_leak_test_preparation', operation, result, {'operation': operation}, include_review_values=True)
        return result

    def review_ip_positioned_hydrostatic_test(self, operation, /, **inputs):
        """Return the selected hydrostatic test review and its positioned source."""
        if operation not in ('review_test_fluid', 'calculate_hydrostatic_pressure', 'review_joint_vessel_test'):
            raise ValueError(f'Unknown hydrostatic test operation: {operation}')
        result = self.evaluate_ip_leak_test(operation, **inputs)
        if operation != 'calculate_hydrostatic_pressure':
            result['findings'] = result['review']
        result['rule_evidence'] = self._linked_rule_evidence('review_ip_positioned_hydrostatic_test', operation, result, {'operation': operation}, include_review_values=True)
        return result

    def review_ip_positioned_pressure_leak_test(self, operation, /, *args, **inputs):
        """Return pneumatic, combined, or sensitive pressure test findings and sources."""
        if operation not in ('review_pneumatic_test', 'review_combined_test', 'review_sensitive_test'):
            raise ValueError(f'Unknown pressure leak test operation: {operation}')
        result = self.evaluate_ip_leak_test(operation, *args, **inputs)
        result['findings'] = result['review']
        result['rule_evidence'] = self._linked_rule_evidence('review_ip_positioned_pressure_leak_test', operation, result, {'operation': operation})
        return result

    def evaluate_ip_leak_test(self, entry_point, /, *args, **inputs):
        """Run a published IP leak-test entry point and return positioned sources."""
        from b3112 import ip1010_alternative as alternative
        from b3112 import ip105_leak_review as leak
        from b3112 import ip105_preparation as prep
        from b3112 import ip106_hydrostatic as hydro
        from b3112 import ip107_109_leak_tests as tests
        handlers = {name: module for module, names in ((leak, ('review_route', 'review_closure_weld_exemption', 'review_post_test_change')), (prep, _piping_reference('b3112.snapshot:957:19')), (hydro, ('review_test_fluid', 'calculate_hydrostatic_pressure', 'review_joint_vessel_test', 'calculate_yield_limited_test_pressure')), (tests, _piping_reference('b3112.snapshot:961:20')), (alternative, ('review_weld', 'review_alternative_test'))) for name in names}
        if entry_point not in handlers:
            raise ValueError('Unknown IP leak-test entry point')
        module = handlers[entry_point]
        links = [link for link in self.leak_test_api_links() if link['entry_point'] == entry_point and link['python_module'] == module.__name__]
        if not links:
            raise KeyError(entry_point)
        pages_by_clause = {}
        for link in links:
            pages_by_clause.setdefault(link['clause_id'], set()).update((link['pdf_page'], *link.get('additional_pdf_pages', ())))
        result = {'review': getattr(module, entry_point)(*args, **inputs), 'rule_links': links, 'source_lines': {clause: [line for line in self.clause(clause)['lines'] if line['pdf_page'] in pages] for clause, pages in pages_by_clause.items()}}
        if entry_point == 'calculate_hydrostatic_pressure':
            result['source_equation_candidates'] = self.equations('24', clause_id='IP-10.6.2', include_regions=True)
        return result

    def appendix_i_api_links(self, clause_id=None):
        """Return Appendix I clause-to-callable links, optionally for an exact clause ID."""
        filters = {} if clause_id is None else {'clause_id': clause_id}
        return list(self._records('appendix_i_api_links', **filters))

    def evaluate_appendix_i(self, entry_point, /, *args, **inputs):
        """Run an Appendix I check and attach its catalogued source provisions."""
        from b3112 import app_i_compressor_building as building
        from b3112 import app_i_compressor_piping as piping
        from b3112 import app_i_compressor_safety as safety
        from b3112 import app_i_compressor_shutdown as shutdown
        from b3112 import app_i_instrument_piping as instruments
        from b3112 import app_i_metering as metering
        from b3112.source_binding import SourceBinding, validate_handler_dtos
        handlers = {handler.__name__: handler for handler in (building.review_compressor_building, building.review_exit_area, building.review_fenced_area, shutdown.review_electrical_and_fire_protection, shutdown.review_emergency_shutdown, safety.review_unit_protection, safety.review_station_pressure_protection, safety.review_hydrogen_engine_muffler, safety.review_building_detection, piping.review_station_piping, piping.review_fuel_piping, instruments.review_instrument_piping, metering.review_metering, metering.review_optional_design_considerations, metering.review_pressure_flow, metering.review_electrical)}
        if not isinstance(entry_point, str) or entry_point not in handlers:
            raise ValueError('Unknown Appendix I entry point')
        handler = handlers[entry_point]
        validate_handler_dtos(handler, args, inputs)
        if entry_point == 'review_emergency_shutdown' and inputs.get('location_basis') is not None:
            from .shutdown_binding import request_binding as shutdown_request_binding
            from .api import release_identity
            if self.verified_catalog_sha256 is None:
                raise ValueError('Documented shutdown locations require a verified Snapshot')
            shutdown_request_binding('evaluate_appendix_i', inputs, (entry_point, *args), project_id=None, source_release=release_identity(self), resolved=True)
        binding = SourceBinding(self, 'evaluate_appendix_i')
        links = binding.read(lambda: [link for link in self.appendix_i_api_links() if link['entry_point'] == entry_point and link['python_module'] == handler.__module__], stage='route_source_lookup', dataset='appendix_i_api_links', scope=entry_point)
        if not links:
            binding.fail('MISSING_SOURCE_ROUTE', 'No positioned handler source declarations', stage='route_source_lookup', dataset='appendix_i_api_links', scope=entry_point)
        sources = {}
        lines = binding.read(lambda: self.supplement('I')['lines'], stage='source_lookup', dataset='supplement_spans', scope='I')
        for link in links:
            pages = {link['pdf_page'], *link.get('additional_pdf_pages', ())}
            clause = link['clause_id']
            sources[clause] = binding.lines([line for line in lines if line['clause_label'] == clause and line['pdf_page'] in pages], dataset='supplement_spans', scope=clause, required_labels=(clause,))
        result = binding.calculated({'review': handler(*args, **inputs), 'rule_links': links, 'source_lines': sources})
        if entry_point == 'review_emergency_shutdown' and inputs.get('transmission_station') is True:
            from .shutdown_binding import assess_locations
            result['shutdown_location_assessment'] = assess_locations(inputs.get('locations'), inputs.get('location_basis'))
        if isinstance(result['review'], tuple):
            result['findings'] = result['review']
        elif isinstance(result['review'], (safety.DetectionReview, metering.FlowReview)):
            result['findings'] = result['review'].findings
        if entry_point == 'review_instrument_piping' and inputs.get('permanently_closed_system') is True:
            result['scope_exclusion'] = _piping_reference('b3112.snapshot:1050:38')
        if 'findings' in result:
            binding.calculated(result)
            result['rule_evidence'] = binding.rule_evidence(lambda: self._linked_rule_evidence('evaluate_appendix_i', entry_point, result, inputs), scope=entry_point, require_nonempty=bool(result['findings']))
            result['requirement_binding_status'] = 'candidate_links_only' if result['findings'] else 'no_computed_findings'
        result['source_refs'] = tuple(binding.refs)
        return result

    def appendix_vii_api_links(self, clause_id=None):
        """Find implemented Appendix VII Python reviews by printed clause identifier."""
        if clause_id is None:
            return [row for row in self._records('appendix_vii_api_links') if 'clause_id' in row]
        return list(self._records('appendix_vii_api_links', clause_id=clause_id))

    def appendix_vii_table_api_links(self, table_label=None):
        """Find Appendix VII Python functions linked to the leak action tables."""
        if table_label is None:
            return [row for row in self._records('appendix_vii_api_links') if 'table_label' in row]
        return list(self._records('appendix_vii_api_links', table_label=table_label))

    def review_appendix_vii_scope(self, **evidence):
        """Return VII-1 scope applicability with positioned source lines."""
        from b3112.app_vii_leak_grades import review_leak_control_scope
        return self._bind_appendix_vii_sources('review_appendix_vii_scope', {'findings': (review_leak_control_scope(**evidence),)}, ('VII-1',), flat=True)

    def review_appendix_vii_method_selection(self, **evidence):
        """Return VII-3.1 survey method selection findings and positioned source lines."""
        from b3112.app_vii_leak_tests import review_survey_method_selection
        return self._bind_appendix_vii_sources('review_appendix_vii_method_selection', {'findings': review_survey_method_selection(**evidence)}, ('VII-3.1',), flat=True, requirements_key='method_selection_requirements')

    def review_appendix_vii_leak_test(self, method, **evidence):
        """See the public API and extraction documentation."""
        from b3112 import app_vii_leak_tests as tests
        methods = {'surface': (tests.review_surface_survey, 'VII-3.2'), 'subsurface': (tests.review_subsurface_survey, 'VII-3.3'), 'vegetation': (tests.review_vegetation_survey, 'VII-3.4'), 'pressure_drop': (tests.review_pressure_drop_test, 'VII-3.5'), 'bubble': (tests.review_bubble_leak_test, 'VII-3.6'), 'ultrasonic': (tests.review_ultrasonic_test, 'VII-3.7')}
        if not isinstance(method, str) or method not in methods:
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:1088:29'))
        handler, root = methods[method]
        findings = handler(**evidence)
        aliases = {'VII-3.2.1': 'VIII-3.2.1'} if method == 'surface' else {}
        return self._bind_appendix_vii_sources('review_appendix_vii_leak_test', {'findings': findings}, (root,), flat=True, descendants=True, aliases=aliases, required_labels=tuple(dict.fromkeys((item.clause for item in findings))))

    def _bind_appendix_vii_sources(self, wrapper, result, clauses, *, flat=False, descendants=False, aliases=None, required_labels=(), requirements_key=None):
        from b3112.source_binding import SourceBinding
        binding = SourceBinding(self, wrapper)
        binding.calculated(result)
        lines = binding.read(lambda: self.supplement('VII')['lines'], stage='source_lookup', dataset='supplement_spans', scope='VII')
        sources = {}
        aliases = {} if aliases is None else aliases
        for clause in clauses:
            selected = [line for line in lines if line.get('clause_label') == clause or (descendants and isinstance(line.get('clause_label'), str) and line['clause_label'].startswith(clause + '.')) or line.get('clause_label') in aliases.values()]
            labels = {line.get('clause_label') for line in selected}
            subclauses = {}
            required = required_labels or (clause,)
            for label in required:
                match = re.fullmatch('([^()]+)((?:\\([a-z]+\\)|\\([0-9]+\\))+)', label)
                if label not in labels and label not in aliases and match and (match[1] in labels):
                    subclauses[label] = (match[_piping_reference_rc3('rc3:b3112.snapshot:1115:45')], re.findall('\\(([^()]+)\\)', match[_piping_reference_rc3('rc3:b3112.snapshot:1115:81')]))
            sources[clause] = binding.lines(selected, dataset='supplement_spans', scope=clause, aliases=aliases, required_labels=tuple((subclauses[label][0] if label in subclauses else label for label in required)))
            for label, (parent, markers) in subclauses.items():
                span = [line for line in sources[clause] if line['clause_label'] == parent]
                for marker in markers:
                    matches = [i for i, line in enumerate(span) if re.match('^\\(' + re.escape(marker) + '\\)(?:\\s|$)', line['search_text'].lstrip())]
                    if len(matches) != 1:
                        binding.fail('SOURCE_MARKER_CARDINALITY_ERROR', 'Expected one positioned subparagraph marker', stage='source_text_binding', dataset='supplement_spans', scope=label)
                    start = matches[0]
                    sibling = '^\\([a-z]+\\)' if marker.isalpha() else '^\\([0-9]+\\)'
                    end = next((i for i in range(start + 1, len(span)) if re.match(sibling, span[i]['search_text'].lstrip())), len(span))
                    span = span[start:end]
                binding.lines(span, dataset='supplement_spans', scope=label, aliases={label: parent}, required_labels=(label,))
        result['source_lines'] = next(iter(sources.values())) if flat else sources
        binding.calculated(result)
        if requirements_key:
            result[requirements_key] = binding.requirements(lambda: [row for row in self.requirements(section='VII') if row['clause_id'] in clauses], dataset='requirements', scope=','.join(clauses), required_scopes=clauses)
        result['source_refs'] = tuple(binding.refs)
        return result

    def appendix_vii_definitions(self, term=None):
        """Return Appendix VII's local definitions and the scope note."""
        lines = self.supplement('VII')['lines']
        return {'definitions': self.definitions(term, clause_id='VII-2'), 'scope_source_lines': [line for line in lines if line['clause_label'] == 'VII-2' and (line['is_heading'] or line['search_text'].startswith(('NOTE:', _piping_reference_rc3('rc3:b3112.snapshot:1145:80'))))]}

    def review_appendix_vii_detector_reading(self, *, repeatable_deviation=None, expressed_in_lel=None, unvented_enclosed_space=None, dissipation_rate_considered=None, accumulation_rate_considered=None):
        """See the public API and extraction documentation."""
        from b3112.gr52_operations import _work_control_finding
        checks = (('repeatable_deviation', True, repeatable_deviation, False), ('expressed_in_lel', True, expressed_in_lel, False), ('dissipation_rate_considered', unvented_enclosed_space, dissipation_rate_considered, True), ('accumulation_rate_considered', unvented_enclosed_space, accumulation_rate_considered, True))
        findings = tuple((_work_control_finding(field, 'VII-2', applies, value, advisory=advisory, page=188) for field, applies, value, advisory in checks))
        return {'findings': findings, **self.appendix_vii_definitions('reading')}

    def appendix_vii_pinpointing_scope(self, *, include_source_ref=False):
        """Return the VII-6.1 scope paragraph at its source page."""
        from b3112.source_binding import SourceBinding
        if type(include_source_ref) is not bool:
            raise ValueError('include_source_ref requires bool')
        binding = SourceBinding(self, 'appendix_vii_pinpointing_scope')
        rows = binding.read(lambda: [line for line in self.supplement('VII')['lines'] if line['clause_label'] == 'VII-6.1' and line['pdf_page'] == _piping_reference_rc3('rc3:b3112.snapshot:1171:77')], stage='source_lookup', dataset='supplement_spans', scope='VII-6.1')
        binding.lines(rows, dataset='supplement_spans', scope='VII-6.1', required_labels=('VII-6.1',))
        return {'source_lines': rows, 'source_refs': tuple(binding.refs)} if include_source_ref else rows

    def review_appendix_vii_leak_location(self, **evidence):
        """Return leak location findings with Appendix VII-6 sources."""
        from b3112.app_vii_leak_location import review_leak_location
        findings = review_leak_location(**evidence)
        return self._bind_appendix_vii_sources('review_appendix_vii_leak_location', {'findings': findings}, ('VII-6.2', 'VII-6.3', 'VII-6.1'), requirements_key='leak_location_requirements')

    def review_appendix_vii_leak_examples(self, *, include_unmatched=False, **observations):
        """Return matching table examples and their highest action priority."""
        from b3112.app_vii_leak_grades import match_leak_grade_examples
        from .leak_sources import bind_tables, grade_basis, TABLE_PAGES
        result = match_leak_grade_examples(include_unmatched=include_unmatched, **observations)
        matches = tuple((row.example for row in result if row.status == 'matched')) if include_unmatched else result
        examples = tuple((row.example for row in result)) if include_unmatched else matches
        labels = tuple(dict.fromkeys((item.table for item in examples)))
        response = {'matches': matches, 'highest_priority_example_grade': matches[_piping_reference_rc3('rc3:b3112.snapshot:1193:82')].grade if matches else None, 'inputs': {'include_unmatched': include_unmatched, **observations}, 'leak_grade_basis': grade_basis('all_grade_examples', tuple(TABLE_PAGES), example_grades=tuple((row.grade for row in matches)))}
        if include_unmatched:
            response['example_reviews'] = result
        response = bind_tables(self, 'review_appendix_vii_leak_examples', response, labels=tuple(TABLE_PAGES), clauses=('VII-5.3',))
        response['source_tables'] = {label: response['engine_source_tables'][label] for label in labels}
        return response

    def review_appendix_vii_initial_classification(self, **evidence):
        """Return VII-5.1–VII-5.3 findings and classification criteria."""
        from b3112.app_vii_leak_grades import review_initial_leak_classification
        from .leak_sources import bind_tables, grade_basis, TABLE_PAGES
        result = {'findings': review_initial_leak_classification(**evidence), 'inputs': dict(evidence), 'leak_grade_basis': grade_basis('assignment_evidence', tuple(TABLE_PAGES), assigned_grade=evidence.get('assigned_grade'))}
        result = bind_tables(self, 'review_appendix_vii_initial_classification', result, labels=tuple(TABLE_PAGES), clauses=('VII-5.1', 'VII-5.2', 'VII-5.3'))
        result['source_tables'] = result['engine_source_tables']
        return result

    def review_appendix_vii_reevaluation(self, **evidence):
        """Return VII-5.4 findings and the referenced Grade 2 and 3 action tables."""
        from b3112.app_vii_leak_grades import review_leak_reevaluation
        from .leak_sources import bind_tables, grade_basis
        labels = ('VII-5.3-2', 'VII-5.3-3')
        result = {'findings': (review_leak_reevaluation(**evidence),), 'inputs': dict(evidence), 'leak_grade_basis': grade_basis('reevaluation_criteria', labels)}
        result = bind_tables(self, 'review_appendix_vii_reevaluation', result, labels=labels, clauses=('VII-5.4',))
        result['source_tables'] = result['engine_source_tables']
        return result

    def review_appendix_vii_leak_action_evidence(self, *, grade, **evidence):
        """Return action evidence findings and the assigned grade's source table."""
        from b3112.app_vii_leak_grades import review_leak_action_evidence
        findings = review_leak_action_evidence(grade=grade, **evidence)
        label = f'VII-5.3-{grade}'
        from .leak_sources import bind_tables, grade_basis
        result = {'findings': findings, 'inputs': {'grade': grade, **evidence}, 'leak_grade_basis': grade_basis('assigned_grade_actions', (label,), assigned_grade=grade)}
        result = bind_tables(self, 'review_appendix_vii_leak_action_evidence', result, labels=(label,), clauses=('VII-5.3',))
        result['source_tables'] = result['engine_source_tables']
        return result

    def review_appendix_vii_leak_action_dates(self, *, grade, **evidence):
        """Audit dated action records and return the applicable source table."""
        from b3112.app_vii_leak_grades import review_leak_action_dates
        findings = review_leak_action_dates(grade=grade, **evidence)
        label = f'VII-5.3-{grade}'
        from .leak_sources import bind_tables, grade_basis
        result = {'findings': findings, 'inputs': {'grade': grade, **evidence}, 'leak_grade_basis': grade_basis('assigned_grade_actions', (label,), assigned_grade=grade)}
        result = bind_tables(self, 'review_appendix_vii_leak_action_dates', result, labels=(label,), clauses=('VII-5.3',))
        result['source_tables'] = result['engine_source_tables']
        return result

    def evaluate_appendix_vii_leak_actions(self, *, percent_lel_in_enclosed_space=None, **schedule_inputs):
        """Return the assigned-grade schedule, optional table example and source tables."""
        from b3112.app_vii_leak_grades import enclosed_space_grade_example, schedule_leak_actions
        from .leak_sources import bind_tables, grade_basis, TABLE_PAGES
        schedule = schedule_leak_actions(**schedule_inputs)
        example = None if percent_lel_in_enclosed_space is None else enclosed_space_grade_example(percent_lel_in_enclosed_space)
        labels = tuple((f'VII-5.3-{grade}' for grade in dict.fromkeys((grade for grade in (schedule_inputs['grade'], example) if grade is not None))))
        engine_labels = tuple(TABLE_PAGES) if percent_lel_in_enclosed_space is not None else labels
        result = {'schedule': schedule, 'enclosed_space_example_grade': example, 'inputs': {'percent_lel_in_enclosed_space': percent_lel_in_enclosed_space, **schedule_inputs}, 'leak_grade_basis': grade_basis('assigned_grade_actions', engine_labels, assigned_grade=schedule_inputs['grade'], example_grades=() if example is None else (example,))}
        result = bind_tables(self, 'evaluate_appendix_vii_leak_actions', result, labels=engine_labels, clauses=('VII-5.3',))
        result['source_tables'] = {label: result['engine_source_tables'][label] for label in labels}
        return result

    def review_appendix_vii_detection_instrument(self, **evidence):
        """Return instrument operation and calibration findings with Appendix VII sources."""
        from b3112.app_vii_instruments import review_detection_instrument
        findings = review_detection_instrument(**evidence)
        return self._bind_appendix_vii_sources('review_appendix_vii_detection_instrument', {'findings': findings}, ('VII-4.1', 'VII-4.2'), requirements_key='instrument_requirements')

    def review_appendix_vi_technical_inquiry(self, **inputs):
        """Return draft checks and the relevant 2014 Appendix VI source lines."""
        from b3112.app_vi_inquiries import review_technical_inquiry
        findings = review_technical_inquiry(**inputs)
        lines = self.supplement('VI')['lines']
        parent = {'revision': 'VI-3', 'addition': 'VI-3', 'interpretation': 'VI-5'}.get(inputs['kind'])
        sections = ('VI-2',) if parent is None else ('VI-2', parent)
        clauses = dict.fromkeys((*sections, *(item.clause for item in findings)))
        return {'findings': findings, 'source_lines': {clause: [line for line in lines if line['clause_label'] == clause] for clause in clauses}, 'inquiry_requirements': [row for row in self.requirements(section='VI') if row['clause_id'] in clauses]}

    def appendix_e_examples(self, example=None):
        """Find Appendix E example sources and replay entry points."""
        if example is None:
            return list(self._records('appendix_e_examples'))
        if type(example) is not int or not 1 <= example <= 5:
            raise ValueError('example must be 1 through 5')
        return list(self._records('appendix_e_examples', clause_id=f'E-{example + 1}'))

    def replay_appendix_e_example(self, example, **inputs):
        """Replay a numbered Appendix E example using the catalog entry."""
        from decimal import Context, ROUND_HALF_UP
        row, = self.appendix_e_examples(example)
        result = getattr(self, row['wrapper'])(**inputs)
        if example == 5:
            return result
        review = result['geometry_balance']['review'] if example == 2 else result['review']
        calculated = {'opening_length': review.opening, 'reinforcement_zone_height_L4': review.zone_height, 'header_pressure_design_wall': review.run_pressure_wall, 'branch_pressure_design_wall': review.branch_pressure_wall}
        dimensions = ((region['pdf_page'], dimension) for region in result['source_figures']['E-2-1'].get('regions', ()) for panel in region.get('panels', ()) if panel['example'] == example for dimension in panel.get('dimensions', ()) if dimension['quantity'] in calculated)
        comparisons = []
        rounding = Context(prec=34, rounding=ROUND_HALF_UP)
        for page, dimension in dimensions:
            printed = Decimal(dimension['value'])
            value = calculated[dimension['quantity']]
            comparisons.append({**dimension, 'pdf_page': page, 'calculated': value, 'matches_printed_precision': rounding.quantize(value, printed) == printed})
        result['figure_dimension_comparison'] = comparisons
        return result

    def replay_appendix_e_example_5(self, *, run_wall_inputs=None, run_stress_evidence=None, **evidence):
        """Return the E-6 coupling route and the printed example and rule sources."""
        from b3112.app_e_branch_examples import calculate_example_5_run_wall, replay_example_5
        run_wall = None
        stress_review = None
        if run_stress_evidence is not None:
            if run_wall_inputs is None or 'allowable_stress_psi' in run_wall_inputs:
                raise ValueError('DB stress selection requires run wall inputs without a manual allowable stress')
            if 'run_pressure_design_verified' in evidence:
                raise ValueError('Supply either run wall inputs or a prior verification result')
            stress_review = self.review_ip_allowable_stress(spec='A53', pdf_page=196, row_in_block=23, temperature_f=450, row_verified=True, **run_stress_evidence)
            if stress_review['status'] == 'met':
                run_wall_inputs = {**run_wall_inputs, 'allowable_stress_psi': stress_review['allowable_stress_psi']}
            else:
                run_wall_inputs = None
        if run_wall_inputs is not None:
            if 'run_pressure_design_verified' in evidence:
                raise ValueError('Supply either run wall inputs or a prior verification result')
            run_wall = calculate_example_5_run_wall(**run_wall_inputs)
            evidence['run_pressure_design_verified'] = {'wall_meets': True, 'wall_below': False}.get(run_wall.status)
        result = replay_example_5(**evidence)
        if stress_review is not None:
            result['run_stress_review'] = stress_review
        if run_wall is not None:
            result['run_wall_review'] = run_wall
            result['source_equation_candidates'] = self.equations('2', clause_id='IP-3.2', include_regions=True) + self.equations('3a', clause_id='IP-3.2.1', include_regions=True)
        return {**result, 'source_lines': {'E-6': [line for line in self.supplement('E')['lines'] if line['clause_label'] == 'E-6'], **{label: self.clause(label)['lines'] for label in ('IP-3.4', 'IP-3.4.1', 'IP-3.2.1')}}}

    def replay_appendix_e_example_4(self):
        """Return the E-5 end-of-corrosion reinforcement balance and sources."""
        from b3112.app_e_branch_examples import replay_example_4
        review = replay_example_4()
        example_lines = [line for line in self.supplement('E')['lines'] if line['clause_label'] == 'E-5']
        return {'review': review, 'source_lines': {'E-5': example_lines, review.clause: self.clause(review.clause)['lines']}, 'source_figures': {'E-2-1': self.figure('E-2-1')}, 'source_opening_calculation_lines': [line for line in example_lines if _piping_reference_rc3('rc3:b3112.snapshot:1376:83') in line['search_text']], 'source_equation_candidates': self.equations(clause_id=review.clause, include_regions=True)}

    def replay_appendix_e_example_3(self):
        """Return the E-4 area balance and its positioned sources."""
        from b3112.app_e_branch_examples import replay_example_3
        review = replay_example_3()
        return {'review': review, 'source_lines': {'E-4': [line for line in self.supplement('E')['lines'] if line['clause_label'] == 'E-4'], review.clause: self.clause(review.clause)['lines']}, 'source_figures': {'E-2-1': self.figure('E-2-1')}, 'source_equation_candidates': self.equations(clause_id=review.clause, include_regions=True)}

    def replay_appendix_e_example_2(self):
        """Return the E-3 balance and published result with positioned evidence."""
        from b3112.app_e_branch_examples import replay_example_2
        lines = [line for line in self.supplement('E')['lines'] if line['clause_label'] == 'E-3']
        return {**replay_example_2(), 'source_lines': lines, 'source_figures': {'E-2-1': self.figure('E-2-1')}, 'source_equation_candidates': self.equations('3a', clause_id='IP-3.2.1', include_regions=True) + self.equations(clause_id='IP-3.4.2', include_regions=True), 'source_pressure_algebra_lines': [line for line in lines if line['pdf_page'] == _piping_reference_rc3('rc3:b3112.snapshot:1404:39') and line['bbox'][_piping_reference_rc3('rc3:b3112.snapshot:1404:60')] > _piping_reference_rc3('rc3:b3112.snapshot:1404:65') and (_piping_reference_rc3('rc3:b3112.snapshot:1404:73') <= line['bbox'][_piping_reference_rc3('rc3:b3112.snapshot:1404:93')] < _piping_reference_rc3('rc3:b3112.snapshot:1404:98'))], 'source_opening_calculation_lines': [line for line in lines if _piping_reference_rc3('rc3:b3112.snapshot:1408:19') in line['search_text'] or line['search_text'].endswith(('p0.438in.', 'p7.749in.'))], 'source_math_regions': [region for page in sorted({line['pdf_page'] for line in lines}) for region in self.math_regions(page, clause_id='E-3', exclude_numbered=True)]}

    def replay_appendix_e_example_1(self):
        """Reproduce the E-2 area balance and attach the example and governing clause."""
        from b3112.app_e_branch_examples import replay_example_1
        review = replay_example_1()
        return {'review': review, 'source_lines': {'E-2': [line for line in self.supplement('E')['lines'] if line['clause_label'] == 'E-2'], review.clause: self.clause(review.clause)['lines']}, 'source_figures': {'E-2-1': self.figure('E-2-1')}, 'source_equation_candidates': self.equations(clause_id=review.clause, include_regions=True)}

    def appendix_a_api_links(self, clause_id=None, *, table_label=None):
        """Find Appendix A advisory and table wrappers."""
        filters = {key: value for key, value in {'clause_id': clause_id, 'table_label': table_label}.items() if value is not None}
        return list(self._records('appendix_a_api_links', **filters))

    def review_appendix_a_hydrogen_damage_safeguards(self, **evidence):
        """Return A-2.11 protective design findings and the cited material provision."""
        from b3112.app_a_design_guidance import review_hydrogen_damage_safeguards
        return {'findings': review_hydrogen_damage_safeguards(**evidence), 'source_lines': [line for line in self.supplement('A')['lines'] if line['clause_label'] in ('A-2.11', 'A-2.11.1', 'A-2.11.2')], 'referenced_clause': self.clause('GR-2.1.4')}

    def review_appendix_a_alloy_service_guidance(self, **evidence):
        """Return A-2.5 through A-2.7 guidance for the chosen alloy family."""
        from b3112.app_a_design_guidance import review_alloy_service_guidance
        finding = review_alloy_service_guidance(**evidence)
        return {'findings': (finding,), 'source_lines': [line for line in self.supplement('A')['lines'] if line['clause_label'] == finding.clause]}

    def review_appendix_a_austenitic_stainless_steel(self, **evidence):
        """See the public API and extraction documentation."""
        from b3112.app_a_design_guidance import review_austenitic_stainless_steel
        return {**review_austenitic_stainless_steel(**evidence), 'source_lines': [line for line in self.supplement('A')['lines'] if line['clause_label'] == 'A-2.4'], 'source_material_row': self.appendix_a_material_compatibility('austenitic_stainless_over_7_percent_nickel')[_piping_reference_rc3('rc3:b3112.snapshot:1461:120')]}

    def review_appendix_a_embrittlement_basis(self, **evidence):
        """Return Appendix A embrittlement design advisories and source context."""
        from b3112.app_a_design_guidance import review_embrittlement_basis
        return {'findings': review_embrittlement_basis(**evidence), 'source_lines': [line for line in self.supplement('A')['lines'] if line['clause_label'] in ('A-2.8', 'A-2.8.1', 'A-2.9', 'A-2.10')], 'referenced_clause': self.clause('GR-2.1'), 'external_references': [citation for label in ('A-2.8', 'A-2.8.1', 'A-2.9', 'A-2.10') for citation in self.external_standard_links(clause_id=label)]}

    def review_appendix_a_nonmetal_electrostatic_grounding(self, **evidence):
        """Return the A-2.12 grounding advisory and its GR-2.1 reference."""
        from b3112.app_a_design_guidance import review_nonmetal_electrostatic_grounding
        return {'findings': (review_nonmetal_electrostatic_grounding(**evidence),), 'source_lines': [line for line in self.supplement('A')['lines'] if line['clause_label'] == 'A-2.12'], 'referenced_clause': self.clause('GR-2.1')}

    def review_appendix_a_welded_branch_guidance(self, **evidence):
        """See the public API and extraction documentation."""
        from b3112.app_a_design_guidance import review_welded_branch_guidance
        return {'findings': review_welded_branch_guidance(**evidence), 'source_lines': [line for line in self.supplement('A')['lines'] if line['clause_label'] == 'A-3.4'], 'referenced_clause': self.clause('GR-3.4.3')}

    def review_appendix_a_autogenous_weld_examination(self, **evidence):
        """Return A-3.5 inspection findings and the cited acceptance tables."""
        from b3112.app_a_design_guidance import review_autogenous_weld_examination
        return {'findings': review_autogenous_weld_examination(**evidence), 'source_lines': [line for line in self.supplement('A')['lines'] if line['clause_label'] == 'A-3.5'], 'source_figures': {'A-3.5-1': self.figure('A-3.5-1')}, 'referenced_clause': self.clause('GR-3.4.4'), 'source_tables': {label: self.table(label) for label in ('IP-10.4.3-1', 'IP-10.4.3-2')}}

    def appendix_a_weld_dimension_limits(self, category=None):
        """Return positioned dimensional criteria from A-3.5."""
        filters = {} if category is None else {'category': category}
        return list(self._records('appendix_a_weld_limits', **filters))

    def review_appendix_a_autogenous_weld_dimensions(self, **evidence):
        """Return A-3.5 dimensional findings, weld sketches and the body clause."""
        from b3112.app_a_design_guidance import review_autogenous_weld_dimensions
        findings, effective_limits = review_autogenous_weld_dimensions(include_effective_limits=True, **evidence)
        limits = {finding.field: [] for finding in findings}
        for row in self.appendix_a_weld_dimension_limits():
            if (field := row.get('finding_field')):
                limits[field].append(row)
        return {'findings': findings, 'source_limits_by_finding': limits, 'effective_limits': effective_limits, 'source_lines': [line for line in self.supplement('A')['lines'] if line['clause_label'] == 'A-3.5'], 'source_figures': {'A-3.5-1': self.figure('A-3.5-1')}, 'referenced_clause': self.clause('GR-3.4.4')}

    def review_appendix_a_weld_filler_guidance(self, **evidence):
        """Return A-3.2 advisories and the referenced filler metal provision."""
        from b3112.app_a_design_guidance import review_weld_filler_guidance
        return {'findings': review_weld_filler_guidance(**evidence), 'source_lines': [line for line in self.supplement('A')['lines'] if line['clause_label'] == 'A-3.2'], 'referenced_clause': self.clause('GR-3.3.1'), 'external_references': self.external_standard_links(clause_id='A-3.2', organization='AWS')}

    def review_appendix_a_brazement_guidance(self, **evidence):
        """Return A-3.3 brazement advisories and the referenced GR-3.8 source."""
        from b3112.app_a_design_guidance import review_brazement_guidance
        return {'findings': review_brazement_guidance(**evidence), 'source_lines': [line for line in self.supplement('A')['lines'] if line['clause_label'] == 'A-3.3'], 'referenced_clause': self.clause('GR-3.8'), 'external_references': self.external_standard_links(clause_id='A-3.3', organization='AWS')}

    def review_appendix_a_mechanized_welding(self, *, sulfur_percent_by_heat=None, **evidence):
        """Return A-3.1 findings and the referenced GR-3.2.5 source."""
        from b3112.app_a_design_guidance import compare_weld_heat_sulfur, review_mechanized_welding
        result = {'findings': review_mechanized_welding(**evidence), 'source_lines': [line for line in self.supplement('A')['lines'] if line['clause_label'] == 'A-3.1' or line['clause_label'].startswith('A-3.1.')], 'referenced_clause': self.clause('GR-3.2.5')}
        if sulfur_percent_by_heat is not None:
            result['sulfur_comparison'] = compare_weld_heat_sulfur(*sulfur_percent_by_heat)
        return result

    def review_appendix_a_weld_heat_treatment_and_alignment(self, **evidence):
        """See the public API and extraction documentation."""
        from b3112.app_a_design_guidance import review_weld_heat_treatment_and_alignment
        return {'findings': review_weld_heat_treatment_and_alignment(**evidence), 'source_lines': [line for line in self.supplement('A')['lines'] if line['clause_label'] in ('A-3.6', 'A-3.7')], 'referenced_clause': self.clause('GR-3.6'), 'source_tables': {'GR-3.6.1-1': self.table('GR-3.6.1-1')}, 'external_references': [citation for label in ('A-3.6', 'A-3.7') for citation in self.external_standard_links(clause_id=label)]}

    def review_appendix_a_inspection_guidance(self, **evidence):
        """See the public API and extraction documentation."""
        from b3112.app_a_design_guidance import review_inspection_guidance
        return {'findings': review_inspection_guidance(**evidence), 'source_lines': [line for line in self.supplement('A')['lines'] if line['clause_label'] in ('A-4', 'A-10.1')], 'referenced_clauses': {label: self.clause(label) for label in ('GR-4.1', 'IP-10.4')}}

    def review_appendix_a_relief_stop_valve_attendance(self, **evidence):
        """Return A-8 attendance guidance and the referenced Part IP clause."""
        from b3112.app_a_design_guidance import review_relief_stop_valve_attendance
        return {'findings': review_relief_stop_valve_attendance(**evidence), 'source_lines': [line for line in self.supplement('A')['lines'] if line['clause_label'] == 'A-8'], 'referenced_clause': self.clause('IP-7.2.1')}

    def review_appendix_a_valve_service(self, **evidence):
        """Return A-7 valve guidance and its Part IP cross-reference."""
        from b3112.app_a_design_guidance import review_valve_service
        return {'findings': review_valve_service(**evidence), 'source_lines': [line for line in self.supplement('A')['lines'] if line['clause_label'] == 'A-7'], 'referenced_clause': self.clause('IP-4.1')}

    def review_appendix_a_pre_weld_atmosphere(self, **evidence):
        """Return A-3 pre-weld evidence findings and positioned sources."""
        from b3112.app_a_design_guidance import review_pre_weld_atmosphere
        return {'findings': review_pre_weld_atmosphere(**evidence), 'source_lines': [line for line in self.supplement('A')['lines'] if line['clause_label'] == 'A-3']}

    def review_appendix_a_unusual_design_conditions(self, **evidence):
        """Return A-5 general design guidance findings and positioned sources."""
        from b3112.app_a_design_guidance import review_unusual_design_conditions
        return {'findings': review_unusual_design_conditions(**evidence), 'source_lines': [line for line in self.supplement('A')['lines'] if line['clause_label'] == 'A-5']}

    def review_appendix_a_ambient_effects(self, **evidence):
        """Return A-5.1 design evidence and the published illustrative values."""
        from b3112.app_a_design_guidance import review_ambient_effects
        return {'findings': review_ambient_effects(**evidence), 'printed_example': _piping_reference('b3112.snapshot:1634:31'), 'source_lines': [line for line in self.supplement('A')['lines'] if line['clause_label'] == 'A-5.1'], 'referenced_clause': self.clause('IP-2.1.7')}

    def review_appendix_a_expansion_joint_guidance(self, **evidence):
        """Return A-6 expansion joint guidance and its Part IP cross-reference."""
        from b3112.app_a_design_guidance import review_expansion_joint_guidance
        return {'findings': review_expansion_joint_guidance(**evidence), 'source_lines': [line for line in self.supplement('A')['lines'] if line['clause_label'] == 'A-6'], 'referenced_clause': self.clause('IP-3.8.4'), 'external_references': self.external_standard_links(clause_id='A-6')}

    def review_appendix_a_dynamic_effects(self, **evidence):
        """Return A-5.2 advisories and the corresponding Part IP source."""
        from b3112.app_a_design_guidance import review_dynamic_effects
        source_lines = [line for line in self.supplement('A')['lines'] if line['clause_label'] == 'A-5.2' or line['clause_label'].startswith('A-5.2.')]
        return {'findings': review_dynamic_effects(**evidence), 'source_lines': source_lines, 'cooldown_source_lines': [line for line in source_lines if line['clause_label'] == 'A-5.2.2'], 'referenced_clause': self.clause('IP-2.1.8')}

    def review_appendix_a_joint_and_cleaning_guidance(self, **evidence):
        """Return A-9.2 through A-9.4 findings and referenced Part IP clauses."""
        from b3112.app_a_design_guidance import review_joint_and_cleaning_guidance
        return {'findings': review_joint_and_cleaning_guidance(**evidence), 'source_lines': [line for line in self.supplement('A')['lines'] if line['clause_label'] in ('A-9.2', 'A-9.3', 'A-9.4')], 'referenced_clauses': {label: self.clause(label) for label in ('IP-9.14', 'IP-9.16', 'IP-9.18')}}

    def review_appendix_a_large_diameter_tube_joints(self, **evidence):
        """Return the A-9.1.5 tube joint advisory and positioned source lines."""
        from b3112.app_a_design_guidance import review_large_diameter_tube_joints
        return {'findings': review_large_diameter_tube_joints(**evidence), 'source_lines': [line for line in self.supplement('A')['lines'] if line['clause_label'] == 'A-9.1.5']}

    def review_appendix_a_flanged_joints(self, **evidence):
        """See the public API and extraction documentation."""
        from b3112.app_a_design_guidance import review_flanged_joints
        findings = review_flanged_joints(**evidence)
        clauses = {'A-9.1', *(finding.clause for finding in findings)}
        return {'findings': findings, 'source_lines': [line for line in self.supplement('A')['lines'] if line['clause_label'] in clauses], 'referenced_clause': self.clause('IP-9.13.2')}

    def review_appendix_a_pneumatic_substitution(self, **evidence):
        """Return A-10.2.2 guidance and its IP-10.7.1 cross-reference."""
        from b3112.app_a_design_guidance import review_pneumatic_substitution
        return {**review_pneumatic_substitution(**evidence), 'source_lines': [line for line in self.supplement('A')['lines'] if line['clause_label'] == 'A-10.2.2'], 'referenced_clause': self.clause('IP-10.7.1')}

    def review_appendix_a_hydrostatic_test_fluid(self, **evidence):
        """Return A-10.2.1 advisories and the referenced IP-10.6.1 source."""
        from b3112.app_a_design_guidance import review_hydrostatic_test_fluid
        return {'findings': review_hydrostatic_test_fluid(**evidence), 'source_lines': [line for line in self.supplement('A')['lines'] if line['clause_label'] == 'A-10.2.1'], 'referenced_clause': self.clause('IP-10.6.1')}

    def review_appendix_a_pipeline_preheating(self, **evidence):
        """Return A-11 guidance and the referenced PL-3.19 source."""
        from b3112.app_a_design_guidance import review_pipeline_preheating
        return {'findings': review_pipeline_preheating(**evidence), 'source_lines': [line for line in self.supplement('A')['lines'] if line['clause_label'] == 'A-11'], 'referenced_clause': self.clause('PL-3.19')}

    def appendix_a_material_compatibility(self, category=None):
        """Return Table A-2-1 gas and liquid guidance and positioned cells."""
        filters = {} if category is None else {'category': category}
        return list(self._records('appendix_a_materials', **filters))

    def review_appendix_a_material_compatibility(self, *, category, hydrogen_form, nickel_percent=None):
        """Return an advisory A-2-1 finding with the selected table row."""
        from b3112.app_a_design_guidance import review_material_compatibility
        rows = self.appendix_a_material_compatibility(category)
        if category is None or len(rows) != 1:
            raise ValueError('Select a material category from Table A-2-1')
        row, = rows
        finding = review_material_compatibility(row, hydrogen_form=hydrogen_form, nickel_percent=nickel_percent)
        return {'findings': (finding,), 'source_row': row, 'hydrogen_form': hydrogen_form, 'printed_classification': row[hydrogen_form]}

    def review_appendix_a_steel_degradation(self, **evidence):
        """Return the steel degradation advisory and its positioned source."""
        from b3112.app_a_design_guidance import review_steel_degradation
        finding = review_steel_degradation(**evidence)
        return {'findings': (finding,), 'source_lines': [line for line in self.supplement('A')['lines'] if line['clause_label'] == finding.clause], 'external_references': self.external_standard_links(clause_id=finding.clause)}

    def review_appendix_a_design_guidance(self, *, material_basis=None, steel_degradation_basis=None, **evidence):
        """Return ventilation and structural metal guidance with source context."""
        from b3112.app_a_design_guidance import review_design_guidance
        appendix = self.appendix('A')
        result = {'findings': review_design_guidance(**evidence), 'source_lines': [line for line in appendix['lines'] if line['clause_label'] in ('A-1.1', 'A-1.2', 'A-2.1')]}
        result['guidance_scope'] = {'section_kind': appendix['section_kind'], 'source_lines': [line for line in result['source_lines'] if line['clause_label'] == 'A-1.1']}
        if material_basis is not None:
            result['material_review'] = self.review_appendix_a_material_compatibility(**material_basis)
        if steel_degradation_basis is not None:
            result['steel_degradation_review'] = self.review_appendix_a_steel_degradation(**steel_degradation_basis)
        return result

    def appendix_b_api_links(self, clause_id=None):
        """Find implemented Appendix B functions by printed clause identifier."""
        filters = {} if clause_id is None else {'clause_id': clause_id}
        return list(self._records('appendix_b_api_links', **filters))

    def review_appendix_b_weld_quality(self, evidence, **stress):
        """Apply B-4 and attach the inherited IP-6.1.5 examination provisions."""
        from b3112.app_b_operating_stress import review_weld_quality
        result = self._ip_joint_findings(review_weld_quality(evidence, **stress))
        result['source_lines']['B-4'] = [line for line in self.supplement('B')['lines'] if line['clause_label'] == 'B-4']
        return result

    def review_appendix_b_reaction_basis(self, *, design_cold_spring_displacement=None, cold_spring_reactions=None, **evidence):
        """Return B-5 reaction basis findings and B-5 through B-7 source lines."""
        from b3112.app_b_operating_stress import calculate_cold_spring_cases, review_reaction_basis, summarize_cold_spring_reactions
        reaction_summary = None
        if cold_spring_reactions is not None:
            for field in ('cold_spring_used', 'two_thirds_case_calculated', 'four_thirds_case_calculated'):
                if field in evidence and evidence[field] is not None and (evidence[field] is not True):
                    raise ValueError(f'Solved reaction inputs conflict with {field}')
                evidence[field] = True
            reaction_summary = summarize_cold_spring_reactions(cold_spring_reactions)
        result = {'findings': review_reaction_basis(**evidence), 'source_lines': [line for line in self.supplement('B')['lines'] if line['clause_label'] in ('B-5', 'B-6', 'B-7')]}
        if design_cold_spring_displacement is not None:
            if evidence.get('cold_spring_used') is False:
                raise ValueError('Cold spring displacement conflicts with cold_spring_used=False')
            result['cold_spring_displacement_cases'] = calculate_cold_spring_cases(design_cold_spring_displacement)
        if reaction_summary is not None:
            result['cold_spring_reaction_extremes'] = reaction_summary
            result['cold_spring_reaction_cases'] = {case: dict(cold_spring_reactions[case]) for case in ('two_thirds', 'four_thirds')}
        return result

    def calculate_appendix_b_operating_load_cases(self, cases, *, axial_sif_evidence=None, allowable_stress_basis=None, weld_evidence=None, **basis):
        """See the public API and extraction documentation."""
        from b3112.app_b_operating_stress import calculate_operating_load_cases, review_operating_stress_limit
        if allowable_stress_basis is not None and set(allowable_stress_basis) - {'cold_basic_allowable', 'hot_basic_allowable', 'stress_range_factor'}:
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:1798:29'))
        result = {'source_lines': [line for line in self.supplement('B')['lines'] if line['clause_label'] in ('B-2', 'B-3')]}
        if axial_sif_evidence is not None:
            if 'axial_sif' in basis:
                raise ValueError('Supply an axial factor or its selection evidence')
            selection = self.select_appendix_b_axial_sif(**axial_sif_evidence)
            result['axial_sif_selection'] = selection
            if selection['status'] != 'resolved':
                result.update(status='needs_evidence', maximum_operating_stress=None, maximum_operating_stress_range=None)
            else:
                basis['axial_sif'] = selection['axial_sif']
                result['status'] = 'calculated'
        if result.get('status') != 'needs_evidence':
            result.update(calculate_operating_load_cases(cases, **basis))
        if allowable_stress_basis is not None:
            result['allowable_stress_review'] = review_operating_stress_limit(**allowable_stress_basis, maximum_operating_stress=result['maximum_operating_stress'], maximum_operating_stress_range=result['maximum_operating_stress_range'])
        if weld_evidence is not None:
            result['weld_quality_review'] = self.review_appendix_b_weld_quality(weld_evidence, maximum_operating_stress_range=result['maximum_operating_stress_range'], allowable_operating_stress=result.get('allowable_stress_review', {}).get('allowable_operating_stress'), equivalent_cycles=result.get('cycle_review', {}).get('equivalent_operating_cycles'))
        labels = []
        if 'operating_stresses' in result:
            labels.extend(('B17a', 'B17b'))
        if 'cycle_review' in result:
            labels.append('B1d')
        if 'allowable_stress_review' in result:
            labels.append('B1a')
        result['source_equation_candidates'] = [candidate for label in labels for candidate in self.equations(label, clause_id='B-3' if label.startswith('B17') else 'B-2', include_regions=True)]
        return result

    def select_appendix_b_axial_sif(self, **evidence):
        """See the public API and extraction documentation."""
        from b3112.app_b_operating_stress import select_axial_stress_intensification_factor
        return {**select_axial_stress_intensification_factor(**evidence), 'source_symbols': self.local_symbols('i_a', clause_id='B-3')}

    def calculate_appendix_b_operating_stress_components(self, *, mode, **components):
        """See the public API and extraction documentation."""
        from b3112.app_b_operating_stress import calculate_operating_stress_components
        equations = {'condition': 'B17a', 'range': 'B17b'}
        if mode not in equations:
            raise ValueError('mode must be condition or range')
        return {**calculate_operating_stress_components(**components), 'equation': equations[mode], 'source_equation_candidates': self.equations(equations[mode], clause_id='B-3', include_regions=True), 'source_symbols': {row['symbol']: row for row in self.local_symbols(clause_id='B-3')}, 'source_lines': [line for line in self.supplement('B')['lines'] if line['clause_label'] == 'B-3']}

    def calculate_appendix_b_equivalent_operating_cycles(self, spectrum):
        """Return B1d equivalent operating cycles with positioned source lines."""
        from b3112.app_b_operating_stress import calculate_equivalent_operating_cycles
        return {**calculate_equivalent_operating_cycles(spectrum), 'source_equation_candidates': self.equations('B1d', clause_id='B-2', include_regions=True), 'source_lines': [line for line in self.supplement('B')['lines'] if line['clause_label'] == 'B-2']}

    def review_appendix_b_operating_stress_limit(self, **evidence):
        """Return B1a operating stress results and the positioned B-2 source."""
        from b3112.app_b_operating_stress import review_operating_stress_limit
        return {**review_operating_stress_limit(**evidence), 'source_equation_candidates': self.equations('B1a', clause_id='B-2', include_regions=True), 'source_lines': [line for line in self.supplement('B')['lines'] if line['clause_label'] == 'B-2']}

    def appendix_c_api_links(self, clause_id=None):
        """Find implemented Appendix C reviews by printed clause identifier."""
        filters = {} if clause_id is None else {'clause_id': clause_id}
        return list(self._records('appendix_c_api_links', **filters))

    def review_appendix_c_yield_pressure_plot(self, **evidence):
        """See the public API and extraction documentation."""
        from b3112.app_c_proof_testing import review_yield_pressure_plot
        return {**review_yield_pressure_plot(**evidence), 'source_lines': [line for line in self.supplement('C')['lines'] if line['clause_label'] in ('C-2.8', 'C-2.8.1', 'C-2.8.2', 'C-2.8.3')]}

    def review_appendix_c_pneumatic_pressure(self, **evidence):
        """Return C-3.1 through C-3.4 pneumatic pressure criteria and evidence."""
        from b3112.app_c_proof_testing import review_pneumatic_pressure
        return {**review_pneumatic_pressure(**evidence), 'source_lines': [line for line in self.supplement('C')['lines'] if line['clause_label'] in ('C-3.1', 'C-3.2', 'C-3.3', 'C-3.4')]}

    def review_appendix_c_pneumatic_procedure(self, **evidence):
        """Return pneumatic test conduct findings and C-3.1/C-3.4 source lines."""
        from b3112.app_c_proof_testing import review_pneumatic_procedure
        return {'findings': review_pneumatic_procedure(**evidence), 'source_lines': [line for line in self.supplement('C')['lines'] if line['clause_label'] in ('C-3.1', 'C-3.4')]}

    def review_appendix_c_pneumatic_records(self, *, record=None, assessed_on=None, attachment_root=None, **evidence):
        """Return pneumatic testing record findings and C-3.5 source lines."""
        from b3112.app_c_proof_testing import review_pneumatic_records
        from .proof_records import review_proof_record, validate_record_binding, bind_record_sources
        review = None
        if record is not None:
            if evidence:
                raise ValueError('Structured record and legacy record flags are mutually exclusive')
            validate_record_binding(record, release={'edition': self.edition, 'document_sha256': self.sha256, 'catalog_sha256': self.verified_catalog_sha256, 'staging_sha256': self.verified_staging_sha256})
            review = review_proof_record(record, method='pneumatic', assessed_on=assessed_on, attachment_root=attachment_root)
            result = {'findings': review.findings, 'record_review': review}
        else:
            result = {'findings': review_pneumatic_records(assessed_on=assessed_on, attachment_root=attachment_root, **evidence)}
        return bind_record_sources(self, 'review_appendix_c_pneumatic_records', result, clauses=('C-3.5',), record_review=review)

    def review_appendix_c_hydrostatic_hold_and_records(self, *, record=None, assessed_on=None, attachment_root=None, **evidence):
        """See the public API and extraction documentation."""
        from b3112.app_c_proof_testing import review_hydrostatic_hold_and_records, _hydrostatic_retest_findings
        from .proof_records import review_proof_record, validate_record_binding, bind_record_sources
        review = None
        if record is not None:
            retest = _hydrostatic_retest_findings(**evidence)
            validate_record_binding(record, release={'edition': self.edition, 'document_sha256': self.sha256, 'catalog_sha256': self.verified_catalog_sha256, 'staging_sha256': self.verified_staging_sha256})
            review = review_proof_record(record, method='hydrostatic', assessed_on=assessed_on, attachment_root=attachment_root)
            result = {'findings': (*retest, *review.findings), 'record_review': review}
        else:
            result = {'findings': review_hydrostatic_hold_and_records(assessed_on=assessed_on, attachment_root=attachment_root, **evidence)}
        return bind_record_sources(self, 'review_appendix_c_hydrostatic_hold_and_records', result, clauses=('C-2.9', 'C-2.10'), record_review=review)

    def review_appendix_c_pressurization(self, **evidence):
        """Return pressure test safety and pressurization findings with source lines."""
        from b3112.app_c_proof_testing import review_pressurization
        return {'findings': review_pressurization(**evidence), 'source_lines': [line for line in self.supplement('C')['lines'] if line['clause_label'] in ('C-1', 'C-2.7')]}

    def review_appendix_c_test_preparation(self, **evidence):
        """Return proof test preparation findings and C-2.1 through C-2.4 source lines."""
        from b3112.app_c_proof_testing import review_test_preparation
        clauses = ('C-2.1', 'C-2.2', 'C-2.3', 'C-2.4')
        return {'findings': review_test_preparation(**evidence), 'source_lines': [line for line in self.supplement('C')['lines'] if line['clause_label'] in clauses]}

    def review_appendix_c_test_equipment(self, **evidence):
        """Return proof test equipment findings and C-2.5/C-2.6 source lines."""
        from b3112.app_c_proof_testing import review_test_equipment
        return {'findings': review_test_equipment(**evidence), 'source_lines': [line for line in self.supplement('C')['lines'] if line['clause_label'] in ('C-2.5', 'C-2.6')]}

    def review_appendix_iii_safeguarding_measures(self, *, selected=None, implementation_evidence=None):
        """Review the selected III-3 and III-4 measures with positioned sources."""
        from b3112.app_iii_safeguarding import review_safeguarding_measures
        findings = review_safeguarding_measures(selected=selected, implementation_evidence=implementation_evidence)
        lines = self.supplement('III')['lines']
        return {'findings': findings, 'source_lines': {clause: [line for line in lines if line['clause_label'] == clause] for clause in ('III-3', 'III-4')}, 'measure_selection_basis': self.requirements(section='III', candidate_id='fec6f5fbe9be8f38ff244ddd') + self.requirements(section='III', candidate_id='2075dd20e64d4f39f5ee1159')}

    def review_appendix_iii_safeguarding(self, **evidence):
        """Return safeguarding findings and the four positioned Appendix III provisions."""
        from b3112.app_iii_safeguarding import review_safeguarding
        findings = review_safeguarding(**evidence)
        lines = self.supplement('III')['lines']
        return {'findings': findings, 'source_lines': {clause: [line for line in lines if line['clause_label'] == clause] for clause in ('III-1', 'III-2', 'III-3', 'III-4')}, 'safeguarding_design_basis': self.requirements(section='III', candidate_id='3834439a1babffcbfbeb25fd') + self.requirements(section='III', candidate_id=_piping_reference_rc3('rc3:b3112.snapshot:1992:60'))}

    def tables(self):
        """Return table fragments grouped by source label in catalog order."""
        tables = {}
        for fragment in self._records('tables_by_label'):
            tables.setdefault(fragment['table_label'], []).append(fragment)
        return tables

    def table(self, label, *, include_glyphs=False):
        """Return table fragments and optionally the indexed glyphs in their source regions."""
        fragments = list(self._records('tables_by_label', table_label=label))
        if not include_glyphs or not fragments:
            return fragments
        fragments_by_page = {}
        for fragment in fragments:
            fragments_by_page.setdefault(fragment['pdf_page'], []).append(fragment)
            fragment['glyph_occurrences'] = []
        for glyph in self.math_glyphs():
            identity = {key: glyph[key] for key in _piping_reference('b3112.snapshot:2029:51')}
            for occurrence in glyph['occurrences']:
                x0, y0, x1, y1 = occurrence['bbox']
                for fragment in fragments_by_page.get(occurrence['pdf_page'], ()):
                    left, top, right, bottom = fragment['bbox']
                    if left <= (x0 + x1) / 2 <= right and top <= (y0 + y1) / 2 < bottom:
                        fragment['glyph_occurrences'].append({**identity, **occurrence})
        for fragment in fragments:
            fragment['glyph_occurrences'].sort(key=lambda item: item['char_ordinal'])
        return fragments

    def detected_grid_cells(self, *, pdf_page=None, candidate_id=None):
        """Return raw grid cells, including empty cells and grids detected in figures."""
        filters = {key: value for key, value in {'pdf_page': pdf_page, 'candidate_id': candidate_id}.items() if value is not None}
        return list(self._records('detected_grid_cells', **filters))

    def examination_extent_matrix(self, *, joint=None, column=None):
        """Return transcribed IP-10.4.2-1 cells and their positioned source rows."""
        filters = {key: value for key, value in {'joint': joint, 'column': column}.items() if value is not None}
        return list(self._records('ip1042_examination_matrix', **filters))

    def preheat_temperatures(self):
        """Return GR-3.5-1 criteria, printed temperatures and source evidence."""
        return list(self._records('gr35_preheat_temperatures', table_label='GR-3.5-1'))

    def review_weld_reinforcement(self, **inputs):
        """Return GR-3.4.6 findings and the selected table evidence."""
        from b3112.gr34_weld_construction import review_weld_reinforcement
        result = review_weld_reinforcement(self, **inputs)
        lines = self.clause('GR-3.4.6')['lines']
        evidence = self._linked_rule_evidence('review_weld_reinforcement', review_weld_reinforcement.__name__, {**result, 'source_lines': {'GR-3.4.6': lines}}, inputs)
        return {**result, 'source_lines': lines, 'rule_evidence': evidence}

    def review_branch_attachment_weld(self, **evidence):
        """Return the GR-3.4.9 review and positioned source."""
        from b3112.gr34_weld_construction import review_branch_attachment_weld
        formula, = self.weld_figure_dimensions('GR-3.4.9-2')
        result = review_branch_attachment_weld(formula=formula, **evidence)
        lines = self.clause('GR-3.4.9')['lines']
        result['rule_evidence'] = self._linked_rule_evidence('review_branch_attachment_weld', review_branch_attachment_weld.__name__, {**result, 'source_lines': {'GR-3.4.9': lines}}, {'connection': 'direct', **evidence})
        return {**result, 'formula_evidence': formula, 'source_lines': lines, 'figures': [self.figure(f'GR-3.4.9-{n}') for n in range(_piping_reference_rc3('rc3:b3112.snapshot:2064:72'), _piping_reference_rc3('rc3:b3112.snapshot:2064:75'))]}

    def review_mitered_joint(self, **evidence):
        """Return the GR-3.4.10 review and positioned source."""
        from b3112.gr34_weld_construction import review_mitered_joint
        result = review_mitered_joint(**evidence)
        lines = self.clause('GR-3.4.10')['lines']
        linked = self._linked_rule_evidence('review_mitered_joint', review_mitered_joint.__name__, {**result, 'source_lines': {'GR-3.4.10': lines}}, evidence)
        return {**result, 'source_lines': lines, 'rule_evidence': linked}

    def review_attachment_weld(self, **evidence):
        """Return GR-3.4.12 checks and positioned source."""
        from b3112.gr34_weld_construction import evaluate_attachment_weld
        result = evaluate_attachment_weld(**evidence)
        lines = self.clause('GR-3.4.12')['lines']
        linked = self._linked_rule_evidence('review_attachment_weld', 'review_attachment_weld', {**result, 'source_lines': {'GR-3.4.12': lines}}, evidence)
        return {**result, 'source_lines': lines, 'rule_evidence': linked}

    def review_pipe_support_fabrication(self, **evidence):
        """Return GR-3.4.13 checks and positioned source."""
        from b3112.gr34_weld_construction import review_pipe_support_fabrication
        return self._joining_material_result('GR-3.4.13', 'review_pipe_support_fabrication', review_pipe_support_fabrication, evidence)

    def review_lap_construction(self, **evidence):
        """Return the GR-3.4.11 review and positioned source."""
        from b3112.gr34_weld_construction import review_lap_construction
        return self._joining_material_result('GR-3.4.11', 'review_lap_construction', review_lap_construction, evidence)

    def weld_figure_dimensions(self, figure_id=None, *, pdf_page=None, figure_pdf_page=None):
        """Return weld dimensions by figure ID, evidence page, or figure page."""
        datasets = _piping_reference('b3112.snapshot:2128:19')
        rows = []
        for label, dataset in datasets.items():
            if figure_id is not None and label != figure_id:
                continue
            if figure_pdf_page is not None and self.figure(label)['pdf_page'] != figure_pdf_page:
                continue
            for row in self._records(dataset, figure_id=label):
                if pdf_page is None or pdf_page == row.get('pdf_page') or pdf_page in row.get('pdf_pages', ()):
                    rows.append(row)
        return rows

    def slip_on_flange_weld_detail(self, **inputs):
        """See the public API and extraction documentation."""
        from b3112.gr34_weld_construction import slip_on_flange_weld_detail
        formula, = self.weld_figure_dimensions('GR-3.4.7-2')
        return {**slip_on_flange_weld_detail(formula=formula, **inputs), 'formula_evidence': formula, 'figure': self.figure('GR-3.4.7-2')}

    def socket_weld_fit_up(self, **inputs):
        """See the public API and extraction documentation."""
        from b3112.gr34_weld_construction import socket_weld_fit_up
        formula, = self.weld_figure_dimensions('GR-3.4.7-3')
        return {**socket_weld_fit_up(formula=formula, **inputs), 'formula_evidence': formula, 'figure': self.figure('GR-3.4.7-3')}

    def fillet_theoretical_throat(self, *, first_leg, second_leg):
        """Return theoretical throat in the supplied length unit with the source figure."""
        from b3112.gr34_weld_construction import fillet_theoretical_throat
        return {'theoretical_throat': fillet_theoretical_throat(first_leg=first_leg, second_leg=second_leg), 'figure': self.figure('GR-3.4.7-1')}

    def review_fillet_socket_weld(self, *, kind, socket_fit_up=None, **evidence):
        """Return GR-3.4.7 checks and the figures for the selected configuration."""
        from b3112.gr34_weld_construction import review_fillet_socket_weld
        fit_up = None
        if socket_fit_up is not None:
            if kind != 'other_socket':
                raise ValueError('Socket fit-up measurements require other_socket')
            fit_up = self.socket_weld_fit_up(**socket_fit_up)
            measured = fit_up['weld_dimension_meets_minimum']
            reported = evidence.get('socket_minimum_dimensions_met')
            if reported is not None and type(reported) is not bool:
                raise ValueError('socket_minimum_dimensions_met must be bool or None')
            if reported is not None and measured is not None and (reported != measured):
                raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:2160:33'))
            if measured is not None:
                evidence['socket_minimum_dimensions_met'] = measured
            elif reported is True:
                evidence['socket_minimum_dimensions_met'] = None
        result = self._joining_material_result('GR-3.4.7', 'review_fillet_socket_weld', review_fillet_socket_weld, dict(kind=kind, **evidence))
        labels = ('GR-3.4.7-1',)
        detail = {'double_welded_slip_on_flange': 'GR-3.4.7-2', 'other_socket': 'GR-3.4.7-3'}
        if kind in detail:
            labels += (detail[kind],)
        if fit_up is not None:
            result['socket_fit_up'] = fit_up
            result['rule_evidence'] = self._linked_rule_evidence('review_fillet_socket_weld', review_fillet_socket_weld.__name__, {**result, 'source_lines': {'GR-3.4.7': result['source_lines']}}, dict(kind=kind, **evidence))
        return {**result, 'figures': [self.figure(label) for label in labels], 'external_references': self.external_standard_links(clause_id='GR-3.4.7')}

    def review_threaded_seal_weld(self, **evidence):
        """Return GR-3.4.8 checks with the source and cited fillet figure."""
        from b3112.gr34_weld_construction import review_threaded_seal_weld
        result = self._joining_material_result('GR-3.4.8', 'review_threaded_seal_weld', review_threaded_seal_weld, evidence)
        return {**result, 'figure': self.figure('GR-3.4.7-1')}

    def review_weld_surface_finish(self, **inputs):
        """Return the GR-3.4.6 surface finish checks, source, and cited figure."""
        from b3112.gr34_weld_construction import review_weld_surface_finish
        lines = self.clause('GR-3.4.6')['lines']
        start = next((i for i, line in enumerate(lines) if line['search_text'].startswith(_piping_reference_rc3('rc3:b3112.snapshot:2202:55'))))
        result = self._joining_material_result('GR-3.4.6', 'review_weld_surface_finish', review_weld_surface_finish, inputs, source_lines=lines[start:])
        return {**result, 'figure': self.figure('GR-3.4.6-1')}

    def weld_reinforcement_limits(self):
        """Return GR-3.4.6-1 thickness bands and positioned height limits."""
        return list(self._records('gr346_weld_reinforcement', table_label='GR-3.4.6-1'))

    def governing_weld_thickness(self, weld_type, *, thinner_wall=None, unit_system=None, **dimensions):
        """Return the calculated thickness and positioned GR-3.6.2 paragraph."""
        from b3112.gr362_thickness import governing_weld_thickness, weld_reinforcement_limit
        evidence = None
        if thinner_wall is not None or unit_system is not None:
            if weld_type != 'groove' or dimensions.get('maximum_reinforcement') is not None:
                raise ValueError('Supply a table lookup or an explicit reinforcement limit for the groove weld')
            limit, evidence = weld_reinforcement_limit(self, thinner_wall=thinner_wall, unit_system=unit_system)
            dimensions['maximum_reinforcement'] = limit
        result = governing_weld_thickness(weld_type, **dimensions)
        lines = self._governing_thickness_paragraph(result.paragraph)
        response = {'basis': result, 'source_lines': lines, 'rule_evidence': self._linked_rule_evidence('governing_weld_thickness', governing_weld_thickness.__name__, {'review': result, 'source_lines': {'GR-3.6.2': lines}}, dimensions, include_review_values=True, review_clause=result.paragraph)}
        if evidence is not None:
            response['table_evidence'] = evidence
        return response

    def branch_pwht_trigger(self, **dimensions):
        """Evaluate the branch-specific trigger and return its paragraph and cited figures."""
        from b3112.gr362_thickness import branch_pwht_trigger
        basis = branch_pwht_trigger(**dimensions)
        lines = self._governing_thickness_paragraph('(e)')
        text = ' '.join((line['search_text'] for line in lines))
        figure_ids = tuple(dict.fromkeys(re.findall('\\bFig\\.\\s*(GR-\\d+(?:\\.\\d+)+-\\d+)', text)))
        if not figure_ids:
            raise ValueError('Missing figure citations in GR-3.6.2(e)')
        return {'basis': basis, 'source_lines': lines, 'figure_evidence': [self.figure(label) for label in figure_ids], 'rule_evidence': self._linked_rule_evidence('branch_pwht_trigger', branch_pwht_trigger.__name__, {'review': basis, 'source_lines': {'GR-3.6.2': lines}}, dimensions, include_review_values=True, review_clause='GR-3.6.2')}

    def attachment_pwht_trigger(self, **inputs):
        """Evaluate GR-3.6.2(f) and return its positioned source paragraph."""
        from b3112.gr362_thickness import attachment_pwht_trigger
        basis = attachment_pwht_trigger(**inputs)
        lines = self._governing_thickness_paragraph('(f)')
        return {'basis': basis, 'source_lines': lines, 'rule_evidence': self._linked_rule_evidence('attachment_pwht_trigger', attachment_pwht_trigger.__name__, {'review': basis, 'source_lines': {'GR-3.6.2': lines}}, inputs, include_review_values=True, review_clause=basis.exception)}

    def _governing_thickness_paragraph(self, paragraph):
        lines = self.clause('GR-3.6.2')['lines']
        start = next((i for i, line in enumerate(lines) if line['search_text'].startswith(paragraph + ' ')))
        end = next((i for i in range(start + 1, len(lines)) if re.match('^\\([a-f]\\) ', lines[i]['search_text'])), len(lines))
        return lines[start:end]

    def postweld_heat_treatment_requirements(self):
        """Return GR-3.6.1-1 criteria, printed treatment cycles and source evidence."""
        return list(self._records('gr36_pwht_requirements', table_label='GR-3.6.1-1'))

    def select_postweld_heat_treatment(self, **inputs):
        """Return the applicable GR-3.6.1-1 treatment cycle and source evidence."""
        from b3112.gr36_pwht import select_pwht
        return select_pwht(self, **inputs)

    def review_austenitic_welding_material(self, **evidence):
        """Return the ferritic weldment service-condition finding and source."""
        from b3112.gr36_pwht import review_austenitic_welding_material
        findings = (review_austenitic_welding_material(**evidence),)
        lines = self.clause('GR-3.6.2')['lines']
        return {'findings': findings, 'source_lines': lines, 'rule_evidence': self._linked_rule_evidence('review_austenitic_welding_material', review_austenitic_welding_material.__name__, {'findings': findings, 'source_lines': {'GR-3.6.2': lines}}, evidence)}

    def select_dissimilar_postweld_heat_treatment(self, ferritic_bases, **inputs):
        """Apply GR-3.6.3 to resolved ferritic material bases and return its source."""
        from b3112.gr36_pwht import select_dissimilar_pwht
        basis = select_dissimilar_pwht(tuple(ferritic_bases), **inputs)
        lines = self.clause('GR-3.6.3')['lines']
        split = next((i for i, line in enumerate(lines) if line['search_text'].startswith('(b) ')))
        applicable_lines = lines[split:] if inputs['includes_austenitic'] else lines[1:split]
        return {'basis': basis, 'source_lines': applicable_lines, 'rule_evidence': self._linked_rule_evidence('select_dissimilar_postweld_heat_treatment', select_dissimilar_pwht.__name__, {'review': basis, 'source_lines': {'GR-3.6.3': applicable_lines}}, inputs, include_review_values=True, review_clause='GR-3.6.3')}

    def review_postweld_heat_treatment(self, *, basis_inputs, cycle_evidence):
        """Select the table basis and review a recorded PWHT holding interval."""
        from b3112.gr36_pwht import review_pwht_cycle
        basis = self.select_postweld_heat_treatment(**basis_inputs)
        findings = review_pwht_cycle(basis, **cycle_evidence)
        group = basis_inputs['material_group'].strip().upper()
        tempering_advisory = self.requirements(candidate_id='ba0c8255203c405fd2c6c64f') if group in {_piping_reference_rc3('rc3:b3112.snapshot:2327:25'), '5A', '5B'} else []
        return {'basis': basis, 'findings': findings, 'table_rule_evidence': {'table_label': 'GR-3.6.1-1', 'rows': basis.table_evidence, 'tempering_advisory': tempering_advisory, 'row_selection_pending': basis.status == 'needs_evidence', 'status': basis.status, 'pending': basis.pending, 'temperature_range': basis.temperature_range, 'temperature_unit': basis.temperature_unit, 'minimum_hold_hours': basis.minimum_hold_hours, 'findings': tuple((finding for finding in findings if finding.clause == 'GR-3.6.1-1'))}, 'rule_evidence': self._linked_rule_evidence('review_postweld_heat_treatment', review_pwht_cycle.__name__, {'findings': findings, 'source_lines': {'GR-3.6.1': self.clause('GR-3.6.1')['lines']}}, cycle_evidence)}

    def fabrication_test_routes(self, test_kind=None):
        """Return the GR-3.10 source paragraphs, cited standards and evidence fields."""
        filters = {} if test_kind is None else {'test_kind': test_kind}
        return list(self._records('gr310_test_routes', **filters))

    def fabrication_test_handlers(self, test_kind, *, part=None):
        """Return related Python functions and source headings for one GR-3.10 route.

        Each function keeps its own signature and applicability requirements.
        """
        from importlib import import_module
        from b3112.gr310_testing import RELATED_TEST_APIS
        if part not in (None, 'IP', 'PL'):
            raise ValueError('part must be IP, PL, or None')
        routes = self.fabrication_test_routes(test_kind)
        if len(routes) != 1:
            raise ValueError(f'Expected one GR-3.10 route for {test_kind!r}')
        route = routes[0]
        clauses = {item['clause_id']: item for item in route['related_part_clauses']}
        allowed = set(RELATED_TEST_APIS.get(test_kind, ()))
        handlers = []
        for link in route['related_python_apis']:
            clause, module, name = (link['clause_id'], link['module'], link['entry_point'])
            if not module.startswith('b3112.') or (clause, module.removeprefix('b3112.'), name) not in allowed:
                raise ValueError(f'Unexpected GR-3.10 handler for {test_kind!r}')
            if part is not None and (not clause.startswith(part + '-')):
                continue
            handler = getattr(import_module(module), name)
            if not callable(handler):
                raise ValueError(f'GR-3.10 handler {module}.{name} is not callable')
            handlers.append({**link, 'handler': handler, 'source': clauses[clause]})
        return handlers

    def review_examiner_qualification(self, **evidence):
        """Return QC or NDE qualification findings with the GR-4.4 source."""
        from b3112.gr43_examination import review_examiner_qualification
        return self._positioned_findings_result('GR-4.4', review_examiner_qualification, evidence)

    def nde_method_references(self, method=None):
        """Return GR-4.3.4 source paragraphs and referenced examination methods."""
        filters = {} if method is None else {'method': method.upper()}
        return list(self._records('gr434_nde_methods', **filters))

    def select_nde_method_reference(self, method, *, subject):
        """Select the positioned GR-4.3.4 reference for an examination subject."""
        if subject not in _piping_reference('b3112.snapshot:2422:26'):
            raise ValueError(f'Unknown examination subject: {subject!r}')
        rows = self.nde_method_references(method)
        if len(rows) != 1:
            raise ValueError(f'Expected one GR-4.3.4 route for {method!r}')
        route = rows[0]
        casting_clause = route['castings_clause']
        if subject == 'casting' and casting_clause is not None:
            return {'status': 'casting_reference', 'route_evidence': route, 'selected_reference': self.clause(casting_clause)}
        if subject in route['article_subjects']:
            return {'status': 'article_reference', 'route_evidence': route, 'selected_reference': {'standard': route['standard'], 'article': route['article'], 'role': route['article_role']}}
        return {'status': 'no_subject_route_in_paragraph', 'route_evidence': route, 'selected_reference': None}

    def review_additional_examination(self, **evidence):
        """See the public API and extraction documentation."""
        from b3112.gr43_examination import review_additional_examination
        findings = review_additional_examination(**evidence)
        sources = {clause: [line for line in self.clause(clause)['lines'] if line['pdf_page'] == page] for clause, page in dict.fromkeys(((item.clause, item.pdf_page) for item in findings))}
        result = {'findings': findings, 'source_lines': sources}
        result['rule_evidence'] = self._linked_rule_evidence('review_additional_examination', review_additional_examination.__name__, result, evidence)
        return result

    def review_nde_method(self, method, *, subject, **evidence):
        """Return the method reference and evidence findings for the selected subject."""
        from b3112.gr43_examination import review_nde_method
        selection = self.select_nde_method_reference(method, subject=subject)
        route = selection['route_evidence']
        findings = review_nde_method(selection, **evidence)
        sources = {route['clause_id']: route['source_lines']}
        if selection['status'] == 'casting_reference':
            target = selection['selected_reference']
            sources[target['clause_id']] = target['lines']
        linked = self._linked_rule_evidence('review_nde_method', review_nde_method.__name__, {'findings': findings, 'source_lines': {'GR-4.3.4': route['source_lines']}}, {'method': route['method']})
        return {**selection, 'findings': findings, 'source_lines': sources, 'rule_evidence': linked}

    def repair_sampling_followup(self, *, repair_reexaminations, remaining_examination):
        """Return the GR-4.10(f) action and source after a recurring repair defect."""
        from b3112.gr43_examination import repair_sampling_followup
        plan = repair_sampling_followup(repair_reexaminations=repair_reexaminations, remaining_examination=remaining_examination)
        lines = self.clause('GR-4.10')['lines']
        start = next((i for i, line in enumerate(lines) if line['search_text'].startswith('(f) ')))
        lines = lines[start:]
        linked = self._linked_rule_evidence('repair_sampling_followup', repair_sampling_followup.__name__, {'review': plan, 'source_lines': {'GR-4.10': lines}}, {}, include_review_values=True, review_clause=plan.clause)
        return {'plan': plan, 'source_lines': lines, 'rule_evidence': linked}

    def review_first_round_examination_samples(self, original, samples, *, worker_match_required):
        """Return sample eligibility findings with the GR-4.10(a) source."""
        from b3112.gr43_examination import review_first_round_samples
        findings = review_first_round_samples(original, tuple(samples), worker_match_required=worker_match_required)
        lines = self.clause('GR-4.10')['lines']
        start = next((i for i, line in enumerate(lines) if line['search_text'].startswith('(a) ')))
        end = next((i for i in range(start + 1, len(lines)) if lines[i]['search_text'].startswith('(b) ')))
        lines = lines[start:end]
        linked = self._linked_rule_evidence('review_first_round_examination_samples', review_first_round_samples.__name__, {'findings': findings, 'source_lines': {'GR-4.10': lines}}, {})
        return {'findings': findings, 'source_lines': lines, 'rule_evidence': linked}

    def review_second_round_examination_samples(self, original, first_round_samples, defective_first_round_ids, samples_by_defect):
        """Return sample assignment findings and the GR-4.10(c) source."""
        from b3112.gr43_examination import review_second_round_samples
        findings = review_second_round_samples(original, first_round_samples, defective_first_round_ids, samples_by_defect)
        lines = self.clause('GR-4.10')['lines']
        start = next((i for i, line in enumerate(lines) if line['search_text'].startswith('(c) ')))
        end = next((i for i in range(start + 1, len(lines)) if lines[i]['search_text'].startswith('(d) ')))
        lines = lines[start:end]
        linked = self._linked_rule_evidence('review_second_round_examination_samples', review_second_round_samples.__name__, {'findings': findings, 'source_lines': {'GR-4.10': lines}}, {})
        return {'findings': findings, 'source_lines': lines, 'rule_evidence': linked}

    def progressive_sampling(self, **results):
        """Plan the next GR-4.10 action with the positioned source clause."""
        from b3112.gr43_examination import progressive_sampling
        plan = progressive_sampling(**results)
        lines = self.clause('GR-4.10')['lines']
        linked = self._linked_rule_evidence('progressive_sampling', progressive_sampling.__name__, {'review': plan, 'source_lines': {'GR-4.10': lines}}, results, include_review_values=True, review_clause=plan.clause)
        return {'plan': plan, 'source_lines': lines, 'rule_evidence': linked}

    def review_progressive_sampling_population(self, **evidence):
        """Return represented-item findings with GR-4.10(e) and GR-4.9 sources."""
        from b3112.gr43_examination import review_represented_items
        findings = review_represented_items(**evidence)
        lines = self.clause('GR-4.10')['lines']
        start = next((i for i, line in enumerate(lines) if line['search_text'].startswith('(e) ')))
        end = next((i for i in range(start + 1, len(lines)) if lines[i]['search_text'].startswith('(f) ')))
        sources = {'GR-4.10(e)': lines[start:end], 'GR-4.9': self.clause('GR-4.9')['lines']}
        linked = self._linked_rule_evidence('review_progressive_sampling_population', review_represented_items.__name__, {'findings': findings, 'source_lines': {'GR-4.10': sources['GR-4.10(e)']}}, evidence)
        return {'findings': findings, 'source_lines': sources, 'rule_evidence': linked}

    def review_system_testing(self, *, part, **evidence):
        """See the public API and extraction documentation."""
        from b3112.gr43_examination import SYSTEM_TEST_REFERENCES, review_system_testing
        if part not in SYSTEM_TEST_REFERENCES:
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:2532:29'))
        reference = SYSTEM_TEST_REFERENCES[part]
        result = {'findings': review_system_testing(**evidence), 'part_testing_reference': reference, 'source_lines': {clause: self.clause(clause)['lines'] for clause in ('GR-4.11', reference)}}
        result['rule_evidence'] = self._linked_rule_evidence('review_system_testing', review_system_testing.__name__, {'findings': result['findings'], 'source_lines': {'GR-4.11': result['source_lines']['GR-4.11']}}, evidence)
        return result

    def review_examination_records(self, **evidence):
        """Return GR-4.12 record preparation and retention findings with their source."""
        from b3112.gr43_examination import review_examination_records, ExaminationRecordReview
        from b3112.record_retention import review_examination_record_cohort, PREPARATION_FIELDS
        from b3112.ip34_design_evidence import Finding
        from b3112.source_binding import SourceBinding
        cohort = None
        if 'records' in evidence or 'expected_record_ids' in evidence:
            if set(evidence) - {'records', 'expected_record_ids', 'assessed_on'}:
                raise ValueError('Cohort records carry their own preparation, dates and design policy')
            cohort = review_examination_record_cohort(**evidence)
            complete = bool(cohort.evaluation.target_ids) and (not cohort.evaluation.missing_target_ids)
            findings = []
            names = (*PREPARATION_FIELDS, 'minimum_retention_period_met')
            if any((check.check_id == 'design_retention_basis_accepted' for check in cohort.evaluation.checks)):
                names += ('design_retention_basis_accepted',)
            for name in names:
                values = [check.status for check in cohort.evaluation.checks if check.check_id == name]
                status = 'not_met' if 'not_met' in values else 'met' if complete and values and (set(values) == {'met'}) else 'needs_evidence'
                findings.append(Finding(name, 'GR-4.12(a)' if name in PREPARATION_FIELDS else 'GR-4.12(b)', status, 69))
            review = ExaminationRecordReview(None, tuple(findings))
        else:
            review = review_examination_records(**evidence)
        result = {'review': review, **({'cohort_review': cohort} if cohort is not None else {})}
        binding = SourceBinding(self, 'review_examination_records')
        binding.calculated(result)
        lines = binding.read(lambda: self.clause('GR-4.12')['lines'], stage='source_lookup', dataset='clause_spans', scope='GR-4.12')
        lines = binding.lines(lines, dataset='clause_spans', scope='GR-4.12')
        linked = binding.rule_evidence(lambda: self._linked_rule_evidence('review_examination_records', review_examination_records.__name__, {'review': review, 'findings': review.findings, 'source_lines': {'GR-4.12': lines}}, evidence, include_review_values=True), scope='GR-4.12')
        return {**result, 'source_lines': lines, 'rule_evidence': linked, 'source_refs': tuple(binding.refs), 'retention_authority_status': 'caller_declarations_not_authenticated'}

    def review_lot_examination(self, **evidence):
        """Return GR-4.13 lot coverage findings and positioned NDE definitions."""
        from b3112.gr43_examination import review_lot_examination
        review = review_lot_examination(**evidence)
        definitions = self.definitions(clause_id='GR-4.13')
        term = '100% examination' if evidence['extent'] == '100_percent' else _piping_reference_rc3('rc3:b3112.snapshot:2585:78')
        definition, = (row for row in definitions if row['term_key'] == term)
        coverage, = (finding for finding in review.findings if finding.field == 'minimum_complete_items_met')
        linked = self._linked_rule_evidence('review_lot_examination', review_lot_examination.__name__, {'findings': review.findings, 'source_lines': {'GR-4.13': definition['source_lines']}}, evidence)
        return {'review': review, 'definitions': definitions, 'rule_evidence': linked, 'coverage_evidence': {'definition': definition, 'finding': coverage, 'lot_size': review.lot_size, 'minimum_complete_items': review.minimum_complete_items, 'confirmed_complete_items': review.confirmed_complete_items}}

    def review_operations_plan(self, **evidence):
        """Return GR-5.2 operating plan findings and their positioned source lines."""
        from b3112.gr52_operations import review_operations_plan
        findings = review_operations_plan(**evidence)
        clauses = dict.fromkeys((finding.clause.split('(')[0] for finding in findings))
        lines = self.clause('GR-5.2')['lines']
        sources = {}
        for clause in clauses:
            if clause == 'GR-5.2':
                end = next((i for i, line in enumerate(lines) if line['search_text'].startswith('GR-5.2.1 ')))
                sources[clause] = lines[:end]
            elif clause == 'GR-5.2.1':
                child_lines = self.clause(clause)['lines']
                end = next((i for i, line in enumerate(child_lines) if line['search_text'].startswith('(b) ')))
                sources[clause] = child_lines[:end]
            else:
                sources[clause] = self.clause(clause)['lines']
        result = {'findings': findings, 'source_lines': sources, 'threat_inventory_guidance': self.requirements(candidate_id='e957f88dc66b6ec67f7dd960')}
        result['rule_evidence'] = self._linked_rule_evidence('review_operations_plan', review_operations_plan.__name__, result, {'plan_path': evidence.get('plan_path')})
        return result

    def review_pipeline_integrity(self, **evidence):
        """See the public API and extraction documentation."""
        from b3112.gr52_operations import review_pipeline_integrity
        review = review_pipeline_integrity(**evidence)
        lines = self._integrity_plan_source('(c)')
        linked = self._linked_rule_evidence('review_pipeline_integrity', review_pipeline_integrity.__name__, {'review': review, 'findings': review.findings, 'source_lines': {'GR-5.2.1': lines}}, evidence, include_review_values=True)
        return {'review': review, 'source_lines': lines, 'rule_evidence': linked}

    def review_industrial_piping_integrity(self, **evidence):
        """Return the GR-5.2.1(b) integrity review and supporting code provisions."""
        from b3112.gr52_operations import review_industrial_piping_integrity
        review = review_industrial_piping_integrity(**evidence)
        lines = self._integrity_plan_source('(b)')
        linked = self._linked_rule_evidence('review_industrial_piping_integrity', review_industrial_piping_integrity.__name__, {'review': review, 'findings': review.findings, 'source_lines': {'GR-5.2.1': lines}}, evidence, include_review_values=True)
        return {'review': review, 'rule_evidence': linked, 'source_lines': {'GR-5.2.1(b)': lines, 'IP-10.6.2': self.clause('IP-10.6.2')['lines']}}

    def _integrity_plan_source(self, paragraph):
        lines = self.clause('GR-5.2.1')['lines']
        start = next((i for i, line in enumerate(lines) if line['search_text'].startswith(paragraph + ' ')))
        end = next((i for i in range(start + 1, len(lines)) if lines[i]['search_text'].startswith('(c) ')), len(lines))
        return lines[start:end]

    def review_accidental_ignition_prevention(self, **evidence):
        """Return ignition prevention findings and the positioned GR-5.2.4 source."""
        from b3112.gr52_operations import review_accidental_ignition_prevention
        result = self._positioned_findings_result('GR-5.2.4', review_accidental_ignition_prevention, evidence)
        return {**result, 'static_charge_guidance': self.requirements(candidate_id='d6471ac3ddbbb418457c6da3')}

    def review_blasting_protection(self, **evidence):
        """Return facility protection findings and the positioned GR-5.2.5 source."""
        from b3112.gr52_operations import review_blasting_protection
        return self._positioned_findings_result('GR-5.2.5', review_blasting_protection, evidence)

    def review_external_corrosion(self, **evidence):
        """Return buried and above-ground corrosion findings and their sources."""
        from b3112.gr53_corrosion import review_external_corrosion
        clauses = ('GR-5.3.1', 'GR-5.3.1.1', 'GR-5.3.1.2')
        result = {'findings': review_external_corrosion(**evidence), 'source_lines': {clause: self.clause(clause)['lines'] for clause in clauses}, 'electrical_survey_guidance': self.requirements(candidate_id='e402c72ce7f9355de353f2dd')}
        result['rule_evidence'] = self._linked_rule_evidence('review_external_corrosion', review_external_corrosion.__name__, result, evidence)
        from b3112.integrity_binding import integrity_assessment
        result['integrity_assessment'] = integrity_assessment('review_external_corrosion', result['findings'])
        return result

    def review_internal_corrosion(self, **evidence):
        """See the public API and extraction documentation."""
        from b3112.gr53_corrosion import review_internal_corrosion
        result = self._positioned_findings_result('GR-5.3.1.3', review_internal_corrosion, evidence)
        from b3112.integrity_binding import integrity_assessment
        result['integrity_assessment'] = integrity_assessment('review_internal_corrosion', result['findings'])
        return result

    def review_corroded_pipe_disposition(self, **evidence):
        """Return disposition findings and the GR-5.3.2 source."""
        from b3112.gr53_corrosion import review_corroded_pipe_disposition
        result = self._positioned_findings_result('GR-5.3.2', review_corroded_pipe_disposition, evidence)
        from b3112.integrity_binding import integrity_assessment
        result['integrity_assessment'] = integrity_assessment('review_corroded_pipe_disposition', result['findings'])
        return result

    def review_cathodic_protection(self, **evidence):
        """Return buried-facility cathodic protection findings and their source."""
        from b3112.gr53_corrosion import review_cathodic_protection
        review = review_cathodic_protection(**evidence)
        lines = self.clause('GR-5.3.1.1')['lines']
        start = next((i for i, line in enumerate(lines) if line['search_text'].startswith('(c) ')))
        end = next((i for i in range(start + 1, len(lines)) if lines[i]['search_text'].startswith('(d) ')))
        lines = lines[start:end]
        linked = self._linked_rule_evidence('review_cathodic_protection', review_cathodic_protection.__name__, {'review': review, 'findings': review.findings, 'source_lines': {'GR-5.3.1.1': lines}}, evidence)
        from b3112.integrity_binding import integrity_assessment
        return {'review': review, 'source_lines': lines, 'rule_evidence': linked, 'integrity_assessment': integrity_assessment('review_cathodic_protection', review)}

    def review_leakage_survey_plan(self, **evidence):
        """Return GR-5.4 survey planning findings and positioned source."""
        from b3112.gr52_operations import review_leakage_survey_plan
        return self._positioned_findings_result('GR-5.4', review_leakage_survey_plan, evidence)

    def review_repair_procedures(self, **evidence):
        """Return GR-5.5 repair procedure findings and positioned source."""
        from b3112.gr52_operations import review_repair_procedures
        return self._positioned_findings_result('GR-5.5', review_repair_procedures, evidence)

    def review_appendix_d_dent_measurement(self, evidence):
        """Return D-1 contour measurement provenance and positioned sources."""
        from b3112.dent_strain import review_dent_measurement
        from .source_binding import SourceBinding
        binding = SourceBinding(self, 'review_appendix_d_dent_measurement')
        result = {'evidence': evidence, 'findings': review_dent_measurement(evidence)}
        binding.calculated(result)
        lines = binding.read(lambda: self.supplement('D')['lines'], stage='source_lookup', dataset='supplement_spans', scope='D-1')
        selected = [line for line in lines if line['clause_label'] == 'D-1']
        binding.lines(selected, dataset='supplement_spans', scope='D-1', required_labels=('D-1',))
        result['source_lines'] = selected
        return result

    def calculate_appendix_d_dent_strain(self, geometry, *, measurement=None):
        """Return Appendix D strain estimates, equation lines, and geometry figure."""
        from b3112.dent_strain import estimate_dent_strain
        from .source_binding import SourceBinding, SourceBindingError
        binding = SourceBinding(self, 'calculate_appendix_d_dent_strain')
        review = estimate_dent_strain(geometry)
        binding.calculated({'review': review})
        result = {'review': review, **self._appendix_d_dent_sources(review, binding=binding)}
        binding.calculated(result)
        if measurement is not None:
            try:
                result['measurement_review'] = self.review_appendix_d_dent_measurement(measurement)
            except SourceBindingError as error:
                binding.calculated({**result, 'measurement_failure': error.failure})
                try:
                    binding.fail(error.context['code'], str(error), stage='measurement_lookup', dataset=error.failure.dataset, scope=error.failure.requested_scope)
                except SourceBindingError as outer:
                    raise outer from error
        return result

    def _appendix_d_dent_sources(self, strain, *, binding=None):
        from .source_binding import SourceBinding
        from collections.abc import Mapping
        if binding is None:
            binding = SourceBinding(self, '_appendix_d_dent_sources')
            binding.calculated({'strain': strain})
        lines = binding.read(lambda: self.supplement('D')['lines'], stage='source_lookup', dataset='supplement_spans', scope='D')
        measurement = [line for line in lines if line['clause_label'] == 'D-1']
        binding.lines(measurement, dataset='supplement_spans', scope='D-1', required_labels=('D-1',))
        equations = [line for line in lines if line['clause_label'] == strain.clause]
        binding.lines(equations, dataset='supplement_spans', scope=strain.clause, required_labels=(strain.clause,))
        transcription = binding.read(lambda: self._optional_transcription('appendix_d_transcription'), stage='transcription_lookup', dataset='appendix_d_transcription', scope=strain.clause)
        if transcription is None:
            binding.fail('MISSING_REQUIRED_TRANSCRIPTION', 'Dent equation transcription is absent (None)', stage='transcription_lookup', dataset='appendix_d_transcription', scope=strain.clause)
        if not isinstance(transcription, Mapping) or not transcription:
            binding.fail('INVALID_TRANSCRIPTION_RECORD', 'Dent equation transcription requires a nonempty object', stage='transcription_lookup', dataset='appendix_d_transcription', scope=strain.clause)
        figure = binding.read(lambda: self.figure(strain.figure), stage='figure_lookup', dataset='figure_index', scope=strain.figure)
        return {'strain_measurement_source_lines': measurement, 'strain_source_lines': equations, 'strain_equation_transcription': transcription, 'strain_geometry_figure': figure}

    def review_dent_assessment(self, geometry, observations, *, passage_required=None, dent_removed_before_passage=None):
        """Return the GR-5.6 dent classification, passage review, and source."""
        from b3112.dent_assessment import WeldImpact, assess_dent, review_device_passage
        from .source_binding import SourceBinding
        binding = SourceBinding(self, 'review_dent_assessment')
        assessment = assess_dent(geometry, observations)
        binding.calculated({'assessment': assessment})
        plain = None if observations.weld is WeldImpact.UNKNOWN else observations.weld is WeldImpact.NONE
        passage = review_device_passage(plain_dent=plain, passage_required=passage_required, passage_safe=observations.device_passage_safe, dent_removed_before_passage=dent_removed_before_passage)
        partial = {'assessment': assessment, 'passage_findings': passage}
        binding.calculated(partial)
        lines = binding.read(lambda: self.clause('GR-5.6')['lines'], stage='source_lookup', dataset='clause_spans', scope='GR-5.6')
        end = binding.read(lambda: next((i for i, line in enumerate(lines) if line['search_text'].startswith('GR-5.6.1 '))), stage='source_boundary', dataset='clause_spans', scope='GR-5.6 before GR-5.6.1')
        selected = lines[:end]
        binding.lines(selected, dataset='clause_spans', scope='GR-5.6')
        return {**partial, 'source_lines': selected, **self._appendix_d_dent_sources(assessment.strains, binding=binding)}

    def review_dent_repair(self, **evidence):
        """Return GR-5.6 repair findings with each referenced source clause."""
        from b3112.repair_review import review_repair
        findings = review_repair(**evidence)
        sources = {}
        for clause, page in dict.fromkeys(((item.clause.split('(')[_piping_reference_rc3('rc3:b3112.snapshot:2839:66')], item.pdf_page) for item in findings)):
            sources.setdefault(clause, []).extend((line for line in self.clause(clause)['lines'] if line['pdf_page'] == page))
        result = {'findings': findings, 'source_lines': sources}
        if evidence.get('method') is not None:
            result['checks'] = evidence['method'].checks
        result['rule_evidence'] = self._linked_rule_evidence('review_dent_repair', 'review_sleeve', result, evidence)
        if 'checks' in result:
            result['rule_evidence'].extend(self._linked_rule_evidence('review_dent_repair_method', 'review_method', result, evidence))
        result['rule_evidence'].extend(self._linked_rule_evidence('review_dent_repair', 'review_repair_evidence', result, evidence))
        return result

    def review_dent_repair_method(self, method, *, numeric_inputs=None, **inputs):
        """See the public API and extraction documentation."""
        from b3112.repair_method import review_method, Method
        from b3112.repair_calculation import PressureReductionInput, GrindingInput, calculate_repair_limits
        calculation = None
        supplied = any((inputs.get(name) is not None for name in ('pressure', 'grinding')))
        if numeric_inputs is not None:
            if any((name in inputs for name in ('pressure', 'grinding'))):
                raise ValueError('Supply numeric_inputs or precomputed repair values, not both')
            if isinstance(numeric_inputs, PressureReductionInput) and method is Method.PRESSURE_REDUCTION:
                slot = 'pressure'
            elif isinstance(numeric_inputs, GrindingInput) and method is Method.EXTERNAL_DAMAGE_GRINDING:
                slot = 'grinding'
            else:
                raise ValueError('Numeric input type does not match the selected repair method')
            calculation = calculate_repair_limits(numeric_inputs, source_identity=dict(edition=self.edition, document_sha256=self.sha256, catalog_sha256=self.verified_catalog_sha256, staging_sha256=self.verified_staging_sha256))
            inputs[slot] = calculation.value
        result = review_method(method, **inputs)
        lines = self.clause('GR-5.6.1')['lines']
        return {'review': result, 'checks': result.checks, 'source_lines': lines, 'numeric_calculation': calculation, 'numeric_basis': 'recomputed_from_inputs' if calculation is not None else 'caller_supplied_unverified' if supplied else 'not_supplied_or_not_required', 'rule_evidence': self._linked_rule_evidence('review_dent_repair_method', review_method.__name__, {'checks': result.checks, 'source_lines': {'GR-5.6.1': lines}}, inputs)}

    def review_weld_repair(self, **evidence):
        """Return GR-5.7 repair findings and positioned repair and test provisions."""
        from b3112.gr57_weld_repair import review_weld_repair
        findings = review_weld_repair(**evidence)
        clauses = ('GR-5.7', 'GR-5.10')
        if evidence.get('route') == 'out_of_service':
            clauses += ('GR-3.4.1',)
        result = {'findings': findings, 'source_lines': {clause: self.clause(clause)['lines'] for clause in clauses}}
        result['rule_evidence'] = self._linked_rule_evidence('review_weld_repair', review_weld_repair.__name__, result, evidence)
        return result

    def review_leak_or_corrosion_repair(self, **evidence):
        """See the public API and extraction documentation."""
        from b3112.gr58_field_repair import review_leak_or_corrosion_repair
        findings = review_leak_or_corrosion_repair(**evidence)
        clauses = ('GR-5.8',) if evidence['route'] == 'bolt_on_clamp' else ('GR-5.8', 'GR-5.10')
        result = {'findings': findings, 'source_lines': {clause: self.clause(clause)['lines'] for clause in clauses}}
        result['rule_evidence'] = self._linked_rule_evidence('review_leak_or_corrosion_repair', review_leak_or_corrosion_repair.__name__, result, evidence)
        return result

    def review_cracking_field_repair(self, **evidence):
        """See the public API and extraction documentation."""
        from b3112.gr58_field_repair import review_cracking_field_repair
        findings = review_cracking_field_repair(**evidence)
        sources = {clause: self.clause(clause)['lines'] for clause in ('GR-5.9', 'GR-5.10')}
        result = {'findings': findings, 'source_lines': sources}
        result['rule_evidence'] = self._linked_rule_evidence('review_cracking_field_repair', review_cracking_field_repair.__name__, result, evidence)
        return result

    def review_repair_testing(self, *, part, **evidence):
        """See the public API and extraction documentation."""
        from b3112.repair_evidence import review_repair_testing
        chapters = {'IP': 'IP-10', 'PL': 'PL-3'}
        if part not in chapters:
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:2933:29'))
        findings = review_repair_testing(**evidence)
        lines = self.clause('GR-5.10')['lines']
        sources = {label: [line for line in lines if line['clause_label'] == label] for label in ('GR-5.10.1', 'GR-5.10.2')}
        linked = self._linked_rule_evidence('review_repair_testing', review_repair_testing.__name__, {'findings': findings, 'source_lines': sources}, evidence)
        return {'findings': findings, 'applicable_chapter': chapters[part], 'source_lines': lines, 'rule_evidence': linked}

    def review_valve_maintenance(self, *, valve_kind, **evidence):
        """See the public API and extraction documentation."""
        from b3112.gr511_valves import review_valve_maintenance
        findings = review_valve_maintenance(valve_kind=valve_kind, **evidence)
        clauses = dict.fromkeys((item.clause.split('(')[0] for item in findings))
        result = {'findings': findings, 'source_lines': {clause: self.clause(clause)['lines'] for clause in clauses}}
        result['rule_evidence'] = self._linked_rule_evidence('review_valve_maintenance', review_valve_maintenance.__name__, result, {'valve_kind': valve_kind})
        return result

    def review_transmission_surveillance(self, **evidence):
        """Return GR-5.12.1 transmission surveillance findings and source."""
        from b3112.gr512_transmission import review_transmission_surveillance
        return self._positioned_findings_result('GR-5.12.1', review_transmission_surveillance, evidence)

    def review_transmission_patrol(self, **evidence):
        """Return the base GR-5.12.2 patrol interval, findings, and source."""
        from b3112.gr512_transmission import review_transmission_patrol
        interval, findings = review_transmission_patrol(**evidence)
        lines = self.clause('GR-5.12.2')['lines']
        result = {'maximum_base_interval_months': interval, 'findings': findings, 'source_lines': lines}
        result['rule_evidence'] = self._linked_rule_evidence('review_transmission_patrol', review_transmission_patrol.__name__, {**result, 'source_lines': {'GR-5.12.2': lines}}, evidence)
        return result

    def review_transmission_service_transition(self, **evidence):
        """Return the applicable GR-5.13–5.15 transition findings and source."""
        from b3112.gr512_transmission import review_transmission_service_transition
        findings = review_transmission_service_transition(**evidence)
        clause = findings[0].clause
        lines = self.clause(clause)['lines']
        linked = self._linked_rule_evidence('review_transmission_service_transition', review_transmission_service_transition.__name__, {'findings': findings, 'source_lines': {clause: lines}}, evidence)
        return {'findings': findings, 'source_lines': lines, 'rule_evidence': linked}

    def review_in_service_repositioning(self, **evidence):
        """Return the GR-5.16 engineering review factors and positioned source."""
        from b3112.gr512_transmission import review_in_service_repositioning
        return self._positioned_findings_result('GR-5.16', review_in_service_repositioning, evidence)

    def review_in_service_integrity_test(self, **evidence):
        """Return GR-5.17 integrity test findings and positioned source."""
        from b3112.gr517_integrity_test import review_in_service_integrity_test
        findings = review_in_service_integrity_test(**evidence)
        lines = self.clause('GR-5.17')['lines']
        sources = {label: [line for line in lines if line['clause_label'] == label] for label in ('GR-5.17', 'GR-5.17.1', 'GR-5.17.2', 'GR-5.17.3')}
        linked = self._linked_rule_evidence('review_in_service_integrity_test', review_in_service_integrity_test.__name__, {'findings': findings, 'source_lines': sources}, evidence)
        return {'findings': findings, 'source_lines': lines, 'rule_evidence': linked}

    def review_distribution_patrol(self, **evidence):
        """Return distribution patrol findings and the positioned GR-5.18 source."""
        from b3112.gr518_distribution import review_distribution_patrol
        return self._positioned_findings_result('GR-5.18', review_distribution_patrol, evidence)

    def review_distribution_leakage_surveys(self, **evidence):
        """Return area-specific GR-5.19 findings, interval, and positioned source."""
        from b3112.gr518_distribution import review_distribution_leakage_surveys
        limit, findings = review_distribution_leakage_surveys(**evidence)
        lines = self.clause('GR-5.19')['lines']
        sources = {label: [line for line in lines if line['clause_label'] == label] for label in ('GR-5.19', 'GR-5.19.1', 'GR-5.19.2')}
        linked = self._linked_rule_evidence('review_distribution_leakage_surveys', review_distribution_leakage_surveys.__name__, {'findings': findings, 'source_lines': sources}, evidence)
        return {'gr519_interval_months': limit, 'findings': findings, 'source_lines': lines, 'rule_evidence': linked}

    def review_distribution_leak_investigation(self, **evidence):
        """Return GR-5.20 investigation and followup findings with their source."""
        from b3112.gr518_distribution import review_distribution_leak_investigation
        findings = review_distribution_leak_investigation(**evidence)
        lines = self.clause('GR-5.20')['lines']
        sources = {label: [line for line in lines if line['clause_label'] == label] for label in ('GR-5.20.1', 'GR-5.20.2', 'GR-5.20.3', 'GR-5.20.4')}
        linked = self._linked_rule_evidence('review_distribution_leak_investigation', review_distribution_leak_investigation.__name__, {'findings': findings, 'source_lines': sources}, evidence)
        return {'findings': findings, 'source_lines': lines, 'rule_evidence': linked, 'grade_three_definition': self.requirements(candidate_id='4926c29897ca7a9f1840b504') if evidence.get('grade') == _piping_reference_rc3('rc3:b3112.snapshot:3052:44') else []}

    def review_distribution_main_repair(self, **evidence):
        """Return the GR-5.21 applicability findings and referenced provisions."""
        from b3112.gr521_distribution_service import review_distribution_main_repair
        findings = review_distribution_main_repair(**evidence)
        sources = {clause: self.clause(clause)['lines'] for clause in ('GR-5.21', 'GR-5.5', 'GR-5.10')}
        result = {'findings': findings, 'source_lines': sources}
        result['rule_evidence'] = self._linked_rule_evidence('review_distribution_main_repair', review_distribution_main_repair.__name__, result, evidence)
        return result

    def review_distribution_abandonment(self, **evidence):
        """Return GR-5.22.1 abandonment findings and positioned source."""
        from b3112.gr521_distribution_service import review_distribution_abandonment
        return self._positioned_findings_result('GR-5.22.1', review_distribution_abandonment, evidence)

    def review_distribution_maintenance_records(self, **evidence):
        """Return GR-5.22.4 maintenance-record findings and positioned source."""
        from b3112.gr521_distribution_service import review_distribution_maintenance_records
        return self._positioned_findings_result('GR-5.22.4', review_distribution_maintenance_records, evidence)

    def review_distribution_decommissioning(self, **evidence):
        """Return GR-5.22.2 temporary disconnection findings and source."""
        from b3112.gr521_distribution_service import review_distribution_decommissioning
        return self._positioned_findings_result('GR-5.22.2', review_distribution_decommissioning, evidence)

    def review_distribution_reinstatement(self, **evidence):
        """Return GR-5.22.3 reinstatement test findings and source."""
        from b3112.gr521_distribution_service import review_distribution_reinstatement
        return self._positioned_findings_result('GR-5.22.3', review_distribution_reinstatement, evidence)

    def review_compressor_station_maintenance(self, **evidence):
        """See the public API and extraction documentation."""
        from b3112.gr523_facilities import review_compressor_station_maintenance
        return self._positioned_findings_result('GR-5.23.1', review_compressor_station_maintenance, evidence)

    def review_holder_maintenance(self, **evidence):
        """Return GR-5.23.2 holder maintenance findings and source."""
        from b3112.gr523_facilities import review_holder_maintenance
        return self._positioned_findings_result('GR-5.23.2', review_holder_maintenance, evidence)

    def review_pressure_station_maintenance(self, **evidence):
        """Return GR-5.23.3 pressure station findings and positioned source."""
        from b3112.gr523_facilities import review_pressure_station_maintenance
        result = self._positioned_findings_result('GR-5.23.3', review_pressure_station_maintenance, evidence)
        result['abnormal_condition_examples'] = self.requirements(clause_id='GR-5.23.3', candidate_id='3e38b022393efe69b7f7e205')
        return result

    def review_vault_maintenance(self, **evidence):
        """See the public API and extraction documentation."""
        from b3112.gr523_facilities import review_vault_maintenance
        lines = [line for line in self.clause('GR-5.23.4')['lines'] if line['pdf_page'] == _piping_reference_rc3('rc3:b3112.snapshot:3118:91')]
        return self._positioned_findings_result('GR-5.23.4', review_vault_maintenance, evidence, source_lines=lines)

    def review_quality_system_program(self, **evidence):
        """See the public API and extraction documentation."""
        from b3112.gr6_quality_system import review_quality_system_program
        result = {'findings': review_quality_system_program(**evidence), 'source_lines': {clause: self.clause(clause)['lines'] for clause in ('GR-6.1', 'GR-6.2')}}
        result['rule_evidence'] = self._linked_rule_evidence('review_quality_system_program', review_quality_system_program.__name__, result, evidence)
        return result

    def review_quality_system_functions(self, **evidence):
        """Return GR-6.3 function findings and positioned source."""
        from b3112.gr6_quality_system import review_quality_system_functions
        findings = review_quality_system_functions(**evidence)
        pages = {item.pdf_page for item in findings}
        lines = [line for line in self.clause('GR-6.3')['lines'] if line['pdf_page'] in pages]
        linked = self._linked_rule_evidence('review_quality_system_functions', review_quality_system_functions.__name__, {'findings': findings, 'source_lines': {'GR-6.3': lines}}, evidence)
        return {'findings': findings, 'source_lines': lines, 'rule_evidence': linked}

    def review_pipeline_scope(self, scope):
        """Return PL-1 applicability findings and the positioned scope provisions."""
        from b3112.pl1_scope import review_pipeline_scope
        from b3112.pipeline_scope_basis import validate_scope_binding
        from b3112.source_binding import SourceBinding
        if getattr(scope, 'basis', None) is not None:
            validate_scope_binding(scope, release=dict(edition=self.edition, document_sha256=self.sha256, catalog_sha256=self.verified_catalog_sha256, staging_sha256=self.verified_staging_sha256))
        binding = SourceBinding(self, 'review_pipeline_scope')
        review = review_pipeline_scope(scope)
        binding.calculated({'review': review})
        sources = {}
        for clause in ('PL-1.1', 'PL-1.2', 'PL-1.3'):
            rows = binding.read(lambda: self.clause(clause)['lines'], stage='source_lookup', dataset='clause_spans', scope=clause)
            lines = binding.read(lambda: [line for line in rows if line['pdf_page'] == _piping_reference_rc3('rc3:b3112.snapshot:3167:82')], stage='source_validation', dataset='clause_spans', scope=clause)
            if clause == 'PL-1.2':
                end = binding.read(lambda: next((i for i, line in enumerate(lines) if line['search_text'] == 'PL'), None), stage='source_validation', dataset='clause_spans', scope=clause)
                if end is None:
                    binding.fail('MISSING_SCOPE_SOURCE_TERMINATOR', 'PL-1.2 source boundary marker is absent', stage='source_validation', dataset='clause_spans', scope=clause)
                lines = lines[:end]
            binding.lines(lines, dataset='clause_spans', scope=clause, required_labels=(clause,))
            sources[clause] = lines
        linked = binding.rule_evidence(lambda: self._linked_rule_evidence('review_pipeline_scope', review_pipeline_scope.__name__, {'findings': review.findings, 'source_lines': sources}, {}), scope='PL-1.1/PL-1.3')
        return {'review': review, 'source_lines': sources, 'source_refs': tuple(binding.refs), 'rule_evidence': linked}

    def review_ip_pressure_design_basis(self, **evidence):
        """See the public API and extraction documentation."""
        from b3112.ip31_design_basis import review_pressure_design_basis
        findings = review_pressure_design_basis(**evidence)
        lines = [line for line in self.clause('IP-3.1')['lines'] if line['clause_label'] == 'IP-3.1']
        linked = self._linked_rule_evidence('review_ip_pressure_design_basis', review_pressure_design_basis.__name__, {'findings': findings, 'source_lines': {'IP-3.1': lines}}, evidence)
        return {'findings': findings, 'source_lines': lines, 'rule_evidence': linked}

    def intersect_ip_element_service_limits(self, elements):
        """Return the common service limits and positioned IP-1.4 source."""
        from b3112.ip1_scope import intersect_element_service_limits
        return {'review': intersect_element_service_limits(elements), 'source_lines': [line for line in self.clause('IP-1.4')['lines'] if line['pdf_page'] == _piping_reference_rc3('rc3:b3112.snapshot:3200:56')]}

    def review_industrial_scope(self, **evidence):
        """Return Part IP scope, external references, and positioned source."""
        from b3112.ip1_scope import review_industrial_scope
        return {'review': review_industrial_scope(**evidence), 'source_lines': self.clause('IP-1.1')['lines'], 'high_pressure_rule_evidence': self.requirements(clause_id='IP-1.1.2', candidate_id='6fb4c5ce33a461df2cf190d1', include_citations=True)}

    @joining_review
    def review_joining_construction_basis(self, **evidence):
        """Return the GR-3.2 joining applicability findings and positioned text."""
        _joining = current_joining()
        from b3112.gr32_qualification import review_joining_construction_basis
        lines = [line for line in _joining.source('clause', 'GR-3.2')['lines'] if line['clause_label'] == 'GR-3.2']
        return self._positioned_findings_result('GR-3.2', review_joining_construction_basis, evidence, source_lines=lines)

    @joining_review
    def review_joining_material_compatibility(self, **evidence):
        """Return the GR-3.2.1 review and positioned source."""
        _joining = current_joining()
        from b3112.gr32_qualification import review_joining_material_compatibility
        return {'checks': _joining.native('review_joining_material_compatibility', review_joining_material_compatibility, **evidence), 'source_lines': _joining.source('clause', 'GR-3.2.1')['lines']}

    @joining_review
    def review_joining_organization_responsibility(self, **evidence):
        """Return the GR-3.2.2 review and positioned source."""
        _joining = current_joining()
        from b3112.gr32_qualification import review_joining_organization_responsibility
        return {'check': _joining.native('review_joining_organization_responsibility', review_joining_organization_responsibility, **evidence), 'source_lines': _joining.source('clause', 'GR-3.2.2')['lines']}

    @joining_review
    def review_welding_filler_material(self, **evidence):
        """Return GR-3.3.1 material checks with positioned source."""
        _joining = current_joining()
        from b3112.gr33_joining_materials import review_filler_material
        return self._joining_material_result('GR-3.3.1', 'review_welding_filler_material', review_filler_material, evidence)

    @joining_review
    def review_backing_ring(self, **evidence):
        """Return GR-3.3.2 material checks with positioned source."""
        _joining = current_joining()
        from b3112.gr33_joining_materials import review_backing_ring, review_backing_ring_sulfur
        sulfur_review = _joining.native('review_backing_ring_sulfur', review_backing_ring_sulfur, evidence.get('sulfur_percent')) if evidence.get('material') == 'ferrous' else None
        return self._joining_material_result('GR-3.3.2', 'review_backing_ring', review_backing_ring, evidence, review=sulfur_review)

    @joining_review
    def review_consumable_insert(self, **evidence):
        """Return GR-3.3.3 material checks with positioned source."""
        _joining = current_joining()
        from b3112.gr33_joining_materials import review_consumable_insert
        declared = dict(evidence)
        geometry = evidence.pop('insert_geometry', None)
        result = self._joining_material_result('GR-3.3.3', 'review_consumable_insert', review_consumable_insert, evidence, link_inputs=declared)
        if geometry is not None:
            from b3112.insert_figure_geometry import attach
            result = attach(self, result, geometry)
        return result

    @joining_review
    def review_brazing_filler_material(self, **evidence):
        """Return GR-3.3.4 material checks with positioned source."""
        _joining = current_joining()
        from b3112.gr33_joining_materials import review_filler_material
        return self._joining_material_result('GR-3.3.4', 'review_brazing_filler_material', review_filler_material, dict(brazing=True, **evidence))

    def _joining_material_result(self, clause, wrapper, handler, evidence, *, review=None, source_lines=None, link_inputs=None):
        _joining = current_joining()
        checks = handler(**evidence) if _joining is None else _joining.native(_joining.primary_handler_name, handler, **evidence)
        lines = (self.clause(clause) if _joining is None else _joining.source('clause', clause))['lines'] if source_lines is None else source_lines
        positioned = {'checks': checks, 'source_lines': {clause: lines}}
        if review is not None:
            positioned['review'] = review
        linked = (self._linked_rule_evidence if _joining is None else lambda *a, **k: _joining.source('_linked_rule_evidence', *a, **k))(wrapper, handler.__name__ if _joining is None else _joining.primary_handler_name, positioned, evidence if link_inputs is None else link_inputs, include_review_values=review is not None)
        return {**positioned, 'source_lines': lines, 'rule_evidence': linked}

    def review_circumferential_weld(self, **evidence):
        """Return GR-3.4.4 checks with positioned source and cited figures."""
        from b3112.gr34_weld_construction import evaluate_circumferential_weld
        review = evaluate_circumferential_weld(**evidence)
        lines = self.clause('GR-3.4.4')['lines']
        positioned = {'checks': review.checks, 'review': review, 'source_lines': {'GR-3.4.4': lines}}
        result = {**positioned, 'source_lines': lines, 'rule_evidence': self._linked_rule_evidence('review_circumferential_weld', 'review_circumferential_weld', positioned, evidence, include_review_values=True)}
        return {**result, 'figures': [self.figure(f'GR-3.4.4-{i}') for i in _piping_reference('b3112.snapshot:3326:66')]}

    def weld_end_envelope_limits(self, **inputs):
        """Return numerical envelope thickness limits and their figure evidence."""
        from b3112.gr34_weld_construction import weld_end_envelope_limits
        figure = self.figure('GR-3.4.5-1')
        formula, = self.weld_figure_dimensions('GR-3.4.5-1')
        return {**weld_end_envelope_limits(formula=formula, **inputs), 'figure': figure, 'formula_evidence': formula, 'figure_note_evidence': [label for region in figure.get('regions', ()) for label in region.get('labels', ()) if label.get('kind') == 'note_summary'], 'source_lines': [line for line in self.clause('GR-3.4.5')['lines'] if line['pdf_page'] == figure['pdf_page']]}

    def review_weld_strength_transition(self, **evidence):
        """See the public API and extraction documentation."""
        from b3112.gr34_weld_construction import review_weld_strength_transition
        lines = self.clause('GR-3.4.5')['lines']
        start = next((i for i, line in enumerate(lines) if line['search_text'].startswith('(b) Welding')))
        end = next((i for i in range(start + 1, len(lines)) if lines[i]['search_text'].startswith('(d) Requirements')))
        result = review_weld_strength_transition(**evidence)
        result['rule_evidence'] = self._linked_rule_evidence('review_weld_strength_transition', review_weld_strength_transition.__name__, {**result, 'source_lines': {'GR-3.4.5': lines[start:end]}}, evidence)
        return {**result, 'source_lines': lines[start:end], 'figure': self.figure('GR-3.4.5-1')}

    def review_weld_diameter_transition(self, **evidence):
        """See the public API and extraction documentation."""
        from b3112.gr34_weld_construction import evaluate_weld_diameter_transition
        lines = self.clause('GR-3.4.5')['lines']
        start = next((i for i, line in enumerate(lines) if line['search_text'].startswith('(d) Requirements')))
        review = evaluate_weld_diameter_transition(**evidence)
        positioned = {'checks': review.checks, 'review': review, 'source_lines': {'GR-3.4.5': lines[start:]}}
        return {**positioned, 'source_lines': lines[start:], 'figure': self.figure('GR-3.4.5-1'), 'rule_evidence': self._linked_rule_evidence('review_weld_diameter_transition', 'review_weld_diameter_transition', positioned, evidence, include_review_values=True, review_clause=review.interior_rule)}

    def review_weld_end_transition(self, **evidence):
        """Return GR-3.4.5 checks with positioned source and cited figures."""
        from b3112.gr34_weld_construction import review_weld_end_transition
        result = self._joining_material_result('GR-3.4.5', 'review_weld_end_transition', review_weld_end_transition, evidence)
        return {**result, 'figures': [self.figure(f'GR-3.4.5-{i}') for i in (_piping_reference_rc3('rc3:b3112.snapshot:3362:67'),)]}

    def review_weld_construction_basis(self, **evidence):
        """Return general weld construction findings and positioned GR-3.4 source."""
        from b3112.gr34_weld_construction import review_weld_construction_basis
        lines = [line for line in self.clause('GR-3.4')['lines'] if line['clause_label'] == 'GR-3.4']
        result = {'findings': review_weld_construction_basis(**evidence), 'process_permissions': {'thermal_arc': True, 'fuel_cutting': True, 'fuel_heating': True}, 'source_lines': lines}
        result['rule_evidence'] = self._linked_rule_evidence('review_weld_construction_basis', review_weld_construction_basis.__name__, {**result, 'source_lines': {'GR-3.4': lines}}, evidence)
        return result

    def review_construction_weld_repair(self, **evidence):
        """Return GR-3.4.1 repair checks and positioned source lines."""
        from b3112.gr34_weld_construction import review_construction_weld_repair
        return self._joining_material_result('GR-3.4.1', 'review_construction_weld_repair', review_construction_weld_repair, evidence)

    def review_component_surface_cleaning(self, **evidence):
        """Return GR-3.4.2 surface checks and their positioned source."""
        from b3112.gr34_weld_construction import review_component_surface_cleaning
        return self._joining_material_result('GR-3.4.2', 'review_component_surface_cleaning', review_component_surface_cleaning, evidence)

    def review_autogenous_butt_geometry(self, **evidence):
        """See the public API and extraction documentation."""
        from b3112.gr34_weld_construction import review_autogenous_butt_geometry
        lines = self.clause('GR-3.4.3')['lines']
        start = next((i for i, line in enumerate(lines) if line['search_text'].startswith('(c) Circumferential')))
        end = next((i for i in range(start + 1, len(lines)) if lines[i]['search_text'].startswith('(d) ')))
        result = self._joining_material_result('GR-3.4.3', 'review_autogenous_butt_geometry', review_autogenous_butt_geometry, evidence, source_lines=lines[start:end])
        return {**result, 'figures': [self.figure(f'GR-3.4.3-{n}') for n in _piping_reference('b3112.snapshot:3429:66')]}

    def review_groove_weld_geometry(self, *, longitudinal=False, **evidence):
        """Return groove-weld checks with the source clause and cited figures."""
        from b3112.gr34_weld_construction import review_groove_weld_geometry
        if type(longitudinal) is not bool:
            raise ValueError('longitudinal must be bool')
        result = self._joining_material_result('GR-3.4.3', 'review_groove_weld_geometry', review_groove_weld_geometry, evidence, link_inputs={**evidence, 'longitudinal': longitudinal})
        return {**result, 'figures': [self.figure(f'GR-3.4.3-{n}') for n in _piping_reference('b3112.snapshot:3442:66')]}

    def review_branch_weld_opening(self, **evidence):
        """Return GR-3.4.3(f) opening checks and the governing figure."""
        from b3112.gr34_weld_construction import review_branch_weld_opening
        lines = self.clause('GR-3.4.3')['lines']
        start = next((i for i, line in enumerate(lines) if line['search_text'].startswith(_piping_reference_rc3('rc3:b3112.snapshot:3426:89'))))
        end = next((i for i in range(start + 1, len(lines)) if lines[i]['search_text'].startswith(_piping_reference_rc3('rc3:b3112.snapshot:3427:97'))))
        formula, = self.weld_figure_dimensions('GR-3.4.3-9')
        result = review_branch_weld_opening(formula=formula, **evidence)
        result['rule_evidence'] = self._linked_rule_evidence('review_branch_weld_opening', review_branch_weld_opening.__name__, {**result, 'source_lines': {'GR-3.4.3': lines[start:end]}}, evidence)
        return {**result, 'source_lines': lines[start:end], 'formula_evidence': formula, 'figure': self.figure('GR-3.4.3-9')}

    def review_tack_weld(self, **evidence):
        """Return tack-weld checks with the positioned GR-3.4.3(b)(2) text."""
        from b3112.gr34_weld_construction import review_tack_weld
        lines = self.clause('GR-3.4.3')['lines']
        start = next((i for i, line in enumerate(lines) if line['search_text'].startswith('(2) Tack welds')))
        end = next((i for i in range(start + 1, len(lines)) if lines[i]['search_text'].startswith('(c) ')))
        return self._joining_material_result('GR-3.4.3', 'review_tack_weld', review_tack_weld, evidence, source_lines=lines[start:end])

    def review_pipe_end_preparation(self, **evidence):
        """See the public API and extraction documentation."""
        from b3112.gr34_weld_construction import review_pipe_end_preparation
        lines = self.clause('GR-3.4.3')['lines']
        end = next((i for i, line in enumerate(lines) if line['search_text'].startswith('(2) Tack welds')))
        return self._joining_material_result('GR-3.4.3', 'review_pipe_end_preparation', review_pipe_end_preparation, evidence, source_lines=lines[:end])

    @joining_review
    def review_joining_process(self, **evidence):
        """Return the GR-3.2.3 process review and positioned source."""
        _joining = current_joining()
        from b3112.gr32_qualification import review_joining_process
        return {'check': _joining.native('review_joining_process', review_joining_process, **evidence), 'source_lines': _joining.source('clause', 'GR-3.2.3')['lines']}

    @joining_review
    def review_welding_brazing_qualification(self, **evidence):
        """Return GR-3.2.4 qualification checks and positioned source lines."""
        _joining = current_joining()
        from b3112.gr32_qualification import review_qualification
        return {'checks': _joining.native('review_qualification', review_qualification, **evidence), 'source_lines': _joining.source('clause', 'GR-3.2.4')['lines']}

    @joining_review
    def review_welding_process_requirements(self, **evidence):
        """Return GR-3.2.5(a) welding process checks and positioned source."""
        _joining = current_joining()
        from b3112.gr32_qualification import review_welding_process_requirements
        lines = _joining.source('clause', 'GR-3.2.5')['lines']
        end = next((i for i, line in enumerate(lines) if line['search_text'].startswith('(b) ')))
        result = {'checks': _joining.native('review_welding_process_requirements', review_welding_process_requirements, **evidence)}
        source = lines[:end]
        linked = _joining.source('_linked_rule_evidence', 'review_welding_process_requirements', 'review_welding_process_requirements', {**result, 'source_lines': {'GR-3.2.5': source}}, evidence)
        return {**result, 'source_lines': source, 'rule_evidence': linked}

    @joining_review
    def review_brazing_process_requirements(self, **evidence):
        """Return GR-3.2.5(c) brazing qualification checks and positioned source."""
        _joining = current_joining()
        from b3112.gr32_qualification import review_brazing_process_requirements
        lines = _joining.source('clause', 'GR-3.2.5')['lines']
        start = next((i for i, line in enumerate(lines) if line['search_text'].startswith('(c) ')))
        result = _joining.native('review_brazing_process_requirements', review_brazing_process_requirements, **evidence)
        source = lines[start:]
        linked = _joining.source('_linked_rule_evidence', 'review_brazing_process_requirements', 'review_brazing_process_requirements', {**result, 'source_lines': {'GR-3.2.5': source}}, evidence)
        return {**result, 'source_lines': source, 'rule_evidence': linked}

    @joining_review
    def review_mechanized_welding_variables(self, **evidence):
        """Return the GR-3.2.5(b) essential-variable checks and positioned source."""
        _joining = current_joining()
        from b3112.gr32_qualification import review_mechanized_welding_variables
        lines = _joining.source('clause', 'GR-3.2.5')['lines']
        start = next((i for i, line in enumerate(lines) if line['search_text'].startswith('(b) ')))
        end = next((i for i in range(start + 1, len(lines)) if lines[i]['search_text'].startswith('(c) ')))
        result = {'checks': _joining.native('review_mechanized_welding_variables', review_mechanized_welding_variables, **evidence), 'guidance_reference': 'A-3.1.2'}
        source = lines[start:end]
        linked = _joining.source('_linked_rule_evidence', 'review_mechanized_welding_variables', 'review_mechanized_welding_variables', {**result, 'source_lines': {'GR-3.2.5': source}}, evidence)
        return {**result, 'source_lines': source, 'rule_evidence': linked}

    @joining_review
    def review_external_procedure_qualification(self, **evidence):
        """Return GR-3.2.6 external procedure checks and positioned source."""
        _joining = current_joining()
        from b3112.gr32_qualification import review_external_procedure_qualification
        return {'checks': _joining.native('review_external_procedure_qualification', review_external_procedure_qualification, **evidence), 'source_lines': _joining.source('clause', 'GR-3.2.6')['lines']}

    @joining_review
    def review_external_performance_qualification(self, **evidence):
        """Return GR-3.2.7 qualification transfer checks and positioned source."""
        _joining = current_joining()
        from b3112.gr32_qualification import review_external_performance_qualification
        return {'checks': _joining.native('review_external_performance_qualification', review_external_performance_qualification, **evidence), 'source_lines': _joining.source('clause', 'GR-3.2.7')['lines']}

    @joining_review
    def review_welding_operator_qualification(self, **evidence):
        """Return the GR-3.2.8 review and positioned source lines."""
        _joining = current_joining()
        from b3112.gr32_qualification import review_operator_qualification
        return {'checks': _joining.native('review_operator_qualification', review_operator_qualification, **evidence), 'source_lines': _joining.source('clause', 'GR-3.2.8')['lines']}

    @joining_review
    def review_welding_brazing_records(self, **evidence):
        """Return the GR-3.2.9 review and positioned source lines."""
        _joining = current_joining()
        from b3112.gr32_qualification import review_qualification_records
        return {'checks': _joining.native('review_qualification_records', review_qualification_records, **evidence), 'source_lines': _joining.source('clause', 'GR-3.2.9')['lines']}

    @joining_review
    def review_welding_brazing_requalification(self, **evidence):
        """Return the GR-3.2.10 review and positioned source lines."""
        _joining = current_joining()
        from b3112.gr32_qualification import review_requalification
        return {'review': _joining.native('review_requalification', review_requalification, **evidence), 'source_lines': _joining.source('clause', 'GR-3.2.10')['lines']}

    def review_packaged_equipment(self, scope, *, scope_context=None):
        """Return the GR-1.4 applicability review and positioned source lines."""
        from b3112.gr14_packaged_equipment import packaged_equipment_findings, review_packaged_equipment
        from .gr_scope_contract import ScopeSources, source_identity
        from .gr_scope_project import validate_context
        validate_context(scope_context, source_release=source_identity(self))
        review = review_packaged_equipment(scope)
        findings = packaged_equipment_findings(scope)
        return ScopeSources(self, 'review_packaged_equipment', {'review': review, 'findings': findings, 'scope_context': scope_context}).bind_gr('GR-1.4', {'scope': scope}, scope_context)

    def review_general_responsibilities(self, *, role, evidence=None):
        """See the public API and extraction documentation."""
        from b3112.ip1_scope import review_industrial_responsibilities
        findings = review_industrial_responsibilities(role=role, evidence=evidence)
        inherited = findings[0].clause
        result = {'findings': findings, 'source_lines': {inherited: self.clause(inherited)['lines']}}
        result['rule_evidence'] = self._linked_rule_evidence('review_general_responsibilities', review_industrial_responsibilities.__name__, result, {'role': role})
        return result

    def review_industrial_responsibilities(self, *, role, evidence=None):
        """Return the selected IP-1.2 role's inherited GR-1.2 requirements."""
        result = self.review_general_responsibilities(role=role, evidence=evidence)
        inherited = next(iter(result['source_lines']))
        referral = inherited.replace('GR-', 'IP-', 1)
        return {**result, 'source_lines': {referral: self.clause(referral)['lines'], **result['source_lines']}}

    def review_designer_qualification(self, **evidence):
        """Return IP-2.1.1 qualification findings and source."""
        from b3112.ip21_design_conditions import review_designer_qualification
        review = review_designer_qualification(**evidence)
        lines = self.clause('IP-2.1.1')['lines']
        linked = self._linked_rule_evidence('review_designer_qualification', review_designer_qualification.__name__, {'findings': review.findings, 'source_lines': {'IP-2.1.1': lines}}, evidence)
        criteria_starts = [i for i, line in enumerate(lines) if line['search_text'].startswith(('(a) ', '(b) ', '(c) ', '(d) '))]
        criteria_lines = {f'IP-2.1.1({letter})': lines[start:end] for letter, start, end in zip('abcd', criteria_starts, [*criteria_starts[_piping_reference_rc3('rc3:b3112.snapshot:3594:85'):], len(lines)])}
        return {'review': review, 'source_lines': lines, 'rule_evidence': linked, 'qualification_criteria_source_lines': criteria_lines}

    def review_component_design_conditions(self, *, listed_governing_case=None, ip3_governing_case=None, listed_rating_demands=None, ip3_wall_demands=None, **evidence):
        """See the public API and extraction documentation."""
        from b3112.ip21_design_conditions import review_component_design_conditions, select_governing_cases
        findings = review_component_design_conditions(**evidence)
        result = {'findings': findings, 'source_lines': {f'IP-2.1.{number}': self.clause(f'IP-2.1.{number}')['lines'] for number in range(_piping_reference_rc3('rc3:b3112.snapshot:3606:93'), _piping_reference_rc3('rc3:b3112.snapshot:3606:96'))}}
        result['rule_evidence'] = self._linked_rule_evidence('review_component_design_conditions', review_component_design_conditions.__name__, result, evidence)
        for key, demands, explicit in (('listed', listed_rating_demands, listed_governing_case), ('ip3', ip3_wall_demands, ip3_governing_case)):
            if demands is None:
                continue
            if explicit is not None:
                raise ValueError('Provide a governing case identifier or candidate demands for each route')
            selection = select_governing_cases(demands)
            result.setdefault('governing_case_selections', {})[key] = selection
            if len(selection['cases']) == 1:
                if key == 'listed':
                    listed_governing_case, = selection['cases']
                else:
                    ip3_governing_case, = selection['cases']
        for case in (listed_governing_case, ip3_governing_case):
            if case is not None and (not isinstance(case, str) or not case.strip()):
                raise ValueError('Provide nonempty governing case identifiers')
        if listed_governing_case is not None or ip3_governing_case is not None or 'governing_case_selections' in result:
            result['governing_case_comparison'] = {'listed_case': listed_governing_case, 'ip3_case': ip3_governing_case, 'different': None if None in (listed_governing_case, ip3_governing_case) else listed_governing_case != ip3_governing_case, 'requirement': self.requirements(clause_id='IP-2.1.2', candidate_id=_piping_reference_rc3('rc3:b3112.snapshot:3634:84'))}
        return result

    def review_design_condition_basis(self, **evidence):
        """Return IP-2.1 unusual-condition findings and Appendix A-5 guidance."""
        from b3112.ip21_design_conditions import review_design_condition_basis
        return {'findings': review_design_condition_basis(**evidence), 'source_lines': {'IP-2.1': [line for line in self.clause('IP-2.1')['lines'] if line['clause_label'] == 'IP-2.1'], 'A-5': [line for line in self.supplement('A')['lines'] if line['clause_label'] == 'A-5']}}

    def review_design_effects(self, **evidence):
        """Return IP-2.1.7–.8 ambient and dynamic effects findings and source."""
        from b3112.ip21_design_conditions import review_design_effects
        result = {'findings': review_design_effects(**evidence), 'source_lines': {clause: self.clause(clause)['lines'] for clause in ('IP-2.1.7', 'IP-2.1.8')}}
        result['rule_evidence'] = self._linked_rule_evidence('review_design_effects', review_design_effects.__name__, result, evidence)
        return result

    def review_component_rating(self, **evidence):
        """Return IP-2.2.1–.4 rating route findings and positioned sources."""
        from b3112.ip22_component_ratings import review_component_rating
        review = review_component_rating(**evidence)
        clauses = dict.fromkeys((item.clause.split('(')[0] for item in review.findings))
        lines = {clause: self.clause(clause)['lines'] for clause in clauses}
        proof = self._linked_rule_evidence('review_component_rating', review_component_rating.__name__, {'review': review, 'findings': review.findings, 'source_lines': lines}, evidence, include_review_values=True)
        result = {'review': review, 'source_lines': lines, 'rule_evidence': proof}
        if evidence['route'] in ('unlisted_published_standard', 'unlisted_other', 'listed_rating_extension'):
            result['appendix_ix_rating_references'] = [requirement for table, candidate in _piping_reference('b3112.snapshot:3698:40') for requirement in self.requirements(table_label=table, candidate_id=candidate, include_citations=True)]
        return result

    def review_service_junction_rating(self, **evidence):
        """Return IP-2.2.5 service junction rating findings and source."""
        from b3112.ip22_component_ratings import review_service_junction_rating
        findings = review_service_junction_rating(**evidence)
        lines = self.clause('IP-2.2.5')['lines']
        proof = self._linked_rule_evidence('review_service_junction_rating', review_service_junction_rating.__name__, {'findings': findings, 'source_lines': {'IP-2.2.5': lines}}, evidence)
        return {'findings': findings, 'source_lines': lines, 'rule_evidence': proof}

    def calculate_ip_allowable_stress_limits(self, *, ix1a_lookup=None, ix4_lookup=None, basic_tension=None, stress_table=None, deformation_sensitive_basis=None, ix4_diameter_lookup=None, ix1a_material_lookup=None, ix1a_metric_lookup=None, bolting_use=None, **inputs):
        """Return IP-2.2.6 limits, optionally using one verified table lookup in psi."""
        from b3112.ip226_stress_limits import calculate_allowable_stress_limits
        from b3112.ip226_stress_limits import _validate_limits_selectors, validate_pending_limits_inputs
        if bolting_use is not None:
            from b3112.bolting_use import normalize_inputs, attach
            native, conditions = normalize_inputs(dict(inputs, bolting_use=bolting_use, ix1a_lookup=ix1a_lookup, ix4_lookup=ix4_lookup, basic_tension=basic_tension, stress_table=stress_table, deformation_sensitive_basis=deformation_sensitive_basis, ix4_diameter_lookup=ix4_diameter_lookup, ix1a_material_lookup=ix1a_material_lookup, ix1a_metric_lookup=ix1a_metric_lookup))
            return attach(self, self.calculate_ip_allowable_stress_limits(**native), conditions, native)
        if ix1a_metric_lookup is not None:
            from b3112.ix1a_metric import normalize_inputs, attach
            native, declared = normalize_inputs(dict(inputs, ix1a_metric_lookup=ix1a_metric_lookup, ix1a_lookup=ix1a_lookup, ix4_lookup=ix4_lookup, basic_tension=basic_tension, stress_table=stress_table, deformation_sensitive_basis=deformation_sensitive_basis, ix4_diameter_lookup=ix4_diameter_lookup, ix1a_material_lookup=ix1a_material_lookup))
            return attach(self, self.calculate_ip_allowable_stress_limits(**native), declared)
        _validate_limits_selectors(stress_table, inputs.get('quality_basis'), deformation_sensitive_basis)
        source = self.clause('IP-2.2.6')['lines']
        lookup = None
        selection = {}
        lookups = (ix1a_lookup, ix1a_material_lookup, ix4_lookup, ix4_diameter_lookup)
        if sum((value is not None for value in lookups)) > 1:
            raise ValueError('Provide one stress table lookup')
        ix1a_inputs = ix1a_lookup if ix1a_material_lookup is None else ix1a_material_lookup
        if deformation_sensitive_basis is not None:
            if ix1a_inputs is None or deformation_sensitive_basis not in ('from_ix1a', 'from_y1'):
                raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:3728:33'))
            if ix1a_inputs.get('deformation_sensitive') is not True:
                raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:3730:33'))
        if ix1a_inputs is not None:
            if basic_tension is not None or stress_table not in (None, 'IX-1A'):
                raise ValueError('An IX-1A lookup supplies its own tension and table')
            if ix1a_material_lookup is None:
                lookup = self.review_ip_allowable_stress(**ix1a_lookup)
            else:
                lookup = self.review_ix1a_stress_by_material(**ix1a_material_lookup)
            from b3112.material_assignment import assignment_for_row
            selection['stress_material_assignment'] = assignment_for_row(lookup.get('source_row'))
            basic_tension = lookup['allowable_stress_psi']
            if deformation_sensitive_basis is not None:
                advisory = lookup.get('ip227_deformation_sensitive_review', {})
                selected = advisory.get('limits', {}).get(deformation_sensitive_basis)
                if basic_tension is None:
                    status = 'stress_lookup_incomplete'
                elif advisory.get('status') != 'recommended_options':
                    status = advisory.get('status', 'applicability_requires_review')
                elif selected is None:
                    status = 'y1_yield_required'
                else:
                    status = 'selected'
                basic_tension = selected if status == 'selected' else None
                selection['deformation_sensitive_selection'] = {'basis': deformation_sensitive_basis, 'basic_tension_psi': basic_tension, 'status': status}
            if basic_tension is None:
                validate_pending_limits_inputs(inputs)
                return {'limits': None, 'stress_lookup': lookup, 'source_lines': source, **selection}
            stress_table = 'IX-1A'
        if ix4_lookup is not None or ix4_diameter_lookup is not None:
            if basic_tension is not None or stress_table not in (None, 'IX-4'):
                raise ValueError('An IX-4 lookup supplies its own tension and table')
            if ix4_diameter_lookup is None:
                lookup = self.review_ip_bolting_design_stress(**ix4_lookup)
            else:
                lookup = self.review_ix4_bolting_stress_by_diameter(**ix4_diameter_lookup)
            basic_tension = lookup['design_stress_psi']
            if basic_tension is None:
                validate_pending_limits_inputs(inputs)
                return {'limits': None, 'stress_lookup': lookup, 'source_lines': source}
            stress_table = 'IX-4'
        limits = calculate_allowable_stress_limits(basic_tension=basic_tension, stress_table=stress_table, **inputs)
        basis = inputs.get('quality_basis')
        proof = self._linked_rule_evidence('calculate_ip_allowable_stress_limits', calculate_allowable_stress_limits.__name__, {'review': limits, 'findings': limits.findings, 'source_lines': {'IP-2.2.6': source}}, {'uses_casting': basis in ('casting', 'castings_joined_by_longitudinal_welds'), 'uses_longitudinal_weld': basis in ('longitudinal_weld', 'castings_joined_by_longitudinal_welds')}, include_review_values=True)
        return {'limits': limits, 'stress_lookup': lookup, 'source_lines': source, 'rule_evidence': proof, **selection}

    def calculate_ip_design_stress_basis(self, **inputs):
        """Return the IP-2.2.7 design stress basis and positioned source."""
        from b3112.ip227_design_stress import calculate_design_stress_basis, stress_basis_assessment
        review = calculate_design_stress_basis(**inputs)
        lines = self.clause('IP-2.2.7')['lines']
        material_route = inputs['material_route']
        bolting = material_route in ('bolting', 'enhanced_bolting')
        strength_paragraphs = _piping_reference('b3112.snapshot:3819:30')
        strength_criteria = {name: review.criteria[paragraph] for name, paragraph in strength_paragraphs.items() if paragraph in review.criteria}
        creep_criteria = {}
        if inputs['creep_criteria_apply']:
            paragraphs = ('(a)(5)', '(a)(6)', '(a)(7)') if bolting else ('(b)(4)', '(b)(5)', '(b)(6)')
            names = ('average_creep_stress', 'average_rupture_stress', 'minimum_rupture_stress')
            creep_criteria = {name: review.criteria[paragraph] for name, paragraph in zip(names, paragraphs)}
        proof = self._linked_rule_evidence('calculate_ip_design_stress_basis', calculate_design_stress_basis.__name__, {'review': review, 'creep_criteria': creep_criteria, 'strength_criteria': strength_criteria, 'strengths': review.room_temperature_strengths, 'source_lines': {'IP-2.2.7': lines}}, {'material_route': material_route, 'bolting': bolting}, include_review_values=True)
        return {'result': review, 'source_lines': lines, 'rule_evidence': proof, 'stress_basis_assessment': stress_basis_assessment('calculate_ip_design_stress_basis', inputs, review)}

    def calculate_room_temperature_strength_basis(self, *, specified_minimum_yield, specified_minimum_tensile, r_y, r_t):
        """Return the IP-2.2.7(b)(8) room-temperature strengths and positioned requirement."""
        from b3112.ip227_design_stress import calculate_room_temperature_strength_basis, stress_basis_assessment
        strengths = calculate_room_temperature_strength_basis(specified_minimum_yield=specified_minimum_yield, specified_minimum_tensile=specified_minimum_tensile, r_y=r_y, r_t=r_t)
        lines = self.clause('IP-2.2.7')['lines']
        start = next((i for i, line in enumerate(lines) if line['search_text'].startswith(_piping_reference('b3112.snapshot:3856:55'))))
        end = next((i for i in range(start + 1, len(lines)) if lines[i]['search_text'].startswith('(c) ')))
        source = lines[start:end]
        proof = self._linked_rule_evidence('calculate_room_temperature_strength_basis', calculate_room_temperature_strength_basis.__name__, {'strengths': strengths, 'source_lines': {'IP-2.2.7': source}}, {})
        return {'strengths': strengths, 'source_lines': source, 'rule_evidence': proof, 'stress_basis_assessment': stress_basis_assessment('calculate_room_temperature_strength_basis', dict(specified_minimum_yield=specified_minimum_yield, specified_minimum_tensile=specified_minimum_tensile, r_y=r_y, r_t=r_t), strengths)}

    def deformation_sensitive_stress_options(self, *, table_ix1a_stress=None, table_y1_yield=None):
        """Return both IP-2.2.7(c) alternatives for deformation-sensitive components."""
        from b3112.ip227_design_stress import deformation_sensitive_stress_options
        limits = deformation_sensitive_stress_options(table_ix1a_stress=table_ix1a_stress, table_y1_yield=table_y1_yield)
        lines = self._ip_design_stress_paragraph('(c)')
        proof = self._linked_rule_evidence('deformation_sensitive_stress_options', 'deformation_sensitive_stress_options', {'limits': limits, 'source_lines': {'IP-2.2.7': lines}}, {})
        return {'limits': limits, 'source_lines': lines, 'rule_evidence': proof, 'y1_external_references': self.external_standard_links(clause_id='IP-2.2.7')}

    def derive_unlisted_temperature_strength(self, *, specified_minimum, expected_at_temperature, expected_at_room_temperature):
        """See the public API and extraction documentation."""
        from b3112.ip227_design_stress import derive_unlisted_temperature_strength
        strength = derive_unlisted_temperature_strength(specified_minimum=specified_minimum, expected_at_temperature=expected_at_temperature, expected_at_room_temperature=expected_at_room_temperature)
        lines = self._ip_design_stress_paragraph('(d)')
        proof = self._linked_rule_evidence('derive_unlisted_temperature_strength', 'derive_unlisted_temperature_strength', {'strength': strength, 'source_lines': {'IP-2.2.7': lines}}, {})
        return {'strength': strength, 'source_lines': lines, 'rule_evidence': proof}

    def _ip_design_stress_paragraph(self, paragraph):
        lines = self.clause('IP-2.2.7')['lines']
        start = next((i for i, line in enumerate(lines) if line['search_text'].startswith(paragraph + ' ')))
        end = next((i for i in range(start + 1, len(lines)) if lines[i]['search_text'].startswith(_piping_reference_rc3('rc3:b3112.snapshot:3869:58'))), len(lines))
        return lines[start:end]

    def review_ip_sustained_stress(self, **evidence):
        """Return IP-2.2.10(a)–(c) pressure and sustained stress findings and source."""
        from b3112.ip2210_sustained_stress import review_sustained_stress
        lines = self.clause('IP-2.2.10')['lines']
        end = next((i for i, line in enumerate(lines) if line['search_text'].startswith('(d) ')))
        review = review_sustained_stress(**evidence)
        result = {'review': review, 'source_lines': lines[:end]}
        result['rule_evidence'] = self._linked_rule_evidence('review_ip_sustained_stress', review_sustained_stress.__name__, {'findings': review.findings, 'source_lines': {'IP-2.2.10': lines[:end]}}, evidence)
        return result

    def review_ip_displacement_stress(self, spectrum, **inputs):
        """Return the IP-2.2.10(d) displacement-stress check and positioned source."""
        from b3112.ip2210_sustained_stress import review_displacement_stress
        from b3112.pl267_cyclic_stress import cyclic_calculation_basis
        from b3112.api import release_identity
        spectrum = tuple(spectrum)
        review = review_displacement_stress(spectrum, **inputs)
        lines = self.clause('IP-2.2.10')['lines']
        start = next((i for i, line in enumerate(lines) if line['search_text'].startswith('(d) ')))
        source_lines = lines[start:]
        linked = self._linked_rule_evidence('review_ip_displacement_stress', review_displacement_stress.__name__, {'review': review, 'source_lines': {'IP-2.2.10': source_lines}}, inputs, include_review_values=True)
        return {'review': review, 'cyclic_calculation_basis': cyclic_calculation_basis(review, spectrum, inputs, release_identity(self), route='IP'), 'source_lines': source_lines, 'rule_evidence': linked, 'source_equation_candidates': self.equations(clause_id='IP-2.2.10', include_regions=True)}

    def review_ip_occasional_stress(self, **inputs):
        """Return the IP-2.2.11 occasional-load check and positioned source."""
        from b3112.ip2211_occasional_stress import review_occasional_stress
        review = review_occasional_stress(**inputs)
        lines = self.clause('IP-2.2.11')['lines']
        if inputs['route'] == 'test':
            start = next((i for i, line in enumerate(lines) if line['search_text'].startswith('(b) ')))
            return {'review': review, 'source_lines': lines[start:], 'rule_evidence': []}
        linked = self._linked_rule_evidence('review_ip_occasional_stress', review_occasional_stress.__name__, {'review': review, 'source_lines': {'IP-2.2.11': lines}}, inputs, include_review_values=True)
        return {'review': review, 'source_lines': lines, 'rule_evidence': linked}

    def review_component_wall_allowances(self, **inputs):
        """See the public API and extraction documentation."""
        from b3112.ip22_component_ratings import review_component_wall_allowances
        review = review_component_wall_allowances(**inputs)
        lines = self.clause('IP-2.2.12')['lines']
        proof = self._linked_rule_evidence('review_component_wall_allowances', review_component_wall_allowances.__name__, {'review': review, 'findings': review.findings, 'source_lines': {'IP-2.2.12': lines}}, inputs, include_review_values=True)
        return {'review': review, 'source_lines': lines, 'rule_evidence': proof}

    def review_component_mechanical_strength(self, **evidence):
        """See the public API and extraction documentation."""
        from b3112.ip22_component_ratings import review_component_mechanical_strength
        result = self._ip_joint_rule_evidence('review_component_mechanical_strength', review_component_mechanical_strength, review_component_mechanical_strength(**evidence))
        return {**result, 'source_lines': result['source_lines']['IP-2.2.13']}

    def review_defective_work(self, **evidence):
        """Return repair and reexamination findings with the GR-4.9 source."""
        from b3112.gr43_examination import review_defective_work
        return self._positioned_findings_result('GR-4.9', review_defective_work, evidence)

    def review_examination_responsibility(self, **evidence):
        """Return GR-4.3 examination responsibility and positioned source."""
        from b3112.gr43_examination import review_examination_responsibility
        lines = [line for line in self.clause('GR-4.3')['lines'] if line['clause_label'] == 'GR-4.3']
        return self._positioned_findings_result('GR-4.3', review_examination_responsibility, evidence, source_lines=lines)

    def review_examination_scope(self, **evidence):
        """Return examination extent and acceptance findings with positioned sources."""
        from b3112.gr43_examination import review_examination_scope
        result = {'findings': review_examination_scope(**evidence), 'source_lines': {label: self.clause(label)['lines'] for label in ('GR-4.5', 'GR-4.6')}}
        result['rule_evidence'] = self._linked_rule_evidence('review_examination_scope', review_examination_scope.__name__, result, evidence)
        return result

    def review_examination_quality_control(self, **evidence):
        """Return construction organization findings and the GR-4.3.1/.3 source clauses."""
        from b3112.gr43_examination import review_examination_quality_control
        findings = review_examination_quality_control(**evidence)
        sources = {label: self.clause(label)['lines'] for label in ('GR-4.3.1', 'GR-4.3.3')}
        result = {'findings': findings, 'source_lines': sources}
        result['rule_evidence'] = self._linked_rule_evidence('review_examination_quality_control', review_examination_quality_control.__name__, result, evidence)
        return result

    def review_examination_sequence(self, **evidence):
        """Return examination sequencing findings and the positioned GR-4.3.2 clause."""
        from b3112.gr43_examination import review_examination_sequence
        return self._positioned_findings_result('GR-4.3.2', review_examination_sequence, evidence)

    def review_owner_inspection(self, **evidence):
        """Return owner inspection findings and positioned GR-4.2.1–.2 clauses."""
        from b3112.gr42_inspection import review_owner_inspection
        findings = review_owner_inspection(**evidence)
        sources = {label: self.clause(label)['lines'] for label in ('GR-4.2.1', 'GR-4.2.2')}
        result = {'findings': findings, 'source_lines': sources}
        result['rule_evidence'] = self._linked_rule_evidence('review_owner_inspection', review_owner_inspection.__name__, result, evidence)
        return result

    def review_inspector_qualification(self, **inputs):
        """Return GR-4.2.3 qualification findings and positioned source lines."""
        from b3112.gr42_inspection import review_inspector_qualification
        review = review_inspector_qualification(**inputs)
        lines = self.clause('GR-4.2.3')['lines']
        linked = self._linked_rule_evidence('review_inspector_qualification', review_inspector_qualification.__name__, {'review': review, 'findings': review.findings, 'source_lines': {'GR-4.2.3': lines}}, inputs, include_review_values=True)
        return {'review': review, 'source_lines': lines, 'rule_evidence': linked}

    @joining_review
    def review_fabrication_test(self, test_kind, *, evidence=None):
        """Return GR-3.10 test findings and the positioned paragraph."""
        _joining = current_joining()
        from b3112.gr310_testing import review_fabrication_test
        routes = _joining.source('fabrication_test_routes', test_kind)
        if len(routes) != 1:
            raise ValueError(f'Expected one GR-3.10 route for {test_kind!r}')
        route = routes[0]
        findings = _joining.native('review_fabrication_test', review_fabrication_test, test_kind, evidence=evidence, route=route)
        lines = route['source_lines']
        linked = _joining.source('_linked_rule_evidence', 'review_fabrication_test', review_fabrication_test.__name__, {'findings': findings, 'source_lines': {'GR-3.10': lines}}, {'test_kind': test_kind})
        return {'findings': findings, 'source_lines': lines, 'route_evidence': route, 'rule_evidence': linked}

    def review_brazement_construction(self, **inputs):
        """Return GR-3.8 construction findings and their source lines."""
        from b3112.gr38_brazing import review_brazement_construction
        findings = review_brazement_construction(**inputs)
        lines = [line for line in self.clause('GR-3.8')['lines'] if line['clause_label'] == 'GR-3.8']
        return {'findings': findings, 'source_lines': lines, 'rule_evidence': self._linked_rule_evidence('review_brazement_construction', review_brazement_construction.__name__, {'findings': findings, 'source_lines': {'GR-3.8': lines}}, inputs)}

    def brazed_lap_formula(self):
        """Return the positioned expression and symbol definitions from Fig. GR-3.8-1."""
        formula, = self._records('brazed_lap_formula', figure_id='GR-3.8-1')
        return formula

    def brazed_lap_length(self, **inputs):
        """Return the lap length and the source formula and figure."""
        from fractions import Fraction
        from b3112.gr38_brazing import brazed_lap_length
        formula = self.brazed_lap_formula()
        length = brazed_lap_length(**inputs, joint_integrity_factor=Fraction(formula['joint_integrity_factor']))
        return {'lap_length': length, 'source_lines': formula['source_lines'], 'formula_evidence': formula, 'figure_evidence': self.figure(formula['figure_id'])}

    def review_brazed_joint_geometry(self, **inputs):
        """Return GR-3.8 joint geometry findings, clause lines and the cited figure."""
        from b3112.gr38_brazing import review_brazed_joint_geometry
        findings = review_brazed_joint_geometry(**inputs)
        lines = {clause: self.clause(clause)['lines'] for clause in ('GR-3.8.1', 'GR-3.8.2', 'GR-3.8.5')}
        result = {'findings': findings, 'source_lines': lines, 'figure_evidence': self.figure('GR-3.8-1')}
        result['rule_evidence'] = self._linked_rule_evidence('review_brazed_joint_geometry', review_brazed_joint_geometry.__name__, result, inputs)
        return result

    def review_brazed_joint_preparation(self, *, mechanical_alignment_tools_used=None, **inputs):
        """Return GR-3.8.5 preparation findings with source and joint figure."""
        from b3112.gr38_brazing import review_brazed_joint_preparation
        if mechanical_alignment_tools_used is not None and type(mechanical_alignment_tools_used) is not bool:
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:4086:29'))
        alignment, = self.requirements(candidate_id='ba031fe34f71a604c41ed29a')
        findings = review_brazed_joint_preparation(**inputs)
        lines = self.clause('GR-3.8.5')['lines']
        mechanical_alignment = {'used': mechanical_alignment_tools_used, 'requirement': alignment}
        return {'findings': findings, 'source_lines': lines, 'figure_evidence': self.figure('GR-3.8-1'), 'mechanical_alignment': mechanical_alignment, 'rule_evidence': self._linked_rule_evidence('review_brazed_joint_preparation', review_brazed_joint_preparation.__name__, {'findings': findings, 'mechanical_alignment': mechanical_alignment, 'source_lines': {'GR-3.8.5': lines}}, inputs)}

    def review_brazing_flux(self, **inputs):
        """See the public API and extraction documentation."""
        from b3112.gr38_brazing import review_brazing_flux
        return self._positioned_findings_result('GR-3.8.6', review_brazing_flux, inputs)

    def review_torch_brazing_cycle(self, **inputs):
        """Return torch brazing findings with the positioned GR-3.8.7 source."""
        from b3112.gr38_brazing import review_torch_brazing_cycle
        return self._positioned_findings_result('GR-3.8.7', review_torch_brazing_cycle, inputs)

    def review_brazing_cleaning(self, **inputs):
        """See the public API and extraction documentation."""
        from b3112.gr38_brazing import review_brazing_cleaning
        findings = review_brazing_cleaning(**inputs)
        sources = {label: self.clause(label)['lines'] for label in ('GR-3.8.4', 'GR-3.8.8')}
        result = {'findings': findings, 'source_lines': sources}
        result['rule_evidence'] = self._linked_rule_evidence('review_brazing_cleaning', review_brazing_cleaning.__name__, result, inputs)
        return result

    def review_rebrazement(self, **inputs):
        """Return GR-3.8.3 repair findings and their source lines."""
        from b3112.gr38_brazing import review_rebrazement
        findings = review_rebrazement(**inputs)
        lines = self.clause('GR-3.8.3')['lines']
        return {'findings': findings, 'source_lines': lines, 'rule_evidence': self._linked_rule_evidence('review_rebrazement', review_rebrazement.__name__, {'findings': findings, 'source_lines': {'GR-3.8.3': lines}}, inputs)}

    def review_forming_condition(self, **inputs):
        """Return forming and bend process findings with the positioned source clauses."""
        from b3112.gr39_forming import review_forming_condition
        findings = review_forming_condition(**inputs)
        lines = self.clause('GR-3.9')['lines']
        forming_lines = [line for line in lines if line['clause_label'] == 'GR-3.9']
        bending_lines = [line for line in lines if line['clause_label'] == 'GR-3.9.1']
        start = next((i for i, line in enumerate(bending_lines) if line['search_text'].startswith('(b) ')))
        end = next((i for i in range(start + 1, len(bending_lines)) if bending_lines[i]['search_text'].startswith('(d) ')))
        relevant_bend_lines = bending_lines[start:end]
        linked = self._linked_rule_evidence('review_forming_condition', review_forming_condition.__name__, {'findings': findings, 'source_lines': {'GR-3.9': forming_lines, 'GR-3.9.1': relevant_bend_lines}}, inputs)
        return {'findings': findings, 'rule_evidence': linked, 'source_lines': {'GR-3.9': forming_lines, _piping_reference_rc3('rc3:b3112.snapshot:4155:37'): relevant_bend_lines}}

    def review_bend_flattening(self, **inputs):
        """See the public API and extraction documentation."""
        from b3112.gr39_forming import review_bend_flattening
        review = review_bend_flattening(**inputs)
        lines = self.clause('GR-3.9.1')['lines']
        start = next((i for i, line in enumerate(lines) if line['search_text'].startswith('(a) Flattening.')))
        end = next((i for i in range(start + 1, len(lines)) if lines[i]['search_text'].startswith('(b) ')))
        lines = lines[start:end]
        linked = self._linked_rule_evidence('review_bend_flattening', review_bend_flattening.__name__, {'review': review, 'findings': review.findings, 'source_lines': {'GR-3.9.1': lines}}, inputs, include_review_values=True)
        return {'review': review, 'source_lines': lines, 'rule_evidence': linked}

    def forming_heat_treatment(self, **inputs):
        """See the public API and extraction documentation."""
        from b3112.gr39_forming import forming_heat_treatment
        basis = forming_heat_treatment(**inputs)
        lines = self.clause('GR-3.9.1')['lines']
        start = next((i for i, line in enumerate(lines) if line['search_text'].startswith(_piping_reference_rc3('rc3:b3112.snapshot:4180:89'))))
        split = next((i for i in range(start + 1, len(lines)) if lines[i]['search_text'].startswith(_piping_reference_rc3('rc3:b3112.snapshot:4181:99'))))
        lines = lines[start:split] if inputs['process'] == 'hot' else lines[split:]
        linked = self._linked_rule_evidence('forming_heat_treatment', forming_heat_treatment.__name__, {'review': basis, 'source_lines': {'GR-3.9.1': lines}}, inputs, include_review_values=True)
        return {'basis': basis, 'source_lines': lines, 'rule_evidence': linked, 'treatment_source_lines': self.clause('GR-3.9.2')['lines']}

    def review_heat_treatment_service_basis(self, **evidence):
        """Return GR-3.6 service guidance and its forming and Appendix A context."""
        from b3112.gr36_pwht import review_heat_treatment_service_basis
        result = {'findings': review_heat_treatment_service_basis(**evidence), 'source_lines': {'GR-3.6': [line for line in self.clause('GR-3.6')['lines'] if line['clause_label'] == 'GR-3.6'], 'GR-3.9': self.clause('GR-3.9')['lines']}, 'appendix_reference': 'A'}
        result['rule_evidence'] = self._linked_rule_evidence('review_heat_treatment_service_basis', review_heat_treatment_service_basis.__name__, result, evidence)
        return result

    def review_forming_post_heat_treatment(self, basis, *, performed_in_accordance_with_gr36=None, gr36_findings=()):
        """Return the GR-3.9.2 finding and the positioned source clause."""
        from b3112.gr39_forming import review_forming_post_heat_treatment
        gr36_findings = tuple(gr36_findings)
        finding = review_forming_post_heat_treatment(basis, performed_in_accordance_with_gr36=performed_in_accordance_with_gr36, gr36_findings=gr36_findings)
        lines = self.clause('GR-3.9.2')['lines']
        return {'finding': finding, 'source_lines': lines, 'gr36_findings': gr36_findings, 'rule_evidence': self._linked_rule_evidence('review_forming_post_heat_treatment', review_forming_post_heat_treatment.__name__, {'findings': (finding,), 'source_lines': {'GR-3.9.2': lines}}, {})}

    def review_heat_treatment_departure(self, *, route, **evidence):
        """Return the GR-3.7 departure basis, route findings, and positioned sources."""
        from b3112.gr36_pwht import review_heat_treatment_departure
        findings = review_heat_treatment_departure(route=route, **evidence)
        sources = {label: [line for line in self.clause(label)['lines'] if line['clause_label'] == label] for label in dict.fromkeys((finding.clause for finding in findings))}
        child_clause, child_wrapper = ('GR-3.7.1', 'review_less_stringent_heat_treatment') if route == 'less_stringent' else ('GR-3.7.1', 'review_more_stringent_heat_treatment') if route == 'more_stringent' else ('GR-3.7.2', 'review_alternative_heat_treatment')
        linked = self._linked_rule_evidence('review_heat_treatment_departure', review_heat_treatment_departure.__name__, {'findings': findings, 'source_lines': {'GR-3.7': sources['GR-3.7']}}, {**evidence, 'route': route})
        linked.extend(self._linked_rule_evidence(child_wrapper, child_wrapper, {'findings': findings, 'source_lines': {child_clause: sources[child_clause]}}, evidence))
        return {'findings': findings, 'source_lines': sources, 'rule_evidence': linked}

    def review_alternative_heat_treatment(self, **inputs):
        """Return GR-3.7.2 substitution findings and the positioned clause."""
        from b3112.gr36_pwht import review_alternative_heat_treatment
        return self._positioned_findings_result('GR-3.7.2', review_alternative_heat_treatment, inputs)

    def review_less_stringent_heat_treatment(self, **inputs):
        """Return GR-3.7.1 exception findings and the positioned clause."""
        from b3112.gr36_pwht import review_less_stringent_heat_treatment
        return self._positioned_findings_result('GR-3.7.1', review_less_stringent_heat_treatment, inputs)

    def _positioned_findings_result(self, clause, handler, inputs, *, source_lines=None):
        _joining = current_joining()
        findings = handler(**inputs) if _joining is None else _joining.native(_joining.primary_handler_name, handler, **inputs)
        lines = (self.clause(clause) if _joining is None else _joining.source('clause', clause))['lines'] if source_lines is None else source_lines
        result = {'findings': findings, 'source_lines': {clause: lines}}
        linked = self._linked_rule_evidence(handler.__name__, handler.__name__, result, inputs) if _joining is None else _joining.source('_linked_rule_evidence', _joining.primary_handler_name, _joining.primary_handler_name, result, inputs)
        return {**result, 'source_lines': lines, 'rule_evidence': linked}

    def review_postweld_heat_treatment_rates(self, **inputs):
        """See the public API and extraction documentation."""
        from b3112.gr36_pwht import review_pwht_rates
        review = review_pwht_rates(**inputs)
        lines = self.clause('GR-3.6.5')['lines']
        return {'review': review, 'source_lines': lines, 'rule_evidence': self._linked_rule_evidence('review_postweld_heat_treatment_rates', review_pwht_rates.__name__, {'review': review, 'findings': (*review.findings, review.cooling_cycle_finding), 'source_lines': {'GR-3.6.5': lines}}, inputs, include_review_values=True, review_clause='GR-3.6.5')}

    def review_postweld_heat_treatment_heating_method(self, **inputs):
        """Return heating-method findings and positioned GR-3.6.4 source lines."""
        from b3112.gr36_pwht import review_pwht_heating_method
        findings = review_pwht_heating_method(**inputs)
        lines = self.clause('GR-3.6.4')['lines']
        return {'findings': findings, 'source_lines': lines, 'rule_evidence': self._linked_rule_evidence('review_postweld_heat_treatment_heating_method', review_pwht_heating_method.__name__, {'findings': findings, 'source_lines': {'GR-3.6.4': lines}}, inputs)}

    def review_local_postweld_heat_treatment_band(self, **inputs):
        """Return local heating geometry findings and the GR-3.6.4(b) source."""
        from b3112.gr36_pwht import evaluate_local_pwht_band
        result = evaluate_local_pwht_band(**inputs)
        lines = self.clause('GR-3.6.4')['lines']
        start = next((i for i, line in enumerate(lines) if line['search_text'].startswith(_piping_reference_rc3('rc3:b3112.snapshot:4309:89'))))
        return {**result, 'source_lines': lines[start:], 'rule_evidence': self._linked_rule_evidence('review_local_postweld_heat_treatment_band', 'review_local_pwht_band', {**result, 'source_lines': {'GR-3.6.4': lines[start:]}}, inputs)}

    def review_postweld_heat_treatment_work_practice(self, **inputs):
        """Review GR-3.6.6–.8 and return the positioned requirements."""
        from b3112.gr36_pwht import evaluate_pwht_work_practice
        result = evaluate_pwht_work_practice(**inputs)
        sources = {clause: self.clause(clause)['lines'] for clause in dict.fromkeys((f.clause for f in result['findings']))}
        result['source_lines'] = {**sources, 'GR-3.6.4': self.clause('GR-3.6.4')['lines']}
        result['rule_evidence'] = self._linked_rule_evidence('review_postweld_heat_treatment_work_practice', 'review_pwht_work_practice', result, inputs)
        return result

    def select_preheat_temperature(self, *, material_group, thickness, tensile_strength, unit_system):
        """Return the GR-3.5-1 table minimum and all matching source rows."""
        from b3112.gr35_preheat import select_preheat
        return select_preheat(self, material_group=material_group, thickness=thickness, tensile_strength=tensile_strength, unit_system=unit_system)

    def review_preheat_temperatures(self, *, basis_inputs, temperature_evidence, preheat_binding=None):
        """Select the preheat table basis and review recorded weld temperatures."""
        from b3112.gr35_preheat import evaluate_preheat_temperatures
        if 'preheat_binding' in temperature_evidence:
            raise ValueError('Use the explicit top-level preheat_binding')
        if preheat_binding is not None:
            from .preheat_binding import request_binding
            from .api import release_identity
            if self.verified_catalog_sha256 is None:
                raise ValueError('Bound preheat evidence requires a verified Snapshot')
            request_binding('review_preheat_temperatures', dict(basis_inputs=basis_inputs, preheat_binding=preheat_binding), project_id=None, source_release=release_identity(self), resolved=True)
        basis = self.select_preheat_temperature(**basis_inputs)
        result = evaluate_preheat_temperatures(basis, **temperature_evidence, preheat_binding=preheat_binding)
        return {'basis': basis, **result, 'rule_evidence': self._linked_rule_evidence('review_preheat_temperatures', 'review_preheat_temperatures', {**result, 'source_lines': {'GR-3.5': self.clause('GR-3.5')['lines']}}, temperature_evidence)}

    def review_preheat_temperature_verification(self, **evidence):
        """Review GR-3.5(c) and return the positioned requirements."""
        from b3112.gr35_preheat import review_temperature_verification
        findings = review_temperature_verification(**evidence)
        lines = [line for line in self.clause('GR-3.5')['lines'] if line['clause_label'] == 'GR-3.5']
        start = next((i for i, line in enumerate(lines) if line['search_text'].startswith('(c) ')))
        end = next((i for i in range(start + 1, len(lines)) if lines[i]['search_text'].startswith('(d) ')))
        positioned = {'findings': findings, 'source_lines': {'GR-3.5': lines[start:end]}}
        return {'findings': findings, 'source_lines': lines[start:end], 'rule_evidence': self._linked_rule_evidence('review_preheat_temperature_verification', review_temperature_verification.__name__, positioned, evidence)}

    def review_preheat_materials(self, *, first, second, **evidence):
        """See the public API and extraction documentation."""
        from b3112.gr35_preheat import review_preheat_materials
        findings = review_preheat_materials(first, second, **evidence)
        lines = [line for line in self.clause('GR-3.5')['lines'] if line['clause_label'] == 'GR-3.5']
        source_lines = {}
        for clause, opening, closing in _piping_reference('b3112.snapshot:4412:40'):
            if any((finding.clause == clause for finding in findings)):
                start = next((i for i, line in enumerate(lines) if line['search_text'].startswith(opening)))
                end = next((i for i in range(start + 1, len(lines)) if lines[i]['search_text'].startswith(closing)))
                source_lines[clause] = lines[start:end]
        return {'findings': findings, 'source_lines': source_lines, 'rule_evidence': self._linked_rule_evidence('review_preheat_materials', review_preheat_materials.__name__, {'findings': findings, 'source_lines': {'GR-3.5': lines}}, evidence)}

    def review_preheat_work_practice(self, **evidence):
        """Return preheat zone and restart findings with the GR-3.5 source lines."""
        from b3112.gr35_preheat import evaluate_preheat_work_practice
        if evidence.get('preheat_binding') is not None:
            from .preheat_binding import request_binding
            from .api import release_identity
            if self.verified_catalog_sha256 is None:
                raise ValueError('Bound preheat evidence requires a verified Snapshot')
            request_binding('review_preheat_work_practice', evidence, project_id=None, source_release=release_identity(self), resolved=True)
        result = evaluate_preheat_work_practice(**evidence)
        lines = [line for line in self.clause('GR-3.5')['lines'] if line['clause_label'] == 'GR-3.5']
        zone_start = next((i for i, line in enumerate(lines) if line['search_text'].startswith('(d) ')))
        zone_end = next((i for i in range(zone_start + 1, len(lines)) if lines[i]['search_text'].startswith('(e) ')))
        restart_start = next((i for i, line in enumerate(lines) if line['search_text'].startswith('(2) Interrupted Welding.')))
        return {**result, 'rule_evidence': self._linked_rule_evidence('review_preheat_work_practice', 'review_preheat_work_practice', {**result, 'source_lines': {'GR-3.5': lines}}, evidence), 'source_lines': {'GR-3.5(d)': lines[zone_start:zone_end], 'GR-3.5(f)(2)': lines[restart_start:]}}

    def qualification_hardness_limits(self, group=None):
        """Return IP-9.6.3-1 limits and their source words by material group."""
        filters = {} if group is None else {'group': group.upper()}
        return list(self._records('ip96_hardness_limits', **filters))

    def review_qualification_hardness(self, survey):
        """See the public API and extraction documentation."""
        from b3112.ip96_hardness import review_qualification_hardness
        return review_qualification_hardness(survey, limits=self)

    def review_ip_qualification_hardness_requirement(self, group, *, testing_conducted=None):
        """Return the IP-9.6.3 testing requirement and applicable table rows."""
        from b3112.ip96_hardness import review_hardness_testing_requirement
        finding, rows = review_hardness_testing_requirement(group, limits=self, testing_conducted=testing_conducted)
        return {**self._ip_joint_findings((finding,)), 'table_evidence': rows}

    def review_ip_construction_qualification_hardness(self, survey):
        """Return hardness findings, their source lines, and the selected table basis."""
        review = self.review_qualification_hardness(survey)
        return {'review': review, **self._ip_joint_findings(review.findings)}

    def plan_examination_extent(self, joint, *, above_class150, ventilated=None, hardness_criteria_apply=None, branch_rt_ut_accessible=None):
        """Plan IP-10.4.2 examinations and return the applicable table evidence."""
        from b3112.ip1042_extent import Joint, plan_examination, printed_joint, validate_table_cell
        joint = coerce_enum(Joint, joint, field='joint')
        plan = plan_examination(joint, above_class150=above_class150, ventilated=ventilated, hardness_criteria_apply=hardness_criteria_apply, branch_rt_ut_accessible=branch_rt_ut_accessible)
        cell = None
        if plan.column is not None:
            cell, = self.examination_extent_matrix(joint=printed_joint(joint).value, column=plan.column)
        validate_table_cell(cell, joint, plan.column)
        return {**asdict(plan), 'joint': joint.value, 'table_evidence': cell}

    def plan_ip_examination_with_design_extent(self, joint, *, design_extent=None, **table_inputs):
        """See the public API and extraction documentation."""
        from b3112.ip1042_extent import validate_design_extents
        plan = self.plan_examination_extent(joint, **table_inputs)
        additional = validate_design_extents(design_extent)
        if design_extent is None:
            plan['pending'] += ('design_extent',)
            if plan['status'] == 'planned':
                plan['status'] = 'needs_evidence'
        sources = {'IP-10.4.2': self.clause('IP-10.4.2')['lines']}
        if plan['joint'] == 'cjp_branch':
            candidates = self.requirements(candidate_id='d2a4f4af39d5878b67dc5308')
            if candidates:
                sources['IP-10.4.4'] = candidates[0]['sources']
        return {'plan': {**plan, 'design_extent': tuple((asdict(extent) for extent in additional))}, 'source_lines': sources['IP-10.4.2'], 'source_by_clause': sources}

    def pl375_bend_limits(self):
        return list(self._records('pl375_bend_limits', table_label='PL-3.7.5-1'))

    def review_pipeline_cold_bend(self, **inputs):
        """See the public API and extraction documentation."""
        from b3112.pl375_bends import review_cold_bend
        return review_cold_bend(self, **inputs)

    def pl232_reinforcement_rules(self, *, hoop_band=None, diameter_band=None):
        """See the public API and extraction documentation."""
        filters = {key: value for key, value in {'hoop_band': hoop_band, 'diameter_band': diameter_band}.items() if value is not None}
        return list(self._records('pl232_reinforcement_rules', table_label='PL-2.3.2-1', **filters))

    def select_pipeline_branch_rules(self, *, design_hoop_stress, header_smys, nominal_branch_diameter, nominal_header_diameter, opening_diameter=None, opening_diameter_unit='mm', integrally_reinforced_forged_outlet_conforms_to_mss_sp97=None):
        """Select PL-2.3.2 requirements and attach the selected source cell."""
        from b3112.pl232_rules import select_branch_rules
        selection = select_branch_rules(self, design_hoop_stress=design_hoop_stress, header_smys=header_smys, nominal_branch_diameter=nominal_branch_diameter, nominal_header_diameter=nominal_header_diameter, opening_diameter=opening_diameter, opening_diameter_unit=opening_diameter_unit, integrally_reinforced_forged_outlet_conforms_to_mss_sp97=integrally_reinforced_forged_outlet_conforms_to_mss_sp97)
        cell, = self.pl232_reinforcement_rules(hoop_band=selection.hoop_band, diameter_band=selection.diameter_band)
        return {**asdict(selection), 'table_evidence': cell}

    def pl25_steel_properties(self, table_label):
        """Return source temperature and property rows for a Part PL steel table."""
        return list(self._records('pl25_steel_properties', table_label=table_label))

    def pipeline_thermal_expansion(self, temperature_f):
        """Return PL-2.5.2-1 total expansion and the source rows used."""
        from b3112.pl25_thermal import thermal_expansion
        return thermal_expansion(self, temperature_f)

    def pipeline_thermal_displacement(self, *, length_ft, start_f, end_f, external_reference=None, external_expansion_in_per_100ft=None):
        """See the public API and extraction documentation."""
        from b3112.pl25_thermal import thermal_displacement_basis
        return thermal_displacement_basis(self, length_ft=length_ft, start_f=start_f, end_f=end_f, external_reference=external_reference, external_expansion_in_per_100ft=external_expansion_in_per_100ft)

    def pipeline_elastic_modulus(self, temperature_f):
        """Return PL-2.5.5-1 elastic modulus and the source rows used."""
        from b3112.pl25_thermal import elastic_modulus
        return elastic_modulus(self, temperature_f)

    def pl361_location_changes(self, option=None):
        """See the public API and extraction documentation."""
        filters = {} if option is None else {'option': option}
        return list(self._records('pl361_location_changes', **filters))

    def calculate_location_change_limit(self, **inputs):
        """Return the PL-3.6.1-1 limit and the selected row with source notes."""
        from b3112.pl361_location_changes import calculate_location_change_limit
        return calculate_location_change_limit(self, **inputs)

    def pl371_design_factors(self, table_label):
        """See the public API and extraction documentation."""
        return list(self._records('pl371_design_factors', table_label=table_label))

    def pl371_chemistry(self):
        """See the public API and extraction documentation."""
        return list(self._records('pl371_chemistry', table_label='PL-3.7.1-4'))

    def pipeline_chemistry_group_basis(self, chemistry):
        """Return the matching composition row or None if the table has no match."""
        from b3112.pl371_option_b import chemistry_group_basis
        return chemistry_group_basis(self, chemistry)

    def pl371_facility_factors(self, table_label):
        """See the public API and extraction documentation."""
        return list(self._records('pl371_facility_factors', table_label=table_label))

    def pipeline_facility_design_basis(self, *, option, facility, location_class, facility_binding=None):
        """Return the selected facility design factor and its source evidence."""
        from b3112.pl371_pressure import facility_design_basis
        if facility_binding is not None:
            from .facility_binding import bound_facility_design
            return bound_facility_design(self, binding=facility_binding, option=option, facility=facility, location_class=location_class)
        return facility_design_basis(self, option=option, facility=facility, location_class=location_class)

    def pipeline_temperature_derating_basis(self, temperature_f=None, *, temperature_c=None):
        """Return the temperature factor and the exact rows used from PL-3.7.1-3."""
        from b3112.pl371_pressure import temperature_derating_basis
        return temperature_derating_basis(self, temperature_f, temperature_c=temperature_c)

    def evaluate_pl_pipeline_factor(self, operation, /, **inputs):
        """Resolve a PL-3.7.1 factor with its table row and governing clause."""
        from b3112 import pl371_pressure as pressure
        handlers = {'basic_design': (pressure.basic_design_basis, 'F'), 'facility_design': (pressure.facility_design_basis, 'F'), 'longitudinal_joint': (pressure.pipeline_joint_factor, 'E'), 'temperature_derating': (pressure.temperature_derating_basis, 'T')}
        if operation not in handlers:
            raise ValueError('Unknown PL pipeline factor operation')
        handler, symbol = handlers[operation]
        if operation == 'facility_design' and 'facility_binding' in inputs:
            basis = self.pipeline_facility_design_basis(**inputs)
        else:
            basis = handler(self, **inputs)
        rules = self.pipeline_factor_references(symbol=symbol, option=inputs.get('option'))
        if operation == 'basic_design':
            control_rule, = self._records('pl_fracture_control_rules')
            rules.append(control_rule)
        return {'review': basis, 'rule_evidence': rules}

    def material_index(self, part=None, *, organization=None, specification=None, grade=None, material_class=None, include_notes=False):
        """Return printed GR-2.1.1 material index entries and source rows."""
        filters = {key: value for key, value in {'part': part, 'organization': organization, 'specification': specification, 'grade': grade, 'material_class': material_class}.items() if value is not None}
        rows = list(self._records('gr_material_index', **filters))
        if include_notes and rows:
            notes = list(self._records('gr_material_index_notes'))
            for row in rows:
                row['notes'] = [note for note in notes if note['part'] == row['part'] and (note['kind'] == 'general' or note['note_label'] in row['numbered_note_labels'])]
        return rows

    def pipeline_yield_strengths(self, *, organization=None, specification=None, grade=None, material_class=None, include_notes=False):
        """See the public API and extraction documentation."""
        filters = {key: value for key, value in {'organization': organization, 'specification': specification, 'grade': grade, 'material_class': material_class}.items() if value is not None}
        rows = list(self._records('ix_pipeline_yield_strengths', **filters))
        if include_notes and rows:
            notes = {note['note_label']: note for note in self._records('ix_pipeline_yield_notes')}
            for row in rows:
                row['notes'] = [notes[label] for label in ('general', *row['note_labels'])]
        return rows

    def pipeline_joint_factors(self, *, organization=None, specification=None, include_rule_evidence=False):
        """See the public API and extraction documentation."""
        filters = {key: value for key, value in {'organization': organization, 'specification': specification}.items() if value is not None}
        rows = list(self._records('ix_pipeline_joint_factors', **filters))
        if include_rule_evidence and rows:
            reference, = self.pipeline_factor_references(symbol='E')
            for row in rows:
                row['rule_evidence'] = reference
        return rows

    def appendix_ix_performance_tables(self, *, part=None):
        """Return the IX-4 table directory with structured factors and source lines."""
        if part not in (None, 'IP', 'PL'):
            raise ValueError('part must be IP, PL, or None')
        uses = (('IX-5A', 'PL'), ('IX-5B', 'IP'), ('IX-5C', 'IP'))
        lines = self.supplement('IX')['lines']
        return {'tables': [{'part': table_part, **self.material_performance_table(label)} for label, table_part in uses if part is None or part == table_part], 'source_lines': [line for line in lines if line['clause_label'] == 'IX-4' and line['pdf_page'] == _piping_reference_rc3('rc3:b3112.snapshot:4656:97')]}

    def material_performance_table(self, table_label):
        """Return one Appendix IX-5 performance factor table with source coordinates."""
        row = next(self._records('ix5_factors', table_label=table_label), None)
        if row is None:
            raise KeyError(table_label)
        return row

    def material_performance_fallbacks(self, table_label, *, part):
        """Return the note-specific fallback references for one IX-5 table."""
        if part not in {'IP', 'PL'}:
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:4670:29'))
        table = self.material_performance_table(table_label)
        guidance = table['application_guidance']
        return {reason: {'table_label': target, 'source_table': table_label, 'pdf_page': table['pdf_page'], 'note_label': note, 'source_lines': table['general_notes_raw'][note]} for reason, target, note in (('outside_temperature_range', guidance['outside_temperature_range_tables'][part], guidance['temperature_note']), ('uncovered_material', guidance['uncovered_material_table'], guidance['uncovered_material_note']))}

    def review_material_performance_applicability(self, table_label, *, part, design_temperature, embrittlement_range=None, material_covered=None):
        """See the public API and extraction documentation."""
        from b3112.pl25_thermal import _exact
        allowed = {'IP': {'IX-5B', 'IX-5C'}, 'PL': {'IX-5A'}}
        if part not in allowed or table_label not in allowed[part]:
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:4695:29'))
        if material_covered is not None and type(material_covered) is not bool:
            raise ValueError('material_covered must be bool or None')
        temperature = _exact(design_temperature)
        within_range = None
        if embrittlement_range is not None:
            low, high = map(_exact, embrittlement_range)
            if low > high:
                raise ValueError('Embrittlement temperature bounds must be ordered')
            within_range = low <= temperature <= high
        references = self.material_performance_fallbacks(table_label, part=part)
        reasons = []
        if within_range is False:
            reasons.append('outside_temperature_range')
        if material_covered is False:
            reasons.append('uncovered_material')
        fallbacks = tuple((references[reason] for reason in reasons))
        missing = tuple((name for name, value in (('embrittlement_range', within_range), ('material_covered', material_covered)) if value is None))
        status = 'fallback_review_required' if fallbacks else 'evidence_required' if missing else 'table_conditions_met'
        return {'status': status, 'table_label': table_label, 'missing_evidence': missing, 'within_embrittlement_range': within_range, 'fallbacks': fallbacks}

    def review_material_performance(self, table_label, *, part, design_temperature, embrittlement_range=None, material_covered=None, tensile_ksi=None, yield_ksi=None, design_pressure_psig=None, performance_binding=None, temperature_unit=None):
        """Review applicability and return a factor basis when its inputs are established."""
        from b3112.pl371_pressure import PerformanceTableRangeError, pipeline_performance_basis, piping_performance_basis
        provider = self
        if performance_binding is not None:
            from b3112.performance_binding import bind_inputs, ValidatedPerformanceSource
            bound = bind_inputs(performance_binding, table_label, part=part, design_temperature=design_temperature, temperature_unit=temperature_unit, embrittlement_range=embrittlement_range, material_covered=material_covered, tensile_ksi=tensile_ksi, yield_ksi=yield_ksi, design_pressure_psig=design_pressure_psig)
            embrittlement_range = bound['embrittlement_range']
            material_covered = bound['material_covered']
            tensile_ksi = bound['tensile_ksi']
            yield_ksi = bound['yield_ksi']
            design_pressure_psig = bound['design_pressure_psig']
            provider = ValidatedPerformanceSource(self, performance_binding)
        elif temperature_unit is not None:
            raise ValueError('Explicit performance temperature_unit requires a material binding')
        result = self.review_material_performance_applicability(table_label, part=part, design_temperature=design_temperature, embrittlement_range=embrittlement_range, material_covered=material_covered)
        result['basis'] = None
        if performance_binding is not None:
            result['performance_binding'] = performance_binding
            result['performance_source'] = provider.metadata
            result['pending'] = performance_binding.pending
        interpolation_ids = _piping_reference('b3112.snapshot:4789:28')
        result['pressure_interpolation_requirements'] = self.requirements(table_label=table_label, candidate_id=interpolation_ids[table_label])
        if result['status'] != 'table_conditions_met':
            return result
        inputs = {'tensile_ksi': tensile_ksi, 'yield_ksi': yield_ksi, 'design_pressure_psig': design_pressure_psig}
        missing = tuple((name for name, value in inputs.items() if value is None))
        if missing:
            result.update(status='evidence_required', missing_evidence=missing)
            return result
        try:
            if part == 'PL':
                result['basis'] = pipeline_performance_basis(provider, **inputs)
            else:
                family = 'carbon_steel' if table_label == 'IX-5B' else 'low_or_intermediate_alloy_steel'
                result['basis'] = piping_performance_basis(provider, material_family=family, **inputs)
        except PerformanceTableRangeError as error:
            result['status'] = error.reason
            from .errors import envelope
            result['lookup_error'] = envelope(error, 'calculation', state={'table_label': table_label, 'wrapper': 'review_material_performance'})
        basis = result['basis']
        if basis is not None and basis.interpolation_fraction is not None:
            entry_point = 'pipeline_performance_basis' if part == 'PL' else 'piping_performance_basis'
            proof = self._linked_rule_evidence('review_material_performance', entry_point, {'limits': {'interpolation_fraction': basis.interpolation_fraction, 'factor': basis.value}, 'source_lines': {'IX-4': []}}, {}, candidate_ids={interpolation_ids[table_label]})
            result['pressure_interpolation_evidence'] = {'fraction': basis.interpolation_fraction, 'factor': basis.value, 'source_points': basis.source_points, 'requirements': result['pressure_interpolation_requirements'], 'rule_evidence': proof}
        return result

    def review_pipeline_performance_factor(self, option, *, table_inputs=None, qualification_inputs=None, include_qualification_rules=False, pipe_toughness_inputs=None):
        """See the public API and extraction documentation."""
        from fractions import Fraction
        from b3112.pl371_option_b import review_option_b_qualification
        if option not in {'A', 'B'}:
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:4803:29'))
        if option == 'A' and (qualification_inputs is not None or pipe_toughness_inputs is not None) or (option == 'B' and table_inputs is not None):
            raise ValueError('Supply inputs for the selected option')
        rule, = self.pipeline_factor_references(symbol='Hf', option=option)
        result = {'option': option, 'rule_evidence': rule, 'factor': None}
        if option == 'A':
            if table_inputs is None:
                return {**result, 'status': 'table_evidence_required'}
            review = self.review_material_performance(rule['table_label'], part='PL', **table_inputs)
            basis = review['basis']
            return {**result, 'status': review['status'], 'review': review, 'factor': basis.value if basis else None}
        if qualification_inputs is None:
            return {**result, 'status': 'qualification_evidence_required'}
        if pipe_toughness_inputs is not None:
            if {'brittle_fracture_control_met', 'ductile_fracture_arrest_met'} & qualification_inputs.keys():
                raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:4821:33'))
            toughness_result = self.review_pl_pipe_toughness(option='B', **pipe_toughness_inputs)
            toughness = toughness_result['review']
            result['pipe_toughness_review'] = toughness
            if include_qualification_rules:
                result['pipe_toughness_rule_evidence'] = toughness_result['rule_evidence']
                result['fracture_control_rule_evidence'] = toughness_result['fracture_control_rule_evidence']
            summaries = {}
            for field, clause in _piping_reference('b3112.snapshot:4870:33'):
                statuses = {finding.status for finding in toughness.findings if finding.clause in {clause, 'PL-3.7.1(b)'}}
                if 'not_met' in statuses:
                    summaries[field] = False
                elif statuses == {'met'} or toughness.pipe_test_disposition == 'small_pipe_test_exception':
                    summaries[field] = True
                else:
                    summaries[field] = None
            qualification_inputs = {**qualification_inputs, **summaries}
        review = review_option_b_qualification(**qualification_inputs)
        if include_qualification_rules:
            clauses = {finding.clause for finding in review.findings}
            result['qualification_rules'] = [rule for rule in self.option_b_qualification_rules() if rule['clause_id'] in clauses]
            references = {item['reference_clause'] for item in result['qualification_rules'] if 'reference_clause' in item}
            if references:
                by_clause = {item['clause_id']: item for item in self.pipe_toughness_rules()}
                for item in result['qualification_rules']:
                    if 'reference_clause' in item:
                        item['referenced_rule_evidence'] = by_clause[item['reference_clause']]
        statuses = {finding.status for finding in review.findings}
        if 'not_met' in statuses:
            status = 'qualification_conditions_not_met'
        elif statuses != {'met'}:
            status = 'qualification_evidence_required'
        else:
            status = 'qualification_checks_met'
            result['factor'] = Fraction(rule['fixed_factor'])
        return {**result, 'status': status, 'review': review}

    def option_b_fracture_strength_rules(self):
        """Return Option B paragraphs (d) through (h) and their printed criteria."""
        return list(self._records('pl_option_b_fracture_strength_rules'))

    def review_pl_option_b_qualification(self, **inputs):
        """See the public API and extraction documentation."""
        from b3112.pl371_option_b import review_option_b_qualification
        review = review_option_b_qualification(**inputs)
        return {'review': review, 'findings': review.findings, 'heat_sampling_findings': tuple((finding for finding in review.findings if finding.field == 'at_least_three_heats_tested' or finding.field.endswith((_piping_reference_rc3('rc3:b3112.snapshot:4878:43'), '.three_specimens')))), 'wps_and_orientation_findings': tuple((finding for finding in review.findings if finding.field.endswith(('.wps_and_retest', '.orientation')))), 'rule_evidence': self.option_b_qualification_rules()}

    def pl_option_b_prescribed_crack_geometry(self, wall_thickness):
        """See the public API and extraction documentation."""
        from b3112.pl371_option_b import prescribed_crack_geometry
        review = prescribed_crack_geometry(wall_thickness)
        rule, = self._records('pl_option_b_qualification_rules', clause_id='PL-3.7.1(b)(2)(-a)(-4)')
        return {'review': review, 'rule_evidence': rule}

    def option_b_qualification_rules(self):
        """Return all Option B qualification paragraphs with source text."""
        return list(self._records('pl_option_b_qualification_rules')) + self.option_b_fracture_strength_rules()

    def review_option_b_qualification_transfer(self, **transfer_inputs):
        """Review reuse of existing Option B qualification values for another pipe."""
        from b3112.pl371_option_b import review_qualification_transfer
        findings = review_qualification_transfer(self, **transfer_inputs)
        rule, = self._records('pl_option_b_qualification_rules', clause_id=findings[0].clause)
        statuses = {finding.status for finding in findings}
        if 'not_met' in statuses:
            status = 'transfer_conditions_not_met'
        elif 'needs_evidence' in statuses:
            status = 'transfer_evidence_required'
        else:
            status = 'transfer_checks_met'
        result = {'status': status, 'findings': findings, 'rule_evidence': rule}
        if all((transfer_inputs.get(key) is not None for key in ('qualified_chemistry', 'candidate_chemistry'))):
            result['chemistry_table_evidence'] = self.pl371_chemistry()
            result['chemistry_group_evidence'] = {role: self.pipeline_chemistry_group_basis(transfer_inputs[f'{role}_chemistry']) for role in ('qualified', 'candidate')}
        return result

    def fracture_strength_limits(self, *, option=None):
        """See the public API and extraction documentation."""
        filters = {} if option is None else {'option': option}
        return list(self._records('pl_fracture_strength_limits', **filters))

    def review_pl_fracture_strength(self, *, option, **inputs):
        """See the public API and extraction documentation."""
        from b3112.pl371_fracture import review_fracture_strength_limits
        return {'findings': review_fracture_strength_limits(option=option, **inputs), 'rule_evidence': self.fracture_strength_limits(option=option)}

    def option_a_weld_charpy_rule(self):
        """See the public API and extraction documentation."""
        rule, = self._records('pl_option_a_weld_charpy_rule')
        return rule

    def review_option_a_weld_charpy(self, *, pipe_od_in, lowest_service_metal_temperature_f, weld_metal=None, heat_affected_zone=None):
        """Review one WPS qualification and return its source criteria."""
        from b3112.pl371_fracture import review_option_a_weld_charpy
        findings = review_option_a_weld_charpy(pipe_od_in=pipe_od_in, lowest_service_metal_temperature_f=lowest_service_metal_temperature_f, weld_metal=weld_metal, heat_affected_zone=heat_affected_zone)
        rule = self.option_a_weld_charpy_rule()
        temperature_rule, = self.pipe_toughness_rules(rule['temperature_reference'])
        return {'findings': findings, 'specimen_count_and_temperature_findings': tuple((finding for finding in findings if finding.field.endswith(('.three_specimens', '.temperature')))), 'specimen_energy_findings': tuple((finding for finding in findings if finding.field.endswith('.energy'))), 'rule_evidence': rule, 'temperature_rule_evidence': temperature_rule}

    def review_option_a_fracture(self, *, pipe_od_in, nominal_wall_in, design_hoop_stress_ksi, smys_ksi, lowest_service_metal_temperature_f, gas_pressure_test, lowest_gas_test_metal_temperature_f=None, heats=(), all_required_heats_represented=None, pipe_maximum_uts_ksi=None, weld_metal_maximum_uts_ksi=None, weld_metal=None, heat_affected_zone=None):
        """See the public API and extraction documentation."""
        from b3112.pl371_fracture import review_fracture_strength_limits, review_pipe_toughness
        pipe = review_pipe_toughness(option='A', pipe_od_in=pipe_od_in, nominal_wall_in=nominal_wall_in, design_hoop_stress_ksi=design_hoop_stress_ksi, smys_ksi=smys_ksi, lowest_service_metal_temperature_f=lowest_service_metal_temperature_f, gas_pressure_test=gas_pressure_test, lowest_gas_test_metal_temperature_f=lowest_gas_test_metal_temperature_f, heats=heats, all_required_heats_represented=all_required_heats_represented)
        strength = review_fracture_strength_limits(option='A', pipe_maximum_uts_ksi=pipe_maximum_uts_ksi, weld_metal_maximum_uts_ksi=weld_metal_maximum_uts_ksi, smys_ksi=smys_ksi)
        weld = self.review_option_a_weld_charpy(pipe_od_in=pipe_od_in, lowest_service_metal_temperature_f=lowest_service_metal_temperature_f, weld_metal=weld_metal, heat_affected_zone=heat_affected_zone)
        return {'pipe_toughness_review': pipe, 'pipe_rule_evidence': self.pipe_toughness_rules(), 'strength_findings': strength, 'strength_rule_evidence': self.fracture_strength_limits(option='A'), 'weld_charpy_review': weld}

    def pipe_toughness_rules(self, clause_id=None):
        """Return the shared brittle fracture and ductile arrest test criteria."""
        filters = {} if clause_id is None else {'clause_id': clause_id}
        return list(self._records('pl_pipe_toughness_rules', **filters))

    def review_pl_fracture_control_applicability(self, *, design_hoop_stress_ksi, smys_ksi):
        """See the public API and extraction documentation."""
        from b3112.pl371_fracture import fracture_control_required
        required = fracture_control_required(design_hoop_stress_ksi=design_hoop_stress_ksi, smys_ksi=smys_ksi)
        rule, = self._records('pl_fracture_control_rules')
        return {'fracture_control_required': required, 'rule_evidence': rule}

    def review_pl_fracture_control_method(self, **inputs):
        """Return propagation control method findings with source evidence."""
        from b3112.pl371_fracture import review_fracture_control_method
        findings = review_fracture_control_method(**inputs)
        rule, = self._records('pl_fracture_control_rules')
        return {'findings': findings, 'rule_evidence': rule}

    def review_pl_material_purchase_requirements(self, **inputs):
        """Return purchase-specification findings and their original clause."""
        from b3112.pl371_fracture import review_material_purchase_requirements
        findings = review_material_purchase_requirements(**inputs)
        rule, = self._records('pl_fracture_control_rules')
        return {'findings': findings, 'rule_evidence': rule}

    def review_pl_pipe_toughness(self, *, option, **inputs):
        """Review pipe toughness without requiring weld qualification inputs."""
        from b3112.pl371_fracture import review_pipe_toughness
        review = review_pipe_toughness(option=option, **inputs)
        rules = self.pipe_toughness_rules()
        if option == 'B':
            rules.extend((row for row in self._records('pl_option_b_fracture_strength_rules') if 'reference_clause' in row))
        trigger, = self._records('pl_fracture_control_rules')
        return {'review': review, 'rule_evidence': rules, 'fracture_control_rule_evidence': trigger}

    def pipeline_factor_references(self, *, symbol=None, option=None):
        """Return the PL-3.7.1 cross-references for F, E, T and Hf."""
        filters = {key: value for key, value in {'symbol': symbol, 'option': option}.items() if value is not None}
        return list(self._records('pl_pipeline_factor_references', **filters))

    def pipeline_strength_rules(self, clause_id=None):
        """Return the printed PL-3.7.1(b)(4) strength basis conditions."""
        filters = {} if clause_id is None else {'clause_id': clause_id}
        return list(self._records('pl_pipeline_strength_rules', **filters))

    def pipeline_pressure_test_rules(self):
        """See the public API and extraction documentation."""
        return list(self._records('pl_pipeline_pressure_test_rules'))

    def evaluate_pl_pipeline_pressure(self, operation, /, *args, ix1b_yield_lookup=None, ix3b_joint_lookup=None, temperature_lookup=None, design_factor_lookup=None, performance_lookup=None, **inputs):
        """See the public API and extraction documentation."""
        from b3112 import pl371_pressure as pressure
        handlers = {'design_pressure': pressure.design_pressure, 'required_nominal_wall': pressure.required_nominal_wall, 'pressure_with_test_limits': pressure.pressure_with_test_limits, 'segment_pressure_with_test_limits': pressure.segment_pressure_with_test_limits, 'mechanical_property_basis': pressure.resolve_mechanical_property_basis, 'wall_thickness': pressure.evaluate_wall_thickness}
        if operation not in handlers:
            raise ValueError('Unknown PL pipeline pressure operation')
        result = {'source_lines': self.clause('PL-3.7.1')['lines']}
        if performance_lookup is not None and (operation != 'required_nominal_wall' or 'material_performance_factor' in inputs):
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:5075:29'))
        if design_factor_lookup is not None:
            if operation not in {'design_pressure', 'required_nominal_wall'} or 'design_factor' in inputs:
                raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:5078:33'))
            factor_operation = design_factor_lookup.get('operation')
            if factor_operation not in {'basic_design', 'facility_design'}:
                raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:5081:33'))
        if temperature_lookup is not None and (operation not in {'design_pressure', 'required_nominal_wall'} or 'temperature_factor' in inputs):
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:5085:29'))
        if ix3b_joint_lookup is not None:
            if operation not in {'design_pressure', 'required_nominal_wall'} or 'joint_factor' in inputs:
                raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:5088:33'))
            if ix1b_yield_lookup is not None and any((ix1b_yield_lookup[key].strip().upper() != ix3b_joint_lookup[key].strip().upper() for key in ('organization', 'specification'))):
                raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:5093:33'))
        bound_factor_review = None
        if design_factor_lookup is not None and design_factor_lookup.get('facility_binding') is not None:
            if ix1b_yield_lookup is not None and (operation not in {'design_pressure', 'required_nominal_wall'} or 'smys' in inputs):
                raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:5097:33'))
            factor_inputs = dict(design_factor_lookup)
            factor_inputs.pop('operation')
            bound_factor_review = self.evaluate_pl_pipeline_factor(factor_operation, **factor_inputs)
            result['design_factor_review'] = bound_factor_review
            if bound_factor_review['review'].value is None:
                return {**result, 'review': None, 'status': bound_factor_review['review'].status, 'pending': bound_factor_review['review'].pending}
        if ix1b_yield_lookup is not None:
            if operation not in {'design_pressure', 'required_nominal_wall'} or 'smys' in inputs:
                raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:5107:33'))
            lookup = self.pipeline_yield_basis(**ix1b_yield_lookup)
            result['yield_lookup'] = lookup
            if lookup['basis'].value is None:
                return {**result, 'review': None}
            inputs['smys'] = lookup['basis'].value
        if ix3b_joint_lookup is not None:
            joint = pressure.pipeline_joint_factor(self, **ix3b_joint_lookup)
            result['joint_lookup'] = joint
            inputs['joint_factor'] = joint.value
        if temperature_lookup is not None:
            temperature = self.pipeline_temperature_derating_basis(**temperature_lookup)
            result['temperature_derating_basis'] = temperature
            inputs['temperature_factor'] = temperature.value
        if design_factor_lookup is not None:
            factor_inputs = dict(design_factor_lookup)
            factor_inputs.pop('operation')
            factor_review = bound_factor_review if bound_factor_review is not None else self.evaluate_pl_pipeline_factor(factor_operation, **factor_inputs)
            result['design_factor_review'] = factor_review
            inputs['design_factor'] = factor_review['review'].value
        if performance_lookup is not None:
            performance_inputs = dict(performance_lookup)
            option = performance_inputs.pop('option')
            if option == 'A' and performance_inputs.get('table_inputs') is not None:
                table_inputs = dict(performance_inputs['table_inputs'])
                if 'design_pressure_psig' in table_inputs:
                    raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:5133:37'))
                table_inputs['design_pressure_psig'] = args[0] if args else inputs['pressure']
                performance_inputs['table_inputs'] = table_inputs
            performance = self.review_pipeline_performance_factor(option, **performance_inputs)
            result['performance_review'] = performance
            if performance['factor'] is None:
                return {**result, 'review': None}
            inputs['material_performance_factor'] = performance['factor']
        review = handlers[operation](*args, **inputs)
        result['review'] = review
        if operation == 'pressure_with_test_limits':
            result['rule_evidence'] = self.pipeline_pressure_test_rules()
            if inputs.get('cold_worked_to_meet_smys'):
                result['rule_evidence'].extend(self.pipeline_strength_rules('PL-3.7.1(b)(4)(-a)'))
        if operation == 'segment_pressure_with_test_limits':
            result['rule_evidence'] = self.pipeline_pressure_test_rules()
            if any((pipe.cold_worked_to_meet_smys for pipe in review.pipe_limits)):
                result['rule_evidence'].extend(self.pipeline_strength_rules('PL-3.7.1(b)(4)(-a)'))
        if operation == 'wall_thickness':
            result['rule_evidence'] = self.pipeline_wall_rules()
            result['review'] = review.findings
            result['limits'] = {'minimum_nominal_wall_in': review.minimum_nominal_wall_in, 'minimum_remaining_wall_in': review.minimum_remaining_wall_in}
        if operation == 'mechanical_property_basis':
            result['rule_evidence'] = self.pipeline_strength_rules(review.clause_id)
        return result

    def pipeline_wall_rules(self, clause_id=None):
        """Return the printed PL-3.7.1(b)(5) wall thickness conditions."""
        filters = {} if clause_id is None else {'clause_id': clause_id}
        return list(self._records('pl_pipeline_wall_rules', **filters))

    def pipeline_yield_basis(self, *, organization, specification, grade=None, material_class=None, actual_psi=None, lower_actual_permitted=None, include_rule_evidence=False, furnace_butt_welded=None, spiral_welded=None):
        """See the public API and extraction documentation."""
        from b3112.pl371_pressure import MechanicalPropertyBasis, resolve_mechanical_property_basis
        if spiral_welded is not None and type(spiral_welded) is not bool:
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:5176:29'))
        if furnace_butt_welded is not None and type(furnace_butt_welded) is not bool:
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:5178:29'))
        if actual_psi is not None:
            from b3112.pl371_pressure import _dimension
            _dimension(actual_psi, _piping_reference_rc3('rc3:b3112.snapshot:5181:34'))
        if lower_actual_permitted is not None and type(lower_actual_permitted) is not bool:
            raise ValueError('lower_actual_permitted must be bool or None')
        key = (organization, specification, grade, material_class)
        rows = self.pipeline_yield_strengths(organization=organization, specification=specification, grade=grade, material_class=material_class, include_notes=True)
        if not rows:
            raise KeyError(key)
        if len(rows) != 1:
            raise ValueError(f"{_piping_reference_rc3('rc3:b3112.snapshot:5193:31:f0')}{key!r}")
        row = rows[0]
        minimum = row['smys_psi']
        if minimum is None:
            basis = MechanicalPropertyBasis(None, 'specified_minimum_evidence_required')
        else:
            basis = resolve_mechanical_property_basis(minimum, actual=actual_psi, lower_actual_permitted=lower_actual_permitted)
        result = {'material': row, 'basis': basis}
        if '2' in row['note_labels']:
            from b3112.ix1a_material_notes import review_ix1b_note2_furnace_butt_weld
            finding = review_ix1b_note2_furnace_butt_weld(furnace_butt_welded=furnace_butt_welded)
            proof = self._linked_rule_evidence('pipeline_yield_basis', 'review_ix1b_note2_furnace_butt_weld', {'findings': (finding,), 'source_lines': {'IX-4': []}}, {})
            result['manufacturing_review'] = {'rule_evidence': proof, 'finding': finding, 'source_requirements': self.requirements(table_label='IX-1B', candidate_id='3a1fa5651ea9602397c86181')}
            if finding.status != 'met':
                result['basis'] = MechanicalPropertyBasis(None, 'pipe_manufacturing_evidence_required' if furnace_butt_welded is None else 'pipe_manufacturing_prohibited')
        if '3' in row['note_labels']:
            from b3112.ix1a_material_notes import review_ix1b_note3_spiral_weld
            finding = review_ix1b_note3_spiral_weld(spiral_welded=spiral_welded)
            result['spiral_weld_review'] = dict(finding=finding, source_note=next((n for n in row['notes'] if n['note_label'] == '3')), original_candidate_id='T04-IX-1B-table-policy-09')
            if finding.status != 'met':
                result['basis'] = MechanicalPropertyBasis(None, 'pipe_manufacturing_evidence_required' if spiral_welded is None else 'pipe_manufacturing_prohibited')
        if include_rule_evidence:
            rule, = self.pipeline_strength_rules(basis.clause_id)
            result['rule_evidence'] = rule
        return result

    def gr_charpy_test_requirements(self, *, scope=None):
        """Return normalized Table GR-2.1.3-1 rules by material, weld, or note."""
        filters = {} if scope is None else {'scope': scope}
        return list(self._records('gr213_test_requirements', **filters))

    def gr_charpy_product_specifications(self, *, product_form=None):
        """Return the ASTM product-form specification rows in GR-2.1.3(b)."""
        filters = {} if product_form is None else {'product_form': product_form}
        return list(self._records('gr213_product_specifications', **filters))

    def gr_charpy_acceptance_criteria(self, *, criterion=None):
        """Return Table GR-2.1.3-3 thresholds, including the printed blank cells."""
        filters = {} if criterion is None else {'criterion': criterion}
        return list(self._records('gr213_acceptance', **filters))

    def gr_charpy_temperature_reductions(self):
        """See the public API and extraction documentation."""
        return list(self._records('gr213_temperature_reductions'))

    def review_gr_charpy(self, kind, /, *, include_table_data=False, charpy_context=None, evidence_records=(), **inputs):
        """Review one Charpy route with required sources and declared evidence coverage."""
        from .charpy_api import evaluate
        return evaluate(self, kind, inputs, include_table_data=include_table_data, charpy_context=charpy_context, evidence_records=evidence_records)

    def _review_gr_charpy(self, kind, /, *, include_table_data=False, _sources, **inputs):
        """Review GR-2.1.3 and optionally attach the relevant structured table records."""
        from b3112.gr213_impact import review_charpy_energy, review_charpy_lateral_expansion, review_charpy_procedure, review_charpy_temperature, review_material_impact_tests, review_weld_impact_pieces, select_weld_impact_basis, review_erratic_impact_result, review_production_weld_impact_exemption, review_small_specimen_exemption, review_low_stress_impact_exemption, review_bolting_impact_basis
        routes = {'temperature': review_charpy_temperature, 'lateral_expansion': review_charpy_lateral_expansion, 'energy': review_charpy_energy, 'procedure': review_charpy_procedure, 'material_tests': review_material_impact_tests, 'weld_test_pieces': review_weld_impact_pieces, 'weld_energy_basis': select_weld_impact_basis, 'erratic_result': review_erratic_impact_result, 'production_weld_exemption': review_production_weld_impact_exemption, 'small_specimen_exemption': review_small_specimen_exemption, 'low_stress_impact_exemption': review_low_stress_impact_exemption}
        if kind == 'bolting_impact_basis':
            fragments = _sources.table('GR-2.1.3-3')
            words = ' '.join((word['text'] for fragment in fragments for row in fragment['rows'] for word in row))
            match = re.search(_piping_reference_rc3('rc3:b3112.snapshot:5281:30'), words)
            if match is None or match[1] != match[3]:
                raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:5283:33'))
            limits = {'MPa': int(match[_piping_reference_rc3('rc3:b3112.snapshot:5284:39')]), 'ksi': int(match[_piping_reference_rc3('rc3:b3112.snapshot:5284:61')])}
            size = re.search('nominalsizesM(\\d+)\\((\\d+)in\\.\\)andunder,.*?boltingoverM(\\d+),', words)
            if size is None or size[1] != size[3]:
                raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:5287:33'))
            review = review_bolting_impact_basis(strength_limits=limits, size_limits={'mm': int(size[_piping_reference_rc3('rc3:b3112.snapshot:5289:77')]), 'in': int(size[_piping_reference_rc3('rc3:b3112.snapshot:5289:97')])}, **inputs)
            result = {'review': review}
            _sources.calculated(result)
            lines = {'GR-2.1.3': _sources.clause((_piping_reference_rc3('rc3:b3112.snapshot:5292:50'),))}
            proof = _sources.proof('review_gr_charpy', 'review_bolting_impact_basis', {**review, 'source_lines': lines}, {'kind': kind})
            result.update(rule_evidence=proof, source_lines=lines['GR-2.1.3'])
            return _sources.finish(result, {'GR-2.1.3-3': _sources.structured('GR-2.1.3-3')}, include_table_data, legacy_bolting=True)
        if kind not in routes:
            raise ValueError('Unknown Charpy review kind')
        stress_ratio_review = None
        material_minimum_review = None
        if kind == 'small_specimen_exemption' and 'ix1a_minimum_lookup' in inputs:
            if inputs.get('applicable_note', 3) != 3 or 'material_minimum_temperature' in inputs:
                raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:5304:33'))
            material_minimum_review = self._charpy_ix1a_minimum(**inputs.pop('ix1a_minimum_lookup'))
            from .gr213_impact import _small_specimen_minimum_inputs
            inputs, material_minimum_review = _small_specimen_minimum_inputs(inputs, material_minimum_review)
        if kind == 'low_stress_impact_exemption' and 'stress_ratio_inputs' in inputs:
            if 'stress_ratio' in inputs:
                raise ValueError('Provide stress_ratio or stress_ratio_inputs')
            stress_ratio_review = self.calculate_stress_ratio(**inputs.pop('stress_ratio_inputs'))
            inputs['stress_ratio'] = stress_ratio_review['exact_ratio_basis']['value']
        pages = _piping_reference('b3112.snapshot:5357:16').get(kind, _piping_reference('b3112.snapshot:5359:100'))
        detail = routes[kind](**{**inputs, 'include_details': True}) if kind == 'lateral_expansion' else routes[kind](**inputs)
        result = {'review': detail['status'] if kind == 'lateral_expansion' else detail}
        _sources.calculated(result)
        result['source_lines'] = _sources.clause(pages)
        if stress_ratio_review is not None:
            result['stress_ratio_review'] = stress_ratio_review
        if material_minimum_review is not None:
            result['material_minimum_review'] = material_minimum_review
        if kind == 'procedure':
            from b3112.gr213_impact import PRODUCT_SPECIFICATIONS
            specification = PRODUCT_SPECIFICATIONS[inputs['product_form']]
            product_line, = (line for line in result['source_lines'] if line['pdf_page'] == _piping_reference_rc3('rc3:b3112.snapshot:5327:52') and line['search_text'].casefold() == f"{inputs['product_form']} {specification}".casefold())
            result['product_specification_source'] = product_line
            result['rule_evidence'] = _sources.proof('review_gr_charpy', routes[kind].__name__, {'findings': result['review'], 'source_lines': {'GR-2.1.3': result['source_lines']}}, {'kind': kind})
        if kind == 'temperature':
            review = result['review']
            result['rule_evidence'] = _sources.proof('review_gr_charpy', routes[kind].__name__, {'review': review, 'source_lines': {'GR-2.1.3': result['source_lines']}}, {'kind': kind, 'thickness_at_least_full_size': review.thickness_at_least_full_size, 'uses_interpolation': bool(review.interpolated_dimensions), 'lateral_expansion_required': inputs['lateral_expansion_required']}, include_review_values=True)
        if kind == 'lateral_expansion':
            result['lateral_expansion_review'] = detail
            result['rule_evidence'] = _sources.proof('review_gr_charpy', routes[kind].__name__, {'limits': detail, 'source_lines': {'GR-2.1.3': result['source_lines']}}, {'kind': kind, 'initial_met': detail['initial_met']})
        if kind == 'energy':
            review = result['review']
            result['rule_evidence'] = _sources.proof('review_gr_charpy', routes[kind].__name__, {'review': review, 'source_lines': {'GR-2.1.3': result['source_lines']}}, {'kind': kind, 'subsize_energy': review.specimen_width_ratio is not None and review.specimen_width_ratio < _piping_reference_rc3('rc3:b3112.snapshot:5357:123'), 'uses_energy_criterion': review.status != 'lateral_expansion_required', 'uses_lateral_expansion_criterion': review.status == 'lateral_expansion_required', 'regular_retest_required': review.regular_retest_required}, include_review_values=True)
        if kind == 'production_weld_exemption':
            result['rule_evidence'] = _sources.proof('review_gr_charpy', routes[kind].__name__, {'findings': (result['review'],), 'source_lines': {'GR-2.1.3': result['source_lines']}}, {'kind': kind})
        if kind == 'erratic_result':
            result['rule_evidence'] = _sources.proof('review_gr_charpy', routes[kind].__name__, {'limits': {'status': result['review']}, 'source_lines': {'GR-2.1.3': result['source_lines']}}, {'kind': kind})
        if kind == 'weld_energy_basis':
            result['rule_evidence'] = _sources.proof('review_gr_charpy', routes[kind].__name__, {'review': result['review'], 'source_lines': {'GR-2.1.3': result['source_lines']}}, {'kind': kind}, include_review_values=True)
        if kind in ('material_tests', 'weld_test_pieces'):
            findings = result['review'].findings if kind == 'material_tests' else result['review']
            table_items = {row['item']: row for row in _sources.structured('GR-2.1.3-1')}
            row_labels = {'A-5': 'A-5(a)', 'B-5': 'B-5(a)'}
            result['table_rule_evidence'] = [{'finding': item, 'table_row': table_items[row_labels.get(label, label)]} for item in findings if item.status != 'not_applicable' for label in (item.clause.removeprefix('Table GR-2.1.3-1 '),)]
            result['rule_evidence'] = _sources.proof('review_gr_charpy', routes[kind].__name__, {'findings': tuple((item for item in findings if item.status != 'not_applicable')), 'source_lines': {'GR-2.1.3': result['source_lines']}}, {'kind': kind, 'column': inputs['column'], 'uses_b5_lot_route': any((item.field == 'b5_lots_covered' and item.status != 'not_applicable' for item in findings))})
        if kind in ('small_specimen_exemption', 'low_stress_impact_exemption'):
            result['rule_evidence'] = _sources.proof('review_gr_charpy', routes[kind].__name__, {'limits': result['review'], 'source_lines': {'GR-2.1.3': result['source_lines']}}, {'kind': kind, 'applicable_note': _piping_reference_rc3('rc3:b3112.snapshot:5402:50') if kind == 'low_stress_impact_exemption' else inputs.get('applicable_note', _piping_reference_rc3('rc3:b3112.snapshot:5402:128'))})
        tables = {}
        if kind == 'temperature' and (not inputs['lateral_expansion_required']):
            tables['GR-2.1.3-2'] = _sources.structured('GR-2.1.3-2')
        elif kind in ('energy', 'lateral_expansion'):
            criterion = 'lateral_expansion' if kind == 'lateral_expansion' or result['review'].status == 'lateral_expansion_required' else 'absorbed_energy'
            tables['GR-2.1.3-3'] = _sources.structured('GR-2.1.3-3', criterion=criterion)
        elif kind in ('material_tests', 'weld_test_pieces'):
            scope = 'material' if kind == 'material_tests' else 'weld'
            column = inputs['column']
            notes = {'Note (2)'} if scope == 'material' else {'Note (3)'}
            if scope == 'material' and column == 'A':
                notes.add('Note (1)')
            if scope == 'weld' and column == 'B':
                notes.add('Note (4)')
            reuse_a5 = scope == 'weld' and (inputs.get('a5_reuse_or_qualification_verified') is True or inputs.get('b5_alternate_evidence') is not None)
            tables['GR-2.1.3-1'] = [row for row in _sources.structured('GR-2.1.3-1') if row['scope'] == scope and row['column'] in (None, column) or row['item'] in notes or (reuse_a5 and row['item'].startswith('A-5'))]
        elif kind == 'procedure':
            tables['GR-2.1.3(b)'] = _sources.structured('GR-2.1.3(b)', product_form=inputs['product_form'])
        return _sources.finish(result, tables, include_table_data)

    def review_gr_fluid_service_material(self, kind, /, **evidence):
        """Evaluate one native GR-2.1.4 route with staged source evidence."""
        from b3112.fluid_service_api import evaluate
        return evaluate(self, kind, evidence)

    def _review_gr_fluid_service_material(self, kind, /, **evidence):
        """Evaluate one native GR-2.1.4 route with staged source evidence."""
        from b3112.fluid_service_api import evaluate
        return evaluate(self, kind, evidence)

    def _gr214_ix2_reference(self, evidence):
        fragments = self.table('IX-2')
        return {'table_label': 'IX-2', 'pdf_pages': [fragment['pdf_page'] for fragment in fragments], 'catalog_subject': 'casting_quality_factors', 'minimum_temperature_status': 'caller_supplied' if evidence.get('ix2_minimum_temperature') is not None else 'not_tabulated'}

    def _gr214_material_external_references(self):
        citations = self.external_standard_links(clause_id='GR-2.1.4', pdf_page=42)
        spans = self._gr214_material_source_spans()
        keys = _piping_reference('b3112.snapshot:5497:15')
        references = {}
        for field, (item, organization, designation) in keys.items():
            words = {word for line in spans[item] for word in line['word_ordinals']}
            references[field] = [citation for citation in citations if (citation['organization'], citation['designation_key']) == (organization, designation) and words.intersection((citation.get('clause_evidence') or {}).get('word_ordinals', ()))]
        return references

    @material_review
    def review_gr_material_selection_guidance(self, **evidence):
        """Return GR-2.1 design considerations and the source paragraph."""
        _material = current_material()
        from b3112.gr21_selection_guidance import review_material_selection_guidance
        findings = _material.native('review_material_selection_guidance', review_material_selection_guidance, **evidence)
        positioned = _material.source('_ip_joint_findings', findings)
        return {'findings': findings, 'rule_evidence': _material.source('_linked_rule_evidence', 'review_gr_material_selection_guidance', 'review_material_selection_guidance', positioned, evidence), 'source_lines': [line for line in _material.source('clause', 'GR-2.1')['lines'] if line['clause_label'] == 'GR-2.1']}

    @material_review
    def review_gr_auxiliary_material_selection(self, **evidence):
        """Return GR-2.2 material-selection findings and positioned source."""
        _material = current_material()
        from b3112.gr22_auxiliary_materials import review_auxiliary_material_selection
        findings = _material.native('review_auxiliary_material_selection', review_auxiliary_material_selection, **evidence)
        positioned = _material.source('_ip_joint_findings', findings)
        return {'findings': findings, 'source_lines': positioned['source_lines']['GR-2.2'], 'rule_evidence': _material.source('_linked_rule_evidence', 'review_gr_auxiliary_material_selection', review_auxiliary_material_selection.__name__, positioned, evidence)}

    @material_review
    def review_material_specification(self, **inputs):
        """Review specification identity and reclaimed material with GR-2.1.1 evidence."""
        _material = current_material()
        from b3112.gr21_serviceability import review_material_specification
        checks = _material.native('review_material_specification', review_material_specification, **inputs)
        lines = _material.source('clause', 'GR-2.1.1')['lines']
        proof = _material.source('_linked_rule_evidence', 'review_material_specification', 'review_material_specification', {'checks': checks, 'source_lines': {'GR-2.1.1': lines}}, inputs)
        return {'checks': checks, 'source_lines': lines, 'rule_evidence': proof}

    @material_review
    def review_column_a_weld_qualification(self, *, note2_inputs=None, note3_inputs=None, **inputs):
        """See the public API and extraction documentation."""
        _material = current_material()
        from b3112.gr21_serviceability import review_column_a_weld_qualification
        units = {'C': 'metric', 'F': 'customary'}
        for note_inputs in (note2_inputs, note3_inputs):
            if note_inputs is not None and note_inputs.get('units') != units.get(inputs.get('unit', 'F')):
                raise ValueError('Column A and its exemption evidence must use the same unit system')
        reviews, shared_minimum = _material.source('_review_column_weld_exemptions', note2_inputs, note3_inputs, inputs)
        if reviews:
            inputs['design_minimum_temperature'] = shared_minimum
        source, = _material.source('requirements', candidate_id='42f1256d0fd8c3e38e9eaa4a')
        text = ''.join(source['raw_text'].split()).replace('−', '-')
        threshold = re.search(_piping_reference_rc3('rc3:b3112.snapshot:5502:30'), text)
        if threshold is None:
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:5504:29'))
        limits = {'C': int(threshold[_piping_reference_rc3('rc3:b3112.snapshot:5505:37')]), 'F': int(threshold[_piping_reference_rc3('rc3:b3112.snapshot:5505:61')])}
        review = _material.native('review_column_a_weld_qualification', review_column_a_weld_qualification, **{**inputs, 'limits': limits})
        proof = _material.source('_linked_rule_evidence', 'review_column_a_weld_qualification', 'review_column_a_weld_qualification', {**review, 'source_lines': {'GR-2.1.3': []}}, inputs)
        return {**review, 'rule_evidence': proof, 'table_label': 'GR-2.1.2-1', 'exemption_reviews': reviews}

    @material_review
    def review_column_b1_weld_qualification(self, *, note2_inputs=None, note3_inputs=None, assigned_curve_lookup=None, **inputs):
        """Return Column B-1 findings and the positioned source requirement."""
        _material = current_material()
        from b3112.gr21_serviceability import review_column_b1_weld_qualification
        if assigned_curve_lookup is not None:
            if inputs.get('assigned_curve_minimum_temperature') is not None:
                raise ValueError('Provide either an assigned curve lookup or an assigned curve minimum')
            units = {'mm': 'metric', 'in': 'customary'}
            thickness_unit = assigned_curve_lookup['unit']
            curve_review = _material.source('minimum_temperature_bracket', **assigned_curve_lookup)
            for note_inputs in (note2_inputs, note3_inputs):
                if note_inputs is not None and note_inputs.get('units') != units[thickness_unit]:
                    raise ValueError('The curve lookup and exemption evidence must use the same unit system')
            column = {'mm': 'temperature_c', 'in': 'temperature_f'}[thickness_unit]
            if curve_review['status'] == 'printed_match':
                inputs['assigned_curve_minimum_temperature'] = Decimal(curve_review['rows'][_piping_reference_rc3('rc3:b3112.snapshot:5526:92')][column])
        reviews, shared_minimum = _material.source('_review_column_weld_exemptions', note2_inputs, note3_inputs, inputs)
        if reviews and (assigned_curve_lookup is not None or any((inputs.get(key) is not None for key in ('assigned_curve_minimum_temperature', 'below_curve_use_permitted_by_figure_notes')))):
            inputs['design_minimum_temperature'] = shared_minimum
        findings = _material.native('review_column_b1_weld_qualification', review_column_b1_weld_qualification, **inputs)
        if assigned_curve_lookup is not None and curve_review['status'] == 'between_printed_rows' and (inputs.get('design_minimum_temperature') is not None):
            bounds = tuple((Decimal(row[column]) for row in curve_review['rows']))
            if bounds[0] > bounds[1]:
                raise ValueError('Expected a nondecreasing assigned curve between printed rows')
            lower, upper = (_material.native('review_column_b1_weld_qualification', review_column_b1_weld_qualification, **{**inputs, 'assigned_curve_minimum_temperature': value}) for value in bounds)
            curve_review['bounding_temperatures'] = bounds
            curve_review['temperature_unit'] = 'C' if thickness_unit == 'mm' else 'F'
            if lower == upper:
                findings = lower
        proof = _material.source('_linked_rule_evidence', 'review_column_b1_weld_qualification', 'review_column_b1_weld_qualification', {'findings': findings, 'source_lines': {'GR-2.1.3': []}}, inputs)
        result = {'findings': findings, 'rule_evidence': proof, 'table_label': 'GR-2.1.2-1', 'exemption_reviews': reviews}
        if assigned_curve_lookup is not None:
            result['assigned_curve_review'] = curve_review
        return result

    def _review_column_weld_exemptions(self, note2_inputs, note3_inputs, inputs):
        _material = current_material()
        reviews = {}
        shared_minimum = inputs.get('design_minimum_temperature')
        if note2_inputs is not None or note3_inputs is not None:
            if inputs.get('notes_2_or_3_exception') is not None:
                raise ValueError('Provide either detailed Note (2)/(3) evidence or an exception summary')
            note_inputs = [item for item in (note2_inputs, note3_inputs) if item is not None]
            if len({item.get('units') for item in note_inputs}) > 1:
                raise ValueError('Notes (2) and (3) must use the same unit system')
            from b3112.pl1_scope import _measurement
            minima = {_measurement(item.get('design_minimum_temperature'), _piping_reference_rc3('rc3:b3112.snapshot:5557:75')) for item in (inputs, *note_inputs)} - {None}
            if len(minima) > 1:
                raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:5559:33'))
            shared_minimum = next(iter(minima), None)
            if note2_inputs is not None:
                reviews['2'] = _material.source('review_gr_charpy', 'low_stress_impact_exemption', **{**note2_inputs, 'design_minimum_temperature': shared_minimum})
            if note3_inputs is not None:
                if note3_inputs.get('applicable_note', 3) != 3:
                    raise ValueError('Small-specimen evidence must use Note (3)')
                reviews['3'] = _material.source('review_gr_charpy', 'small_specimen_exemption', **{**note3_inputs, 'design_minimum_temperature': shared_minimum})
            statuses = [review['review']['status'] for review in reviews.values()]
            if 'exemption_applies' in statuses:
                inputs['notes_2_or_3_exception'] = True
            elif len(statuses) == 2 and 'needs_evidence' not in statuses:
                inputs['notes_2_or_3_exception'] = False
        return (reviews, shared_minimum)

    @material_review
    def review_unlisted_impact_basis(self, **inputs):
        """Return the impact qualification route and positioned table requirement."""
        _material = current_material()
        from b3112.gr21_serviceability import review_unlisted_impact_basis
        findings = _material.native('review_unlisted_impact_basis', review_unlisted_impact_basis, **inputs)
        proof = _material.source('_linked_rule_evidence', 'review_unlisted_impact_basis', 'review_unlisted_impact_basis', {'findings': findings, 'source_lines': {'GR-2.1.3': []}}, inputs)
        return {'findings': findings, 'rule_evidence': proof, 'table_label': 'GR-2.1.2-1'}

    @material_review
    def review_unlisted_material(self, evidence):
        """Review unlisted material with the positioned GR-2.1.1 source."""
        _material = current_material()
        from b3112.gr21_serviceability import review_unlisted_material
        checks = _material.native('review_unlisted_material', review_unlisted_material, evidence)
        lines = _material.source('clause', 'GR-2.1.1')['lines']
        proof = _material.source('_linked_rule_evidence', 'review_unlisted_material', 'review_unlisted_material', {'checks': checks, 'source_lines': {'GR-2.1.1': lines}}, {})
        return {'checks': checks, 'source_lines': lines, 'rule_evidence': proof}

    @material_review
    def review_listed_low_temperature_use(self, **inputs):
        """See the public API and extraction documentation."""
        _material = current_material()
        from b3112.gr21_serviceability import review_listed_low_temperature_use
        table_review = None
        if 'table_basis' in inputs:
            from b3112.gr21_toughness_table import bind_table_inputs
            inputs = dict(inputs)
            table_basis = inputs.pop('table_basis')
            inputs, table_review = bind_table_inputs(self, inputs, table_basis)
        checks = _material.native('review_listed_low_temperature_use', review_listed_low_temperature_use, **inputs)
        lines = {'GR-2.1.2': _material.source('clause', 'GR-2.1.2')['lines']}
        proof = _material.source('_linked_rule_evidence', 'review_listed_low_temperature_use', 'review_listed_low_temperature_use', {'checks': checks, 'source_lines': lines}, inputs)
        result = {'checks': checks, 'source_lines': lines, 'rule_evidence': proof}
        if table_review is not None:
            result['toughness_table_assessment'] = table_review
        return result

    @material_review
    def review_serviceability(self, *, full_operating_range_verified=None, **inputs):
        """Review material temperature limits and return their source clauses."""
        _material = current_material()
        inputs = dict(inputs)
        has_temperature_basis = 'temperature_basis' in inputs
        temperature_basis = inputs.pop('temperature_basis', None)
        from b3112.gr21_serviceability import review_operating_temperature_suitability, review_serviceability
        checks = _material.native('review_serviceability', review_serviceability, **inputs)
        lines = {label: _material.source('clause', label)['lines'] for label in ('GR-2.1.1', 'GR-2.1.2')}
        operating_range_check = _material.native('review_operating_temperature_suitability', review_operating_temperature_suitability, verified=full_operating_range_verified)
        proof = _material.source('_linked_rule_evidence', 'review_serviceability', 'review_serviceability', {'checks': (*checks, operating_range_check), 'source_lines': lines}, inputs)
        result = {'checks': checks, 'operating_range_check': operating_range_check, 'source_lines': lines, 'rule_evidence': proof}
        if has_temperature_basis:
            from b3112.gr21_temperature_basis import evaluate_temperature_basis
            result['piping_temperature_cautions_assessment'] = evaluate_temperature_basis(temperature_basis)
        return result

    @material_review
    def review_listed_material(self, part, *, organization, specification, pressure_psi, grade=None, material_class=None, use_evidence=None, hydrogen_suitability_demonstrated=None):
        """See the public API and extraction documentation."""
        _material = current_material()
        from b3112.gr21_material_pressure import review_material_pressure
        from b3112.gr21_material_use import MaterialUseEvidence, review_material_use
        quantities = {'IP': 'design_pressure', 'PL': 'maximum_operating_pressure'}
        if part not in quantities:
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:5638:29'))
        if part == 'PL' and grade is None and (material_class is None):
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:5640:29'))
        rows = _material.source('material_index', part, organization=organization, specification=specification, grade=grade, material_class=material_class, include_notes=True)
        key = (part, organization, specification, grade, material_class)
        if not rows:
            raise KeyError(key)
        if len(rows) != 1:
            raise ValueError(f'Material index entry is ambiguous: {key!r}')
        row = rows[0]
        pressure_checks = _material.native('review_material_pressure', review_material_pressure, row, pressure_psi=pressure_psi, quantity=quantities[part], hydrogen_suitability_demonstrated=hydrogen_suitability_demonstrated)
        use_checks = _material.native('review_material_use', review_material_use, row, evidence=MaterialUseEvidence() if use_evidence is None else use_evidence)
        rule_evidence = []
        checks_by_group = {'pressure_checks': pressure_checks, 'use_checks': use_checks}
        for link in _material.source('_records', 'requirement_rule_links', clause_id='GR-2.1.2', wrapper='review_listed_material'):
            if link.get('wrapper_inputs', {}).get('part') != part:
                continue
            for check in checks_by_group[link['result_group']]:
                if (check.note_kind, check.note_label) == (link['note_kind'], link['note_label']):
                    candidate, = _material.source('requirements', candidate_id=link['id'])
                    rule_evidence.append({'requirement': candidate, 'check': check})
        return {'material': row, 'pressure_checks': pressure_checks, 'use_checks': use_checks, 'rule_evidence': rule_evidence}

    def stress_material_assignment(self, label, *, spec, pdf_page, row_in_block):
        """See the public API and extraction documentation."""
        from b3112.material_assignment import assignment_for_row
        if type(label) is not str or label != 'IX-1A' or type(spec) is not str or (not spec.strip()):
            raise ValueError('Assignment query requires canonical IX-1A/spec text')
        if type(pdf_page) is not int or pdf_page < _piping_reference_rc3('rc3:b3112.snapshot:5670:49') or type(row_in_block) is not int or (row_in_block < 1):
            raise ValueError('Assignment query requires positive native page/row integers')
        rows = [r for r in self.stress_rows(label, spec=spec) if pdf_page in r['pdf_pages'] and r['row_in_block'] == row_in_block]
        if len(rows) > 1:
            raise ValueError('Ambiguous material assignment row')
        return assignment_for_row(rows[0] if rows else None)

    def stress_rows(self, label, *, spec=None, include_curve_evidence=False, printed_grade=None, product_group=None, printed_temper=None, material_family=None):
        """Filter stress rows by printed material identifiers and available product groups."""
        filters = {'table_label': label}
        if spec is not None:
            filters['spec_token'] = spec
        rows = list(self._records('ix_stress_cells', **filters))
        if printed_grade is not None:
            grade = printed_grade.strip().casefold()
            matching_rows = []
            for row in rows:
                printed = (row.get('grade_cell', {}).get('printed_grade') or '').casefold()
                if printed == grade or (re.fullmatch('[a-z0-9]+(?:,[a-z0-9]+)+', printed) and grade in printed.split(',')):
                    matching_rows.append(row)
            rows = matching_rows
        if product_group is not None:
            rows = [row for row in rows if (row.get('product_group') or {}).get('group') == product_group]
        if material_family is not None:
            rows = [row for row in rows if (row.get('material_family') or {}).get('family') == material_family]
        if printed_temper is not None:
            if not isinstance(printed_temper, str) or not printed_temper.strip():
                raise ValueError('Provide a nonempty printed temper')
            temper = ''.join(printed_temper.casefold().split())
            rows = [row for row in rows if ''.join((row.get('temper_cell', {}).get('printed_temper') or '').casefold().split()) == temper]
        if include_curve_evidence:
            figures = {}
            for row in rows:
                for mark in row.get('minimum_temperature_bar_evidence', ()):
                    reference = mark.get('curve_reference')
                    if reference:
                        figure_id = reference['figure_id']
                        if figure_id not in figures:
                            figures[figure_id] = self.figure(figure_id)
                        mark['curve_figure_evidence'] = figures[figure_id]
        return rows

    def select_ix4_bolting_rows(self, *, spec, printed_grade, diameter_in, hex_stock=None, hex_size_in=None, printed_temper=None, material_family=None):
        """Match diameter bounds. Use printed_grade=None for rows with an empty grade cell."""
        from fractions import Fraction
        from b3112.pl1_scope import _measurement
        diameter = _measurement(diameter_in, 'bolting diameter in inches', minimum=0)
        if not diameter:
            raise ValueError('Provide a positive bolting diameter')
        if hex_stock is not None and type(hex_stock) is not bool:
            raise ValueError('hex_stock must be bool or None')
        hex_size = _measurement(hex_size_in, 'hex stock size in inches', minimum=0)
        if hex_size is not None and (hex_size == 0 or hex_stock is not True):
            raise ValueError('Provide a positive hex size with hex_stock=True')
        if printed_grade is not None and (not isinstance(printed_grade, str) or not printed_grade.strip()):
            raise ValueError('Provide the printed bolting grade or None for an empty grade cell')
        matches, needs_review = ([], [])
        review_reasons = []
        rows = self.stress_rows('IX-4', spec=spec.strip().upper(), printed_grade=printed_grade, printed_temper=printed_temper, material_family=material_family)
        if printed_grade is None:
            rows = [row for row in rows if row['grade_cell']['printed_grade'] is None]
        for row in rows:
            cell = row['diameter_cell']
            if cell['status'] == 'requires_product_geometry' and (hex_stock is False or hex_size is not None):
                if 'hex_size_condition' in cell:
                    bounds = cell['hex_size_condition']
                    if hex_size is not None and Fraction(bounds['lower_inclusive_in']) <= hex_size <= Fraction(bounds['upper_inclusive_in']):
                        matches.append(row)
                    continue
                if 'excluded_hex_size_condition' in cell:
                    limit = Fraction(cell['excluded_hex_size_condition']['lower_exclusive_in'])
                    if hex_size is None or hex_size <= limit:
                        matches.append(row)
                    continue
            if cell['status'] != 'resolved':
                needs_review.append(row)
                review_reasons.append({'pdf_page': row['pdf_pages'][_piping_reference_rc3('rc3:b3112.snapshot:5759:49')], 'row_in_block': row['row_in_block'], 'reason': cell['status']})
                continue
            comparisons = {'lower_exclusive_in': lambda limit: diameter > limit, 'lower_inclusive_in': lambda limit: diameter >= limit, 'upper_exclusive_in': lambda limit: diameter < limit, 'upper_inclusive_in': lambda limit: diameter <= limit}
            if all((compare(Fraction(cell[key])) for key, compare in comparisons.items() if key in cell)):
                matches.append(row)
        return {'diameter_in': diameter, 'matches': matches, 'rows_requiring_review': needs_review, 'review_reasons': review_reasons}

    def ix1a_tabulated_strengths(self, *, spec, pdf_page, row_in_block):
        """See the public API and extraction documentation."""
        return self._ix_tabulated_strengths('IX-1A', spec, pdf_page, row_in_block)

    def ix4_tabulated_strengths(self, *, spec, pdf_page, row_in_block):
        """See the public API and extraction documentation."""
        return self._ix_tabulated_strengths('IX-4', spec, pdf_page, row_in_block)

    def _ix_tabulated_strengths(self, label, spec, pdf_page, row_in_block):
        rows = [row for row in self.stress_rows(label, spec=spec.strip().upper()) if row['pdf_pages'][0] == pdf_page and row['row_in_block'] == row_in_block]
        if not rows:
            return {'status': 'no_match', 'strengths': {}}
        row, = rows
        return self._ix_strengths_from_row(row)

    @staticmethod
    def _ix_strengths_from_row(row):
        strengths = {}
        for label, cell in row['strength_cells'].items():
            value = cell['value_ksi']
            strengths[label] = {**cell, 'value_ksi': Decimal(value) if value is not None else None, **{key: [{'ordinal': word['ordinal'], 'bbox': [word[k] for k in ('x0', 'top', 'x1', 'bottom')], 'kind': 'word', 'payload': word} for word in cell[key]] for key in ('source_header_words', 'source_words')}}
        return {'status': 'row_found', 'table_label': row['table_label'], 'spec_token': row['spec_token'], 'pdf_page': row['pdf_pages'][_piping_reference_rc3('rc3:b3112.snapshot:5803:45')], 'row_in_block': row['row_in_block'], 'strengths': strengths}

    def _ix_stress_note_evidence(self, row, cells):
        label = row['table_label']
        links = [link for link in self.stress_note_links(label, spec=row['spec_token']) if link['pdf_pages'] == row['pdf_pages'] and link['row_in_block'] == row['row_in_block']]
        refs = [ref for link in links for ref in link['refs']]
        positions = {(cell['pdf_page'], cell['temperature_f']) for cell in cells}
        markers = [marker for link in links for marker in link['marker_legend_links'] if (marker['pdf_page'], marker['temperature_f']) in positions]
        labels = {ref['target_note'] for ref in refs} | {marker['legend_note'] for marker in markers}
        minimum = row.get('minimum_temperature_cell')
        if row['minimum_temperature_bar_evidence'] or (minimum and '|' in minimum['source_word']['text']):
            labels.add('3' if label == 'IX-4' else '4')
        notes = self.stress_notes(label)
        group = row.get('product_group')
        group_references = []
        if group is not None:
            heading = group['source_heading']
            group_references = [{'target_note': number, 'pdf_page': group['pdf_page'], 'source_word': heading} for number in re.findall('\\((\\d+)\\)', heading['text'])]
        group_labels = {ref['target_note'] for ref in group_references}
        family = row.get('material_family')
        family_references = []
        if family is not None:
            heading = family['source_heading']
            family_references = [{'target_note': number, 'pdf_page': family['pdf_page'], 'source_word': heading} for number in re.findall('\\((\\d+)\\)', heading['text'])]
        family_labels = {ref['target_note'] for ref in family_references}
        general_notes = self.stress_notes('IX-1A') if label == 'IX-4' else notes
        return {'row_references': refs, 'cell_marker_references': markers, 'numbered_notes': [note for note in notes if note['group'] == 'numbered' and note['label'] in labels], 'product_group_references': group_references, 'product_group_notes': [note for note in notes if note['group'] == 'numbered' and note['label'] in group_labels], 'material_family_references': family_references, 'material_family_notes': [note for note in notes if note['group'] == 'numbered' and note['label'] in family_labels], 'general_notes': [note for note in general_notes if note['group'] == 'general']}

    def _charpy_ix1a_minimum(self, *, spec, pdf_page, row_in_block, row_verified=None, curve_inputs=None):
        from .gr213_impact import _validate_small_specimen_lookup, _verify_small_specimen_source_rows
        lookup = dict(spec=spec, pdf_page=pdf_page, row_in_block=row_in_block, row_verified=row_verified, curve_inputs=curve_inputs)
        _validate_small_specimen_lookup(lookup)
        if row_verified is not None and type(row_verified) is not bool:
            raise ValueError('row_verified must be bool or None')
        rows = [row for row in self.stress_rows('IX-1A', spec=spec.strip().upper()) if row['pdf_pages'][0] == pdf_page and row['row_in_block'] == row_in_block]
        _verify_small_specimen_source_rows(lookup, rows)
        if len(rows) != 1:
            return {'status': 'ambiguous' if rows else 'no_match', 'minimum_temperature_f': None}
        row, = rows
        markers = row['minimum_temperature_bar_evidence']
        values = {marker['minimum_temperature_f'] for marker in markers}
        cell = row.get('minimum_temperature_cell')
        if cell is not None:
            values.add(cell['minimum_temperature_f'])
        minimum = next(iter(values)) if row_verified is True and len(values) == 1 else None
        if minimum is None and row_verified is True and (curve_inputs is not None):
            from fractions import Fraction
            curves = {marker['curve_reference']['curve'] if marker['curve_reference'] else None for marker in markers}
            if cell is not None:
                curves.add(cell['curve'])
            if len(curves) == 1 and None not in curves:
                curve, = curves
                bracket = self.minimum_temperature_bracket(curve, **curve_inputs)
                result = {'status': 'needs_evidence', 'minimum_temperature_f': None, 'source_row': row, 'curve_minimum_review': bracket}
                if bracket['status'] == 'printed_match':
                    point, = bracket['rows']
                    result.update(status='resolved', minimum_temperature_f=Fraction(point['temperature_f']), minimum_temperature_c=Fraction(point['temperature_c']))
                return result
        return {'status': 'resolved' if minimum is not None else 'needs_evidence', 'minimum_temperature_f': minimum, 'source_row': row}

    def review_ix1a_seamless_fitting(self, *, a240_stress_inputs=None, **inputs):
        """Resolve the Note (31) material basis and its positioned source."""
        from b3112.ix1a_material_notes import review_note31_seamless_fitting
        review = review_note31_seamless_fitting(**inputs)
        proof = self._linked_rule_evidence('review_ix1a_seamless_fitting', 'review_note31_seamless_fitting', {**review, 'source_lines': {'IX-4': []}}, inputs)
        result = {**review, 'rule_evidence': proof}
        if review['use_basis_minimum_temperature_and_stress'] and review['comparable_a240_grade']:
            grade = review['comparable_a240_grade'].strip().upper()
            right_words = self.page_geometry(207, kind='word')
            candidates = []
            for row in self.stress_rows('IX-1A', spec='A240', printed_grade=grade):
                if row['pdf_pages'] != _piping_reference('b3112.snapshot:5947:39'):
                    continue
                left = row['grade_cell']['source_words']
                if len(left) != 1 or left[0]['text'] != grade or len(row['source_anchors']) != 2:
                    continue
                top = row['source_anchors'][1]['top']
                right = [word for word in right_words if 470 <= word['bbox'][0] < 525 and abs(word['bbox'][1] - top) <= 2.25 and (word['payload']['text'] == grade)]
                if len(right) == 1:
                    word, = left
                    grade_words = [{'pdf_page': _piping_reference_rc3('rc3:b3112.snapshot:5914:37'), 'kind': 'word', 'ordinal': word['ordinal'], 'payload': word, 'bbox': [word[key] for key in ('x0', 'top', 'x1', 'bottom')]}, {**right[_piping_reference_rc3('rc3:b3112.snapshot:5916:33')], 'pdf_page': _piping_reference_rc3('rc3:b3112.snapshot:5916:49')}]
                    candidates.append({'spec': 'A240', 'pdf_page': _piping_reference_rc3('rc3:b3112.snapshot:5918:67'), 'row_in_block': row['row_in_block'], 'source_row': row, 'source_grade_words': grade_words})
            status = 'no_match'
            if candidates:
                status = 'unique_candidate' if len(candidates) == 1 else 'ambiguous'
            result['a240_grade_lookup'] = {'grade': grade, 'status': status, 'candidates': candidates}
        if a240_stress_inputs is not None:
            if not review['use_basis_minimum_temperature_and_stress']:
                raise ValueError('The A240 stress basis applies to A276 fitting material')
            stress_inputs = dict(a240_stress_inputs)
            row_number = stress_inputs.pop('row_in_block', None)
            if row_number is not None and (type(row_number) is not int or row_number < 1):
                raise ValueError('The comparable A240 row number must be a positive integer')
            if {'spec', 'pdf_page'} & stress_inputs.keys():
                raise ValueError('The comparable A240 grade determines the specification and source page')
            candidates = result.get('a240_grade_lookup', {}).get('candidates', [])
            selected = [item for item in candidates if item['row_in_block'] == row_number]
            if row_number is None and len(candidates) == 1:
                selected = candidates
            if row_number is not None and (not selected):
                raise ValueError('Select a row belonging to the comparable A240 grade')
            basis_review = {'status': 'comparable_row_required', 'allowable_stress_psi': None}
            if selected and any((finding.status != 'met' for finding in review['findings'])):
                basis_review['status'] = 'fitting_evidence_required'
                if any((finding.status == 'not_met' for finding in review['findings'])):
                    basis_review['status'] = 'fitting_requirements_not_met'
            elif selected:
                candidate, = selected
                basis_review = self.review_ip_allowable_stress(spec=candidate['spec'], pdf_page=candidate['pdf_page'], row_in_block=candidate['row_in_block'], **stress_inputs)
            result['a240_stress_basis_review'] = basis_review
        return result

    def review_ix1a_casting_impregnation(self, *, row_lookup=None, **inputs):
        """See the public API and extraction documentation."""
        from b3112.ix1a_material_notes import review_note52_casting_impregnation
        row_evidence = None
        if row_lookup is not None:
            if 'note_applies' in inputs:
                raise ValueError('Provide a row lookup or manual applicability')
            row_evidence = self._ix1a_casting_heading_evidence(**row_lookup)
            inputs['note_applies'] = row_evidence['note_applies']
        finding = review_note52_casting_impregnation(**inputs)
        note, = (note for note in self.stress_notes('IX-1A') if note['label'] == '52')
        proof = self._linked_rule_evidence('review_ix1a_casting_impregnation', 'review_note52_casting_impregnation', {'findings': (finding,), 'source_lines': {'IX-4': []}}, inputs)
        return {'finding': finding, 'source_note': note, 'rule_evidence': proof, 'row_evidence': row_evidence}

    def review_ix1a_casting_constituents(self, *, row_lookup=None, **inputs):
        """See the public API and extraction documentation."""
        from fractions import Fraction
        from b3112.ix1a_material_notes import review_note53_casting_constituents
        row_evidence = None
        if row_lookup is not None:
            if 'note_applies' in inputs:
                raise ValueError('Provide a row lookup or manual applicability')
            row_evidence = self._ix1a_casting_heading_evidence(**row_lookup)
            inputs['note_applies'] = row_evidence['note_applies']
        requirement, = self.requirements(table_label='IX-1A', candidate_id='d8f62a0b3f987bf4f14e92c3')
        match = re.search('less than (\\d+)%', requirement['raw_text'])
        if match is None:
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:5985:29'))
        review = review_note53_casting_constituents(**{**inputs, 'multiplier': Fraction(int(match[_piping_reference_rc3('rc3:b3112.snapshot:5986:98')]), _piping_reference_rc3('rc3:b3112.snapshot:5986:103'))})
        proof = self._linked_rule_evidence('review_ix1a_casting_constituents', 'review_note53_casting_constituents', {'findings': (review['finding'],), 'source_lines': {'IX-4': []}}, inputs)
        return {**review, 'row_evidence': row_evidence, 'rule_evidence': proof}

    def _ix1a_casting_heading_evidence(self, *, spec, pdf_page, row_in_block, row_verified=None):
        if row_verified is not None and type(row_verified) is not bool:
            raise ValueError('row_verified must be bool or None')
        rows = [row for row in self.stress_rows('IX-1A', spec=spec.strip().upper()) if row['pdf_pages'][0] == pdf_page and row['row_in_block'] == row_in_block]
        applies, heading = (None, None)
        group = rows[0].get('product_group') if len(rows) == 1 else None
        if group is not None:
            word = group['source_heading']
            heading = {'kind': 'word', 'ordinal': word['ordinal'], 'payload': word, 'bbox': [word[key] for key in ('x0', 'top', 'x1', 'bottom')]}
            if row_verified is True:
                applies = _piping_reference('b3112.snapshot:6052:26') <= set(re.findall('\\((\\d+)\\)', word['text']))
        return {'note_applies': applies, 'source_heading': heading, 'source_row': rows[_piping_reference_rc3('rc3:b3112.snapshot:6007:35')] if len(rows) == _piping_reference_rc3('rc3:b3112.snapshot:6007:54') else None}

    def review_ix1a_small_pipe(self, **inputs):
        """Evaluate Note (19) for material known to cite that note."""
        from b3112.ix1a_material_notes import note19_small_pipe_stress_factor
        note, = (note for note in self.stress_notes('IX-1A') if note['group'] == 'numbered' and note['label'] == '19')
        limits = note19_small_pipe_stress_factor(**inputs)
        proof = self._linked_rule_evidence('review_ix1a_small_pipe', 'note19_small_pipe_stress_factor', {'limits': limits, 'source_lines': {'IX-4': []}}, inputs)
        return {**limits, 'source_note': note, 'rule_evidence': proof}

    def review_ix1a_stress_by_material(self, *, spec, printed_grade, temperature_f, product_group=None, printed_temper=None, verified_row=None, material_family=None, **evidence):
        """See the public API and extraction documentation."""
        if not isinstance(printed_grade, str) or not printed_grade.strip():
            raise ValueError('Provide the printed material grade')
        rows = self.stress_rows('IX-1A', spec=spec.strip().upper(), printed_grade=printed_grade, product_group=product_group, printed_temper=printed_temper, material_family=material_family)
        if verified_row is not None:
            if not isinstance(verified_row, (tuple, list)) or len(verified_row) != 2 or any((type(value) is not int or value < 1 for value in verified_row)):
                raise ValueError('Provide verified_row as a PDF page and row number')
            if evidence.get('row_verified') is not True:
                raise ValueError('Confirm row_verified before using verified_row')
            selected = [row for row in rows if (row['pdf_pages'][_piping_reference_rc3('rc3:b3112.snapshot:6039:45')], row['row_in_block']) == tuple(verified_row)]
            if len(selected) != 1:
                raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:6041:33'))
        elif len(rows) != 1:
            return {'status': 'row_selection_requires_review' if rows else 'no_match', 'allowable_stress_psi': None, 'candidates': rows}
        else:
            selected = rows
        row, = selected
        result = self.review_ip_allowable_stress(spec=row['spec_token'], pdf_page=row['pdf_pages'][0], row_in_block=row['row_in_block'], temperature_f=temperature_f, **evidence)
        return {**result, 'candidates': rows}

    def review_ip_allowable_stress(self, *, spec, pdf_page, row_in_block, temperature_f, row_verified=None, cell_and_notes_verified=None, minimum_temperature_met=None, curve_inputs=None, weld_carbon_percent=None, radiography_after_heat_treatment=None, gr36_heat_treatment_requirements_met=None, gr36_pwht_inputs=None, other_gr36_requirements_met=None, heat_treatment=None, furnace_butt_welded=None, graphitization_inputs=None, high_temperature_heat_treatment_inputs=None, joining_method=None, annealed_stress_basis_verified=None, verified_annealed_row_in_block=None, annealed_cell_and_notes_verified=None, annealed_minimum_temperature_met=None, seamless_fitting=None, seamless_fitting_inputs=None, solution_heat_treated=None, gr213_impact_test_met=None, material_carbon_percent=None, die_forged=None, tensile_test_inputs=None, austenitic_grade=None, maximum_operating_temperature_f=None, pipe_manufacturing_inputs=None, killed_steel_advantages_considered=None, note42_plate_inputs=None, clad_plate_inputs=None, material_temper=None, small_pipe_inputs=None, welded_construction=None, thermal_cutting_employed=None, thick_material_inputs=None, note16_pipe_inputs=None, note14_thickness_in=None, final_heat_treatment_conforms=None, deformation_sensitive=None, table_y1_yield_psi=None, note22_exposure_inputs=None, casting_impregnation_inputs=None, casting_constituent_inputs=None):
        """See the public API and extraction documentation."""
        from b3112.material_fabrication import review as review_fabrication
        fabrication = review_fabrication(welded_construction=welded_construction, thermal_cutting_employed=thermal_cutting_employed)
        result = self._review_ix_stress('IX-1A', spec=spec, pdf_page=pdf_page, row_in_block=row_in_block, temperature_f=temperature_f, row_verified=row_verified, cell_and_notes_verified=cell_and_notes_verified, minimum_temperature_met=minimum_temperature_met, curve_inputs=curve_inputs)
        if result['source_row'] is not None:
            result['tabulated_strengths'] = self._ix_strengths_from_row(result['source_row'])
        if casting_impregnation_inputs is not None or casting_constituent_inputs is not None:
            row_lookup = {'spec': spec, 'pdf_page': pdf_page, 'row_in_block': row_in_block, 'row_verified': row_verified}
            if casting_impregnation_inputs is not None:
                result['note52_casting_impregnation_review'] = self.review_ix1a_casting_impregnation(row_lookup=row_lookup, **casting_impregnation_inputs)
            if casting_constituent_inputs is not None:
                result['note53_casting_constituents_review'] = self.review_ix1a_casting_constituents(row_lookup=row_lookup, **casting_constituent_inputs)
        notes = result.get('note_evidence', {}).get('numbered_notes', [])
        if 'note_evidence' not in result and result['source_row'] is not None:
            notes = self._ix_stress_note_evidence(result['source_row'], [])['numbered_notes']
        tensile_note = next((note for note in notes if note['label'] in _piping_reference('b3112.snapshot:6146:72')), None)
        note16 = next((note for note in notes if note['label'] == '16'), None)
        if note16 is not None:
            from b3112.ix1a_material_notes import ix1a_note16_pipe_tensile_basis
            basis = ix1a_note16_pipe_tensile_basis(**note16_pipe_inputs or {})
            result['note16_pipe_tensile_basis'] = {**basis, 'source_note': note16}
        if tensile_note is not None:
            from b3112.ix1a_material_notes import ix1a_thick_material_tensile_basis
            basis = ix1a_thick_material_tensile_basis(note_label=tensile_note['label'], **thick_material_inputs or {})
            result['thick_material_tensile_basis'] = {**basis, 'source_note': tensile_note}
        note21 = next((note for note in notes if note['label'] == '21'), None)
        if note21 is not None:
            strength = result['tabulated_strengths']['strengths']['yield']
            result['note21_yield_strength_basis'] = {'basis': 'similar_material_yield_strengths', 'tabulated_yield_ksi': strength['value_ksi'], 'source_yield_words': strength['source_words'], 'source_note': note21}
        note43 = next((note for note in notes if note['label'] == '43'), None)
        if note43 is not None:
            from fractions import Fraction
            text = ''.join((line['raw_text'] for line in note43['lines']))
            match = re.search('(\\d+)%ofthoseforthecorrespondingcorematerial', text)
            if match is None:
                raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:6128:33'))
            result['note43_tabulated_stress_basis'] = {'fraction_of_core_material_stress': Fraction(int(match[_piping_reference_rc3('rc3:b3112.snapshot:6130:71')]), _piping_reference_rc3('rc3:b3112.snapshot:6130:76')), 'source_note': note43}
        note42 = next((note for note in notes if note['label'] == '42'), None)
        if note42 is not None:
            from b3112.ix1a_material_notes import note42_impact_test_temperature
            impact = note42_impact_test_temperature(**note42_plate_inputs or {})
            proof = self._linked_rule_evidence('review_ip_allowable_stress', 'note42_impact_test_temperature', {'limits': impact, 'source_lines': {'IX-4': []}}, note42_plate_inputs or {})
            result['note42_impact_test_temperature'] = {**impact, 'source_note': note42, 'rule_evidence': proof}
        if graphitization_inputs is not None:
            result['graphitization_reviews'] = [self._review_ix1a_graphitization_note(note, temperature_f, graphitization_inputs) for note in notes if note['label'] in _piping_reference('b3112.snapshot:6193:54')]
        note49 = next((item for item in notes if item['label'] == '49'), None)
        if note49 is not None:
            self._apply_ix1a_note49(result, note49, temperature_f, heat_treatment)
        nonpressure_notes = {note['label']: note for note in notes if note['label'] in _piping_reference('b3112.snapshot:6198:87')}
        if nonpressure_notes:
            if row_verified is True:
                result['allowable_stress_psi'] = None
                result['status'] = 'stress_material_use_prohibited'
            result['nonpressure_only_source_notes'] = list(nonpressure_notes.values())
        if '46' in nonpressure_notes:
            proof = self._linked_rule_evidence('review_ip_allowable_stress', 'review_ip_allowable_stress', {'limits': {'status': result['status'], 'pressure_use_permitted': False if row_verified is True else None}, 'source_lines': {'IX-4': []}}, {})
            if proof:
                result['nonpressure_only_evidence'] = proof[0]['requirement']
                result['nonpressure_only_rule_evidence'] = proof
        note40 = next((note for note in notes if note['label'] == '40'), None)
        if note40 is not None:
            from b3112.ix1a_material_notes import review_note40_killed_steel
            finding = review_note40_killed_steel(temperature_f=temperature_f, killed_steel_advantages_considered=killed_steel_advantages_considered)
            result['note40_killed_steel_review'] = {'finding': finding, 'source_note': note40, 'referenced_clause_lines': self._gr214_material_source_spans()['(2)(-c)']}
        note37 = next((note for note in notes if note['label'] == '37'), None)
        if note37 is not None:
            from b3112.ix1a_material_notes import review_note37_thermal_instability
            finding = review_note37_thermal_instability(temperature_f=temperature_f)
            result['note37_thermal_instability_review'] = {'finding': finding, 'source_note': note37}
        material_findings = []
        note32 = next((note for note in notes if note['label'] == '32'), None)
        if note32 is not None:
            result['note32_fabrication_review'] = {**fabrication, 'source_note': note32}
            if fabrication['declarations_supplied']:
                material_findings.extend(fabrication['findings'])
        family = (result['source_row'] or {}).get('material_family')
        if family is not None and '(7)' in family['source_heading']['text']:
            word = family['source_heading']
            heading = {'kind': 'word', 'ordinal': word['ordinal'], 'bbox': [word[key] for key in ('x0', 'top', 'x1', 'bottom')], 'payload': word}
            result['note7_stress_typography'] = self._ix1a_stress_typography(result, heading)
            if '(6)' in word['text'] and austenitic_grade is True:
                from b3112.ix1a_material_notes import review_note6_final_heat_treatment
                note6, = (note for note in self.stress_notes('IX-1A') if note['group'] == 'numbered' and note['label'] == '6')
                finding = review_note6_final_heat_treatment(final_heat_treatment_conforms=final_heat_treatment_conforms)
                proof = self._linked_rule_evidence('review_ip_allowable_stress', 'review_note6_final_heat_treatment', {'findings': (finding,), 'source_lines': {'IX-4': []}}, {})
                result['note6_final_heat_treatment_review'] = {'finding': finding, 'source_note': note6, 'source_group_heading': heading, 'rule_evidence': proof, 'source_requirements': self.requirements(table_label='IX-1A', candidate_id=_piping_reference_rc3('rc3:b3112.snapshot:6209:58'))}
                if result['status'] == 'met' and finding.status != 'met':
                    result.update(status='stress_evidence_required' if final_heat_treatment_conforms is None else 'stress_cell_requires_review', allowable_stress_psi=None)
        note14 = next((note for note in notes if note['label'] == '14'), None)
        if note14 is not None:
            from b3112.ix1a_material_notes import review_note14_thickness
            words = result['source_row']['size_cell']['source_words']
            printed_size = words[0]['text'] if len(words) == 1 else None
            review = review_note14_thickness(printed_size=printed_size, thickness_in=note14_thickness_in)
            result['note14_thickness_review'] = {**review, 'source_size_words': words, 'source_note': note14}
            material_findings.append(review['finding'])
        note28 = next((note for note in notes if note['label'] == '28'), None)
        if note28 is not None and welded_construction is not None:
            from b3112.gr52_operations import _work_control_finding
            words = result['source_row']['temper_cell']['source_words']
            suitable_basis = None
            if len(words) == 1:
                temper = words[0]['text']
                suitable_basis = 'O' in temper.split(',') or temper.endswith('wld.')
            finding = _work_control_finding('welded_aluminum_stress_basis_matches_row', _piping_reference_rc3('rc3:b3112.snapshot:6234:60'), welded_construction, suitable_basis, page=216)
            result['note28_welded_construction_review'] = {'finding': finding, 'source_temper_words': words, 'source_note': note28}
            if welded_construction is True and suitable_basis is False:
                result['note28_welded_construction_review']['candidate_rows'] = self._ix1a_welded_aluminum_candidates(result['source_row'], temper)
            material_findings.append(finding)
        note41 = next((note for note in notes if note['label'] == '41'), None)
        if note41 is not None and material_temper is not None:
            from b3112.ix1a_material_notes import review_note41_temper
            words = result['source_row']['temper_cell']['source_words']
            review = review_note41_temper(material_temper=material_temper, printed_temper=words[0]['text'] if len(words) == 1 else None)
            finding = review['finding']
            proof = self._linked_rule_evidence('review_ip_allowable_stress', 'review_note41_temper', {'findings': (finding,), 'source_lines': {'IX-4': []}}, {})
            result['note41_temper_review'] = {**review, 'source_temper_words': words, 'source_note': note41, 'rule_evidence': proof}
            material_findings.append(finding)
        note45 = next((note for note in notes if note['label'] == '45'), None)
        if note45 is not None:
            from b3112.ix1a_material_notes import review_note45_clad_plate_thickness
            review = review_note45_clad_plate_thickness(**clad_plate_inputs or {})
            result['note45_clad_plate_review'] = {**review, 'source_note': note45}
            material_findings.append(review['finding'])
        note36 = next((note for note in notes if note['label'] == '36'), None)
        if note36 is not None:
            from b3112.ix1a_material_notes import review_note36_pipe_condition
            findings = review_note36_pipe_condition(**pipe_manufacturing_inputs or {})
            result['note36_pipe_manufacturing_review'] = {'findings': findings, 'source_note': note36}
            material_findings.extend(findings)
        note35 = next((note for note in notes if note['label'] == '35'), None)
        if note35 is not None:
            from b3112.ix1a_material_notes import review_note35_operating_temperature
            finding = review_note35_operating_temperature(maximum_operating_temperature_f=maximum_operating_temperature_f)
            result['note35_operating_temperature_review'] = {'finding': finding, 'source_note': note35}
            material_findings.append(finding)
        note54 = next((note for note in notes if note['label'] == '54'), None)
        if note54 is not None:
            from b3112.ix1a_material_notes import review_note54_austenitic_grade
            finding = review_note54_austenitic_grade(austenitic_grade=austenitic_grade)
            result['note54_austenitic_grade_review'] = {'finding': finding, 'source_note': note54}
            material_findings.append(finding)
        note15 = next((note for note in notes if note['label'] == '15'), None)
        if note15 is not None:
            from b3112.ix1a_material_notes import review_note15_tensile_verification
            findings = review_note15_tensile_verification(**tensile_test_inputs or {})
            proof = self._linked_rule_evidence('review_ip_allowable_stress', 'review_note15_tensile_verification', {'findings': findings, 'source_lines': {'IX-4': []}}, tensile_test_inputs or {})
            result['note15_tensile_test_review'] = {'findings': findings, 'source_note': note15, 'rule_evidence': proof}
            material_findings.extend(findings)
        note33 = next((note for note in notes if note['label'] == '33'), None)
        if note33 is not None:
            from b3112.ix1a_material_notes import review_note33_die_forging
            finding = review_note33_die_forging(die_forged=die_forged)
            result['note33_die_forging_review'] = {'finding': finding, 'source_note': note33}
            material_findings.append(finding)
        note22 = next((note for note in notes if note['label'] == '22'), None)
        if note22 is not None:
            from b3112.ix1a_material_notes import note22_carbide_precipitation
            review = note22_carbide_precipitation(material_carbon_percent=material_carbon_percent)
            result['note22_carbide_precipitation_review'] = {**review, 'source_note': note22, 'referenced_clause_lines': self._gr214_austenitic_source()[_piping_reference_rc3('rc3:b3112.snapshot:6318:108')]}
            if note22_exposure_inputs is not None:
                result['note22_carbide_precipitation_review']['exposure_review'] = self.review_gr_fluid_service_material('austenitic_sensitization', pressure_containing=True, austenitic_stainless=True, **note22_exposure_inputs)
        carbon_notes = [note for note in notes if note['label'] in _piping_reference('b3112.snapshot:6374:67')]
        if carbon_notes:
            from b3112.ix1a_material_notes import review_high_temperature_carbon
            reviews = []
            for note in carbon_notes:
                finding = review_high_temperature_carbon(note_label=note['label'], temperature_f=temperature_f, material_carbon_percent=material_carbon_percent)
                material_findings.append(finding)
                reviews.append({'finding': finding, 'source_note': note})
            result['high_temperature_material_carbon_reviews'] = reviews
        note30 = next((item for item in notes if item['label'] == '30'), None)
        if note30 is not None:
            from b3112.ix1a_material_notes import review_note30_solution_heat_treatment
            finding = review_note30_solution_heat_treatment(temperature_f=temperature_f, solution_heat_treated=solution_heat_treated, gr213_impact_test_met=gr213_impact_test_met)
            proof = self._linked_rule_evidence('review_ip_allowable_stress', 'review_note30_solution_heat_treatment', {'findings': (finding,), 'source_lines': {'IX-4': []}}, {})
            result['note30_solution_heat_treatment_review'] = {'finding': finding, 'source_note': note30, 'rule_evidence': proof}
            material_findings.append(finding)
        note31 = next((item for item in notes if item['label'] == '31'), None)
        if seamless_fitting is not None and type(seamless_fitting) is not bool:
            raise ValueError('seamless_fitting must be bool or None')
        fitting_basis = None
        if note31 is not None:
            from b3112.gr52_operations import _work_control_finding
            if seamless_fitting is True:
                fitting_inputs = dict(seamless_fitting_inputs or {})
                a240_inputs = dict(fitting_inputs.pop('a240_stress_inputs', {}) or {})
                if 'temperature_f' in a240_inputs:
                    raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:6367:37'))
                fitting_review = self.review_ix1a_seamless_fitting(**fitting_inputs)
                if fitting_review['use_basis_minimum_temperature_and_stress']:
                    fitting_review = self.review_ix1a_seamless_fitting(**fitting_inputs, a240_stress_inputs={**a240_inputs, 'temperature_f': temperature_f})
                    fitting_basis = fitting_review['a240_stress_basis_review']
                elif a240_inputs:
                    raise ValueError('The A240 stress basis applies to A276 fitting material')
            else:
                if seamless_fitting_inputs is not None:
                    raise ValueError('Confirm seamless fitting applicability before supplying Note (31) evidence')
                finding = _work_control_finding('seamless_fitting_applicability_resolved', _piping_reference_rc3('rc3:b3112.snapshot:6380:63'), None if seamless_fitting is None else False, None, page=217)
                fitting_review = {'findings': (finding,)}
            result['note31_seamless_fitting_review'] = {**fitting_review, 'source_note': note31}
            material_findings.extend(fitting_review['findings'])
        note29 = next((item for item in notes if item['label'] == '29'), None)
        if note29 is not None:
            from b3112.ix1a_material_notes import review_note29_joined_material
            row = result['source_row']
            anchor = row['source_anchors'][0]
            page_words = self.page_geometry(pdf_page, kind='word') if pdf_page == _piping_reference_rc3('rc3:b3112.snapshot:6392:82') else []
            temper_words = [word for word in page_words if 300 <= word['bbox'][0] < 345 and abs(word['bbox'][1] - anchor['top']) <= 2.25 and re.fullmatch('H\\d+', word['payload']['text'])]
            if row_verified is True and temper_words:
                annealed_stress_basis_verified = False
            finding = review_note29_joined_material(joining_method=joining_method, annealed_stress_basis_verified=annealed_stress_basis_verified)
            proof = self._linked_rule_evidence('review_ip_allowable_stress', 'review_note29_joined_material', {'findings': (finding,), 'source_lines': {'IX-4': []}}, {})
            result['note29_joined_material_review'] = {'finding': finding, 'source_note': note29, 'rule_evidence': proof}
            if temper_words:
                result['note29_joined_material_review']['source_temper_words'] = temper_words
                if joining_method in {'welded', 'brazed', 'soldered'}:
                    result['note29_joined_material_review']['annealed_row_candidates'] = self._ix1a_annealed_row_candidates(row, page_words)
            material_findings.append(finding)
        for note in notes:
            if note['label'] in _piping_reference('b3112.snapshot:6460:32'):
                review = self._review_ix1a_high_temperature_heat_treatment(note, temperature_f, high_temperature_heat_treatment_inputs or {})
                result.setdefault('high_temperature_heat_treatment_reviews', []).append(review)
                material_findings.extend(review['findings'])
        note55 = next((item for item in notes if item['label'] == '55'), None)
        if note55 is not None:
            from b3112.ix1a_material_notes import review_note55_furnace_butt_weld
            finding = review_note55_furnace_butt_weld(furnace_butt_welded=furnace_butt_welded)
            proof = self._linked_rule_evidence('review_ip_allowable_stress', 'review_note55_furnace_butt_weld', {'findings': (finding,), 'source_lines': {'IX-4': []}}, {})
            result['note55_weld_process_review'] = {'finding': finding, 'source_note': note55, 'rule_evidence': proof}
            material_findings.append(finding)
        note44 = next((item for item in notes if item['label'] == '44'), None)
        if note44 is not None:
            from b3112.ix1a_material_notes import review_note44_pipe_heat_treatment
            from b3112.gr52_operations import _both_conditions
            cycle_review = None
            if gr36_pwht_inputs is not None:
                if gr36_heat_treatment_requirements_met is not None:
                    raise ValueError('Provide either detailed GR-3.6 review inputs or a summary')
                basis_inputs = gr36_pwht_inputs['basis_inputs']
                if basis_inputs.get('part', 'IP') != 'IP':
                    raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:6441:37'))
                cycle_review = self.review_postweld_heat_treatment(**{**gr36_pwht_inputs, 'basis_inputs': {**basis_inputs, 'part': 'IP'}})
                statuses = {item.status for item in cycle_review['findings']}
                cycle_met = False if 'not_met' in statuses else True if statuses == {'met'} else None
                gr36_heat_treatment_requirements_met = _both_conditions(cycle_met, other_gr36_requirements_met)
            finding = review_note44_pipe_heat_treatment(gr36_heat_treatment_requirements_met=gr36_heat_treatment_requirements_met)
            proof = self._linked_rule_evidence('review_ip_allowable_stress', 'review_note44_pipe_heat_treatment', {'findings': (finding,), 'source_lines': {'IX-4': []}}, {})
            result['note44_heat_treatment_review'] = {'finding': finding, 'source_note': note44, 'referenced_clause': 'GR-3.6', 'rule_evidence': proof}
            if cycle_review is not None:
                result['note44_heat_treatment_review']['pwht_cycle_review'] = cycle_review
            material_findings.append(finding)
        note13 = next((item for item in notes if item['label'] == '13'), None)
        if note13 is not None:
            from b3112.ix1a_material_notes import review_note13_radiography
            finding = review_note13_radiography(radiography_after_heat_treatment=radiography_after_heat_treatment)
            proof = self._linked_rule_evidence('review_ip_allowable_stress', 'review_note13_radiography', {'findings': (finding,), 'source_lines': {'IX-4': []}}, {})
            result['note13_radiography_review'] = {'finding': finding, 'source_note': note13, 'rule_evidence': proof}
            material_findings.append(finding)
        note = next((item for item in notes if item['label'] == '48'), None)
        if note is not None:
            from fractions import Fraction
            from b3112.ix1a_material_notes import review_note48_weld_carbon
            requirement, = self.requirements(table_label='IX-1A', candidate_id='30da4236f16b84d7f3becaf0')
            match = re.search(_piping_reference_rc3('rc3:b3112.snapshot:6477:30'), requirement['raw_text'])
            if match is None:
                raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:6480:33'))
            limits = {'trigger_f': int(match[_piping_reference_rc3('rc3:b3112.snapshot:6481:45')]), 'minimum_carbon_percent': Fraction(match[_piping_reference_rc3('rc3:b3112.snapshot:6481:91')])}
            finding = review_note48_weld_carbon(temperature_f=temperature_f, weld_carbon_percent=weld_carbon_percent, **limits)
            proof = self._linked_rule_evidence('review_ip_allowable_stress', 'review_note48_weld_carbon', {'findings': (finding,), 'source_lines': {requirement['clause_id']: []}}, {})
            result['note48_weld_carbon_review'] = {'finding': finding, 'source_note': note, 'requirement': requirement, 'limits': limits, 'rule_evidence': proof}
            material_findings.append(finding)
        if material_findings:
            result['material_condition_findings'] = tuple(material_findings)
        statuses = {finding.status for finding in material_findings}
        if result['status'] == 'met' and statuses & {'not_met', 'needs_evidence'}:
            result['allowable_stress_psi'] = None
            result['status'] = 'stress_material_condition_not_met' if 'not_met' in statuses else 'stress_evidence_required'
        note19 = next((note for note in notes if note['label'] == '19'), None)
        if note19 is not None:
            from decimal import Context, localcontext
            review = self.review_ix1a_small_pipe(**small_pipe_inputs or {})
            result['note19_small_pipe_review'] = review
            if result['status'] == 'met':
                factor = review['factor']
                if factor is None:
                    result['allowable_stress_psi'] = None
                    result['status'] = 'stress_evidence_required'
                elif factor != 1:
                    result['note19_small_pipe_review']['unadjusted_stress_psi'] = result['allowable_stress_psi']
                    with localcontext(Context(prec=34)):
                        result['allowable_stress_psi'] *= Decimal(factor.numerator) / Decimal(factor.denominator)
        if fitting_basis is not None and result['status'] != 'stress_material_use_prohibited':
            if 'not_met' in statuses:
                result['allowable_stress_psi'] = None
                result['status'] = 'stress_material_condition_not_met'
            elif row_verified is not True or 'needs_evidence' in statuses or fitting_basis['status'] == 'comparable_row_required':
                result['allowable_stress_psi'] = None
                result['status'] = 'stress_evidence_required'
            else:
                fitting_review = result['note31_seamless_fitting_review']
                original_review = {key: value for key, value in result.items() if key != 'note31_seamless_fitting_review'}
                result = {**fitting_basis, 'note31_seamless_fitting_review': fitting_review, 'note31_original_fitting_row_review': original_review}
        if verified_annealed_row_in_block is not None:
            review = result.get('note29_joined_material_review', {})
            candidates = review.get('annealed_row_candidates', [])
            if type(verified_annealed_row_in_block) is not int or not any((row['row_in_block'] == verified_annealed_row_in_block for row in candidates)):
                raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:6535:33'))
            if row_verified is not True:
                raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:6537:33'))
            if result['status'] == 'stress_material_condition_not_met' and all((finding.status in {'met', 'not_applicable'} or finding.field == 'annealed_stress_basis_verified' for finding in material_findings)):
                replacement = self.review_ip_allowable_stress(spec=spec, pdf_page=pdf_page, row_in_block=verified_annealed_row_in_block, temperature_f=temperature_f, row_verified=True, cell_and_notes_verified=annealed_cell_and_notes_verified, minimum_temperature_met=annealed_minimum_temperature_met, curve_inputs=curve_inputs, weld_carbon_percent=weld_carbon_percent, radiography_after_heat_treatment=radiography_after_heat_treatment, gr36_heat_treatment_requirements_met=gr36_heat_treatment_requirements_met, furnace_butt_welded=furnace_butt_welded, joining_method=joining_method, heat_treatment='annealed', high_temperature_heat_treatment_inputs=high_temperature_heat_treatment_inputs)
                replacement['note29_annealed_substitution'] = {'original_row': result['source_row'], 'review': review}
                return replacement
        if deformation_sensitive is not None and type(deformation_sensitive) is not bool:
            raise ValueError('deformation_sensitive must be bool or None')
        typography = result.get('note7_stress_typography')
        if deformation_sensitive is True and typography is not None:
            cells = typography['cells']
            confirmed = any((cell['italic'] is True or cell['bold'] is True for cell in cells))
            uncertain = not cells or any((cell['italic'] is None or cell['bold'] is None for cell in cells))
            if confirmed:
                advisory = self.deformation_sensitive_stress_options(table_ix1a_stress=result['allowable_stress_psi'], table_y1_yield=table_y1_yield_psi)
                advisory['status'] = 'recommended_options'
            else:
                advisory = {'status': 'typography_requires_review' if uncertain else 'not_applicable', 'source_lines': self._ip_design_stress_paragraph('(c)')}
            result['ip227_deformation_sensitive_review'] = advisory
        if 'note32_fabrication_review' in result:
            item = result['note32_fabrication_review']
            item['checked_stress_psi'] = result['allowable_stress_psi'] if item['status'] == 'met' else None
        return result

    def _ix1a_stress_typography(self, result, heading):
        """Return the numeric glyph evidence for each selected printed cell."""
        note, = (note for note in self.stress_notes('IX-1A') if note['group'] == 'numbered' and note['label'] == '7')
        cells = result.get('interpolation', {}).get('source_cells', ())
        if result['source_cell'] is not None:
            cells = (result['source_cell'],)
        pages = {page: self.page_geometry(page, kind='char') for page in {cell['pdf_page'] for cell in cells}}
        evidence = []
        for cell in cells:
            digits = [glyph for glyph in pages[cell['pdf_page']] if glyph['payload']['text'].isdigit() and any((word['x0'] - 0.2 <= glyph['bbox'][0] <= glyph['bbox'][2] <= word['x1'] + 0.2 and word['top'] - 0.2 <= glyph['bbox'][1] <= glyph['bbox'][3] <= word['bottom'] + 0.2 for word in cell['source_words']))]
            fonts = sorted({glyph['payload']['fontname'] for glyph in digits})
            italic = all(('Italic' in font for font in fonts)) if fonts else None
            if fonts and all(('Bold' in font for font in fonts)):
                bold = True
            elif fonts and all(('Normal' in font for font in fonts)):
                bold = False
            else:
                bold = None
            evidence.append({'pdf_page': cell['pdf_page'], 'temperature_f': cell['temperature_f'], 'glyphs': digits, 'fonts': fonts, 'italic': italic, 'bold': bold, 'exceeds_two_thirds_expected_yield': True if italic else None, 'equals_ninety_percent_expected_yield': True if bold else None})
        return {'cells': evidence, 'source_note': note, 'source_group_heading': heading, 'referenced_clause': self.clause('IP-2.2.7')}

    def review_ix1a_welded_aluminum_substitution(self, *, original_lookup, candidate_pdf_page, candidate_row_in_block, candidate_evidence):
        """See the public API and extraction documentation."""
        candidate_evidence = dict(candidate_evidence)
        original_thickness = original_lookup.get('note14_thickness_in')
        candidate_thickness = candidate_evidence.get('note14_thickness_in')
        if original_thickness is not None and candidate_thickness is not None and (original_thickness != candidate_thickness):
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:6618:29'))
        thickness = original_thickness if original_thickness is not None else candidate_thickness
        if thickness is not None:
            original_lookup = {**original_lookup, 'note14_thickness_in': thickness}
            candidate_evidence['note14_thickness_in'] = thickness
        original = self.review_ip_allowable_stress(**original_lookup, welded_construction=True)
        review = original.get('note28_welded_construction_review', {})
        matches = [candidate for candidate in review.get('candidate_rows', ()) if candidate['pdf_page'] == candidate_pdf_page and candidate['row_in_block'] == candidate_row_in_block]
        if len(matches) != 1:
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:6630:29'))
        if original_lookup.get('row_verified') is not True:
            raise ValueError('Verify the original IX-1A row before substituting its welded stress basis')
        candidate, = matches
        result = self.review_ip_allowable_stress(spec=candidate['spec'], pdf_page=candidate['pdf_page'], row_in_block=candidate['row_in_block'], temperature_f=original_lookup['temperature_f'], welded_construction=True, **candidate_evidence)
        retained = tuple((finding for finding in original.get('material_condition_findings', ()) if finding is not review['finding']))
        statuses = {finding.status for finding in retained}
        if original['status'] in {'stress_material_use_prohibited', 'stress_temperature_prohibited'}:
            result.update(status=original['status'], allowable_stress_psi=None)
        elif result['status'] == 'met' and statuses & {'not_met', 'needs_evidence'}:
            result.update(status='stress_material_condition_not_met' if 'not_met' in statuses else 'stress_evidence_required', allowable_stress_psi=None)
        return {**result, 'note28_substitution': {'original_review': original, 'selected_candidate': candidate, 'retained_material_findings': retained}}

    def _ix1a_welded_aluminum_candidates(self, row, temper):
        if not re.fullmatch('[HT]\\d+', temper):
            return []
        group = row.get('product_group')
        alloy = row['grade_cell']['printed_grade']
        if not group or not alloy:
            return []
        matches = []
        for candidate in self.stress_rows('IX-1A', spec=row['spec_token']):
            page = candidate['pdf_pages'][0]
            candidate_group = candidate.get('product_group')
            if not candidate_group or candidate_group['group'] != group['group']:
                continue
            words = candidate['temper_cell']['source_words']
            if candidate['grade_cell']['printed_grade'] != alloy or len(words) != 1:
                continue
            word, = words
            label = word['text']
            if 'O' in label.split(',') if temper.startswith('H') else label.endswith('wld.') and temper in label.removesuffix('wld.').split(','):
                matches.append({'spec': row['spec_token'], 'pdf_page': page, 'row_in_block': candidate['row_in_block'], 'product_group': candidate_group, 'source_temper_word': {'pdf_page': page, 'kind': 'word', 'ordinal': word['ordinal'], 'bbox': [word[key] for key in ('x0', 'top', 'x1', 'bottom')], 'payload': word}})
        return matches

    def _ix1a_annealed_row_candidates(self, row, page_words):

        def row_words(candidate):
            top = candidate['source_anchors'][0]['top']
            return [word for word in page_words if abs(word['bbox'][1] - top) <= 2.25]

        def material_key(words):
            return tuple((word['payload']['text'] for word in words if word['bbox'][0] < 300))
        key = material_key(row_words(row))
        page = row['pdf_pages'][0]
        matches = []
        for candidate in self.stress_rows('IX-1A', spec=row['spec_token']):
            if candidate['pdf_pages'][0] != page:
                continue
            words = row_words(candidate)
            tempers = [word for word in words if 300 <= word['bbox'][0] < 345 and re.fullmatch('O\\d+(?:,O\\d+)*', word['payload']['text'])]
            if tempers and material_key(words) == key:
                matches.append({'spec': row['spec_token'], 'pdf_page': page, 'row_in_block': candidate['row_in_block'], 'source_temper_words': tempers})
        return matches

    def _review_ix1a_high_temperature_heat_treatment(self, note, temperature_f, inputs):
        from b3112.ix1a_material_notes import review_high_temperature_heat_treatment
        label = note['label']
        text = ''.join((''.join(line['raw_text'].split()) for line in note['lines']))
        temperatures = re.findall('\\(([\\d,]+)(?:°|�+)F\\)', text)
        if len(temperatures) != 2:
            raise ValueError(f"{_piping_reference_rc3('rc3:b3112.snapshot:6707:31:f0')}{label})")
        trigger, minimum = (int(value.replace(',', '')) for value in temperatures)
        findings = review_high_temperature_heat_treatment(note_label=label, temperature_f=temperature_f, trigger_f=trigger, minimum_treatment_f=minimum, **inputs)
        proof = self._linked_rule_evidence('review_ip_allowable_stress', 'review_high_temperature_heat_treatment', {'findings': findings, 'source_lines': {'IX-4': []}}, inputs)
        return {'findings': findings, 'trigger_f': trigger, 'minimum_treatment_f': minimum, 'source_note': note, 'rule_evidence': proof}

    def _review_ix1a_graphitization_note(self, note, temperature_f, inputs):
        from b3112.ix1a_material_notes import review_graphitization_note
        candidates = _piping_reference('b3112.snapshot:6769:21')
        candidate_id = candidates[note['label']]
        requirement, = self.requirements(table_label='IX-1A', candidate_id=candidate_id)
        match = re.search(_piping_reference_rc3('rc3:b3112.snapshot:6725:26'), requirement['raw_text'])
        if match is None:
            raise ValueError('Could not read the graphitization temperature in IX-1A')
        threshold_c, threshold = map(int, match.groups())
        item = _piping_reference('b3112.snapshot:6776:15')[note['label']]
        spans = self._gr214_material_source_spans()
        gr_limits = self._gr214_above_temperature_limits(spans, (item,))
        reference = {'clause_id': 'GR-2.1.4', 'item': f'(b){item}', 'source_lines': spans[item], 'temperature_thresholds': {'C': gr_limits['C'][_piping_reference_rc3('rc3:b3112.snapshot:6733:68')], 'F': gr_limits['F'][_piping_reference_rc3('rc3:b3112.snapshot:6733:92')]}, 'thresholds_match': (threshold_c, threshold) == (gr_limits['C'][_piping_reference_rc3('rc3:b3112.snapshot:6734:85')], gr_limits['F'][_piping_reference_rc3('rc3:b3112.snapshot:6734:104')])}
        finding = review_graphitization_note(note_label=note['label'], temperature_f=temperature_f, threshold_f=threshold, **inputs)
        proof = self._linked_rule_evidence('review_ip_allowable_stress', 'review_graphitization_note', {'findings': (finding,), 'source_lines': {requirement['clause_id']: []}}, inputs, candidate_ids={candidate_id})
        return {'finding': finding, 'threshold_f': threshold, 'source_note': note, 'referenced_clause': reference, 'rule_evidence': proof}

    def _apply_ix1a_note49(self, result, note, temperature_f, heat_treatment):
        from b3112.ix1a_material_notes import review_note49_annealed_stress
        text = ''.join((''.join(line['raw_text'].split()) for line in note['lines']))
        match = re.search(_piping_reference_rc3('rc3:b3112.snapshot:6749:26'), text)
        if match is None:
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:6751:29'))
        threshold, printed_temperature = (int(value.replace(',', '')) for value in match.groups()[:2])
        stress = Decimal(match[_piping_reference_rc3('rc3:b3112.snapshot:6753:31')]) * 1000
        review = review_note49_annealed_stress(temperature_f=temperature_f, heat_treatment=heat_treatment, temperature_threshold_f=threshold, printed_temperature_f=printed_temperature, printed_annealed_stress_psi=stress)
        proof = self._linked_rule_evidence('review_ip_allowable_stress', 'review_note49_annealed_stress', {'limits': review, 'source_lines': {'IX-4': []}}, {})
        result['note49_annealed_stress_review'] = {**review, 'source_note': note, 'rule_evidence': proof}
        if review['applies'] and result['status'] == 'met':
            if review['status'] == 'printed_match':
                result['allowable_stress_psi'] = stress
            else:
                result['allowable_stress_psi'] = None
                result['status'] = 'temperature_requires_separate_review'

    def review_ix4_a194_nut_temperature(self, *, grade, **inputs):
        """Review A194 nut temperature limits and return IX-4 source notes."""
        grade = grade.strip().upper()
        rows = list(self._records('ix4_a194_nut_limits', grade=grade))
        if not rows:
            raise ValueError('Select a grade listed in IX-4 Note (10)')
        row, = rows
        return self._review_ix4_a194_nut_limit(row, **inputs)

    def _review_ix4_a194_nut_limit(self, row, **inputs):
        from b3112.ix4_nut_temperature import L7_THRESHOLDS, NOTE9_CONDITIONS, review_a194_nut_temperature
        grade = row['grade']
        threshold = row.get('l7_threshold', L7_THRESHOLDS.get(grade))
        note9_condition = row.get('note9_condition', NOTE9_CONDITIONS.get(grade))
        review = review_a194_nut_temperature(grade=grade, grade_limits={grade: (row['limits_c'], row['limits_f'])}, l7_thresholds={} if threshold is None else {grade: threshold}, note9_conditions={} if note9_condition is None else {grade: note9_condition}, **inputs)
        labels = _piping_reference('b3112.snapshot:6837:17') if note9_condition is not None else {_piping_reference_rc3('rc3:b3112.snapshot:6790:98')}
        candidate_ids = set()
        if threshold is not None:
            candidate_ids.add('c4af8fc0a839411cdc8e3ce1')
        if note9_condition is not None:
            candidate_ids.add('f4b82f6077bd4aeb82a1003e')
        proof = self._linked_rule_evidence('review_ix4_a194_nut_temperature', 'review_a194_nut_temperature', {'limits': review, 'source_lines': {'IX-4': []}}, {}, candidate_ids=candidate_ids) if candidate_ids else []
        return {'review': review, 'source_notes': [note for note in self.stress_notes('IX-4') if note['label'] in labels], 'source_limit_row': row, 'rule_evidence': proof}

    def review_ix4_thread_root_hardness(self, *, row_lookup=None, **inputs):
        """Return thread-root hardness findings and IX-4 Note (13) evidence."""
        from fractions import Fraction
        from b3112.ix4_thread_hardness import review_thread_root_hardness
        row_evidence = None
        if row_lookup is not None:
            if inputs.get('note_applies') is not None:
                raise ValueError('Provide either an IX-4 row lookup or manual Note (13) applicability')
            row_evidence = self._ix4_thread_root_hardness_row(**row_lookup)
            inputs['note_applies'] = row_evidence['note_applies']
        note, = (note for note in self.stress_notes('IX-4') if note['label'] == '13')
        lines = [''.join(line['raw_text'].split()) for line in note['lines']]
        hardness = re.search('maximumhardnessshallbeRockwellC(\\d+)', lines[0])
        flat = re.search('flatareaatleast(\\d+)mm\\((\\d+)⁄in\\.\\)', lines[1])
        if hardness is None or flat is None or (not lines[2].isdigit()) or (int(lines[2]) == 0):
            raise ValueError('Could not read the hardness and flat width criteria from IX-4 Note (13)')
        widths = {'mm': int(flat[_piping_reference_rc3('rc3:b3112.snapshot:6821:33')]), 'in': Fraction(int(flat[_piping_reference_rc3('rc3:b3112.snapshot:6821:62')]), int(lines[_piping_reference_rc3('rc3:b3112.snapshot:6821:77')]))}
        limits = {'maximum_hardness_hrc': int(hardness[_piping_reference_rc3('rc3:b3112.snapshot:6822:55')]), 'minimum_flat_widths': widths}
        findings = review_thread_root_hardness(**{**inputs, **limits})
        proof = self._linked_rule_evidence('review_ix4_thread_root_hardness', 'review_thread_root_hardness', {'findings': findings, 'source_lines': {'IX-4': []}}, inputs)
        return {'findings': findings, 'rule_evidence': proof, 'row_evidence': row_evidence, 'source_note': note, 'limits': limits}

    def _ix4_thread_root_hardness_row(self, *, spec, pdf_page, row_in_block, row_verified=None):
        if row_verified is not None and type(row_verified) is not bool:
            raise ValueError('row_verified must be bool or None')
        rows = [row for row in self.stress_rows('IX-4', spec=spec.strip().upper()) if row['pdf_pages'][0] == pdf_page and row['row_in_block'] == row_in_block]
        if len(rows) != 1:
            return {'status': 'ambiguous' if rows else 'no_match', 'note_applies': None, 'source_row': None, 'note_references': []}
        row, = rows
        references = [ref for ref in self._ix_stress_note_evidence(row, [])['row_references'] if ref['target_note'] == '13']
        return {'status': 'row_verified' if row_verified is True else 'needs_evidence', 'note_applies': bool(references) if row_verified is True else None, 'source_row': row, 'note_references': references}

    def review_ix4_bolting_stress_by_diameter(self, *, spec, printed_grade, diameter_in, temperature_f, hex_stock=None, hex_size_in=None, printed_temper=None, verified_row=None, material_family=None, **evidence):
        """Evaluate a unique diameter match or a caller-verified (page, row) candidate."""
        selection = self.select_ix4_bolting_rows(spec=spec, printed_grade=printed_grade, diameter_in=diameter_in, hex_stock=hex_stock, hex_size_in=hex_size_in, printed_temper=printed_temper, material_family=material_family)
        matches = selection['matches']
        if verified_row is not None:
            if not isinstance(verified_row, (tuple, list)) or len(verified_row) != 2 or any((type(value) is not int or value < 1 for value in verified_row)):
                raise ValueError('Provide verified_row as a PDF page and row number')
            if evidence.get('row_verified') is not True:
                raise ValueError('Confirm row_verified before using verified_row')
            matches = [row for row in (*matches, *selection['rows_requiring_review']) if (row['pdf_pages'][_piping_reference_rc3('rc3:b3112.snapshot:6864:37')], row['row_in_block']) == tuple(verified_row)]
            if len(matches) != 1:
                raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:6867:33'))
            selection['verified_row'] = tuple(verified_row)
        elif selection['rows_requiring_review'] or len(matches) > 1:
            return {'status': 'row_selection_requires_review', 'design_stress_psi': None, 'selection': selection, 'multiple_diameter_matches': len(matches) > _piping_reference_rc3('rc3:b3112.snapshot:6871:64')}
        if not matches:
            return {'status': 'no_match', 'design_stress_psi': None, 'selection': selection}
        row, = matches
        review = self.review_ip_bolting_design_stress(spec=row['spec_token'], pdf_page=row['pdf_pages'][0], row_in_block=row['row_in_block'], temperature_f=temperature_f, **evidence)
        return {**review, 'selection': selection}

    def review_ip_bolting_design_stress(self, *, spec, pdf_page, row_in_block, temperature_f, row_verified=None, cell_and_notes_verified=None, minimum_temperature_met=None, carbon_percent=None, note9_impact_test_met=None, l7_impact_test_met=None, prior_service_maximum_f=None, room_temperature_service=None, verified_note8_threshold_f=None, thread_root_hardness_inputs=None, note6_leakage_inputs=None, note14_temper_inputs=None, note12_service_suitability_verified=None):
        """Resolve IX-4 stress cells and attach product temperature and hardness reviews."""
        result = self._review_ix_stress('IX-4', spec=spec, pdf_page=pdf_page, row_in_block=row_in_block, temperature_f=temperature_f, row_verified=row_verified, cell_and_notes_verified=cell_and_notes_verified, minimum_temperature_met=minimum_temperature_met)
        result['design_stress_psi'] = result.pop('allowable_stress_psi')
        if result.get('violated_minimum_temperature_limits') or result.get('exceeded_double_bar_limits'):
            values = {key: result[key] for key in ('status', 'violated_minimum_temperature_limits', 'exceeded_double_bar_limits') if key in result}
            proof = self._linked_rule_evidence('review_ip_bolting_design_stress', 'review_ip_bolting_design_stress', {'limits': values, 'source_lines': {'IX-4': []}}, {})
            if proof:
                result['temperature_limit_evidence'] = proof[0]['requirement']
                result['temperature_limit_rule_evidence'] = proof
        source_row = result['source_row']
        if source_row is not None:
            result['tabulated_strengths'] = self._ix_strengths_from_row(source_row)
        if thread_root_hardness_inputs is not None:
            result['thread_root_hardness_review'] = self.review_ix4_thread_root_hardness(row_lookup={'spec': spec, 'pdf_page': pdf_page, 'row_in_block': row_in_block, 'row_verified': row_verified}, **thread_root_hardness_inputs)
        notes = result.get('note_evidence', {}).get('numbered_notes', [])
        if note14_temper_inputs is not None:
            note = next((note for note in notes if note['label'] == '14'), None)
            if note is not None:
                result['note14_temper_review'] = self._review_ix4_note14_temper(note, note14_temper_inputs)
        if note6_leakage_inputs is not None:
            from b3112.ix4_service_history import review_note6_leakage
            note = next((note for note in notes if note['label'] == '6'), None)
            if note is not None:
                findings = review_note6_leakage(**note6_leakage_inputs)
                proof = self._linked_rule_evidence('review_ip_bolting_design_stress', 'review_note6_leakage', {'findings': findings, 'source_lines': {'IX-4': []}}, note6_leakage_inputs)
                result['note6_leakage_review'] = {'findings': findings, 'source_note': note, 'rule_evidence': proof}
        for note in notes:
            if note['label'] == '12':
                from b3112.ix4_service_history import review_note12_alloy_suitability
                review = review_note12_alloy_suitability(temperature_f=temperature_f, service_suitability_verified=note12_service_suitability_verified)
                proof = self._linked_rule_evidence('review_ip_bolting_design_stress', 'review_note12_alloy_suitability', {**review, 'source_lines': {'IX-4': []}}, {})
                result['note12_suitability_review'] = {**review, 'source_note': note, 'rule_evidence': proof}
            if note['label'] == '8':
                result['note8_service_review'] = self._review_ix4_note8_service(note, source_row, prior_service_maximum_f, room_temperature_service, verified_note8_threshold_f)
        if source_row is not None and source_row['spec_token'] == 'A194':
            reviews = {}
            for limit in self._records('ix4_a194_nut_limits'):
                product_row = limit.get('source_product_row')
                if product_row is None or (product_row['pdf_page'], product_row['row_in_block']) != (pdf_page, row_in_block):
                    continue
                grade = limit['grade']
                reviews[grade] = self._review_ix4_a194_nut_limit(limit, unit='F', metal_temperature=temperature_f, carbon_percent=carbon_percent, note9_impact_test_met=note9_impact_test_met, l7_impact_test_met=l7_impact_test_met)
            result['product_temperature_reviews'] = reviews
        return result

    def _review_ix4_note14_temper(self, note, inputs):
        from b3112.ix4_service_history import review_note14_temper
        text = ''.join((''.join(line['raw_text'].split()) for line in note['lines']))
        match = re.search(_piping_reference_rc3('rc3:b3112.snapshot:6963:26'), text)
        if match is None:
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:6965:29'))
        tempers = re.findall('T\\d+', match[1])
        findings = review_note14_temper(**{**inputs, 'stress_relieved_tempers': tempers})
        proof = self._linked_rule_evidence('review_ip_bolting_design_stress', 'review_note14_temper', {'findings': findings, 'source_lines': {'IX-4': []}}, inputs)
        return {'findings': findings, 'stress_relieved_tempers': tempers, 'source_note': note, 'rule_evidence': proof}

    def _review_ix4_note8_service(self, note, row, prior_service_maximum_f, room_temperature_service, verified_note8_threshold_f):
        from b3112.ix4_service_history import review_note8_service
        minimum = row.get('minimum_temperature_cell')
        markers = [cell for cell in row['cells'] if '|' in cell['marks']]
        if minimum and '|' in minimum['source_word']['text']:
            markers.insert(0, minimum)
        review = review_note8_service(candidate_thresholds_f=[marker.get('temperature_f', marker.get('minimum_temperature_f')) for marker in markers], prior_service_maximum_f=prior_service_maximum_f, room_temperature_service=room_temperature_service, verified_note8_threshold_f=verified_note8_threshold_f)
        threshold = review['threshold_f']
        values = {**review, 'threshold_f': int(threshold) if threshold is not None else None, 'candidate_thresholds_f': list(map(int, review['candidate_thresholds_f']))}
        proof = self._linked_rule_evidence('review_ip_bolting_design_stress', 'review_note8_service', {'limits': values, 'source_lines': {'IX-4': []}}, {})
        return {**values, 'rule_evidence': proof, 'source_note': note, 'source_markers': markers, 'referenced_clause_lines': self._gr214_ferritic_brittleness_lines()}

    def _gr214_halide_source(self):
        return self._gr214_material_source_spans()['(3)(-a)']

    def _gr214_ferritic_brittleness_lines(self):
        return self._gr214_material_source_spans()['(3)(-c)']

    def _gr214_austenitic_source(self):
        source = self._gr214_material_source_spans()['(3)(-b)']
        return (source, self._gr214_austenitic_ranges(source))

    def _gr214_material_source_spans(self):
        lines = self.clause('GR-2.1.4')['lines']
        from b3112.catalog import CatalogDataError
        starts = [i for i, line in enumerate(lines) if line['raw_text'].startswith(_piping_reference_rc3('rc3:b3112.snapshot:7012:80'))]
        ends = [i for i, line in enumerate(lines) if line['raw_text'].startswith('(c) Cladding')]
        if len(starts) != 1 or len(ends) != 1 or starts[0] >= ends[0]:
            raise CatalogDataError('MATERIAL_SOURCE_BOUNDARY_ERROR', dataset='clause_spans', scope='GR-2.1.4', detail='Expected unique ordered b/c markers')
        start, end = (starts[_piping_reference_rc3('rc3:b3112.snapshot:7016:25')], ends[_piping_reference_rc3('rc3:b3112.snapshot:7016:33')])
        headings = []
        parents = []
        for index in range(start + 1, end):
            match = re.match('\\((\\d+|-[a-z]|-\\d+)\\)', lines[index]['raw_text'])
            if match is None:
                continue
            label = match[1]
            depth = 0 if label.isdigit() else 1 if label[1:].isalpha() else 2
            if depth > len(parents):
                raise CatalogDataError('MATERIAL_SOURCE_HIERARCHY_ERROR', dataset='clause_spans', scope='GR-2.1.4(b)', detail='A material item has no parent')
            parents[depth:] = [match[_piping_reference_rc3('rc3:b3112.snapshot:7026:37')]]
            headings.append((index, depth, ''.join(parents)))
        spans = {}
        for position, (index, depth, label) in enumerate(headings):
            if label in spans:
                raise CatalogDataError('DUPLICATE_MATERIAL_SOURCE_ITEM', dataset='clause_spans', scope=label, detail='Material item occurs twice')
            stop = next((i for i, level, _ in headings[position + 1:] if level <= depth), end)
            spans[label] = lines[index:stop]
        return spans

    @staticmethod
    def _gr214_aluminum_limits(spans):
        text = ''.join((''.join(line['raw_text'].split()) for line in spans['(5)(-d)']))
        matches = tuple(re.finditer('uppertemperaturelimitof(\\d+)°C\\((\\d+)°F\\)', text))
        match = matches[0] if len(matches) == 1 else None
        if match is None:
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:7041:29'))
        return {'C': int(match[_piping_reference_rc3('rc3:b3112.snapshot:7042:31')]), 'F': int(match[_piping_reference_rc3('rc3:b3112.snapshot:7042:51')])}

    @staticmethod
    def _gr214_silicon_killed_limits(lines):
        text = ''.join((''.join(line['raw_text'].split()) for line in lines))
        matches = tuple(re.finditer(_piping_reference_rc3('rc3:b3112.snapshot:7047:36'), text))
        match = matches[0] if len(matches) == 1 else None
        if match is None:
            raise ValueError('Could not read the GR-2.1.4 silicon-killed steel criteria')
        return {'minimum_silicon_percent': match[_piping_reference_rc3('rc3:b3112.snapshot:7051:49')], 'C': int(match[_piping_reference_rc3('rc3:b3112.snapshot:7051:68')]), 'F': int(match[_piping_reference_rc3('rc3:b3112.snapshot:7051:88')])}

    @staticmethod
    def _gr214_graphitization_limits(spans):
        return Snapshot._gr214_above_temperature_limits(spans, ('(2)(-a)', '(2)(-b)'))

    @staticmethod
    def _gr214_nickel_limits(spans):
        return Snapshot._gr214_above_temperature_limits(spans, ('(4)(-b)(-1)', '(4)(-b)(-2)'))

    @staticmethod
    def _gr214_above_temperature_limits(spans, items):
        celsius, fahrenheit = ([], [])
        for item in items:
            text = ''.join((''.join(line['raw_text'].split()) for line in spans[item]))
            matches = tuple(re.finditer(_piping_reference_rc3('rc3:b3112.snapshot:7066:40'), text))
            match = matches[0] if len(matches) == 1 else None
            if match is None:
                raise ValueError(f'Could not read the GR-2.1.4(b){item} temperature threshold')
            celsius.append(int(match[1]))
            fahrenheit.append(int(match[2].replace(',', '')))
        return {'C': tuple(celsius), 'F': tuple(fahrenheit)}

    @staticmethod
    def _gr214_tantalum_limits(lines):
        text = ''.join((''.join(line['raw_text'].split()) for line in lines))
        pattern = '(\\d+)°C\\((\\d+)°F\\)'
        above_matches = tuple(re.finditer('Above' + pattern, text))
        below_matches = tuple(re.finditer('Below' + pattern, text))
        above = above_matches[0] if len(above_matches) == 1 else None
        below = below_matches[0] if len(below_matches) == 1 else None
        if above is None or below is None or above.groups() != below.groups():
            raise ValueError('Could not read the GR-2.1.4 tantalum threshold')
        return {'C': int(above[_piping_reference_rc3('rc3:b3112.snapshot:7083:31')]), 'F': int(above[_piping_reference_rc3('rc3:b3112.snapshot:7083:51')])}

    @staticmethod
    def _gr214_austenitic_ranges(source):
        text = ''.join((''.join(line['raw_text'].split()) for line in source))
        matches = tuple(re.finditer('between(\\d+)°Cand(\\d+)°C\\(([\\d,]+)°Fand([\\d,]+)°F\\)', text))
        match = matches[0] if len(matches) == 1 else None
        if match is None:
            raise ValueError('Could not read the GR-2.1.4 austenitic sensitization ranges')
        lower_c, upper_c, lower_f, upper_f = (int(value.replace(',', '')) for value in match.groups())
        return {'C': (lower_c, upper_c), 'F': (lower_f, upper_f)}

    @staticmethod
    def _gr214_ferritic_limits(lines):
        matches = [match for line in lines if (match := re.fullmatch('(\\d+)\\s*°C\\s*\\((\\d+)\\s*°F\\)', line['raw_text'].strip()))]
        match = matches[0] if len(matches) == 1 else None
        if match is None:
            raise ValueError('Could not read the GR-2.1.4 ferritic stainless steel thresholds')
        return {'C': int(match[_piping_reference_rc3('rc3:b3112.snapshot:7101:31')]), 'F': int(match[_piping_reference_rc3('rc3:b3112.snapshot:7101:51')])}

    def _review_ix_stress(self, label, *, spec, pdf_page, row_in_block, temperature_f, row_verified, cell_and_notes_verified, minimum_temperature_met, curve_inputs=None):
        from decimal import Context, localcontext
        from fractions import Fraction
        from b3112.pl25_thermal import _exact
        evidence = {'row_verified': row_verified, 'cell_and_notes_verified': cell_and_notes_verified, 'minimum_temperature_met': minimum_temperature_met}
        if any((value is not None and type(value) is not bool for value in evidence.values())):
            raise ValueError('Stress evidence must be boolean or unknown')
        rows = [row for row in self.stress_rows(label, spec=spec.strip().upper()) if row['pdf_pages'][0] == pdf_page and row['row_in_block'] == row_in_block]
        result = {'allowable_stress_psi': None, 'source_row': None, 'source_cell': None, 'evidence': evidence}
        if len(rows) != 1:
            return {**result, 'status': 'ambiguous' if rows else 'no_match'}
        row, = rows
        result['source_row'] = row
        temperature = _exact(temperature_f)
        minimum_bars = row['minimum_temperature_bar_evidence']
        minimum_cell = row.get('minimum_temperature_cell')
        reference_minimum = None
        if minimum_cell is not None:
            result['minimum_temperature_cell'] = minimum_cell
            printed_minimum = minimum_cell['minimum_temperature_f']
            if '|' in minimum_cell['source_word']['text']:
                result['minimum_temperature_single_bar'] = minimum_cell['source_word']
            if printed_minimum is not None:
                reference_minimum = printed_minimum
                meets_printed_minimum = temperature >= printed_minimum
                result['meets_printed_minimum_temperature'] = meets_printed_minimum
                if row_verified is True and minimum_temperature_met is None and meets_printed_minimum:
                    evidence['minimum_temperature_met'] = True
        if minimum_bars:
            result['minimum_temperature_bar_evidence'] = minimum_bars
        marked_curve = any((marker['curve_reference'] for marker in minimum_bars))
        if marked_curve and curve_inputs is None:
            result['curve_minimum_review'] = {'status': 'thickness_evidence_required'}
            result['note_evidence'] = self._ix_stress_note_evidence(row, [])
            evidence['minimum_temperature_met'] = None
            return {**result, 'status': 'stress_evidence_required'}
        if curve_inputs is not None:
            curves = {marker['curve_reference']['curve'] for marker in minimum_bars if marker['curve_reference']}
            if minimum_cell is not None and minimum_cell['curve'] is not None:
                curves.add(minimum_cell['curve'])
            if len(curves) != 1:
                raise ValueError('The selected IX-1A row must identify one minimum-temperature curve')
            curve, = curves
            bracket = self.minimum_temperature_bracket(curve, **curve_inputs)
            result['curve_minimum_review'] = bracket
            meets_curve_minimum = None
            if bracket['status'] == 'printed_match':
                point, = bracket['rows']
                limit = Fraction(point['temperature_f'])
                reference_minimum = limit
                result['curve_minimum_review'] = {**bracket, 'minimum_temperature_f': limit}
                meets_curve_minimum = temperature >= limit
            elif bracket['status'] == 'between_printed_rows':
                low, high = (Fraction(point['temperature_f']) for point in bracket['rows'])
                if low > high:
                    raise ValueError('Expected a nondecreasing minimum-temperature bracket')
                result['curve_minimum_review']['bounding_temperatures_f'] = (low, high)
                if low == high:
                    result['curve_minimum_review']['minimum_temperature_f'] = high
                    reference_minimum = high
                meets_curve_minimum = True if temperature >= high else False if temperature < low else None
            result['meets_curve_minimum_temperature'] = meets_curve_minimum
            if marked_curve and meets_curve_minimum is False:
                result['note_evidence'] = self._ix_stress_note_evidence(row, [])
                return {**result, 'status': 'stress_temperature_prohibited' if row_verified is True else 'stress_evidence_required'}
            if marked_curve and meets_curve_minimum is None:
                evidence['minimum_temperature_met'] = None
            elif row_verified is True and meets_curve_minimum is True and (minimum_temperature_met is None):
                evidence['minimum_temperature_met'] = True
        violated_minimums = [marker for marker in minimum_bars if marker['position'] == 'before_minimum_temperature' and marker['minimum_temperature_f'] is not None and (temperature < marker['minimum_temperature_f'])]
        if violated_minimums:
            result['violated_minimum_temperature_limits'] = violated_minimums
            result['note_evidence'] = self._ix_stress_note_evidence(row, [])
            status = 'stress_temperature_prohibited' if row_verified is True else 'stress_evidence_required'
            return {**result, 'status': status}
        double_bar_limits = [{'temperature_f': cell['temperature_f'], 'source_cell': cell, 'marker': marker} for cell in row['cells'] for marker in cell['double_bar_evidence'] if marker['position'] == 'after_value' and cell['value_ksi'] is not None]
        exceeded_limits = [limit for limit in double_bar_limits if temperature > limit['temperature_f']]
        if exceeded_limits:
            result['exceeded_double_bar_limits'] = exceeded_limits
            if label == 'IX-1A':
                result['upper_temperature_limit_requirement'] = self.requirements(table_label=label, candidate_id='45729ed00380c852b4db9376')
            result['note_evidence'] = self._ix_stress_note_evidence(row, [limit['source_cell'] for limit in exceeded_limits])
            status = 'stress_temperature_prohibited' if row_verified is True else 'stress_evidence_required'
            return {**result, 'status': status}
        lookup_temperature = temperature
        bracket = result.get('curve_minimum_review', {})
        bounds = bracket.get('bounding_temperatures_f')
        if evidence['minimum_temperature_met'] is True and reference_minimum is None and bounds and (temperature < bounds[1]):
            first = min(row['cells'], key=lambda cell: cell['temperature_f'], default=None)
            if first is None or first['temperature_relation'] != 'up_to_from_minimum' or bounds[1] > first['temperature_f']:
                return {**result, 'status': 'temperature_requires_separate_review'}
            lookup_temperature = bounds[1]
            result['below_minimum_stress_basis'] = {'design_temperature_f': temperature, 'lookup_temperature_f': lookup_temperature, 'bounding_temperatures_f': bounds, 'rule_evidence': self.requirements(candidate_id='d3a816a64768aa3833a21d43')}
        if evidence['minimum_temperature_met'] is True and reference_minimum is not None and (temperature < reference_minimum):
            lookup_temperature = reference_minimum
            result['below_minimum_stress_basis'] = {'design_temperature_f': temperature, 'lookup_temperature_f': lookup_temperature, 'rule_evidence': self.requirements(candidate_id='d3a816a64768aa3833a21d43')}
        cells = [cell for cell in row['cells'] if cell['temperature_f'] == lookup_temperature or (cell['temperature_relation'] == 'up_to_from_minimum' and lookup_temperature < cell['temperature_f'])]
        weight = None
        if cells:
            cell, = cells
            result['source_cell'] = cell
        else:
            ordered = sorted(row['cells'], key=lambda item: item['temperature_f'])
            index = bisect_left([item['temperature_f'] for item in ordered], lookup_temperature)
            if not 0 < index < len(ordered):
                return {**result, 'status': 'temperature_requires_separate_review'}
            lower, upper = ordered[index - 1:index + 1]
            cells = [lower, upper]
            weight = (lookup_temperature - lower['temperature_f']) / (upper['temperature_f'] - lower['temperature_f'])
            result['interpolation'] = {'source_cells': cells, 'fraction': weight, 'rule_evidence': self.clause('IP-2.2.6')}
        result['note_evidence'] = self._ix_stress_note_evidence(row, cells)
        if any((cell['status'] == 'unresolved' for cell in cells)):
            return {**result, 'status': 'stress_cell_requires_review'}
        if any((cell['value_ksi'] is None for cell in cells)):
            return {**result, 'status': 'stress_not_tabulated'}
        if False in evidence.values():
            return {**result, 'status': 'stress_conditions_not_met'}
        if None in evidence.values():
            return {**result, 'status': 'stress_evidence_required'}
        stress_ksi = Fraction(cells[_piping_reference_rc3('rc3:b3112.snapshot:7252:36')]['value_ksi'])
        if weight is not None:
            stress_ksi += weight * (Fraction(cells[_piping_reference_rc3('rc3:b3112.snapshot:7254:51')]['value_ksi']) - stress_ksi)
        with localcontext(Context(prec=34)):
            stress = Decimal(stress_ksi.numerator * _piping_reference_rc3('rc3:b3112.snapshot:7256:52')) / Decimal(stress_ksi.denominator)
        return {**result, 'status': 'met', 'allowable_stress_psi': stress}

    def minimum_temperature_table(self, curve=None, *, include_header_notes=False):
        """Return printed nominal thickness and minimum-temperature pairs."""
        filters = {} if curve is None else {'curve': curve}
        rows = list(self._records('gr_minimum_temperatures', **filters))
        if include_header_notes and rows:
            notes = {note['note_label']: note for note in self.minimum_temperature_notes(kind='numbered')}
            for row in rows:
                for reference in row['header_note_references']:
                    reference['note'] = notes[reference['note_label']]
        return rows

    def minimum_temperature_axes(self):
        """See the public API and extraction documentation."""
        record, = self._records('minimum_temperature_axes', figure_id='GR-2.1.2-1')
        return record

    def minimum_temperature_bracket(self, curve, thickness, *, unit, component=None):
        """Locate the printed row or the adjacent rows for a nominal thickness."""
        if unit not in {'mm', 'in'}:
            raise ValueError("Thickness unit must be 'mm' or 'in'")
        if curve not in {'A', 'B', 'C', 'D'}:
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:7280:29'))
        if component not in {None, 'blind_flange', 'blank'}:
            raise ValueError("Component must be 'blind_flange', 'blank', or None")
        try:
            requested = thickness if isinstance(thickness, Fraction) else Decimal(str(thickness))
        except InvalidOperation as exc:
            raise ValueError('Thickness must be a positive finite number') from exc
        if isinstance(requested, Decimal) and (not requested.is_finite()) or requested <= 0:
            raise ValueError('Thickness must be a positive finite number')
        thickness_basis = {}
        requested = Fraction(requested)
        if component:
            requested /= 4
            thickness_basis = {'lookup_thickness': str(requested), 'thickness_unit': unit, 'thickness_basis_note': next((note for note in self.minimum_temperature_notes(kind='numbered') if note['note_label'] == _piping_reference_rc3('rc3:b3112.snapshot:7299:45')))}
        field = f'thickness_{unit}'
        rows = sorted(self.minimum_temperature_table(curve), key=lambda row: Decimal(row[field]))
        keys = [Decimal(row[field]) for row in rows]
        index = bisect_left(keys, requested)
        if index < len(keys) and keys[index] == requested:
            return {'status': 'printed_match', 'rows': rows[index:index + _piping_reference_rc3('rc3:b3112.snapshot:7307:74')], **thickness_basis}
        if 0 < index < len(keys):
            return {'status': 'between_printed_rows', 'rows': rows[index - _piping_reference_rc3('rc3:b3112.snapshot:7309:75'):index + _piping_reference_rc3('rc3:b3112.snapshot:7309:85')], **thickness_basis}
        return {'status': 'outside_printed_range', 'rows': rows[:_piping_reference_rc3('rc3:b3112.snapshot:7310:65')] if index == _piping_reference_rc3('rc3:b3112.snapshot:7310:80') else rows[-_piping_reference_rc3('rc3:b3112.snapshot:7310:93'):], **thickness_basis}

    def review_impact_curve_exemption(self, curve, thickness, *, unit, design_minimum, component=None):
        """Review the curve exemption for an already assigned material curve."""
        from b3112.pl1_scope import _measurement
        design = _measurement(design_minimum, _piping_reference_rc3('rc3:b3112.snapshot:7317:46'))
        bracket = self.minimum_temperature_bracket(curve, thickness, unit=unit, component=component)
        temperature_field = 'temperature_c' if unit == 'mm' else 'temperature_f'
        bounds = tuple((Fraction(row[temperature_field]) for row in bracket['rows']))
        meets = None
        if design is not None and bracket['status'] != 'outside_printed_range':
            lower, upper = (min(bounds), max(bounds))
            if design >= upper:
                meets = True
            elif design < lower:
                meets = False
        lines = self.clause('GR-2.1.2')['lines']
        end = next((i for i, line in enumerate(lines) if line['search_text'] == _piping_reference('b3112.snapshot:7377:45')))
        return {'exemption_conditions_met': meets, 'curve_bracket': bracket, 'temperature_bounds': bounds, 'temperature_unit': 'C' if unit == 'mm' else 'F', 'source_lines': lines[end - _piping_reference_rc3('rc3:b3112.snapshot:7333:44'):end + _piping_reference_rc3('rc3:b3112.snapshot:7333:52')]}

    @material_review
    def review_manufacturing_weld_impact(self, **inputs):
        """Apply the indexed fabrication-weld impact-test trigger and exception."""
        _material = current_material()
        from b3112.gr21_serviceability import review_manufacturing_weld_impact
        note, = (row for row in _material.source('minimum_temperature_notes', kind='numbered') if row['note_label'] == '3')
        trigger = note['impact_test_trigger']
        limits = {'C': trigger['temperature_c'], 'F': trigger['temperature_f']}
        findings = _material.native('review_manufacturing_weld_impact', review_manufacturing_weld_impact, limits=limits, **inputs)
        evidence = _material.source('_linked_rule_evidence', 'review_manufacturing_weld_impact', 'review_manufacturing_weld_impact', {'findings': findings, 'source_lines': {'GR-2.1.3': []}}, inputs)
        return {'findings': findings, 'figure_note': note, 'rule_evidence': evidence}

    @material_review
    def review_carbon_steel_general_minimum(self, **inputs):
        """Review the general carbon steel route using the figure's printed minimum."""
        _material = current_material()
        inputs = dict(inputs)
        has_figure_impact = 'figure_impact_inputs' in inputs
        figure_inputs = inputs.pop('figure_impact_inputs', None)
        from b3112.gr21_serviceability import review_carbon_steel_general_minimum
        note, = (row for row in _material.source('minimum_temperature_notes', kind='general') if row['note_label'] == 'c')
        match = re.search(_piping_reference_rc3('rc3:b3112.snapshot:7356:26'), note['raw_text'].replace('−', '-'))
        if match is None:
            raise ValueError('Could not read the general carbon steel minimum from Fig. GR-2.1.2-1')
        limits = {'C': int(match[_piping_reference_rc3('rc3:b3112.snapshot:7359:33')]), 'F': int(match[_piping_reference_rc3('rc3:b3112.snapshot:7359:53')])}
        checks = (_material.native('review_carbon_steel_general_minimum', review_carbon_steel_general_minimum, limits=limits, **inputs),)
        evidence = _material.source('_linked_rule_evidence', 'review_carbon_steel_general_minimum', 'review_carbon_steel_general_minimum', {'checks': checks, 'source_lines': {'GR-2.1.3': []}}, inputs)
        result = {'checks': checks, 'minimum_temperatures': limits, 'figure_note': note, 'rule_evidence': evidence}
        if has_figure_impact:
            from b3112.material_figure_binding import evaluate_figure_impact
            result['figure_impact_assessment'] = evaluate_figure_impact(_material, inputs, figure_inputs)
        return result

    @material_review
    def review_carbon_steel_curve_options(self, **inputs):
        """Return alternate curve eligibility with the positioned figure notes."""
        _material = current_material()
        from b3112.gr21_serviceability import review_carbon_steel_curve_options
        checks = _material.native('review_carbon_steel_curve_options', review_carbon_steel_curve_options, **inputs)
        evidence = _material.source('_linked_rule_evidence', 'review_carbon_steel_curve_options', 'review_carbon_steel_curve_options', {'checks': checks, 'source_lines': {'GR-2.1.3': []}}, inputs)
        notes = [note for note in _material.source('minimum_temperature_notes', kind='numbered') if note['note_label'] in _piping_reference('b3112.snapshot:7422:122')]
        return {'checks': checks, 'rule_evidence': evidence, 'figure_notes': notes}

    def minimum_temperature_notes(self, *, kind=None):
        """Return the source notes that accompany the four minimum-temperature curves."""
        filters = {} if kind is None else {'kind': kind}
        return list(self._records('gr_minimum_temperature_notes', **filters))

    def stress_ratio_notes(self):
        """Return the definition and loading conditions from Fig. GR-2.1.2-2."""
        return list(self._records('gr_stress_ratio_notes'))

    def weld_impact_rules(self, clause_id=None):
        """Return source evidence for the austenitic weld impact-test branches."""
        filters = {} if clause_id is None else {'clause_id': clause_id}
        return list(self._records('gr_weld_impact_rules', **filters))

    def stress_ratio_curve(self):
        """Return the original graph vector path and axis calibration in PDF coordinates."""
        curve, = self._records('gr_stress_ratio_curve')
        return curve

    @material_review
    def calculate_stress_ratio(self, *, coincident_loads_verified=None, longitudinal_stress_basis_verified=None, **inputs):
        """See the public API and extraction documentation."""
        _material = current_material()
        from b3112.gr21_stress_ratio import calculate_stress_ratio, calculate_exact_stress_ratio
        from b3112.gr21_serviceability import ServiceabilityCheck
        evidence = {'longitudinal_stress_basis_verified': longitudinal_stress_basis_verified, 'coincident_loads_verified': coincident_loads_verified}
        if any((value is not None and type(value) is not bool for value in evidence.values())):
            raise ValueError('Stress ratio basis evidence must be bool or None')
        checks = tuple((ServiceabilityCheck(field, 'Fig. GR-2.1.2-2', value, 38) for field, value in evidence.items()))
        positioned = {'checks': checks, 'source_lines': {'GR-2.1.3': []}}
        return {'ratio': _material.native('calculate_stress_ratio', calculate_stress_ratio, **inputs), 'exact_ratio_basis': calculate_exact_stress_ratio(**inputs), 'figure_notes': _material.source('stress_ratio_notes'), 'figure': _material.source('figure', 'GR-2.1.2-2'), 'checks': checks, 'rule_evidence': _material.source('_linked_rule_evidence', 'calculate_stress_ratio', 'calculate_stress_ratio', positioned, evidence)}

    @material_review
    def review_reduced_minimum(self, **inputs):
        """See the public API and extraction documentation."""
        _material = current_material()
        from b3112.gr21_stress_ratio import review_reduced_minimum, reduced_minimum_basis, reduced_minimum_inputs
        inputs = reduced_minimum_inputs(inputs)
        curve = _material.source('stress_ratio_curve')
        review = _material.native('review_reduced_minimum', review_reduced_minimum, curve=curve, **inputs)
        lines = _material.source('clause', 'GR-2.1.2')['lines']
        proof = _material.source('_linked_rule_evidence', 'review_reduced_minimum', 'review_reduced_minimum', {'review': review, 'source_lines': {'GR-2.1.2': lines}}, {'test_applies': review.safeguards_required is not None, 'safeguards_required': review.safeguards_required}, include_review_values=True)
        return {'review': review, 'numerical_basis': reduced_minimum_basis(curve=curve, **inputs), 'curve_evidence': curve, 'source_lines': lines, 'rule_evidence': proof}

    @material_review
    def review_below_minimum_rating(self, **inputs):
        """Return the GR-2.1.2(b)(5) low-temperature stress or rating check."""
        _material = current_material()
        from b3112.gr21_serviceability import review_below_minimum_rating
        result = _material.native('review_below_minimum_rating', review_below_minimum_rating, **inputs)
        lines = _material.source('clause', 'GR-2.1.2')['lines']
        proof = _material.source('_linked_rule_evidence', 'review_below_minimum_rating', 'review_below_minimum_rating', {'limits': result, 'source_lines': {'GR-2.1.2': lines}}, {})
        return {'review': result, 'source_lines': lines, 'rule_evidence': proof}

    @material_review
    def review_note_5_tests(self, **inputs):
        """See the public API and extraction documentation."""
        _material = current_material()
        from b3112.gr21_stress_ratio import review_note_5_tests
        result = _material.native('review_note_5_tests', review_note_5_tests, **inputs)
        proof = _material.source('_linked_rule_evidence', 'review_note_5_tests', 'review_note_5_tests', {'limits': result, 'source_lines': {'GR-2.1.3': _material.source('clause', 'GR-2.1.3')['lines']}}, {})
        row, = proof
        return {**result, 'requirement': row['requirement'], 'rule_evidence': proof}

    @material_review
    def review_low_temperature_impact(self, *, note_5_evidence=None, **inputs):
        """Review the low-temperature impact-test branch with its source clause."""
        _material = current_material()
        from b3112.gr21_stress_ratio import review_low_temperature_impact
        note_review = None
        if note_5_evidence is not None:
            if 'note_5_exception_applies' in inputs:
                raise ValueError('Provide Note (5) test evidence or an exception summary')
            note_review = _material.source('review_note_5_tests', design_minimum=inputs['design_minimum'], **note_5_evidence)
            inputs['note_5_exception_applies'] = note_review['exception_applies']
        review = _material.native('review_low_temperature_impact', review_low_temperature_impact, **inputs)
        lines = _material.source('clause', 'GR-2.1.2')['lines']
        proof = _material.source('_linked_rule_evidence', 'review_low_temperature_impact', 'review_low_temperature_impact', {'review': review, 'source_lines': {'GR-2.1.2': lines}}, {}, include_review_values=True)
        result = {'review': review, 'source_lines': lines, 'rule_evidence': proof}
        if note_review is not None:
            result['note_5_review'] = note_review
        return result

    @material_review
    def review_austenitic_weld_impact(self, **inputs):
        """See the public API and extraction documentation."""
        _material = current_material()
        from b3112.gr21_weld_impact import review_austenitic_weld_impact
        review = _material.native('review_austenitic_weld_impact', review_austenitic_weld_impact, **inputs)
        rules = [rule for rule in _material.source('weld_impact_rules') if rule['clause_id'] == review.clause_id or rule['clause_id'].startswith(review.clause_id + '(')]
        lines = _material.source('clause', 'GR-2.1.2')['lines']
        start = next((index for index, line in enumerate(lines) if line['search_text'].startswith(_piping_reference('b3112.snapshot:7516:98'))))
        heading = lines[start:start + 3]
        return {'review': review, 'rule_evidence': rules, 'exemption_scope_source_lines': heading}

    def review_ix1a_note10_material(self, *, spec, pdf_page, row_in_block, temperature_f, pipe_safeguarded=None):
        """See the public API and extraction documentation."""
        spec = spec.strip().upper()
        rows = [row for row in self.stress_rows('IX-1A', spec=spec) if (row['pdf_pages'][_piping_reference_rc3('rc3:b3112.snapshot:7477:37')], row['row_in_block']) == (pdf_page, row_in_block)]
        if len(rows) != 1:
            return {'status': 'ambiguous' if rows else 'no_match', 'note_references': []}
        references = [ref for link in self.stress_note_links('IX-1A', spec=spec) if (link['pdf_pages'][_piping_reference_rc3('rc3:b3112.snapshot:7481:44')], link['row_in_block']) == (pdf_page, row_in_block) for ref in link['refs'] if ref['target_note'] == '10']
        if not references:
            return {'status': 'note_not_applicable', 'note_references': []}
        return {**self.review_ix1a_note10_safeguarding(temperature_f=temperature_f, pipe_safeguarded=pipe_safeguarded), 'note_references': references}

    def review_ix1a_note10_safeguarding(self, *, temperature_f, pipe_safeguarded=None):
        """Evaluate the Note 10 safeguard condition for applicable pipe."""
        from b3112.pl1_scope import _measurement
        temperature = _measurement(temperature_f, 'temperature in F')
        if temperature is None:
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:7495:29'))
        if pipe_safeguarded is not None and type(pipe_safeguarded) is not bool:
            raise ValueError('pipe_safeguarded must be bool or None')
        required = not -20 <= temperature <= 366
        return {'safeguards_required': required, 'temperature_limits_f': _piping_reference('b3112.snapshot:7546:73'), 'status': {True: 'met', False: 'not_met', None: 'needs_evidence'}[pipe_safeguarded] if required else 'not_applicable', 'requirement': self.requirements(table_label='IX-1A', candidate_id='c4bc073388fb4a56709572b0')}

    def ix1a_note56_markers(self):
        """Return letter markers in the positioned copper-alloy material rows."""
        markers = []
        for block in self._records('ix_stress_rows', table_label='IX-1A'):
            if block['pdf_pages'][0] != 208:
                continue
            for index, row in enumerate(block['rows'], 1):
                if row['left'] is None:
                    continue
                for word in row['left']['words']:
                    if word['text'] in ('a', 'b') and 172 <= word['x0'] < 175:
                        markers.append({'marker': word['text'], 'spec': row['spec_token'], 'pdf_page': _piping_reference_rc3('rc3:b3112.snapshot:7516:52'), 'row_in_block': index, 'source_word': word})
        return markers

    def review_ix1a_note56_material(self, *, spec, pdf_page, row_in_block, **evidence):
        """Resolve the printed Note 56 marker for a selected material row."""
        identity = (spec.strip().upper(), pdf_page, row_in_block)
        rows = [row for row in self.stress_rows('IX-1A', spec=identity[0]) if (row['pdf_pages'][_piping_reference_rc3('rc3:b3112.snapshot:7523:37')], row['row_in_block']) == identity[1:]]
        if not rows:
            return {'status': 'no_match', 'source_markers': []}
        markers = [row for row in self.ix1a_note56_markers() if (row['spec'], row['pdf_page'], row['row_in_block']) == identity]
        if not markers:
            return {'status': 'note_not_applicable', 'source_markers': []}
        if len(markers) != 1:
            return {'status': 'ambiguous_marker', 'source_markers': markers}
        marker, = markers
        return {**self.review_ix1a_note56_qualification(marker['marker'], **evidence), 'source_markers': markers}

    def review_ix1a_note56_qualification(self, marker, *, welded=None, individually_qualified=None):
        """See the public API and extraction documentation."""
        if marker not in ('a', 'b'):
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:7539:29'))
        if any((value is not None and type(value) is not bool for value in (welded, individually_qualified))):
            raise ValueError('Qualification evidence must be bool or None')
        required = True if marker == 'b' else welded
        status = 'not_applicable' if required is False else 'needs_evidence' if required is None else {True: 'met', False: 'not_met', None: 'needs_evidence'}[individually_qualified]
        return {'status': status, 'qualification_required': required, 'welding_not_recommended': marker == 'a', 'requirement': self.requirements(table_label='IX-1A', candidate_id='c394e14951b143f1159cd53b')}

    def review_ix1a_note34_wps(self, *, spec, pdf_page, row_in_block, wps_qualified_for_strength_level=None):
        """See the public API and extraction documentation."""
        if wps_qualified_for_strength_level is not None and type(wps_qualified_for_strength_level) is not bool:
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:7552:29'))
        spec = spec.strip().upper()
        rows = [row for row in self.stress_rows('IX-1A', spec=spec) if row['pdf_pages'][0] == pdf_page and row['row_in_block'] == row_in_block]
        if not rows:
            return {'status': 'no_match', 'note_references': [], 'requirement': []}
        links = [link for link in self.stress_note_links('IX-1A', spec=spec) if link['pdf_pages'][0] == pdf_page and link['row_in_block'] == row_in_block]
        references = [ref for link in links for ref in link['refs'] if ref['target_note'] == '34']
        status = {True: 'met', False: 'not_met', None: 'needs_evidence'}[wps_qualified_for_strength_level]
        return {'status': status if references else 'note_not_applicable', 'note_references': references, 'requirement': self.requirements(table_label='IX-1A', candidate_id=_piping_reference_rc3('rc3:b3112.snapshot:7564:54'), include_citations=True)}

    def review_ix1a_fitting_note27(self, *, fitting_spec, fitting_grade, temperature_f, higher_strength_base_verified=None, base_material=None, verified_fitting_row=None):
        """See the public API and extraction documentation."""
        if higher_strength_base_verified is not None and type(higher_strength_base_verified) is not bool:
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:7571:29'))
        rows = self.stress_rows('IX-1A', spec=fitting_spec, printed_grade=fitting_grade)
        links = [link for link in self.stress_note_links('IX-1A', spec=fitting_spec) if any((ref['target_note'] == '27' for ref in link['refs']))]
        keys = {(tuple(link['pdf_pages']), link['row_in_block']) for link in links}
        rows = [row for row in rows if (tuple(row['pdf_pages']), row['row_in_block']) in keys]
        if verified_fitting_row is not None:
            if not isinstance(verified_fitting_row, (tuple, list)) or len(verified_fitting_row) != 2 or any((type(value) is not int or value < 1 for value in verified_fitting_row)):
                raise ValueError('Provide verified_fitting_row as a PDF page and row number')
            rows = [row for row in rows if (row['pdf_pages'][_piping_reference_rc3('rc3:b3112.snapshot:7582:41')], row['row_in_block']) == tuple(verified_fitting_row)]
        requirement = self.requirements(table_label='IX-1A', candidate_id=_piping_reference_rc3('rc3:b3112.snapshot:7583:74'))
        selected_keys = {(tuple(row['pdf_pages']), row['row_in_block']) for row in rows}
        result = {'fitting_rows': rows, 'requirement': requirement, 'allowable_stress_psi': None, 'fitting_note_links': [link for link in links if (tuple(link['pdf_pages']), link['row_in_block']) in selected_keys]}
        if not rows:
            return {**result, 'status': 'note_not_applicable'}
        if len(rows) != 1:
            return {**result, 'status': 'ambiguous_fitting'}
        if higher_strength_base_verified is False:
            return {**result, 'status': 'not_met'}
        if higher_strength_base_verified is None or base_material is None:
            return {**result, 'status': 'needs_evidence'}
        review = self.review_ix1a_stress_by_material(temperature_f=temperature_f, **base_material)
        return {**result, 'status': review['status'], 'allowable_stress_psi': review['allowable_stress_psi'], 'base_material_review': review}

    def review_ix1a_csa_pipe_stress(self, grade, *, temperature_f, produced_to_csa_z245_1=None, **evidence):
        """See the public API and extraction documentation."""
        equivalence = self.review_ix1a_csa_pipe_equivalence(grade, produced_to_csa_z245_1=produced_to_csa_z245_1)
        if equivalence['status'] != 'met':
            return {'status': equivalence['status'], 'allowable_stress_psi': None, 'csa_equivalence': equivalence}
        result = self.review_ix1a_stress_by_material(spec='API5L', printed_grade=equivalence['api_5l_grade'], temperature_f=temperature_f, **evidence)
        return {**result, 'csa_equivalence': equivalence}

    def review_ix1a_csa_pipe_equivalence(self, grade, *, produced_to_csa_z245_1=None):
        """Establish the Note 50 listed-material equivalence from production evidence."""
        if produced_to_csa_z245_1 is not None and type(produced_to_csa_z245_1) is not bool:
            raise ValueError('produced_to_csa_z245_1 must be bool or None')
        if grade is None or not str(grade).strip():
            raise ValueError('Provide the CSA pipe grade')
        matches = self.ix1a_csa_pipe_equivalence(grade)
        status = 'grade_not_listed' if not matches else {True: 'met', False: 'not_met', None: 'needs_evidence'}[produced_to_csa_z245_1]
        return {'status': status, 'api_5l_grade': matches[_piping_reference_rc3('rc3:b3112.snapshot:7626:36')]['api_5l_grade'] if status == 'met' else None, 'source_rows': matches, 'requirement': self.requirements(table_label='IX-1A', candidate_id=_piping_reference_rc3('rc3:b3112.snapshot:7628:79'))}

    def ix1a_csa_pipe_equivalence(self, grade=None):
        """Return Note 50 grade equivalents with their positioned source rows."""
        note, = [row for row in self.stress_notes('IX-1A') if row['label'] == '50']
        matches = []
        for line in note['lines']:
            match = re.fullmatch(_piping_reference_rc3('rc3:b3112.snapshot:7636:33'), line['raw_text'])
            if match:
                api_grade, csa_grade = match.groups()
                matches.append({'api_5l_grade': api_grade, 'csa_z245_1_grade': csa_grade, 'source': line})
        if len(matches) != 10 or len({row['csa_z245_1_grade'] for row in matches}) != 10:
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:7641:29'))
        return [row for row in matches if grade is None or row['csa_z245_1_grade'] == str(grade).strip()]

    def stress_notes(self, label):
        return list(self._records('ix_stress_notes', table_label=label))

    def stress_note_links(self, label, *, spec=None):
        filters = {'table_label': label}
        if spec is not None:
            filters['spec_token'] = spec
        return list(self._records('ix_stress_note_links', **filters))

    def requirements(self, *, module=None, clause_id=None, include_descendants=False, section=None, pdf_page=None, modal_term=None, candidate_id=None, include_citations=False, table_label=None, has_rule_links=None):
        """Find extracted requirement candidates and their positioned source lines.

        A page filter matches any source page of a candidate. The complete
        candidate is returned, including any lines that span other pages.
        Citations, when requested, are matched to those source lines.
        """
        if include_descendants and clause_id is None:
            raise ValueError('include_descendants requires clause_id')
        if has_rule_links is not None and type(has_rule_links) is not bool:
            raise ValueError('has_rule_links must be bool or None')
        linked_ids = set()
        if has_rule_links is not None:
            linked_ids = {row['id'] for row in self._records('requirement_rule_links')}
        filters = {key: value for key, value in {'module': module, 'section': section, 'table_label': table_label}.items() if value is not None}
        if candidate_id is not None:
            filters['id'] = candidate_id
        if clause_id is not None and (not include_descendants):
            filters['clause_id'] = clause_id
        datasets = ('requirement_candidates', 'supplement_requirements')
        if section is not None:
            datasets = ('supplement_requirements',)
        results = []
        citations_by_clause = {}
        referrals_by_clause = {}
        if include_citations:
            for referral in self.ip_construction_referrals():
                referrals_by_clause.setdefault(referral['clause_id'], []).append(referral)
        for name in datasets:
            for row in self._records(name, **filters):
                if has_rule_links is not None and (row['id'] in linked_ids) != has_rule_links:
                    continue
                label = row.get('clause_id') or ''
                if include_descendants and label != clause_id and (not label.startswith(clause_id + '.')):
                    continue
                if modal_term is not None and modal_term not in row['modal_terms']:
                    continue
                if pdf_page is not None and (not any((source['pdf_page'] == pdf_page for source in row['sources']))):
                    continue
                if include_citations:
                    if label not in citations_by_clause:
                        citations_by_clause[label] = self.clause_citations(label, include_appendices=True, include_clauses=True)
                        citations_by_clause[label]['external_standards'] = self.external_standard_links(clause_id=label)
                        citations_by_clause[label]['construction_referrals'] = referrals_by_clause.get(label, [])
                    row['citations'] = self._citations_in_requirement(row['sources'], citations_by_clause[label])
                results.append(row)
        return results

    @staticmethod
    def _citations_in_requirement(sources, citations):
        words = {(line['pdf_page'], ordinal) for line in sources for ordinal in line['word_ordinals']}
        boxes = {(line['pdf_page'], tuple(line['bbox'])) for line in sources}

        def matches(citation):
            if 'citation_anchor' in citation:
                anchor = citation['citation_anchor']
                return (anchor['pdf_page'], anchor['word_ordinal']) in words
            page = citation['pdf_page']
            word = citation.get('source_word')
            if word:
                return (page, word['ordinal']) in words
            if 'clause_evidence' in citation:
                evidence = citation['clause_evidence']
                return evidence is not None and (evidence['pdf_page'], tuple(evidence['bbox'])) in boxes
            if 'source_lines' in citation:
                return any(((page, tuple(line['bbox'])) in boxes for line in citation['source_lines']))
            return (page, tuple(citation['source_bbox'])) in boxes
        return {kind: [citation for citation in rows if matches(citation)] for kind, rows in citations.items()}

    def requirements_citing_standard(self, designation_key, *, organization=None, status=None):
        """Find requirements with source-aligned occurrences of an indexed standard."""
        links = self.external_standard_links(designation_key=designation_key, organization=organization, status=status)
        return self._requirements_matching_references(links, 'matched_external_standards')

    def requirements_citing_target(self, native_label, *, target_kind=None, clause_id=None, pdf_page=None):
        """Find requirements that cite an indexed internal target by its printed label."""
        links = self.references_to(native_label, target_kind=target_kind, clause_id=clause_id, pdf_page=pdf_page)
        return self._requirements_matching_references(links, 'matched_references')

    def requirements_citing_equation(self, equation_label, *, target_clause_id, target_pdf_page=None, target_label_word_ordinal=None):
        """Find requirements citing the equation identified by its label and target location."""
        links = []
        for citation in self.equation_references(equation_label):
            targets = [target for target in citation['targets'] if target['clause_id'] == target_clause_id and (target_pdf_page is None or target['pdf_page'] == target_pdf_page) and (target_label_word_ordinal is None or target['label_word_ordinal'] == target_label_word_ordinal)]
            if targets:
                links.append({**citation, 'matched_targets': targets})
        return self._requirements_matching_references(links, 'matched_equation_references')

    def _requirements_matching_references(self, links, result_key):
        by_clause = {}
        for link in links:
            if link['clause_id'] is not None:
                by_clause.setdefault(link['clause_id'], []).append(link)
        if not by_clause:
            return []
        results = []
        for row in self.requirements():
            links = by_clause.get(row['clause_id'])
            if links:
                matched = self._citations_in_requirement(row['sources'], {result_key: links})
                if matched[result_key]:
                    results.append({**row, **matched})
        return results

    def math_regions(self, pdf_page, *, clause_id=None, exclude_numbered=False):
        """Return positioned math regions filtered by candidate clause or equation numbering."""
        regions = list(self._records('math_regions', pdf_page=pdf_page))
        if clause_id is not None:
            regions = [region for region in regions if clause_id in region['clause_candidates']]
        if not exclude_numbered:
            return regions
        numbered = {region_id for equation in self.equations(pdf_page=pdf_page) for region_id in equation['region_ids']}
        return [region for region in regions if region['id'] not in numbered]

    def math_glyphs(self, *, font=None, status=None, pdf_page=None):
        """Return font-specific glyphs, optionally with occurrences on one PDF page."""
        filters = {key: value for key, value in {'font': font, 'status': status}.items() if value is not None}
        rows = list(self._records('math_glyph_index', **filters))
        if pdf_page is None:
            return rows
        result = []
        for row in rows:
            occurrences = [item for item in row['occurrences'] if item['pdf_page'] == pdf_page]
            if occurrences:
                result.append({**row, 'occurrences': occurrences, 'occurrence_count': len(occurrences)})
        return result

    def equations(self, equation_label=None, *, pdf_page=None, clause_id=None, status=None, include_regions=False, include_fraction_chars=False, include_clause_api_links=False):
        """See the public API and extraction documentation."""
        filters = {key: value for key, value in {'equation_label': equation_label, 'pdf_page': pdf_page, 'clause_id': clause_id, 'status': status}.items() if value is not None}
        equations = list(self._records('equation_candidates', **filters))
        if include_clause_api_links:
            clause_ids = {equation['clause_id'] for equation in equations}
            links_by_clause = {clause: [] for clause in clause_ids}
            for link in self.rule_api_links():
                clause = link.get('clause_id')
                if clause in links_by_clause and link.get('wrapper'):
                    links_by_clause[clause].append(link)
            for equation in equations:
                equation['clause_api_links'] = links_by_clause[equation['clause_id']]
        if include_regions:
            regions_by_page = {page: {region['id']: region for region in self.math_regions(page)} for page in {equation['pdf_page'] for equation in equations}}
            for equation in equations:
                regions = regions_by_page[equation['pdf_page']]
                equation['regions'] = [regions[region_id] for region_id in equation['region_ids']]
        if include_fraction_chars:
            ordinals_by_page = {}
            for equation in equations:
                for bar in equation.get('fraction_bar_candidates', ()):
                    ordinals = ordinals_by_page.setdefault(equation['pdf_page'], set())
                    ordinals.update(bar['above_char_ordinals'])
                    ordinals.update(bar['below_char_ordinals'])
            chars_by_page = {page: self._positioned_chars(page, sorted(ordinals)) for page, ordinals in ordinals_by_page.items()}
            for equation in equations:
                for bar in equation.get('fraction_bar_candidates', ()):
                    chars = chars_by_page[equation['pdf_page']]
                    for side in ('above', 'below'):
                        bar[f'{side}_chars'] = [{**chars[ordinal], 'ordinal': ordinal} for ordinal in bar[f'{side}_char_ordinals']]
        return equations

    def _positioned_chars(self, pdf_page, ordinals):
        with self._connect() as db:
            return {row['ordinal']: json.loads(row['content_json']) for row in db.execute("SELECT ordinal, content_json FROM geometry\n                       WHERE pdf_page=? AND kind='char'\n                         AND ordinal IN (SELECT value FROM json_each(?))", (pdf_page, json.dumps(ordinals)))}

    def math_region_chars(self, pdf_page, region_id, *, include_mappings=False):
        """Return the original positioned characters for one extracted math region."""
        region = next(self._records('math_regions', pdf_page=pdf_page, id=region_id), None)
        if region is None:
            raise KeyError((pdf_page, region_id))
        ordinals = region['context_char_ordinals']
        chars = self._positioned_chars(pdf_page, ordinals)
        result = [{**chars[ordinal], 'ordinal': ordinal} for ordinal in ordinals]
        if include_mappings:
            mappings = {glyph['ordinal']: glyph['mapping'] for glyph in region['math_glyphs']}
            for char in result:
                char['mapping'] = mappings.get(char['ordinal'])
        return result

    def references(self, pdf_page=None, *, clause_id=None, target_kind=None, source_role=None):
        """Return reference candidates filtered by source page, clause, kind, or role."""
        filters = {key: value for key, value in {'pdf_page': pdf_page, 'clause_id': clause_id, 'inferred_target_kind': target_kind, 'source_role': source_role}.items() if value is not None}
        return list(self._records('reference_links', **filters))

    def references_to(self, native_label, *, target_kind=None, clause_id=None, pdf_page=None):
        """Find references whose resolved targets include the label and optional kind.

        Each result includes only its matching targets in ``matched_targets``.
        The original targets and resolution status remain available on the row.
        """
        resolved_statuses = {'label_match', 'table_family_match', 'ambiguous'}
        results = []
        for row in self.references(pdf_page, clause_id=clause_id):
            if row['status'] not in resolved_statuses:
                continue
            matches = [target for target in row['targets'] if target.get('native_label', row['native_label']) == native_label and (target_kind is None or target['kind'] == target_kind)]
            if matches:
                results.append({**row, 'matched_targets': matches})
        return results

    def clause_citations(self, clause_id, *, include_descendants=False, pdf_page=None, include_appendices=False, include_clauses=False):
        """Return table, figure, equation and optional appendix and clause citations.

        Keep each citation's original source and target resolution data.
        Dotted descendants are included only when explicitly requested.
        """
        exact_clause = None if include_descendants else clause_id
        citations = {'tables': [], 'figures': [], 'equations': []}
        kinds = {'table': 'tables', 'figure': 'figures'}
        if include_appendices:
            citations['appendices'] = []
            kinds['appendix'] = 'appendices'
        if include_clauses:
            citations['clauses'] = []
            kinds['clause'] = 'clauses'

        def in_scope(row):
            label = row.get('clause_id') or ''
            return label == clause_id or (include_descendants and label.startswith(clause_id + '.'))
        for row in self.references(pdf_page, clause_id=exact_clause):
            if not in_scope(row):
                continue
            kind = row['inferred_target_kind']
            if include_clauses:
                if kind == 'clause' and row['status'] == 'contextual_mention':
                    continue
                if kind is None and row['status'] == 'label_match' and (len(row['targets']) == 1) and (row['targets'][0]['kind'] == 'clause'):
                    kind = 'clause'
            if kind in kinds:
                citations[kinds[kind]].append(row)
        for row in self.equation_references(pdf_page=pdf_page, clause_id=exact_clause):
            if in_scope(row):
                citations['equations'].append(row)
        return citations

    def equation_references(self, equation_label=None, *, pdf_page=None, clause_id=None, include_equations=False):
        """Return prose citations and optionally the source regions of each target equation."""
        filters = {key: value for key, value in {'equation_label': equation_label, 'pdf_page': pdf_page, 'clause_id': clause_id}.items() if value is not None}
        references = list(self._records('equation_references', **filters))
        if not include_equations:
            return references
        pages = {target['pdf_page'] for reference in references for target in reference['targets']}
        equations = {(page, equation['label_word_ordinal']): equation for page in pages for equation in self.equations(pdf_page=page, include_regions=True)}
        for reference in references:
            for target in reference['targets']:
                equation = equations[target['pdf_page'], target['label_word_ordinal']]
                if any((equation[key] != value for key, value in target.items())):
                    raise ValueError(f'Equation citation does not match its target: {target}')
                target['equation'] = equation
        return references

    def formula_or_comparison_candidates(self, *, pdf_page=None):
        """Return positioned staging candidates for formula and comparison review."""
        query = "SELECT id,pdf_page,x0,top,x1,bottom,payload_json,status\n                   FROM candidate WHERE kind='formula_or_comparison'"
        params = ()
        if pdf_page is not None:
            query += ' AND pdf_page=?'
            params = (pdf_page,)
        with self._connect() as db:
            return [{'id': row[_piping_reference_rc3('rc3:b3112.snapshot:7972:27')], 'pdf_page': row[_piping_reference_rc3('rc3:b3112.snapshot:7972:47')], 'bbox': tuple(row[_piping_reference_rc3('rc3:b3112.snapshot:7972:69'):_piping_reference_rc3('rc3:b3112.snapshot:7972:71')]), 'source': json.loads(row[_piping_reference_rc3('rc3:b3112.snapshot:7973:42')]), 'status': row[_piping_reference_rc3('rc3:b3112.snapshot:7973:61')]} for row in db.execute(query + ' ORDER BY pdf_page,id', params)]

    def figure_candidates(self, pdf_page):
        with self._connect() as db:
            rows = db.execute("SELECT native_label,x0,top,x1,bottom,payload_json,status\n                   FROM candidate WHERE kind='figure_caption' AND pdf_page=? ORDER BY id", (pdf_page,)).fetchall()
        return [{'pdf_page': pdf_page, 'native_label': row['native_label'], 'bbox': [row[k] for k in ('x0', 'top', 'x1', 'bottom')], 'payload': json.loads(row['payload_json']), 'status': row['status']} for row in rows]

    def symbols(self, symbol=None):
        """Return Appendix IV entries, preserving duplicate symbol definitions."""
        filters = {'symbol': symbol} if symbol is not None else {}
        return list(self._records('appendix_iv_symbols', **filters))

    def local_symbols(self, symbol=None, *, clause_id=None):
        """Return symbols defined within a specific clause, preserving case."""
        filters = {key: value for key, value in {'symbol': symbol, 'clause_id': clause_id}.items() if value is not None}
        return list(self._records('local_symbols', **filters))

    def resolve_symbol(self, symbol, *, clause_id=None):
        """Resolve a case-sensitive symbol from its clause or Appendix IV."""
        if not isinstance(symbol, str) or not symbol.strip():
            raise ValueError('Provide a nonempty symbol')
        if clause_id is not None and (not isinstance(clause_id, str) or not clause_id.strip()):
            raise ValueError('clause_id must be a nonempty string')
        local = self.local_symbols(symbol, clause_id=clause_id) if clause_id is not None else []
        appendix = self.symbols(symbol)
        candidates = local or appendix
        status = 'resolved' if len(candidates) == 1 else 'ambiguous' if candidates else 'not_found'
        return {'status': status, 'scope': 'clause' if local else 'appendix_iv' if appendix else None, 'definition': candidates[_piping_reference_rc3('rc3:b3112.snapshot:8013:37')] if status == 'resolved' else None, 'candidates': candidates, 'appendix_iv_entries': appendix}

    def review_ip_branch_route(self, request):
        """Return the Part IP branch design route and supporting clauses."""
        from fractions import Fraction
        from b3112.ip34_branch_route import review_branch_route
        review = review_branch_route(request)
        clauses = dict.fromkeys((clause.split('(')[0] for clause in review.clauses))
        lines = {clause: self.clause(clause)['lines'] for clause in clauses}
        scope_lines = lines.get('IP-3.4')
        if scope_lines is None:
            scope_lines = self.clause('IP-3.4')['lines']
        thin_wall = Fraction(request.run_od) >= 100 * Fraction(request.run_wall)
        evidence = self._linked_rule_evidence('review_ip_branch_route', review_branch_route.__name__, {'review': review, 'source_lines': {**lines, 'IP-3.4': scope_lines}}, {'ratio_rule': 'ratio_at_least_100' if thin_wall else 'ratio_under_100', 'route': review.clauses[_piping_reference_rc3('rc3:b3112.snapshot:8034:37')], 'branch_status': review.status}, include_review_values=True)
        return {'review': review, 'source_lines': lines, 'rule_evidence': evidence}

    def review_ip_branch_reinforcement(self, request, *, ring_width_constant=None, vent_hole_per_gr349g=None, reinforcement_material_differs=None, reinforcement_material_compatible=None, branch_intersects_run_longitudinal_weld=None, run_is_seamless=None, run_pressure_wall_calculation=None, branch_pressure_wall_calculation=None, run_weld_strength_reduction_factor=None, branch_weld_strength_reduction_factor=None, run_joint_factor_inputs=None, branch_joint_factor_inputs=None, reinforcement_basis=None):
        """See the public API and extraction documentation."""
        from b3112.ip34_welded_branch import calculate_reinforcement, _prepare_pressure_walls, _calculate_reinforcement, _exact_calculated_pressure_walls
        from b3112.gr52_operations import _work_control_finding
        applied_request, calculated_walls, straight_pipe_reviews, base_quality_factors, applied_quality_factors, joint_factor_reviews = _prepare_pressure_walls(request, run_pressure_wall_calculation=run_pressure_wall_calculation, branch_pressure_wall_calculation=branch_pressure_wall_calculation, run_weld_strength_reduction_factor=run_weld_strength_reduction_factor, branch_weld_strength_reduction_factor=branch_weld_strength_reduction_factor, run_joint_factor_inputs=run_joint_factor_inputs, branch_joint_factor_inputs=branch_joint_factor_inputs, joint_factor_lookup=self.review_ip_basic_joint_factor)
        exact_pressure_walls = _exact_calculated_pressure_walls(straight_pipe_reviews)
        review = _calculate_reinforcement(applied_request, exact_pressure_walls=exact_pressure_walls)
        findings = tuple((_work_control_finding(field, 'IP-3.4.2', request.ring_thickness > 0, value, page=102) for field, value in (('ring_width_constant', ring_width_constant), ('vent_hole_per_gr349g', vent_hole_per_gr349g))))
        findings += (_work_control_finding('reinforcement_material_compatible', 'IP-3.4.2', reinforcement_material_differs, reinforcement_material_compatible, page=_piping_reference_rc3('rc3:b3112.snapshot:8074:84')),)
        lines = self.clause(review.clause)['lines']
        if branch_intersects_run_longitudinal_weld is not None and type(branch_intersects_run_longitudinal_weld) is not bool:
            raise ValueError('Longitudinal weld intersection must be bool or None')
        if run_is_seamless is not None and type(run_is_seamless) is not bool:
            raise ValueError('run_is_seamless must be bool or None')
        if run_is_seamless and branch_intersects_run_longitudinal_weld:
            raise ValueError('A seamless run cannot have an intersecting longitudinal weld')
        run_stress_basis = 'S_permitted' if run_is_seamless else {True: 'SEW_required', False: 'S_permitted', None: 'intersection_evidence_required'}[branch_intersects_run_longitudinal_weld]
        thickness_basis, = self.requirements(candidate_id='ab757c366f0ccc1d2e15aafa')
        geometry_sources = {field: [line for line in lines if line['pdf_page'] == _piping_reference_rc3('rc3:b3112.snapshot:8092:43') and line['bbox'][_piping_reference_rc3('rc3:b3112.snapshot:8092:64')] < _piping_reference_rc3('rc3:b3112.snapshot:8092:69') and (start <= line['bbox'][_piping_reference_rc3('rc3:b3112.snapshot:8093:46')] < end)] for field, start, end in _piping_reference('b3112.snapshot:8151:37')}
        result = {'review': review, 'findings': findings, 'source_lines': lines, 'source_geometry_lines': geometry_sources, 'source_equation_candidates': self.equations(clause_id='IP-3.4.2', include_regions=True), 'pressure_wall_basis': {'requirement': thickness_basis, 'run_stress_basis': run_stress_basis, 'weld_joint_quality_reference': 'IX-3A', 'weld_strength_reduction_reference': 'IP-2.2.10(a)', 'branch_stress_basis': 'SEW_required', 'calculated_pressure_walls': calculated_walls, 'straight_pipe_reviews': straight_pipe_reviews, 'base_quality_factors': base_quality_factors, 'applied_quality_factors': applied_quality_factors, 'joint_factor_reviews': joint_factor_reviews, 'weld_strength_reduction_factors': {member: factor for member, factor in (('run', run_weld_strength_reduction_factor), ('branch', branch_weld_strength_reduction_factor)) if factor is not None}, 'straight_pipe_inputs': {member: calculation for member, calculation in (('run', run_pressure_wall_calculation), ('branch', branch_pressure_wall_calculation)) if calculation is not None}, 'supplied_run_pressure_wall': request.run_pressure_wall, 'supplied_branch_pressure_wall': request.branch_pressure_wall, 'applied_run_pressure_wall': applied_request.run_pressure_wall, 'applied_branch_pressure_wall': applied_request.branch_pressure_wall, 'exact_calculated_pressure_walls': exact_pressure_walls, 'pressure_wall_transport': 'exact_fraction/1'}}
        from .branch_binding import assess_branch
        from .api import release_identity
        result['branch_assessment'] = assess_branch(request, review, result['pressure_wall_basis'], reinforcement_basis, release=release_identity(self), work_controls=dict(ring_width_constant=ring_width_constant, vent_hole_per_gr349g=vent_hole_per_gr349g, reinforcement_material_differs=reinforcement_material_differs, reinforcement_material_compatible=reinforcement_material_compatible))
        result['rule_evidence'] = self._linked_rule_evidence('review_ip_branch_reinforcement', calculate_reinforcement.__name__, {**result, 'source_lines': {review.clause: lines}}, {'external_pressure': request.external_pressure}, include_review_values=True)
        return result

    def review_ip_branch_external_pressure(self, request, **evidence):
        """Apply IP-3.4.5 with caller-supplied pressure design wall thicknesses."""
        from dataclasses import replace
        result = self.review_ip_branch_reinforcement(replace(request, external_pressure=True), **evidence)
        lines = self.clause('IP-3.4.5')['lines']
        applied_pressure_walls = {'run': request.run_pressure_wall, 'branch': request.branch_pressure_wall}
        proof = self._linked_rule_evidence('review_ip_branch_external_pressure', 'calculate_reinforcement', {'review': result['review'], 'applied_pressure_walls': applied_pressure_walls, 'source_lines': {'IP-3.4.5': lines}}, {}, include_review_values=True)
        return {'review': result['review'], 'findings': result['findings'], 'applied_pressure_walls': applied_pressure_walls, 'pressure_wall_basis': result['pressure_wall_basis'], 'branch_assessment': result['branch_assessment'], 'source_lines': {'IP-3.4.5': lines, 'IP-3.4.2': result['source_lines']}, 'source_equation_candidates': result['source_equation_candidates'], 'source_geometry_lines': result['source_geometry_lines'], 'rule_evidence': [*proof, *result['rule_evidence']]}

    def review_ip_branch_design(self, evidence):
        """Return additional branch design findings and their positioned sources."""
        from b3112.ip34_design_evidence import review_branch_design
        findings = review_branch_design(evidence)
        lines = [line for line in self.clause('IP-3.4.4')['lines'] if line['pdf_page'] == _piping_reference_rc3('rc3:b3112.snapshot:8178:90')]
        proof = self._linked_rule_evidence('review_ip_branch_design', review_branch_design.__name__, {'findings': findings, 'source_lines': {'IP-3.4.4': lines}}, {})
        return {'findings': findings, 'source_lines': lines, 'rule_evidence': proof}

    def review_ip_extruded_outlet(self, design):
        """Return extruded outlet reinforcement areas and the IP-3.4.3 source."""
        from b3112.ip34_extruded_outlet import review_extruded_outlet
        review = review_extruded_outlet(design)
        lines = self.clause(review.clause)['lines']
        proof = self._linked_rule_evidence('review_ip_extruded_outlet', review_extruded_outlet.__name__, {'review': review, 'source_lines': {review.clause: lines}}, {'areas_calculated': review.areas is not None, 'k_rule_item': review.k_rule_item, 'geometry_checked': review.geometry_checked}, include_review_values=True)
        height_regions = [region for region in self.math_regions(102) if region['id'] in ('math:102:1:2284', 'math:102:1:2314')] if review.zone_height is not None else []
        return {'review': review, 'source_lines': lines, 'rule_evidence': proof, 'source_equation_candidates': self.equations(clause_id=review.clause, include_regions=True), 'source_zone_height_regions': height_regions, 'source_figure': self.figure('IP-3.4.3-1'), 'source_k_rule_lines': [line for line in lines if line['pdf_page'] == _piping_reference_rc3('rc3:b3112.snapshot:8211:39') and line['bbox'][_piping_reference_rc3('rc3:b3112.snapshot:8211:60')] >= _piping_reference_rc3('rc3:b3112.snapshot:8211:66') and (_piping_reference_rc3('rc3:b3112.snapshot:8212:20') <= line['bbox'][_piping_reference_rc3('rc3:b3112.snapshot:8212:40')] < _piping_reference_rc3('rc3:b3112.snapshot:8212:45'))]}

    def review_ip_extruded_header_identification(self, evidence):
        """Return the IP-3.4.3(h) header marking findings and their source."""
        from b3112.ip34_design_evidence import review_header_identification
        findings = review_header_identification(evidence)
        lines = self.clause('IP-3.4.3')['lines']
        proof = self._linked_rule_evidence('review_ip_extruded_header_identification', review_header_identification.__name__, {'findings': findings, 'source_lines': {'IP-3.4.3': lines}}, {})
        return {'findings': findings, 'source_lines': lines, 'rule_evidence': proof}

    def review_ip_branch_openings(self, openings, regions, pairs, *, extruded=False):
        """Return overlapping opening reinforcement checks and their source."""
        from b3112.ip34_multiple_openings import review_multiple_openings
        review = review_multiple_openings(openings, regions, pairs, extruded=extruded)
        clauses = ('IP-3.4.3', 'IP-3.4.2') if extruded else ('IP-3.4.2',)
        lines = {clause: self.clause(clause)['lines'] for clause in clauses}
        evidence = self._linked_rule_evidence('review_ip_branch_openings', review_multiple_openings.__name__, {'review': review, 'source_lines': lines}, {}, include_review_values=True)
        return {'review': review, 'source_lines': lines, 'rule_evidence': evidence, 'evaluation': review.evaluate_area_requirements().as_dict()}

    def review_ip_closure(self, design, *, engine=None, performance_table=None, performance_inputs=None, pressure_unit=None):
        """See the public API and extraction documentation."""
        from b3112.ip35_closure import review_closure, _validate_closure_input
        lines = self.clause('IP-3.5')['lines']
        boundary = next((i for i, line in enumerate(lines) if line['search_text'].startswith('(c) Openings')))
        lines = lines[:boundary]
        equations = self.equations('13', clause_id='IP-3.5', include_regions=True)
        performance = None
        if (performance_table is None) != (performance_inputs is None):
            raise ValueError('Provide the performance table and its evidence together')
        _validate_closure_input(design, pending_material=performance_table is not None)
        if performance_table is not None and design.listed_per_ip31 is False and (design.covered_by_bpvc_rules is True):
            from dataclasses import replace
            from decimal import Context, Decimal, localcontext
            if pressure_unit != 'psig':
                raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:8261:33'))
            performance = self.review_material_performance(performance_table, part='IP', design_pressure_psig=design.design_gauge_pressure, **performance_inputs)
            basis = performance['basis']
            if basis is None:
                return {'review': None, 'performance_review': performance, 'status': performance['status'], 'source_lines': lines, 'rule_table': self.table('IP-3.5-1'), 'rule_evidence': [], 'source_equation_candidates': equations}
            from b3112.exact import decimal_exact
            design = replace(design, material_factor=decimal_exact(basis.value))
        review = review_closure(design, engine)
        proof = self._linked_rule_evidence('review_ip_closure', review_closure.__name__, {'review': review, 'source_lines': {review.clause: lines}}, {'uses_bpvc': review.request is not None}, include_review_values=True)
        return {'review': review, 'source_lines': lines, 'rule_table': self.table(review.table), 'source_equation_candidates': equations, 'rule_evidence': proof, **({'performance_review': performance} if performance is not None else {})}

    def review_ip_closure_opening(self, **inputs):
        """Return opening reinforcement checks and positioned IP-3.5(c) source."""
        from b3112.ip35_openings import review_closure_opening
        from b3112.opening_binding import assess_opening
        from b3112.api import release_identity
        opening_basis = inputs.pop('opening_basis', None)
        review = review_closure_opening(**inputs)
        lines = self.clause('IP-3.5')['lines']
        boundary = next((i for i, line in enumerate(lines) if line['search_text'].startswith('(c) Openings')))
        lines = lines[boundary:]
        area_review = review.route == 'area_review'
        evidence = self._linked_rule_evidence('review_ip_closure_opening', review_closure_opening.__name__, {'review': review, 'findings': review.findings, 'source_lines': {'IP-3.5': lines}}, {'area_review': area_review, 'curved': not inputs['flat'], 'uses_opening_rules': area_review or review.route == 'inherent_reinforcement'}, include_review_values=True)
        return {'review': review, 'source_lines': lines, 'rule_evidence': evidence, 'opening_assessment': assess_opening(inputs, review, opening_basis, release=release_identity(self))}

    def review_ip_flange_route(self, **inputs):
        """Return the IP-3.6.1 flange design route and positioned source."""
        from b3112.ip36_flange import flange_route
        review = flange_route(**inputs)
        lines = self.clause('IP-3.6.1')['lines']
        evidence = self._linked_rule_evidence('review_ip_flange_route', flange_route.__name__, {'review': review, 'source_lines': {'IP-3.6.1': lines}}, {'route': review.status}, include_review_values=True)
        return {'review': review, 'source_lines': lines, 'rule_evidence': evidence}

    def review_ip_blind_flange(self, design=None, *, engine=None, listed_per_ip31=False, ug34_applicable=True, performance_table=None, performance_inputs=None, pressure_unit=None):
        """Return the IP-3.6.2 blind flange review and positioned source."""
        from b3112.ip36_flange import review_blind_flange, _validate_blind_flange_input
        equations = self.equations('14', clause_id='IP-3.6.2', include_regions=True)
        performance = None
        if (performance_table is None) != (performance_inputs is None):
            raise ValueError('Provide the performance table and its evidence together')
        _validate_blind_flange_input(design, listed_per_ip31=listed_per_ip31, ug34_applicable=ug34_applicable, pending_material=performance_table is not None)
        if performance_table is not None and listed_per_ip31 is False and (ug34_applicable is True) and (design is not None):
            from dataclasses import replace
            from decimal import Context, Decimal, localcontext
            if pressure_unit != 'psig':
                raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:8334:33'))
            performance = self.review_material_performance(performance_table, part='IP', design_pressure_psig=design.pressure, **performance_inputs)
            basis = performance['basis']
            if basis is None:
                return {'review': None, 'performance_review': performance, 'status': performance['status'], 'source_lines': self.clause('IP-3.6.2')['lines'], 'rule_evidence': [], 'source_equation_candidates': equations}
            from b3112.exact import decimal_exact
            design = replace(design, material_factor=decimal_exact(basis.value))
        review = review_blind_flange(design, engine=engine, listed_per_ip31=listed_per_ip31, ug34_applicable=ug34_applicable)
        lines = self.clause(review.clause)['lines']
        evidence = self._linked_rule_evidence('review_ip_blind_flange', review_blind_flange.__name__, {'review': review, 'source_lines': {review.clause: lines}}, {'uses_ug34': review.request is not None}, include_review_values=True)
        return {'review': review, 'source_lines': lines, 'rule_evidence': evidence, 'source_equation_candidates': equations, **({'performance_review': performance} if performance is not None else {})}

    def calculate_ip_permanent_blank(self, *, performance_table=None, performance_inputs=None, pressure_unit=None, **inputs):
        """Return the IP-3.6.3 blank thickness calculation and positioned source."""
        from b3112.ip36_blank import calculate_blank, _validate_blank_inputs
        equations = self.equations('15', clause_id='IP-3.6.3', include_regions=True)
        performance = None
        if (performance_table is None) != (performance_inputs is None):
            raise ValueError('Provide the performance table and its evidence together')
        if performance_table is not None:
            from decimal import Context, Decimal, localcontext
            if 'material_factor' in inputs:
                raise ValueError('Provide a material factor or an IX-5 table review')
            if pressure_unit != 'psig':
                raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:8372:33'))
            _validate_blank_inputs(**inputs, material_factor=None, pending_material=True)
            performance = self.review_material_performance(performance_table, part='IP', design_pressure_psig=inputs['pressure'], **performance_inputs)
            basis = performance['basis']
            if basis is None:
                return {'review': None, 'performance_review': performance, 'status': performance['status'], 'source_lines': self.clause('IP-3.6.3')['lines'], 'rule_evidence': [], 'source_equation_candidates': equations}
            from b3112.exact import decimal_exact
            inputs['material_factor'] = decimal_exact(basis.value)
        review = calculate_blank(**inputs)
        lines = self.clause(review.clause)['lines']
        evidence = self._linked_rule_evidence('calculate_ip_permanent_blank', calculate_blank.__name__, {'review': review, 'source_lines': {review.clause: lines}}, {}, include_review_values=True)
        return {'review': review, 'source_lines': lines, 'rule_evidence': evidence, 'source_equation_candidates': equations, **({'performance_review': performance} if performance is not None else {})}

    def review_ip_reducer(self, kind, **inputs):
        """Return the applicable IP-3.7 reducer route and source."""
        from b3112.ip37_reducer import review_reducer
        review = review_reducer(kind, **inputs)
        references = [review.clause]
        if review.sections:
            references.append('IP-3.5')
        elif review.status == 'ip382_qualification_path':
            references.append('IP-3.8.2')
        elif review.status == 'ip31_listed_route':
            references.append('IP-3.1')
        lines = {clause: self.clause(clause)['lines'] for clause in references}
        evidence = self._linked_rule_evidence('review_ip_reducer', review_reducer.__name__, {'review': review, 'source_lines': lines}, {'uses_sections': bool(review.sections)}, include_review_values=True)
        return {'review': review, 'source_lines': lines, 'rule_evidence': evidence}

    def review_ip_component_qualification(self, **inputs):
        """Return the IP-3.8.1–.3 qualification review and applicable clauses."""
        from b3112.ip38_qualification import review_qualification
        review = review_qualification(**inputs)
        clauses = ('IP-3.8.2', review.clause) if review.clause == 'IP-3.8.3' else (review.clause,)
        lines = {clause: self.clause(clause)['lines'] for clause in clauses}
        evidence = self._linked_rule_evidence('review_ip_component_qualification', review_qualification.__name__, {'review': review, 'findings': review.findings, 'source_lines': lines}, {}, include_review_values=True)
        return {'review': review, 'source_lines': lines, 'rule_evidence': evidence}

    def review_ip_expansion_joint(self, design):
        """Return IP-3.8.4 expansion joint findings and source."""
        from b3112.ip38_expansion_joint import JointType, review_expansion_joint
        review = review_expansion_joint(design)
        lines = self.clause('IP-3.8.4')['lines']
        evidence = self._linked_rule_evidence('review_ip_expansion_joint', review_expansion_joint.__name__, {'review': review, 'findings': review.findings, 'source_lines': {'IP-3.8.4': lines}}, {'design_item': 'a' if design.kind == JointType.METALLIC_BELLOWS else 'b', 'bellows': design.kind != JointType.OTHER}, include_review_values=True)
        return {'review': review, 'source_lines': lines, 'rule_evidence': evidence}

    def review_ip_valve(self, evidence):
        """Return IP-4.1 valve and specialty component findings and source."""
        from b3112.ip4_components import review_valve
        findings = review_valve(evidence)
        lines = {clause: self.clause(clause)['lines'] for clause in ('IP-4.1', 'IP-4.1.1', 'IP-4.1.2')}
        proof = self._linked_rule_evidence('review_ip_valve', review_valve.__name__, {'findings': findings, 'source_lines': lines}, {})
        return {'findings': findings, 'source_lines': lines['IP-4.1'], 'rule_evidence': proof}

    def review_ip_component_bolting(self, evidence):
        """See the public API and extraction documentation."""
        from b3112.ip4_components import review_bolting
        review = review_bolting(evidence)
        lines = [line for line in self.clause('IP-4.2')['lines'] if line['pdf_page'] == _piping_reference_rc3('rc3:b3112.snapshot:8459:88')]
        result = {'review': review, 'findings': review.findings, 'source_lines': {'IP-4.2': lines}}
        proof = self._linked_rule_evidence('review_ip_component_bolting', review_bolting.__name__, result, {'has_tapped_holes': evidence.pressure_retaining_tapped_holes_in_metallic_component}, include_review_values=True)
        return {**result, 'source_lines': lines, 'rule_evidence': proof}

    def _ip_joint_findings(self, findings):
        """Attach positioned source for the clauses and pages cited by findings."""
        sources = {}
        for clause, page in dict.fromkeys(((item.clause.split('(')[_piping_reference_rc3('rc3:b3112.snapshot:8471:66')], item.pdf_page) for item in findings)):
            sources.setdefault(clause, []).extend((line for line in self.clause(clause)['lines'] if line['pdf_page'] == page))
        return {'findings': findings, 'source_lines': sources}

    def review_ip_welded_joint(self, evidence):
        from b3112.ip52_welded_joint import review_welded_joint
        return self._ip_joint_rule_evidence('review_ip_welded_joint', review_welded_joint, review_welded_joint(evidence))

    def _ip_joint_rule_evidence(self, wrapper, handler, findings, **inputs):
        result = self._ip_joint_findings(findings)
        return {**result, 'rule_evidence': self._linked_rule_evidence(wrapper, handler.__name__, result, inputs)}

    def review_ip_flange_selection(self, evidence):
        from b3112.ip53_selection import review_flange_selection
        return self._ip_joint_rule_evidence('review_ip_flange_selection', review_flange_selection, review_flange_selection(evidence))

    def review_ip_flange_bolting(self, evidence):
        from b3112.ip53_selection import review_flange_bolting
        review = review_flange_bolting(evidence)
        return {'review': review, **self._ip_joint_rule_evidence('review_ip_flange_bolting', review_flange_bolting, review.findings)}

    def review_ip_flange_joint(self, evidence, **inputs):
        from b3112.ip53_flange_joint import review_flange_joint
        return self._ip_joint_rule_evidence('review_ip_flange_joint', review_flange_joint, review_flange_joint(evidence, **inputs))

    def review_ip_service_joint(self, kind, **inputs):
        """Review an IP-5.4–5.8 service joint using the selected rule."""
        from enum import Enum
        if not isinstance(kind, str) or isinstance(kind, Enum):
            raise TypeError('Service joint kind requires its string role,not an Enum domain')
        from b3112 import ip54_58_joints as joints
        handlers = {'expanded': joints.review_expanded_joint, 'taper_threaded': joints.review_taper_threaded, 'straight_threaded': joints.review_straight_threaded, 'tubing': joints.review_tubing_joint, 'brazed': joints.review_brazed_joint, 'special': joints.review_special_joint}
        if kind in ('caulked', 'soldered', 'soldered_fillet'):
            if inputs:
                raise ValueError('A prohibited joint designation takes no evidence')
            handler = joints.review_prohibited_joint
            findings = (handler(kind),)
        elif kind in handlers:
            handler = handlers[kind]
            findings = handler(**inputs)
        else:
            raise ValueError('Unknown IP-5 service joint kind')
        return self._ip_joint_rule_evidence('review_ip_service_joint', handler, findings, kind=kind)

    def review_ip_flexibility_screen(self, design):
        """Return the IP-6.1.5 flexibility screening route and source."""
        from b3112.ip61_flexibility_screen import screen_flexibility
        from b3112.system_analysis import validate_analysis_binding, bind_local_result
        from b3112.api import release_identity
        validate_analysis_binding(design=design, release=release_identity(self))
        review = screen_flexibility(design)
        payload = bind_local_result(self, 'review_ip_flexibility_screen', review, ('IP-6.1.5',), flat_sources=True, require_rule_evidence=review.lhs is not None, equation_lookup=lambda: self.equations('16', clause_id='IP-6.1.5', include_regions=True), rule_lookup=lambda payload: self._linked_rule_evidence('review_ip_flexibility_screen', screen_flexibility.__name__, {'review': review, 'source_lines': {'IP-6.1.5': payload['source_lines']}}, {'evaluated_equation': review.lhs is not None}, include_review_values=True))
        return payload

    def review_ip_flexibility_system_basis(self, **evidence):
        """Return IP-6.1.5(c) system modeling findings and positioned source."""
        from b3112.ip61_flexibility_screen import review_system_analysis_basis
        return self._ip_joint_rule_evidence('review_ip_flexibility_system_basis', review_system_analysis_basis, review_system_analysis_basis(**evidence))

    def review_ip_formal_flexibility_analysis(self, design, **evidence):
        """See the public API and extraction documentation."""
        from b3112.ip61_flexibility_screen import review_formal_analysis
        screening = self.review_ip_flexibility_screen(design)['review']
        return {'screening': screening, 'analysis_boundary': screening.analysis_boundary, **self._ip_joint_rule_evidence('review_ip_formal_flexibility_analysis', review_formal_analysis, review_formal_analysis(screening, **evidence))}

    def calculate_ip_displacement_from_moments(self, design):
        """Return displacement stress from analyzed moment ranges and source."""
        from b3112.ip61_displacement import displacement_stress
        from b3112.system_analysis import validate_analysis_binding, bind_local_result
        from b3112.api import release_identity
        validate_analysis_binding(design=design, release=release_identity(self))
        review = displacement_stress(design)
        payload = bind_local_result(self, 'calculate_ip_displacement_from_moments', review, ('IP-6.1.5',), flat_sources=True, equation_lookup=lambda: [row for row in self.equations(clause_id='IP-6.1.5', include_regions=True) if row['equation_label'] in review.equations], rule_lookup=lambda payload: self._linked_rule_evidence('calculate_ip_displacement_from_moments', displacement_stress.__name__, {'review': review, 'source_lines': {'IP-6.1.5': payload['source_lines']}}, {'reducing_branch': design.reducing_branch is not None}, include_review_values=True))
        return payload

    def review_ip_flexibility_analysis_basis(self, **evidence):
        """Return IP-6.1.3 analysis findings and their positioned source."""
        from b3112.ip6_design_objectives import review_flexibility_analysis_basis
        return {'findings': review_flexibility_analysis_basis(**evidence), 'source_lines': self.clause('IP-6.1.3')['lines'], 'self_springing_basis': self.requirements(clause_id='IP-6.1.3', candidate_id='a72dfdfc22da82163cb21c6f')}

    def normalize_ip_segment_displacement_stress(self, stress, *, operating_modulus, ambient_modulus):
        """See the public API and extraction documentation."""
        from b3112.ip6_design_objectives import normalize_segment_displacement_stress
        return {'stress': normalize_segment_displacement_stress(stress, operating_modulus=operating_modulus, ambient_modulus=ambient_modulus), 'source_lines': [line for line in self.clause('IP-6.1.3')['lines'] if line['pdf_page'] == _piping_reference_rc3('rc3:b3112.snapshot:8604:101')]}

    def review_ip_flexibility_applicability(self, **evidence):
        """Return the IP-6.1 applicability finding and positioned source."""
        from b3112.ip6_design_objectives import review_flexibility_applicability
        findings = review_flexibility_applicability(**evidence)
        lines = [line for line in self.clause('IP-6.1')['lines'] if line['clause_label'] == 'IP-6.1']
        result = {'findings': findings, 'source_lines': lines}
        if any((finding.field == 'average_axial_displacement_stress_considered' for finding in findings)):
            result['rule_evidence'] = self._linked_rule_evidence('review_ip_flexibility_applicability', 'review_flexibility_applicability', {'findings': findings, 'source_lines': {'IP-6.1': lines}}, evidence)
        return result

    def review_ip_flexibility_requirements(self, **evidence):
        """Return piping flexibility requirements and their positioned sources."""
        from b3112.ip6_design_objectives import review_flexibility_requirements
        return {'findings': review_flexibility_requirements(**evidence), 'source_lines': {label: self.clause(label)['lines'] for label in ('IP-6.1.1', 'IP-6.1.2', 'IP-6.1.8')}, 'layout_risk_basis': self.requirements(clause_id='IP-6.1.8', candidate_id=_piping_reference_rc3('rc3:b3112.snapshot:8628:47'), include_citations=True)}

    def review_ip_piping_movements(self, **evidence):
        """Return IP-6.1.7 movement findings and their source."""
        from b3112.ip6_design_objectives import review_piping_movements
        return {'findings': review_piping_movements(**evidence), 'source_lines': self.clause('IP-6.1.7')['lines']}

    def review_ip_support_objectives(self, **inputs):
        """Return IP-6.2.1 support objective findings and their source."""
        from b3112.ip6_design_objectives import review_support_objectives
        result = self._ip_joint_rule_evidence('review_ip_support_objectives', review_support_objectives, review_support_objectives(**inputs))
        return {**result, 'source_lines': self.clause('IP-6.2.1')['lines']}

    def review_ip_support_load_basis(self, basis):
        """Return support loading findings and their positioned source."""
        from b3112.ip62_supports import review_load_basis
        return self._ip_joint_rule_evidence('review_ip_support_load_basis', review_load_basis, review_load_basis(basis))

    def review_ip_support_stress(self, design):
        """Return support stress checks and their positioned source."""
        from b3112.ip62_supports import review_support_stress
        review = review_support_stress(design)
        result = self._ip_joint_rule_evidence('review_ip_support_stress', review_support_stress, review.findings)
        if 'IP-6.2.3' not in result['source_lines']:
            result['source_lines']['IP-6.2.3'] = self.clause('IP-6.2.3')['lines']
        return {'review': review, **result}

    def review_ip_flexibility_calculation_basis(self, **evidence):
        """See the public API and extraction documentation."""
        from b3112.ip6_design_objectives import review_flexibility_calculation_basis
        return self._ip_joint_findings(review_flexibility_calculation_basis(**evidence))

    def calculate_ip_thermal_inputs(self, design, properties):
        """See the public API and extraction documentation."""
        from b3112.ip61_thermal import thermal_inputs
        return {'review': thermal_inputs(design, properties), 'source_lines': self.clause('IP-6.1.4')['lines']}

    def review_ip_reaction_basis(self, **evidence):
        """See the public API and extraction documentation."""
        from b3112.ip61_reactions import review_reaction_basis
        return self._ip_joint_findings(review_reaction_basis(**evidence))

    def estimate_ip_reactions(self, extremes, **inputs):
        """See the public API and extraction documentation."""
        from b3112.ip61_reactions import estimate_reactions
        from b3112.system_analysis import validate_analysis_binding, bind_local_result
        from b3112.api import release_identity
        validate_analysis_binding(basis=inputs.get('basis'), release=release_identity(self))
        review = estimate_reactions(extremes, **inputs)
        return bind_local_result(self, 'estimate_ip_reactions', review, ('IP-6.1.6',), flat_sources=True, equation_lookup=lambda: self.equations(clause_id='IP-6.1.6', include_regions=True))

    def review_ip_displacement_joint_quality(self, stress, evidence):
        from b3112.ip61_joint_quality import review_joint_quality
        from b3112.ip61_displacement import DisplacementReview, validate_call_scope
        from b3112.api import release_identity
        validate_call_scope('review_ip_displacement_joint_quality', {'stress': stress}, (), release=release_identity(self))
        payload = self._ip_joint_rule_evidence('review_ip_displacement_joint_quality', review_joint_quality, review_joint_quality(stress, evidence))
        payload['trigger_basis'] = 'declared_stress_flag'
        if type(stress) is DisplacementReview:
            payload['analysis_boundary'] = stress.analysis_boundary
        return payload

    def review_ip_displacement_and_examination(self, design, evidence):
        """See the public API and extraction documentation."""
        stress = self.calculate_ip_displacement_from_moments(design)
        examination = self.review_ip_displacement_joint_quality(stress['review'], evidence)
        return {**stress, 'findings': examination['findings'], 'examination_source_lines': examination['source_lines'], 'trigger_basis': 'local_displacement_calculation', 'examination_rule_evidence': examination['rule_evidence']}

    def review_ip_support_material(self, evidence):
        from b3112.ip62_material_threads import review_support_material
        return self._ip_joint_rule_evidence('review_ip_support_material', review_support_material, review_support_material(evidence))

    def review_ip_support_adjustment_threads(self, **evidence):
        from b3112.ip62_material_threads import review_adjustment_threads
        return self._ip_joint_rule_evidence('review_ip_support_adjustment_threads', review_adjustment_threads, review_adjustment_threads(**evidence))

    def review_ip_support_fixture(self, kind, evidence, **inputs):
        from b3112.ip62_fixtures import review_fixture
        return self._ip_joint_rule_evidence('review_ip_support_fixture', review_fixture, review_fixture(kind, evidence, **inputs), kind=kind)

    def review_ip_support_attachment(self, evidence, **inputs):
        from b3112.ip62_fixtures import review_attachment
        review = review_attachment(evidence, **inputs)
        return {'review': review, **self._ip_joint_rule_evidence('review_ip_support_attachment', review_attachment, review.findings)}

    def review_ip_support_attachment_reinforcement(self, **evidence):
        """Return the reinforcement permission and its positioned source."""
        from b3112.ip62_fixtures import review_attachment_reinforcement
        return self._ip_joint_rule_evidence('review_ip_support_attachment_reinforcement', review_attachment_reinforcement, review_attachment_reinforcement(**evidence))

    def review_ip_support_structural_connection(self, **evidence):
        from b3112.ip62_fixtures import review_structural_connection
        return self._ip_joint_rule_evidence('review_ip_support_structural_connection', review_structural_connection, review_structural_connection(**evidence))

    def review_ip_instrument_piping(self, evidence):
        """See the public API and extraction documentation."""
        from b3112.ip7_systems import review_instrument
        return self._ip_joint_rule_evidence('review_ip_instrument_piping', review_instrument, review_instrument(evidence))

    def review_ip_relief_system(self, **evidence):
        """Review an IP-7.2 relief path and return the governing sources."""
        from b3112.ip7_systems import review_relief_system
        result = review_relief_system(**evidence)
        lines = {label: [line for line in self.clause(label)['lines'] if line['clause_label'] == label] for label in ('IP-7.2', 'IP-7.2.1', 'IP-7.2.2', 'IP-7.2.3')}
        proof = self._linked_rule_evidence('review_ip_relief_system', review_relief_system.__name__, {**result, 'source_lines': lines}, {})
        for wrapper, handler in _piping_reference('b3112.snapshot:8841:32'):
            proof.extend(self._linked_rule_evidence(wrapper, handler, {**result, 'source_lines': lines}, {}))
        return {**result, 'source_lines': lines, 'rule_evidence': proof}

    def review_ip_relief_stop_valve(self, evidence):
        """Return IP-7.2.1 relief stop valve findings and positioned source."""
        from b3112.ip7_systems import review_stop_valve
        return self._ip_joint_rule_evidence('review_ip_relief_stop_valve', review_stop_valve, review_stop_valve(evidence))

    def review_ip_relief_discharge(self, evidence):
        """Return IP-7.2.2 discharge piping findings and positioned source."""
        from b3112.ip7_systems import review_discharge
        return self._ip_joint_rule_evidence('review_ip_relief_discharge', review_discharge, review_discharge(evidence))

    def review_ip_relief_device(self, evidence):
        """Return IP-7.2.3 relief device findings, BPVC references, and source."""
        from b3112.ip7_systems import review_device
        review = review_device(evidence)
        return {'review': review, **self._ip_joint_rule_evidence('review_ip_relief_device', review_device, review.findings)}

    def ip_construction_referrals(self, *, clause_id=None, target_label=None):
        """Look up indexed IP-9 construction referrals by source or target label."""
        filters = {key: value for key, value in {'clause_id': clause_id, 'target_label': target_label}.items() if value is not None}
        try:
            return list(self._records('ip_construction_referrals', **filters))
        except FileNotFoundError:
            return []

    def ip_construction_references(self, clause, *, include_targets=False):
        """Return IP-9 referrals and optionally the target clauses and indexed callables."""
        from b3112.ip9_construction_scope import construction_references
        references = construction_references(clause)
        lines = self.clause(clause)['lines']
        if clause == 'IP-9.18':
            lines = lines[:3]
        result = {'references': references, 'source_lines': lines}
        if include_targets:
            targets = []
            links = self.rule_api_links()
            for reference in references:
                if reference == _piping_reference_rc3('rc3:b3112.snapshot:8831:32'):
                    appendix = self.appendix('A')
                    targets.append({'reference': reference, 'kind': 'appendix', 'pdf_pages': list(range(appendix['pdf_page_start'], appendix['pdf_page_end'] + _piping_reference_rc3('rc3:b3112.snapshot:8835:87'))), 'descendant_api_links': [link for link in links if (link.get('clause_id') or '').startswith('A-')]})
                    continue
                label = reference.split('(')[0]
                headings = self.clause_review_index(clause_id=label)
                if label == 'IP-6':
                    chapters = [row for row in self.clause_review_index() if row['clause_id'].startswith(label + '.')]
                    targets.append({'reference': reference, 'kind': 'chapter', 'clauses': chapters, 'descendant_api_links': [link for link in links if (link.get('clause_id') or '').startswith(label + '.')]})
                    continue
                targets.append({'reference': reference, 'kind': 'clause', 'heading': headings[_piping_reference_rc3('rc3:b3112.snapshot:8852:52')] if headings else None, 'exact_api_links': [link for link in links if link.get('clause_id') == label], 'descendant_api_links': [link for link in links if reference == label and (link.get('clause_id') or '').startswith(label + '.')]})
            result['targets'] = targets
        return result

    def review_ip_construction_referral(self, clause):
        """Return the printed referral and the indexed target routes for one IP-9 clause."""
        result = self.ip_construction_references(clause, include_targets=True)
        return {**result, 'referral': {'printed_references': result['references'], 'targets': result['targets']}}

    def review_ip_construction_scope(self, **evidence):
        """Return general IP-9 construction findings and their source."""
        from b3112.ip9_construction_scope import review_construction_scope
        return self._ip_joint_findings(review_construction_scope(**evidence))

    def review_ip_construction_appendix(self, section, *, applies=None, requirements_met=None):
        """Apply IP-9.6 to one appendix using its cataloged publication and obligation status."""
        from b3112.ip9_construction_scope import review_construction_appendix
        appendix = self.appendix(section)
        if appendix['publication_status'] != 'included':
            raise ValueError(f"Appendix {appendix['section']}{_piping_reference_rc3('rc3:b3112.snapshot:8881:61:f2')}")
        finding = review_construction_appendix(section=appendix['section'], mandatory=appendix['section_kind'] == 'mandatory_appendix', applies=applies, requirements_met=requirements_met)
        return {**self._ip_joint_findings((finding,)), 'appendix': appendix}

    def review_ip_piping_cleaning(self, **evidence):
        """See the public API and extraction documentation."""
        from b3112.ip9_construction_scope import review_piping_cleaning
        result = self._ip_joint_findings(review_piping_cleaning(**evidence))
        result['source_lines']['IP-9.18'] = self.ip_construction_references('IP-9.18')['source_lines']
        return result

    def review_ip_construction_responsibilities(self, *, role, evidence=None):
        """Review the GR-1.2 responsibilities referred to by IP-9.2."""
        result = self.review_general_responsibilities(role=role, evidence=evidence)
        result['source_lines']['IP-9.2'] = self.clause('IP-9.2')['lines']
        return result

    def review_ip_construction_packaged_equipment(self, scope, *, scope_context=None):
        """Review interconnecting piping under IP-9.4 and GR-1.4."""
        from .gr_scope_contract import ScopeSources
        result = self.review_packaged_equipment(scope, scope_context=scope_context)
        return ScopeSources(self, 'review_ip_construction_packaged_equipment', result).bind_ip_referral(scope, scope_context)

    def review_ip_construction_exclusion(self, *, excluded_by_part_ip_or_pl=None):
        """Return the IP-9.5 exclusion and its GR-1.4(a) source."""
        from b3112.gr14_packaged_equipment import PackagedEquipmentScope
        from b3112.ip9_construction_scope import review_packaged_equipment_exclusion
        excluded = review_packaged_equipment_exclusion(excluded_by_part_ip_or_pl=excluded_by_part_ip_or_pl)
        scope = self.review_packaged_equipment(PackagedEquipmentScope(excluded_by_part_ip_or_pl=excluded))
        clause = 'GR-1.4(a)'
        return {'excluded': excluded, 'source_lines': {'IP-9.5': self.clause('IP-9.5')['lines'], 'GR-1.4': scope['source_lines']}, 'scope_source_lines': {clause: scope['scope_source_lines'][clause]}, 'rule_evidence': [row for row in scope['rule_evidence'] if any((finding.clause == clause for finding in row['findings']))]}

    @joining_review
    def review_ip_construction_joining(self, *, process, stage, gr_requirements_applied=None, part_requirements_applied=None):
        """See the public API and extraction documentation."""
        _joining = current_joining()
        result = _joining.source('review_joining_construction_basis', process=process, stage=stage, part='IP', gr_requirements_applied=gr_requirements_applied, part_requirements_applied=part_requirements_applied)
        gr_finding = next((finding for finding in result['findings'] if finding.field == 'gr_requirements_applied'))
        from b3112.ip34_design_evidence import Finding
        return {'findings': result['findings'], 'construction_findings': (Finding('gr_requirements_applied', 'IP-9.6.1', gr_finding.status, _piping_reference_rc3('rc3:b3112.snapshot:8935:140')),), 'source_lines': {'IP-9.6.1': _joining.source('clause', 'IP-9.6.1')['lines'], 'GR-3.2': result['source_lines']}}

    @joining_review
    def evaluate_ip_construction_joining(self, operation, /, **evidence):
        """Apply the selected GR-3.2 process or qualification rule under IP-9.6.1."""
        _joining = current_joining()
        if 'part' in evidence and evidence['part'] != 'IP':
            raise ValueError('IP-9.6.1 fixes the child qualification part to IP')
        if operation == 'qualification':
            evidence = {**evidence, 'part': 'IP'}
        routes = {'material_compatibility': ('GR-3.2.1', self.review_joining_material_compatibility), 'organization_responsibility': ('GR-3.2.2', self.review_joining_organization_responsibility), 'process': ('GR-3.2.3', self.review_joining_process), 'qualification': ('GR-3.2.4', self.review_welding_brazing_qualification), 'welding_process': ('GR-3.2.5(a)', self.review_welding_process_requirements), 'mechanized_variables': ('GR-3.2.5(b)', self.review_mechanized_welding_variables), 'brazing_process': ('GR-3.2.5(c)', self.review_brazing_process_requirements), 'external_procedure': ('GR-3.2.6', self.review_external_procedure_qualification), 'external_performance': ('GR-3.2.7', self.review_external_performance_qualification), 'operator_qualification': ('GR-3.2.8', self.review_welding_operator_qualification), 'records': ('GR-3.2.9', self.review_welding_brazing_records), 'requalification': ('GR-3.2.10', self.review_welding_brazing_requalification)}
        if operation not in routes:
            raise ValueError(f'Unknown joining operation: {operation}')
        label, review = routes[operation]
        result = _joining.child(review, **evidence)
        return {**result, 'source_lines': {'IP-9.6.1': _joining.source('clause', 'IP-9.6.1')['lines'], label: result['source_lines']}}

    @joining_review
    def review_ip_construction_joining_material(self, kind, /, **evidence):
        """See the public API and extraction documentation."""
        _joining = current_joining()
        routes = {'welding_filler': ('GR-3.3.1', self.review_welding_filler_material), 'backing_ring': ('GR-3.3.2', self.review_backing_ring), 'consumable_insert': ('GR-3.3.3', self.review_consumable_insert), 'brazing_filler': ('GR-3.3.4', self.review_brazing_filler_material)}
        if kind not in routes:
            raise ValueError(f'Unknown joining material kind: {kind}')
        if 'brazing' in evidence:
            raise ValueError('The joining material kind determines whether brazing applies')
        label, review = routes[kind]
        result = _joining.child(review, **evidence)
        result = {**result, 'source_lines': {'IP-9.6.2': _joining.source('clause', 'IP-9.6.2')['lines'], label: result['source_lines']}}
        inherited_links = _joining.source('_linked_rule_evidence', 'review_ip_construction_joining_material', _piping_reference('b3112.snapshot:9029:110')[kind], result, {**evidence, 'kind': kind}, candidate_ids={row['id'] for row in _joining.source('requirements', clause_id='IP-9.6.2')})
        return {**result, 'rule_evidence': [*result['rule_evidence'], *inherited_links]}

    def evaluate_ip_construction_weld(self, operation, /, **inputs):
        """See the public API and extraction documentation."""
        if 'part' in inputs and inputs['part'] != 'IP':
            raise ValueError('IP-9.7 fixes the child weld construction part to IP')
        if operation == 'weld_diameter_transition':
            inputs = {**inputs, 'part': 'IP'}
        routes = {'weld_construction_basis': ('', self.review_weld_construction_basis), 'construction_weld_repair': (_piping_reference_rc3('rc3:b3112.snapshot:8974:41'), self.review_construction_weld_repair), 'component_surface_cleaning': (_piping_reference_rc3('rc3:b3112.snapshot:8975:43'), self.review_component_surface_cleaning), 'pipe_end_preparation': (_piping_reference_rc3('rc3:b3112.snapshot:8976:37'), self.review_pipe_end_preparation), 'tack_weld': (_piping_reference_rc3('rc3:b3112.snapshot:8977:26'), self.review_tack_weld), 'autogenous_butt_geometry': (_piping_reference_rc3('rc3:b3112.snapshot:8978:41'), self.review_autogenous_butt_geometry), 'groove_weld_geometry': (_piping_reference_rc3('rc3:b3112.snapshot:8979:37'), self.review_groove_weld_geometry), 'branch_weld_opening': (_piping_reference_rc3('rc3:b3112.snapshot:8980:36'), self.review_branch_weld_opening), 'circumferential_weld': (_piping_reference_rc3('rc3:b3112.snapshot:8981:37'), self.review_circumferential_weld), 'weld_end_transition': (_piping_reference_rc3('rc3:b3112.snapshot:8982:36'), self.review_weld_end_transition), 'weld_diameter_transition': (_piping_reference_rc3('rc3:b3112.snapshot:8983:41'), self.review_weld_diameter_transition), 'weld_strength_transition': (_piping_reference_rc3('rc3:b3112.snapshot:8984:41'), self.review_weld_strength_transition), 'weld_end_envelope_limits': (_piping_reference_rc3('rc3:b3112.snapshot:8985:41'), self.weld_end_envelope_limits), 'weld_reinforcement': (_piping_reference_rc3('rc3:b3112.snapshot:8986:35'), self.review_weld_reinforcement), 'weld_surface_finish': (_piping_reference_rc3('rc3:b3112.snapshot:8987:36'), self.review_weld_surface_finish), 'branch_attachment_weld': (_piping_reference_rc3('rc3:b3112.snapshot:8988:39'), self.review_branch_attachment_weld), 'mitered_joint': (_piping_reference_rc3('rc3:b3112.snapshot:8989:30'), self.review_mitered_joint), 'lap_construction': (_piping_reference_rc3('rc3:b3112.snapshot:8990:33'), self.review_lap_construction)}
        if operation not in routes:
            raise ValueError(f'Unknown weld construction operation: {operation}')
        suffix, review = routes[operation]
        result = review(**inputs)
        result = {**result, 'source_lines': {'IP-9.7' + suffix: self.clause('IP-9.7' + suffix)['lines'][:_piping_reference_rc3('rc3:b3112.snapshot:8997:72')], 'GR-3.4' + suffix: result['source_lines']}}
        if suffix in _piping_reference('b3112.snapshot:9065:21') or operation == 'weld_end_transition':
            clause = 'IP-9.7' + suffix
            local = {**result, 'source_lines': {clause: result['source_lines'][clause]}}
            evidence = self._linked_rule_evidence('evaluate_ip_construction_weld', review.__name__, local, inputs)
            combined = {row['requirement']['id']: row for row in result['rule_evidence']}
            for row in evidence:
                current = combined.setdefault(row['requirement']['id'], {'requirement': row['requirement']})
                for key, values in row.items():
                    if key == 'requirement':
                        continue
                    if isinstance(values, tuple):
                        current[key] = tuple(dict.fromkeys((*current.get(key, ()), *values)))
                    else:
                        current[key] = {**current.get(key, {}), **values}
            result['rule_evidence'] = list(combined.values())
        return result

    def review_ip_construction_fillet_socket_weld(self, *, kind, size_measured_per_figure=None, socket_minimum_dimensions_met=None, socket_service=None, fillet_purpose=None, socket_fit_up=None):
        """See the public API and extraction documentation."""
        from b3112.ip52_welded_joint import review_fillet_weld_use, review_socket_weld_service
        construction = self.review_fillet_socket_weld(kind=kind, size_measured_per_figure=size_measured_per_figure, socket_minimum_dimensions_met=socket_minimum_dimensions_met, socket_fit_up=socket_fit_up)
        findings = ()
        if kind == 'other_socket':
            findings = review_socket_weld_service(**{} if socket_service is None else socket_service)
        elif socket_service is not None:
            raise ValueError('Socket service evidence requires the other_socket configuration')
        if kind == 'fillet' or fillet_purpose is not None:
            findings += (review_fillet_weld_use(purpose=fillet_purpose),)
        service_lines = self.clause('IP-5.2.2')['lines']
        boundaries = [next((index for index, line in enumerate(service_lines) if line['search_text'].startswith(heading))) for heading in (_piping_reference_rc3('rc3:b3112.snapshot:9040:38'), _piping_reference_rc3('rc3:b3112.snapshot:9040:58'), _piping_reference_rc3('rc3:b3112.snapshot:9040:78'))]
        socket_start, fillet_start, seal_start = boundaries
        return {**construction, 'findings': findings, 'source_lines': {'IP-9.7.7': self.clause('IP-9.7.7')['lines'], 'GR-3.4.7': construction['source_lines'], 'IP-5.2.2(b)': service_lines[socket_start:fillet_start], 'IP-5.2.2(c)': service_lines[fillet_start:seal_start]}}

    def review_ip_construction_preheat(self, *, basis_inputs, temperature_evidence, verification_evidence=None, work_practice_evidence=None, preheat_binding=None):
        """Review IP-9.8 preheat temperatures, measurement, zone, and restart evidence."""
        temperature = self.review_preheat_temperatures(basis_inputs=basis_inputs, temperature_evidence=temperature_evidence, preheat_binding=preheat_binding)
        verification = self.review_preheat_temperature_verification(**{} if verification_evidence is None else verification_evidence)
        work_inputs = dict(work_practice_evidence or {})
        if 'preheat_binding' in work_inputs:
            raise ValueError('Use the explicit top-level preheat_binding')
        from .preheat_binding import number
        if work_inputs.get('wps_minimum_preheat') is not None and temperature_evidence.get('wps_minimum_preheat') is not None:
            if number(work_inputs['wps_minimum_preheat']) != number(temperature_evidence['wps_minimum_preheat']):
                raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:9062:33'))
        work_inputs.setdefault('wps_minimum_preheat', temperature_evidence.get('wps_minimum_preheat'))
        work_practice = self.review_preheat_work_practice(unit_system=basis_inputs['unit_system'], **work_inputs, preheat_binding=preheat_binding)
        findings = temperature['findings'] + verification['findings'] + work_practice['findings']
        ip_lines = self.clause('IP-9.8')['lines']
        preheat_review = temperature['preheat_temperature_review']
        work_values = {key: work_practice[key] for key in ('restart_temperatures', 'preheat_zone') if key in work_practice}
        local_evidence = self._linked_rule_evidence('review_ip_construction_preheat', 'review_preheat_temperatures', {'findings': findings, 'preheat_temperature_review': preheat_review, 'source_lines': {'IP-9.8': ip_lines}, **work_values}, work_inputs, candidate_ids={row['id'] for row in self.requirements(clause_id='IP-9.8')})
        return {'basis': temperature['basis'], **({'preheat_assessment': temperature['preheat_assessment']} if 'preheat_assessment' in temperature else {}), **work_values, 'preheat_temperature_review': preheat_review, 'findings': findings, 'rule_evidence': temperature['rule_evidence'] + verification['rule_evidence'] + work_practice['rule_evidence'] + local_evidence, 'source_lines': {'IP-9.8': ip_lines, 'GR-3.5': self.clause('GR-3.5')['lines'], 'GR-3.5(c)': verification['source_lines'], **work_practice['source_lines']}}

    def review_ip_construction_forming_heat_treatment_basis(self, *, operation, **evidence):
        """See the public API and extraction documentation."""
        result = self.review_heat_treatment_service_basis(operation=operation, **evidence)
        return {**result, 'source_lines': {'IP-9.9': [line for line in self.clause('IP-9.9')['lines'] if line['clause_label'] == 'IP-9.9'], **result['source_lines']}}

    def evaluate_ip_construction_pwht_thickness(self, operation, /, *, weld_type=None, **inputs):
        """Evaluate the IP-9.9.2 thickness or a weld-specific PWHT trigger."""
        routes = {'governing_thickness': self.governing_weld_thickness, 'branch_trigger': self.branch_pwht_trigger, 'attachment_trigger': self.attachment_pwht_trigger}
        if operation not in routes:
            raise ValueError(f'Unknown PWHT thickness operation: {operation}')
        if operation == 'governing_thickness':
            inputs['weld_type'] = weld_type
        elif weld_type is not None:
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:9108:29'))
        result = routes[operation](**inputs)
        return {**result, 'source_lines': {'IP-9.9.2': self.clause('IP-9.9.2')['lines'], 'GR-3.6.2': result['source_lines']}}

    def select_ip_construction_dissimilar_pwht(self, ferritic_bases, **inputs):
        """Select the IP-9.9.3 cycle for dissimilar materials."""
        result = self.select_dissimilar_postweld_heat_treatment(ferritic_bases, **inputs)
        return {**result, 'source_lines': {'IP-9.9.3': self.clause('IP-9.9.3')['lines'], 'GR-3.6.3': result['source_lines']}}

    def review_ip_construction_local_pwht_band(self, **inputs):
        """See the public API and extraction documentation."""
        result = self.review_local_postweld_heat_treatment_band(**inputs)
        return {**result, 'source_lines': {'IP-9.9.4': self.clause('IP-9.9.4')['lines'], 'GR-3.6.4(b)': result['source_lines']}}

    def review_ip_construction_pwht_work_practice(self, **evidence):
        """Review IP-9.9.6–9.9.8 temperature monitoring, delay, and successive heats."""
        result = self.review_postweld_heat_treatment_work_practice(**evidence)
        return {**result, 'source_lines': {**{label: self.clause(label)['lines'][:_piping_reference_rc3('rc3:b3112.snapshot:9132:51')] for label in ('IP-9.9.6', 'IP-9.9.7', 'IP-9.9.8')}, **result['source_lines']}}

    def review_ip_construction_pwht_rates(self, **evidence):
        """See the public API and extraction documentation."""
        result = self.review_postweld_heat_treatment_rates(**evidence)
        return {**result, 'source_lines': {'IP-9.9.5': self.clause('IP-9.9.5')['lines'], 'GR-3.6.5': result['source_lines']}}

    def review_ip_construction_pwht_heating_method(self, **evidence):
        """Review IP-9.9.4 heating methods."""
        result = self.review_postweld_heat_treatment_heating_method(**evidence)
        return {**result, 'source_lines': {'IP-9.9.4': self.clause('IP-9.9.4')['lines'], 'GR-3.6.4': result['source_lines']}}

    def review_ip_construction_pwht_cycle(self, *, basis_inputs, cycle_evidence):
        """See the public API and extraction documentation."""
        if 'part' in basis_inputs:
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:9153:29'))
        result = self.review_postweld_heat_treatment(basis_inputs={**basis_inputs, 'part': 'IP'}, cycle_evidence=cycle_evidence)
        return {**result, 'source_lines': {label: self.clause(label)['lines'] for label in ('IP-9.9.1', 'GR-3.6.1')}}

    def review_ip_construction_heat_treatment_departure(self, *, route, **evidence):
        """See the public API and extraction documentation."""
        result = self.review_heat_treatment_departure(route=route, **evidence)
        return {**result, 'source_lines': {'IP-9.10': self.clause('IP-9.10')['lines'], **result['source_lines']}}

    def evaluate_ip_construction_brazement(self, operation, /, **inputs):
        """Evaluate an IP-9.11 brazement operation under its GR-3.8 provision."""
        routes = {'construction': ('GR-3.8', self.review_brazement_construction), 'lap_length': ('GR-3.8-1', self.brazed_lap_length), 'geometry': (None, self.review_brazed_joint_geometry), 'rebrazement': ('GR-3.8.3', self.review_rebrazement), 'cleaning': (None, self.review_brazing_cleaning), 'preparation': ('GR-3.8.5', self.review_brazed_joint_preparation), 'flux': ('GR-3.8.6', self.review_brazing_flux), 'torch_cycle': ('GR-3.8.7', self.review_torch_brazing_cycle)}
        if operation not in routes:
            raise ValueError(f'Unknown brazement operation: {operation}')
        label, review = routes[operation]
        result = review(**inputs)
        lines = result['source_lines']
        return {**result, 'source_lines': {'IP-9.11': self.clause('IP-9.11')['lines'], **(lines if label is None else {label: lines})}}

    def evaluate_ip_construction_support(self, operation, /, *args, **inputs):
        """Review the IP-9.17 fabrication, attachment, or support design operation."""
        routes = {'attachment_weld': ('GR-3.4.12', self.review_attachment_weld), 'support_fabrication': ('GR-3.4.13', self.review_pipe_support_fabrication), 'load_basis': (None, self.review_ip_support_load_basis), 'stress': (None, self.review_ip_support_stress), 'attachment_design': (None, self.review_ip_support_attachment), 'structural_connection': (None, self.review_ip_support_structural_connection)}
        if operation not in routes:
            raise ValueError(f'Unknown pipe support operation: {operation}')
        label, review = routes[operation]
        result = review(*args, **inputs)
        lines = result['source_lines']
        ip_lines = self.clause('IP-9.17')['lines']
        if label is not None:
            local = {**result, 'source_lines': {'IP-9.17': ip_lines}}
            evidence = self._linked_rule_evidence('evaluate_ip_construction_support', review.__name__, local, inputs, candidate_ids={row['id'] for row in self.requirements(clause_id='IP-9.17')})
            result['rule_evidence'] = [*result['rule_evidence'], *evidence]
        return {**result, 'source_lines': {'IP-9.17': ip_lines, **(lines if label is None else {label: lines})}}

    def review_ip_construction_seal_weld(self, *, all_exposed_threads_covered=None, liquid_hydrogen_service=None, **service_evidence):
        """Review construction and service restrictions for an IP-9.7.8 seal weld."""
        from b3112.ip52_welded_joint import review_seal_weld_service
        construction = self.review_threaded_seal_weld(all_exposed_threads_covered=all_exposed_threads_covered, liquid_hydrogen_service=liquid_hydrogen_service)
        findings = review_seal_weld_service(**service_evidence)
        service_lines = self.clause('IP-5.2.2')['lines']
        start = next((index for index, line in enumerate(service_lines) if line['search_text'].startswith(_piping_reference_rc3('rc3:b3112.snapshot:9228:55'))))
        return {**construction, 'findings': findings, 'source_lines': {'IP-9.7.8': self.clause('IP-9.7.8')['lines'], 'GR-3.4.8': construction['source_lines'], 'IP-5.2.2(d)': service_lines[start:]}}

    def review_ip_forming_procedure(self, operation, evidence, items):
        """Return IP-9.12 forming or bending findings with source."""
        from b3112.ip912_forming import review_forming_procedure
        return self._ip_joint_rule_evidence('review_ip_forming_procedure', review_forming_procedure, review_forming_procedure(operation, evidence, items))

    def review_ip_flange_assembly(self, evidence):
        """Return IP-9.13 flange assembly findings with source."""
        from b3112.ip913_assembly import review_flange_assembly
        return self._ip_joint_rule_evidence('review_ip_flange_assembly', review_flange_assembly, review_flange_assembly(evidence))

    def review_ip_assembly_basis(self, **evidence):
        """See the public API and extraction documentation."""
        from b3112.ip913_assembly import review_assembly_basis
        findings = review_assembly_basis(**evidence)
        lines = {label: self.clause(label)['lines'] for label in ('IP-9.13', 'IP-6.1', 'IP-6.2')}
        result = {'findings': findings, 'source_lines': lines}
        return {**result, 'rule_evidence': self._linked_rule_evidence('review_ip_assembly_basis', review_assembly_basis.__name__, result, {})}

    def review_ip_assembly_alignment(self, **evidence):
        """Return IP-9.13 alignment findings with source."""
        from b3112.ip913_assembly import review_alignment
        return self._ip_joint_rule_evidence('review_ip_assembly_alignment', review_alignment, review_alignment(**evidence))

    def review_ip_joint_installation(self, kind, evidence):
        """Return the applicable IP-9.14–9.16 joint installation findings with source."""
        from b3112 import ip914_16_installation as installation
        handlers = {'threaded': installation.review_threaded_installation, 'tubing': installation.review_tubing_installation, 'expanded_or_special': installation.review_expanded_special_installation}
        if type(kind) is not str or kind not in handlers:
            raise ValueError('Unknown IP-9 joint installation kind')
        handler = handlers[kind]
        return self._ip_joint_rule_evidence('review_ip_joint_installation', handler, handler(evidence), kind=kind)

    def review_ip_inspection_responsibilities(self, *, evidence=None):
        """Check owner and construction organization responsibilities."""
        from b3112.ip104_examination_methods import review_inspection_responsibilities
        return review_inspection_responsibilities(evidence=evidence)

    def review_ip_preoperation_examination(self, **inputs):
        """Check preoperation examination, sequence, and quality program evidence."""
        from b3112.ip104_examination_methods import review_preoperation_examination
        return review_preoperation_examination(**inputs)

    def review_ip_positioned_inspection_responsibilities(self, **inputs):
        """Return the examination findings with their positioned source."""
        from b3112.ip104_examination_methods import review_inspection_responsibilities
        return self._ip_joint_rule_evidence('review_ip_positioned_inspection_responsibilities', review_inspection_responsibilities, self.review_ip_inspection_responsibilities(**inputs))

    def review_ip_positioned_preoperation_examination(self, **inputs):
        """Return the examination findings with their positioned source."""
        from b3112.ip104_examination_methods import review_preoperation_examination
        return self._ip_joint_rule_evidence('review_ip_positioned_preoperation_examination', review_preoperation_examination, self.review_ip_preoperation_examination(**inputs))

    def review_ip_examination_procedure(self, *, evidence=None):
        """See the public API and extraction documentation."""
        from b3112.ip104_examination_methods import review_examination_procedure
        return review_examination_procedure(evidence=evidence)

    def ip_weld_acceptance_matrix(self):
        """Return printed criterion symbols and examination markers with source coordinates."""
        fragment, = self.table('IP-10.4.3-1')
        method_headers = _piping_reference('b3112.snapshot:9381:25')
        for _, header, x in method_headers:
            if not any((word['text'][::-1] == header and abs(word['x0'] - x) < 2 for line in fragment['rows'] for word in line)):
                raise ValueError(f'Missing positioned examination header {header}')
        matrix = []
        for line in fragment['rows']:
            if line and line[0]['text'] == 'GENERALNOTES:':
                break
            methods = [word for word in line if word['x0'] >= 410 and word['text'] in ('✓', '...')]
            if len(methods) != 3:
                if matrix and line and all((280 <= word['x0'] < 410 for word in line)):
                    matrix[-1]['imperfection_label_lines'].append(' '.join((word['text'] for word in line)))
                    matrix[-1]['label_continuation_words'].extend(line)
                continue
            criteria = [word for word in line if word['x0'] < 280]
            if len(criteria) != 9:
                raise ValueError('Expected nine weld acceptance criteria columns')
            symbols = [word['text'] for word in criteria]
            label = ' '.join((word['text'] for word in line if 280 <= word['x0'] < 410))
            if symbols[-1] == 'GDepthofundercut':
                symbols[-_piping_reference_rc3('rc3:b3112.snapshot:9338:25')], label = ('G', 'Depthofundercut')
            matrix.append({'imperfection_label': label, 'criterion_symbols': tuple(symbols), 'imperfection_label_lines': [label], 'label_continuation_words': [], 'examination_markers': tuple((word['text'] for word in methods)), 'examination_methods': dict(zip((name for name, _, _ in method_headers), (word['text'] == '✓' for word in methods), strict=True)), 'pdf_page': fragment['pdf_page'], 'source_words': line})
        if len(matrix) != 9:
            raise ValueError('Expected nine weld imperfection rows')
        return matrix

    def ip_weld_acceptance_criteria(self):
        """See the public API and extraction documentation."""
        fragment, = self.table('IP-10.4.3-3')
        criteria = {}
        current = None
        for line in fragment['rows']:
            token = line[0]['text']
            if token == 'NOTES:':
                break
            if token in tuple('ABCDEFGHIJKL'):
                current = {'symbol': token, 'pdf_page': fragment['pdf_page'], 'source_rows': []}
                criteria[token] = current
            if current is not None:
                current['source_rows'].append(line)
        if set(criteria) != set('ABCDEFGHIJKL'):
            raise ValueError('Incomplete weld acceptance criterion legend')
        return criteria

    def select_ip_weld_acceptance_criterion(self, *, imperfection_label, design_condition, weld_type):
        """See the public API and extraction documentation."""
        conditions = ('up_to_class_150_ventilated', 'up_to_class_150_not_ventilated', 'above_class_150')
        weld_types = ('girth_or_miter_groove', 'longitudinal_groove', 'fillet')
        if design_condition not in conditions or weld_type not in weld_types:
            raise ValueError('Select a printed design condition and weld type')
        rows = [row for row in self.ip_weld_acceptance_matrix() if row['imperfection_label'] == imperfection_label]
        if len(rows) != 1:
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:9378:29'))
        row, = rows
        column = 3 * conditions.index(design_condition) + weld_types.index(weld_type)
        symbol = row['criterion_symbols'][column]
        requirement, = self.requirements(clause_id='IP-10.4.3', candidate_id='a32be67ab39614417cf65935')
        return {'symbol': symbol, 'matrix_row': row, 'criterion': self.ip_weld_acceptance_criteria().get(symbol), 'requirement': requirement}

    def review_ip_weld_imperfection(self, *, imperfection_label, design_condition, weld_type, evidence=None):
        """Select the criterion and evaluate the supplied evidence for one imperfection."""
        selection = self.select_ip_weld_acceptance_criterion(imperfection_label=imperfection_label, design_condition=design_condition, weld_type=weld_type)
        inputs = {} if evidence is None else evidence
        symbol = selection['symbol']
        required_inputs = {'E': ('thinner_wall', 'unit'), 'F': ('thinner_wall', 'unit'), 'H': ('thinner_wall', 'unit'), 'K': ('unit',), 'L': ('thinner_wall', 'unit_system')}
        missing = tuple((field for field in required_inputs.get(symbol, ()) if inputs.get(field) is None))
        if missing:
            return {**selection, 'status': 'needs_evidence', 'assessment': {'status': 'needs_evidence', 'missing_evidence': missing}}
        reviewers = {'D': self.review_ip_weld_internal_porosity, 'E': lambda **values: self.review_ip_weld_internal_inclusions('E', **values), 'F': lambda **values: self.review_ip_weld_internal_inclusions('F', **values), 'H': self.review_ip_weld_undercut_depth, 'J': self.review_ip_weld_root_concavity, 'K': self.review_ip_weld_surface_finish, 'L': self.review_ip_weld_reinforcement_acceptance}
        if symbol in reviewers:
            result = reviewers[symbol](**inputs)
        else:
            result = self.review_ip_weld_criterion_presence(symbol, **inputs)
        if 'finding' in result:
            status = result['finding'].status
        elif symbol == 'L':
            checks = {check.met for check in result['checks']}
            status = 'not_met' if False in checks else 'needs_evidence' if None in checks else 'met'
        elif 'status' in result:
            status = result['status']
        else:
            status = result['review']['status']
        return {**selection, 'status': status, 'assessment': result}

    def review_ip_weld_criterion_presence(self, symbol, *, imperfection_present=None):
        """See the public API and extraction documentation."""
        from b3112.ip1043_acceptance import review_weld_criterion_presence
        finding = review_weld_criterion_presence(symbol, imperfection_present=imperfection_present)
        return {'finding': finding, 'criterion': self.ip_weld_acceptance_criteria().get(symbol)}

    def review_ip_weld_internal_inclusions(self, symbol, **inputs):
        """Evaluate criterion E or F with the positioned criterion source."""
        from b3112.ip1043_acceptance import review_weld_internal_inclusions
        return {'review': review_weld_internal_inclusions(symbol, **inputs), 'criterion': self.ip_weld_acceptance_criteria()[symbol]}

    def review_ip_weld_surface_finish(self, **inputs):
        """See the public API and extraction documentation."""
        from b3112.ip1043_acceptance import review_weld_surface_finish
        return {'review': review_weld_surface_finish(**inputs), 'criterion': self.ip_weld_acceptance_criteria()['K']}

    def review_ip_weld_undercut_depth(self, **inputs):
        """Evaluate criterion H with the positioned criterion source."""
        from b3112.ip1043_acceptance import review_weld_undercut_depth
        return {'review': review_weld_undercut_depth(**inputs), 'criterion': self.ip_weld_acceptance_criteria()['H']}

    def review_ip_weld_root_concavity(self, *, thicknesses=None, contour_smooth=None):
        """See the public API and extraction documentation."""
        from b3112.ip104_examination_methods import review_weld_acceptance_geometry
        fields = {'root_concavity_preserves_thinner_member_thickness', 'root_concavity_contour_smooth_without_sharp_edges'}
        findings = tuple((finding for finding in review_weld_acceptance_geometry(evidence={'root_concavity_contour_smooth_without_sharp_edges': contour_smooth}, single_groove_root_concavity_thicknesses=thicknesses) if finding.field in fields))
        statuses = {finding.status for finding in findings}
        status = 'not_met' if 'not_met' in statuses else 'met' if statuses == {'met'} else 'needs_evidence'
        return {'status': status, 'findings': findings, 'criterion': self.ip_weld_acceptance_criteria()['J']}

    def review_ip_weld_reinforcement_acceptance(self, **inputs):
        """Evaluate criterion L using the referenced GR-3.4.6 reinforcement limits."""
        return {**self.review_weld_reinforcement(**inputs), 'criterion': self.ip_weld_acceptance_criteria()['L']}

    def review_ip_weld_internal_porosity(self, *, appendix4_met=None, bpvc_edition=None):
        """Record the external BPVC Appendix 4 disposition for criterion D."""
        if appendix4_met is not None and type(appendix4_met) is not bool:
            raise ValueError('appendix4_met must be bool or None')
        if bpvc_edition is not None and (not isinstance(bpvc_edition, str) or not bpvc_edition.strip()):
            raise ValueError('Provide a nonempty BPVC edition')
        if appendix4_met is not None and bpvc_edition is None:
            raise ValueError('Provide the BPVC edition used to assess internal porosity')
        return {'status': {None: 'external_review_required', True: 'met', False: 'not_met'}[appendix4_met], 'external_reference': _piping_reference_rc3('rc3:b3112.snapshot:9487:34'), 'bpvc_edition': bpvc_edition, 'criterion': self.ip_weld_acceptance_criteria()['D']}

    def ip_weld_acceptance_sources(self):
        """Return the governing weld acceptance requirement and its three tables."""
        requirement, = self.requirements(clause_id='IP-10.4.3', candidate_id='a32be67ab39614417cf65935', include_citations=True)
        return {'requirement': requirement, 'tables': {label: self.table(label) for label in ('IP-10.4.3-1', 'IP-10.4.3-2', 'IP-10.4.3-3')}}

    def review_ip_weld_acceptance_geometry(self, *, evidence=None, adjacent_surface_heights=None, od_adjacent_surface_heights=None, id_adjacent_surface_heights=None, fillet_leg_lengths=None, fillet_face_distance_on_throat_normal=None, nonbutt_theoretical_throat=None, nonbutt_face_distance_on_throat_normal=None, design_maximum_od_butt_groove_reinforcement_height=None, design_maximum_id_butt_groove_reinforcement_height=None, single_groove_root_concavity_thicknesses=None):
        """See the public API and extraction documentation."""
        from b3112.ip104_examination_methods import butt_groove_reinforcement_height, review_weld_acceptance_geometry
        from b3112.pl1_scope import _measurement
        result = self._ip_joint_rule_evidence('review_ip_weld_acceptance_geometry', review_weld_acceptance_geometry, review_weld_acceptance_geometry(evidence=evidence, single_groove_root_concavity_thicknesses=single_groove_root_concavity_thicknesses))
        if adjacent_surface_heights is not None:
            result['butt_groove_reinforcement_height'] = butt_groove_reinforcement_height(adjacent_surface_heights)
        for surface, heights in (('od', od_adjacent_surface_heights), ('id', id_adjacent_surface_heights)):
            if heights is not None:
                result[f'{surface}_butt_groove_reinforcement_height'] = butt_groove_reinforcement_height(heights)
        if fillet_leg_lengths is not None:
            first_leg, second_leg = fillet_leg_lengths
            result['fillet_theoretical_throat'] = self.fillet_theoretical_throat(first_leg=first_leg, second_leg=second_leg)['theoretical_throat']
        if fillet_face_distance_on_throat_normal is not None:
            if fillet_leg_lengths is None:
                raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:9547:33'))
            distance = _measurement(fillet_face_distance_on_throat_normal, 'fillet face distance', 0)
            result['fillet_face_offset_from_theoretical_throat'] = distance - Fraction(result['fillet_theoretical_throat'])
        if nonbutt_theoretical_throat is not None or nonbutt_face_distance_on_throat_normal is not None:
            throat = _measurement(nonbutt_theoretical_throat, 'nonbutt theoretical throat', 0)
            distance = _measurement(nonbutt_face_distance_on_throat_normal, 'nonbutt face distance', 0)
            if throat is None or throat == 0 or distance is None:
                raise ValueError('A positive nonbutt theoretical throat and a face distance are required')
            result['nonbutt_face_offset_from_theoretical_throat'] = distance - throat
        measurement_fields = _piping_reference('b3112.snapshot:9627:29')
        measurements = {field: result[field] for field in measurement_fields if field in result}
        if measurements:
            for row in result['rule_evidence']:
                if row['requirement']['id'] == 'c32321ecf9265c44ee3f1fde':
                    row['calculated_values'] = measurements
                    break
        design_limit_reviews = {}
        for surface, maximum in (('od', design_maximum_od_butt_groove_reinforcement_height), ('id', design_maximum_id_butt_groove_reinforcement_height)):
            if maximum is None:
                continue
            limit = _measurement(maximum, f"{_piping_reference_rc3('rc3:b3112.snapshot:9572:44:f0')}{surface.upper()} reinforcement height", 0)
            height = result.get(f'{surface}_butt_groove_reinforcement_height')
            design_limit_reviews[f'{surface}_butt_groove_design_limit_review'] = {'maximum_height': limit, 'measured_height': height, 'meets_limit': None if height is None else height <= limit}
        result.update(design_limit_reviews)
        result['acceptance_sources'] = self.ip_weld_acceptance_sources()
        if design_limit_reviews:
            for row in result['rule_evidence']:
                if row['requirement']['id'] == '3d285cd59c41e4562da4653f':
                    row['calculated_values'] = design_limit_reviews
                    break
        return result

    def review_ip_positioned_examination_procedure(self, *, evidence=None):
        """Return procedure findings with the paragraph split around the table inserts."""
        from b3112.ip104_examination_methods import review_examination_procedure
        return self._ip_joint_rule_evidence('review_ip_positioned_examination_procedure', review_examination_procedure, self.review_ip_examination_procedure(evidence=evidence))

    def review_ip_positioned_examination_method(self, method, *, subject=None, evidence=None):
        """Return method-specific examination findings and their positioned source."""
        from b3112.ip104_examination_methods import review_examination_method
        result = self._ip_joint_rule_evidence('review_ip_positioned_examination_method', review_examination_method, self.review_ip_examination_method(method, subject=subject, evidence=evidence))
        result['method_requirement'] = self.requirements(clause_id='IP-10.4.5.1', candidate_id='b2627f5d6e2cb3043fc725a0')
        if method == 'special':
            result['special_method_requirement'] = self.requirements(clause_id='IP-10.4.5.1', candidate_id='c7ca8e7bca49386ff2847b28')
        return result

    def review_ip_examination_method(self, method, *, subject=None, evidence=None):
        """Return evidence findings for the selected IP examination method."""
        from b3112.ip104_examination_methods import review_examination_method
        return review_examination_method(method, subject=subject, evidence=evidence)

    def review_ip_positioned_ut(self, operation, /, **inputs):
        """Return the selected ultrasonic examination findings with positioned source."""
        from b3112.ip10456_ultrasonic import review_calibration, review_longitudinal_exam
        routes = {'calibration': (review_calibration, self.review_ip_ut_calibration), 'longitudinal_exam': (review_longitudinal_exam, self.review_ip_ut_longitudinal_exam)}
        if operation not in routes:
            raise ValueError(f'Unknown ultrasonic examination operation: {operation}')
        handler, route = routes[operation]
        return self._ip_joint_rule_evidence('review_ip_positioned_ut', handler, route(**inputs), operation=operation)

    def review_ip_ut_calibration(self, **inputs):
        """Review the calibration route and transfer-method evidence."""
        from b3112.ip10456_ultrasonic import review_calibration
        return review_calibration(**inputs)

    def review_ip_ut_transfer_indication(self, **inputs):
        """See the public API and extraction documentation."""
        from b3112.ip10456_ultrasonic import review_transfer_indication
        return review_transfer_indication(**inputs)

    def review_ip_ut_longitudinal_exam(self, **inputs):
        """See the public API and extraction documentation."""
        from b3112.ip10456_ultrasonic import review_longitudinal_exam
        return review_longitudinal_exam(**inputs)

    def review_ip_production_hardness(self, group, scale, readings, **inputs):
        """Return the production hardness comparison and IP-10.4.3 source."""
        from b3112.ip1043_acceptance import review_production_hardness
        review = review_production_hardness(group, scale, readings, **inputs)
        sources = self.ip_weld_acceptance_sources()
        lines = self.clause('IP-10.4.3')['lines']
        if review.clause == 'IP-10.4.5.7(c)':
            lines = [*lines, *self.clause('IP-10.4.5.7')['lines']]
        return {'review': review, 'source_lines': lines, 'acceptance_requirement': sources['requirement'], 'hardness_table': sources['tables']['IP-10.4.3-2']}

    def review_ip_brazed_defects(self, observed):
        """Return brazed joint acceptance findings and positioned source."""
        from b3112.ip1043_acceptance import review_brazed_defects
        return self._ip_joint_findings(review_brazed_defects(observed))

    def review_ip_production_hardness_survey(self, **inputs):
        """Return survey coverage, hardness comparison, and source provisions."""
        from b3112.ip10457_survey import review_survey, survey_assessment
        review = review_survey(**inputs)
        return {'review': review, 'findings': review.findings, 'survey_assessment': survey_assessment(review), 'source_lines': {clause: self.clause(clause)['lines'] for clause in ('IP-10.4.5.7', 'IP-10.4.3')}}

    def review_ip_material_test(self, test, **inputs):
        """Return material test applicability, findings, and source."""
        from b3112.ip1011_material_testing import MaterialTest, review_material_test
        review = review_material_test(coerce_enum(MaterialTest, test, field='test'), **inputs)
        lines = self.clause('IP-10.11')['lines']
        result = {'review': review, 'findings': review.findings, 'source_lines': {'IP-10.11': lines}}
        proof = self._linked_rule_evidence('review_ip_material_test', review_material_test.__name__, result, {}, include_review_values=True)
        return {**result, 'source_lines': lines, 'rule_evidence': proof}

    def review_ip_test_record(self, **inputs):
        """Return testing record and retention findings with source."""
        from b3112.ip1012_records import review_test_record
        review = review_test_record(**inputs)
        lines = [line for line in self.clause('IP-10.12')['lines'] if line['pdf_page'] == _piping_reference_rc3('rc3:b3112.snapshot:9694:90')]
        result = {'review': review, 'findings': review.findings, 'source_lines': {'IP-10.12': lines}}
        proof = self._linked_rule_evidence('review_ip_test_record', review_test_record.__name__, result, {}, include_review_values=True)
        return {**result, 'source_lines': lines, 'rule_evidence': proof}

    def review_pl_valve(self, evidence):
        """Return PL-2.2 valve findings and source."""
        from b3112.pl22_valves import review_valve
        review = review_valve(evidence)
        return {'review': review, **self._ip_joint_findings(review.findings)}

    def review_pl_component(self, kind, /, *args, **inputs):
        """Review one PL-2.2 component design or selection route."""
        from b3112 import pl223_flange as flange
        from b3112 import pl224_fittings as fittings
        from b3112 import pl225_226_components as components
        from b3112 import pl22_component_design as design
        from b3112.pl22_valves import review_pressure_reducing_device
        handlers = {'general_design': design.review_component_design, 'unlisted_component': design.review_unlisted_component, 'flange': flange.review_flange, 'bolting': flange.review_bolting, 'gasket': flange.review_gasket, 'fitting': fittings.review_fitting, 'welded_component': fittings.review_welded_component, 'other_pressure_design': components.review_other_pressure_design, 'quick_opening_closure': components.review_quick_opening_closure, 'weld_cap': components.review_weld_cap, 'closure_head': components.review_closure_head}
        if kind == 'pressure_reducing_device':
            findings = (review_pressure_reducing_device(*args, **inputs),)
        elif kind in handlers:
            findings = handlers[kind](*args, **inputs)
        else:
            raise ValueError('Unknown PL-2.2 component kind')
        return self._ip_joint_findings(findings)

    def evaluate_pl_branch_reinforcement(self, operation, /, *args, **inputs):
        """Return a PL-2.3 or PL-2.4 branch result with its governing source."""
        from b3112 import pl231_reinforcement as reinforcement
        from b3112 import pl232_rules as rules
        from b3112 import pl241_multiple_openings as openings
        from b3112 import pl242_extruded_outlet as outlet
        routes = {'zone': (reinforcement.reinforcement_zone, 'PL-2.3.1'), 'area': (reinforcement.review_reinforcement_area, 'PL-2.3.1'), 'ring_or_saddle': (reinforcement.review_ring_or_saddle, 'PL-2.3.1'), 'branch_angle': (reinforcement.review_branch_angle, 'PL-2.3.1'), 'branch_attachment': (reinforcement.review_branch_attachment, 'PL-2.3.1'), 'branch_load_evidence': (reinforcement.review_branch_load_evidence, 'PL-2.3.1'), 'details': (rules.review_branch_details, 'PL-2.3.2'), 'combined_openings': (openings.review_combined_reinforcement, 'PL-2.4.1'), 'enclosing_opening': (openings.review_enclosing_opening, 'PL-2.4.1'), 'extruded_outlet': (outlet.review_extruded_outlet, 'PL-2.4.2'), 'combined_extruded_outlets': (outlet.review_combined_extruded_outlets, 'PL-2.4.2'), 'outlet_marking': (outlet.review_outlet_marking, 'PL-2.4.2')}
        if operation not in routes:
            raise ValueError('Unknown PL branch reinforcement operation')
        handler, clause = routes[operation]
        lines = self.clause(clause)['lines']
        if operation == 'combined_extruded_outlets':
            lines = self.clause('PL-2.4.1')['lines'] + lines
        review = handler(*args, **inputs)
        result = {'review': review, 'source_lines': lines}
        if clause == 'PL-2.3.1':
            result['fabricated_branch_requirement'] = self.requirements(clause_id=clause, candidate_id='b410854f069b2a02391a3e02')
        if operation == 'extruded_outlet':
            result['findings'] = review.findings
        return result

    def review_pl_flexibility(self, evidence, **inputs):
        """Review flexibility and reaction inputs using the extracted property table."""
        from b3112.pl253_flexibility import review_flexibility
        review = review_flexibility(self, evidence, **inputs)
        return {'review': review, **self._ip_joint_findings(review.findings)}

    def review_pl_longitudinal_load_cases(self, cases, *, expected_case_ids=None):
        """Review named PL-2.6 load cases and identify the highest utilization."""
        from collections.abc import Mapping
        from functools import cmp_to_key
        from b3112.pl262_longitudinal import _quadratic, _quadratic_compare, _quadratic_signed_tenth
        if not isinstance(cases, Mapping):
            raise ValueError('Supply a named load-case mapping')
        results = {}
        ratios = {}
        utilization_by_check = {}
        signed_squared_utilization_by_check = {}
        exact_ranking_by_check = {}
        exact_expressions_by_check = {}
        governing_checks = {}
        ranking = {}
        for case_id, inputs in cases.items():
            if type(case_id) is not str or not case_id.strip():
                raise ValueError('Case IDs must be nonempty strings')
            result = self.review_pl_longitudinal_load_case(**inputs)
            results[case_id] = result
            stress = result['stress_review']
            cyclic = result.get('cyclic_review')
            local = result.get('local_circumferential_review')
            if stress is not None or cyclic is not None or local is not None:
                checks = {}
                comparison = {}
                longitudinal_exact = result.get('longitudinal_exact_assessment')
                longitudinal_expression = None
                if stress is not None:
                    if longitudinal_exact is not None:
                        longitudinal_expression = longitudinal_exact['utilization_expression']
                        longitudinal = longitudinal_expression[0] if longitudinal_expression[1] == 0 else longitudinal_exact['display_stress'] / stress.maximum_permitted_stress
                        checks['longitudinal'] = longitudinal
                        comparison['longitudinal'] = longitudinal * abs(longitudinal) if longitudinal_expression[1] == 0 else None
                    elif stress.longitudinal_stress is not None:
                        longitudinal = stress.longitudinal_stress / stress.maximum_permitted_stress
                        checks['longitudinal'] = longitudinal
                        comparison['longitudinal'] = longitudinal * abs(longitudinal)
                biaxial = result.get('biaxial_review')
                if biaxial is not None:
                    checks['biaxial'] = Fraction(max(biaxial.combined_stresses)) / biaxial.maximum_permitted_stress
                    comparison['biaxial'] = biaxial.maximum_utilization_squared
                if local is not None:
                    ratio = local.longitudinal_stress / local.maximum_permitted_stress
                    checks['local_circumferential'] = ratio
                    comparison['local_circumferential'] = ratio * abs(ratio)
                utilization_by_check[case_id] = checks
                signed_squared_utilization_by_check[case_id] = comparison
                exact = {name: None if value is None else value ** 5 for name, value in comparison.items()}
                expressions = {name: _quadratic(value) for name, value in exact.items() if value is not None}
                if longitudinal_expression is not None:
                    expression = _quadratic_signed_tenth(longitudinal_expression)
                    expressions['longitudinal'] = expression
                    exact['longitudinal'] = expression[0] if expression[1] == 0 else None
                if cyclic is not None:
                    checks['cyclic'] = cyclic.maximum_stress_range / Fraction(cyclic.allowable_stress_range)
                    exact['cyclic'] = cyclic.utilization_to_tenth
                    expressions['cyclic'] = _quadratic(cyclic.utilization_to_tenth)
                exact_ranking_by_check[case_id] = exact
                exact_expressions_by_check[case_id] = expressions
                if not expressions:
                    continue
                governing_check = max(expressions, key=cmp_to_key(lambda a, b: _quadratic_compare(expressions[a], expressions[b])))
                ranking[case_id] = expressions[governing_check]
                governing_checks[case_id] = tuple((check for check, value in expressions.items() if _quadratic_compare(value, ranking[case_id]) == 0))
                ratios[case_id] = checks[governing_check]
        if not results:
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:9852:29'))
        pending = []
        for case_id, result in results.items():
            longitudinal_status = result.get('longitudinal_status', result['status'])
            fatigue = result.get('local_fatigue_review')
            if longitudinal_status not in ('met', 'not_met', 'not_applicable') or (fatigue is not None and fatigue.status == 'needs_evidence'):
                pending.append(case_id)
        highest_rank = max(ranking.values(), key=cmp_to_key(_quadratic_compare), default=None)
        controlling = tuple((key for key, rank in ranking.items() if _quadratic_compare(rank, highest_rank) == 0))
        highest = max((ratios[key] for key in controlling), default=None)
        if any((result['status'] == 'not_met' for result in results.values())):
            status = 'not_met'
        elif pending:
            status = 'needs_evidence'
        else:
            status = 'met' if ratios else 'not_applicable'
        result = {'status': status, 'cases': results, 'utilization': ratios, 'pending_cases': tuple(pending), 'utilization_by_check': utilization_by_check, 'signed_squared_utilization_by_check': signed_squared_utilization_by_check, 'signed_tenth_power_utilization_by_check': exact_ranking_by_check, 'exact_tenth_power_expression_by_check': exact_expressions_by_check, 'utilization_display_only_cases': tuple((key for key, value in results.items() if value.get('longitudinal_exact_assessment', {}).get('utilization_expression', _piping_reference('b3112.snapshot:9954:94'))[_piping_reference_rc3('rc3:b3112.snapshot:9878:139')] != _piping_reference_rc3('rc3:b3112.snapshot:9878:145'))), 'governing_checks': governing_checks, 'highest_evaluated_utilization': highest, 'controlling_evaluated_cases': controlling}
        from .pl_load_binding import bind_collection
        from .api import release_identity
        return bind_collection(result, expected_case_ids, release=release_identity(self))

    def review_pl_longitudinal_load_case(self, *, restraint_evidence, hoop_stress=None, hoop_inputs=None, external_axial=None, bending=None, smys, temperature_derating_factor=None, design_temperature_f=None, design_temperature_c=None, restrained_thermal_stress=None, thermal_inputs=None, axial_inputs=None, straight_bending_inputs=None, component_bending_inputs=None, biaxial_method=None, biaxial_load_duration=None, biaxial_k=None, straight_pipe_geometry=None, axial_force=None, straight_bending_moment=None, include_construction_residual_stress=None, construction_residual_stress=None, cyclic_inputs=None, local_through_wall_bending=None, local_fatigue_evidence=None, load_basis=None):
        """Review native loads and their separately declared frame/source basis."""
        from .pl_load_binding import parameters, bind_result
        from .api import release_identity
        values = {k: v for k, v in locals().items() if k not in ('self', 'load_basis', 'parameters', 'bind_result', 'release_identity')}
        result = self._review_pl_longitudinal_load_case(**values)
        result['load_source_snapshot'] = {'temperature_derating_rows': self.pl371_design_factors('PL-3.7.1-3')} if result.get('temperature_derating_basis') is not None else {}
        return bind_result('longitudinal_load_case', parameters('longitudinal_load_case', values), result, load_basis, release=release_identity(self))

    def _review_pl_longitudinal_load_case(self, *, restraint_evidence, hoop_stress=None, hoop_inputs=None, external_axial=None, bending=None, smys, temperature_derating_factor=None, design_temperature_f=None, design_temperature_c=None, restrained_thermal_stress=None, thermal_inputs=None, axial_inputs=None, straight_bending_inputs=None, component_bending_inputs=None, biaxial_method=None, biaxial_load_duration=None, biaxial_k=None, straight_pipe_geometry=None, axial_force=None, straight_bending_moment=None, include_construction_residual_stress=None, construction_residual_stress=None, cyclic_inputs=None, local_through_wall_bending=None, local_fatigue_evidence=None):
        """See the public API and extraction documentation."""
        from b3112.pl262_longitudinal import straight_pipe_section
        from b3112.pl25_thermal import _exact
        if include_construction_residual_stress is not None and type(include_construction_residual_stress) is not bool:
            raise ValueError('Residual stress inclusion must be bool or None')
        if construction_residual_stress is not None:
            if include_construction_residual_stress is not True:
                raise ValueError('Select residual stress inclusion before supplying its value')
            _exact(construction_residual_stress)
        section = None
        if axial_force is not None or straight_bending_moment is not None:
            if straight_pipe_geometry is None:
                raise ValueError('Geometry-derived loads require straight pipe geometry')
            if axial_force is not None and axial_inputs is not None or (straight_bending_moment is not None and straight_bending_inputs is not None):
                raise ValueError('Supply one geometry basis per load component')
            section = straight_pipe_section(**straight_pipe_geometry)
            if axial_force is not None:
                axial_inputs = {'axial_force': axial_force, 'pipe_metal_area': section.metal_area}
            if straight_bending_moment is not None:
                straight_bending_inputs = {'moment': straight_bending_moment, 'section_modulus': section.section_modulus}
        elif straight_pipe_geometry is not None:
            raise ValueError('Straight pipe geometry requires an axial force or bending moment')
        if hoop_stress is not None and hoop_inputs is not None:
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:9946:29'))
        biaxial_requested = any((value is not None for value in (biaxial_method, biaxial_load_duration, biaxial_k)))
        if biaxial_requested and (biaxial_method is None or biaxial_load_duration is None or component_bending_inputs is not None or (restraint_evidence.get('bends_present') is not False)):
            raise ValueError('Biaxial review requires a straight pipe, method, and load duration')
        if sum((value is not None for value in (temperature_derating_factor, design_temperature_f, design_temperature_c))) > 1:
            raise ValueError('Supply only one temperature derating input')
        if restrained_thermal_stress is not None and thermal_inputs is not None:
            raise ValueError('Supply thermal stress or thermal inputs, not both')
        if straight_bending_inputs is not None and component_bending_inputs is not None:
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:9959:29'))
        bending_operation = 'straight_bending'
        bending_calculation = straight_bending_inputs
        if component_bending_inputs is not None:
            bending_operation = 'component_bending'
            bending_calculation = component_bending_inputs
        components = (('external_axial', external_axial, axial_inputs, 'external_axial'), ('bending', bending, bending_calculation, bending_operation))
        for field, value, calculation, _ in components:
            if value is not None and calculation is not None:
                raise ValueError(f'Provide one input source for {field}')
        restraint = self.evaluate_pl_stress('axial_restraint', **restraint_evidence)
        classification = restraint['review']
        if classification.restrained is False and include_construction_residual_stress is True:
            raise ValueError('Construction residual-stress inclusion requires a restrained load case')
        result = {'restraint': classification, 'pressure_stress': None, 'stress_review': None, 'source_lines': restraint['source_lines'], 'status': classification.finding.status}
        if section is not None:
            result['straight_pipe_section'] = section
        if classification.restrained is None and restraint_evidence.get('steel_piping') is not True:
            return result
        if local_through_wall_bending is not None:
            if hoop_inputs is not None:
                hoop = self.evaluate_pl_stress('nominal_hoop', **hoop_inputs)
                hoop_stress = hoop['review']
                result['hoop_stress'] = hoop_stress
                result['source_lines'].update(hoop['source_lines'])
                hoop_inputs = None
            if temperature_derating_factor is None and (design_temperature_f is not None or design_temperature_c is not None):
                basis = self.pipeline_temperature_derating_basis(design_temperature_f, temperature_c=design_temperature_c)
                result['temperature_derating_basis'] = basis
                temperature_derating_factor = basis.value
            if hoop_stress is not None and temperature_derating_factor is not None:
                local = self.evaluate_pl_stress('local_circumferential', pressure_hoop=hoop_stress, through_wall_bending=local_through_wall_bending, smys=smys, temperature_derating_factor=temperature_derating_factor)
                result['local_circumferential_review'] = local['review']
                result['source_lines'].update(local['source_lines'])
        if classification.restrained is None:
            if restraint_evidence.get('steel_piping') is True:
                self._add_pl_independent_stress_reviews(result, cyclic_inputs, local_fatigue_evidence)
            return result
        if classification.restrained is False and thermal_inputs is not None:
            raise ValueError('Restrained thermal inputs require a restrained load case')
        if classification.restrained is False and biaxial_requested:
            raise ValueError('Biaxial review requires a restrained load case')
        if hoop_inputs is not None:
            hoop = self.evaluate_pl_stress('nominal_hoop', **hoop_inputs)
            hoop_stress = hoop['review']
            result['hoop_stress'] = hoop_stress
            result['source_lines'].update(hoop['source_lines'])
        if hoop_stress is None:
            result['status'] = 'needs_hoop_stress'
            self._add_pl_independent_stress_reviews(result, cyclic_inputs, local_fatigue_evidence)
            return result
        pressure = self.evaluate_pl_stress('pressure', hoop_stress, restrained=classification.restrained)
        result['pressure_stress'] = pressure['review']
        result['source_lines'].update(pressure['source_lines'])
        inputs = dict(pressure=pressure['review'], smys=smys, temperature_derating_factor=temperature_derating_factor)
        for field, value, calculation, operation in components:
            if calculation is not None:
                value = self.evaluate_pl_stress(operation, **calculation)['review']
                result[field + '_stress'] = value
            inputs[field] = value
        missing = tuple((field for field, *_ in components if inputs[field] is None))
        if missing:
            result['status'] = 'needs_longitudinal_components'
            result['missing_components'] = missing
            self._add_pl_independent_stress_reviews(result, cyclic_inputs, local_fatigue_evidence)
            return result
        if temperature_derating_factor is None:
            if design_temperature_f is None and design_temperature_c is None:
                result['status'] = 'needs_temperature_derating_basis'
                self._add_pl_independent_stress_reviews(result, cyclic_inputs, local_fatigue_evidence)
                return result
            basis = self.pipeline_temperature_derating_basis(design_temperature_f, temperature_c=design_temperature_c)
            result['temperature_derating_basis'] = basis
            inputs['temperature_derating_factor'] = basis.value
        if classification.restrained:
            if thermal_inputs is not None:
                thermal = self.evaluate_pl_stress('thermal', **thermal_inputs)
                restrained_thermal_stress = thermal['review']
                result['thermal_stress'] = restrained_thermal_stress
            if restrained_thermal_stress is None:
                result['status'] = 'needs_thermal_stress'
                result['source_lines']['PL-2.6.3'] = self.clause('PL-2.6.3')['lines']
                self._add_pl_independent_stress_reviews(result, cyclic_inputs, local_fatigue_evidence)
                return result
            review = self.evaluate_pl_stress('restrained', thermal=restrained_thermal_stress, include_construction_residual_stress=include_construction_residual_stress, construction_residual_stress=construction_residual_stress, **inputs)
        else:
            review = self.evaluate_pl_stress('unrestrained', **inputs)
        result['stress_review'] = review['review']
        result['source_lines'].update(review['source_lines'])
        result['status'] = review['review'].evaluate_upper_bound('longitudinal_load_case').status
        if component_bending_inputs is not None and review['review'].longitudinal_stress is not None:
            from dataclasses import replace
            from b3112.pl262_longitudinal import _component_bending_terms, _quadratic, _quadratic_compare
            from b3112.pl25_thermal import _exact
            stress = review['review']
            squared = _component_bending_terms(**component_bending_inputs)[2]
            rational = _exact(inputs['pressure']) + _exact(inputs['external_axial'])
            if classification.restrained:
                rational += _exact(restrained_thermal_stress)
            if construction_residual_stress is not None:
                rational += _exact(construction_residual_stress)
            total = _quadratic(rational, 1, squared)
            maximum = stress.maximum_permitted_stress
            met = _quadratic_compare(total, _quadratic(maximum)) <= 0
            residual_pending = classification.restrained and stress.construction_residual_stress_included is None
            exact_status = 'not_met' if not met else 'needs_evidence' if residual_pending else 'met'
            result['longitudinal_exact_assessment'] = dict(representation='q+c*sqrt(r)', stress_expression=total, utilization_expression=_quadratic(total[0] / maximum, total[1] / maximum, total[2]), bending_squared=squared, maximum_permitted_stress=maximum, display_stress=stress.longitudinal_stress, meets_maximum=met, residual_stress_decision=stress.construction_residual_stress_included, status=exact_status, engineering_approval='not_evaluated')
            result['stress_review'] = replace(stress, longitudinal_stress=total[0] if total[1] == 0 else None, meets_maximum=met if total[1] == 0 else None)
            result['status'] = exact_status
        result['longitudinal_status'] = result['status']
        if biaxial_requested:
            from b3112.pl25_thermal import _exact
            biaxial_inputs = {**inputs, 'bending_magnitude': abs(_exact(inputs['bending']))}
            del biaxial_inputs['bending']
            biaxial = self.evaluate_pl_stress('restrained_biaxial', hoop=hoop_stress, thermal=restrained_thermal_stress, method=biaxial_method, load_duration=biaxial_load_duration, k=biaxial_k, **biaxial_inputs)
            result['biaxial_review'] = biaxial['review']
            result['source_lines'].update(biaxial['source_lines'])
            if not biaxial['review'].meets_maximum:
                result['status'] = 'not_met'
        self._add_pl_independent_stress_reviews(result, cyclic_inputs, local_fatigue_evidence)
        return result

    def _add_pl_independent_stress_reviews(self, result, cyclic_inputs, local_fatigue_evidence):
        local = result.get('local_circumferential_review')
        if cyclic_inputs is None and local_fatigue_evidence is None and (local is None):
            return
        if result['stress_review'] is None:
            result['longitudinal_status'] = result['status']
        if local is not None and (not local.meets_maximum):
            result['status'] = 'not_met'
        if cyclic_inputs is not None:
            cyclic = self.evaluate_pl_stress('cyclic', **cyclic_inputs)
            result['cyclic_review'] = cyclic['review']
            result['cyclic_calculation_basis'] = cyclic['cyclic_calculation_basis']
            result['source_lines'].update(cyclic['source_lines'])
            result['source_equation_candidates'] = cyclic['source_equation_candidates']
            if not cyclic['review'].meets_limit:
                result['status'] = 'not_met'
        if local_fatigue_evidence is not None:
            fatigue = self.evaluate_pl_stress('local_fatigue', **local_fatigue_evidence)
            finding = fatigue['review']
            result['local_fatigue_review'] = finding
            result['source_lines'].update(fatigue['source_lines'])
            if finding.status == 'not_met':
                result['status'] = 'not_met'
            elif finding.status == 'needs_evidence' and result['status'] == 'met':
                result['status'] = 'needs_evidence'

    def evaluate_pl_stress(self, operation, /, *args, **inputs):
        """Evaluate a PL-2.6 stress component, limit, or flexibility screen."""
        load_basis = inputs.pop('load_basis', None)
        from .pl_load_binding import handlers as load_handlers, parameters, bind_result
        if load_basis is not None and operation not in load_handlers():
            raise ValueError('Load basis requires a supported PL load operation')
        from b3112 import pl262_longitudinal as longitudinal
        from b3112.pl266_flexibility_screen import screen_flexibility
        from b3112.pl267_cyclic_stress import review_cyclic_stress, review_local_fatigue, review_local_stress_evaluation
        routes = {'axial_restraint': (longitudinal.review_axial_restraint, ('PL-2.6.1',)), 'nominal_hoop': (longitudinal.nominal_hoop_stress, ('PL-3.7.1',)), 'pressure': (longitudinal.pressure_stress, ('PL-2.6.2',)), 'thermal': (longitudinal.restrained_thermal_stress, ('PL-2.6.2',)), 'thermal_cases': (longitudinal.review_restrained_thermal_stress_cases, ('PL-2.6.2',)), 'straight_bending': (longitudinal.straight_bending_stress, ('PL-2.6.2',)), 'component_bending': (longitudinal.component_bending_stress, ('PL-2.6.2',)), 'component_bending_review': (longitudinal.review_component_bending, ('PL-2.6.2',)), 'external_axial': (longitudinal.external_axial_stress, ('PL-2.6.2',)), 'restrained': (longitudinal.review_restrained_stress, ('PL-2.6.3',)), 'restrained_biaxial': (longitudinal.review_restrained_biaxial, ('PL-2.6.4',)), 'biaxial_load_cases': (longitudinal.review_biaxial_load_cases, ('PL-2.6.4',)), 'unrestrained': (longitudinal.review_unrestrained_stress, ('PL-2.6.5',)), 'flexibility_screen': (screen_flexibility, ('PL-2.6.6',)), 'cyclic': (review_cyclic_stress, ('PL-2.6.7', 'IP-2.2.10')), 'local_circumferential': (longitudinal.review_local_circumferential_stress, ('PL-2.6.8',)), 'local_fatigue': (review_local_fatigue, ('PL-2.6.8',)), 'local_stress_evaluation': (review_local_stress_evaluation, ('PL-2.6.8',))}
        if operation not in routes:
            raise ValueError('Unknown PL-2.6 operation')
        handler, clauses = routes[operation]
        if operation == 'flexibility_screen':
            from b3112.system_analysis import validate_analysis_binding, bind_local_result
            from b3112.api import release_identity
            validate_analysis_binding(analysis_record=inputs.get('analysis_record'), release=release_identity(self))
            review = handler(*args, **inputs)
            return bind_local_result(self, 'evaluate_pl_stress', review, clauses)
        result = {'review': handler(*args, **inputs), 'source_lines': {clause: self.clause(clause)['lines'] for clause in clauses}}
        if operation == 'cyclic':
            from inspect import signature
            from b3112.pl267_cyclic_stress import cyclic_calculation_basis
            from b3112.api import release_identity
            bound = signature(handler).bind(*args, **inputs)
            bound.apply_defaults()
            values = dict(bound.arguments)
            spectrum = values.pop('spectrum')
            result['cyclic_calculation_basis'] = cyclic_calculation_basis(result['review'], spectrum, values, release_identity(self), route='PL')
            result['source_equation_candidates'] = self.equations(clause_id='IP-2.2.10', include_regions=True)
        if operation in load_handlers():
            from .api import release_identity
            result = bind_result(operation, parameters(operation, inputs, args), result, load_basis, release=release_identity(self))
        return result

    def evaluate_pl_pipe_support(self, operation, /, *args, **inputs):
        """Return PL-2.7 or PL-2.8 pipe support results and positioned source."""
        from b3112 import pl27_exposed_supports as exposed
        from b3112.pl28_buried_anchorage import evaluate_buried_piping
        if operation == 'end_force':
            force = exposed.internal_pressure_end_force(*args, **inputs)
            return {'review': force, 'source_lines': {'PL-2.7.4': self.clause('PL-2.7.4')['lines']}}
        handlers = {'exposed_supports': exposed.review_exposed_supports, 'exposed_joint': exposed.review_exposed_joint, 'attachment': exposed.review_attachment}
        if operation == 'buried_piping':
            review = evaluate_buried_piping(*args, **inputs)
            return {'review': review, **self._ip_joint_findings(review.findings)}
        if operation not in handlers:
            raise ValueError('Unknown PL pipe support operation')
        return self._ip_joint_findings(handlers[operation](*args, **inputs))

    def evaluate_pl_pipeline_design(self, operation, /, *args, **inputs):
        """Return PL-3.1–3.5 design results and source lines for their findings."""
        from b3112.pl31_design import review_design_conditions
        from b3112 import pl32_location_class as location
        from b3112.pl35_risk import review_risk_assessment
        if operation == 'surveyed_building_count':
            count = location.maximum_surveyed_building_count(*args, **inputs)
            return {'review': count, 'source_lines': {'PL-3.2.1': self.clause('PL-3.2.1')['lines']}}
        if operation == 'multistory_building':
            multistory = location.is_multistory_building(*args, **inputs)
            return {'review': multistory, 'source_lines': {'PL-3.2.2': self.clause('PL-3.2.2')['lines']}}
        routes = {'design_conditions': review_design_conditions, 'location_class': location.review_location_class, 'short_pipeline_location_class': location.review_short_pipeline_location_class, 'class1_division2': location.review_class1_division2, 'cluster_termination': location.review_cluster_termination, 'location_design_basis': location.review_location_design_basis, 'risk_assessment': review_risk_assessment}
        if operation not in routes:
            raise ValueError('Unknown PL pipeline design operation')
        review = routes[operation](*args, **inputs)
        if isinstance(review, tuple):
            findings = review
        elif operation == 'cluster_termination':
            findings = (review,)
        elif operation == 'risk_assessment':
            findings = (review.finding,)
        else:
            findings = review.findings
        result = {'review': review, **self._ip_joint_findings(findings)}
        if operation == 'short_pipeline_location_class':
            for clause in ('PL-3.2.1', 'PL-3.2.2'):
                result['source_lines'][clause] = self.clause(clause)['lines']
        if operation in ('location_class', 'short_pipeline_location_class'):
            for clause in ('PL-3.3.1', 'PL-3.3.2'):
                result['source_lines'].setdefault(clause, self.clause(clause)['lines'])
            result['source_lines'].setdefault('PL-3.2.2', self.clause('PL-3.2.2')['lines'])
        result['rule_evidence'] = self._linked_rule_evidence('evaluate_pl_pipeline_design', routes[operation].__name__, result, {'operation': operation, 'base_class': getattr(review, 'base_class', None)}, include_review_values=True)
        return result

    def evaluate_pl_location_change(self, operation, /, *args, **inputs):
        """Evaluate a PL-3.6 location-change requirement with positioned source."""
        from b3112.pl361_surveillance import review_surveillance
        from b3112.pl362_maop import review_maop_revision
        from b3112 import pl363_365_followup as followup
        if operation == 'table_limit':
            review = self.calculate_location_change_limit(*args, **inputs)
            lines = {'PL-3.5': [line for line in self.clause('PL-3.5')['lines'] if line['pdf_page'] == _piping_reference_rc3('rc3:b3112.snapshot:10257:98')], 'PL-3.6.1': self.clause('PL-3.6.1')['lines']}
            result = {'review': review, 'source_lines': lines}
            result['rule_evidence'] = [] if review is None else self._linked_rule_evidence('evaluate_pl_location_change', 'calculate_location_change_limit', result, {**inputs, 'operation': operation}, include_review_values=True)
            return result
        routes = {'surveillance': review_surveillance, 'maop_revision': review_maop_revision, 'pressure_protection': followup.review_pressure_protection, 'valve_locations': followup.review_valve_locations, 'existing_public_assembly': followup.review_existing_public_assembly}
        if operation not in routes:
            raise ValueError('Unknown PL-3.6 location change operation')
        if operation == 'maop_revision':
            from b3112.maop_basis import validate_context_source, source_release
            context = inputs.get('context')
            if context is not None:
                validate_context_source(context, self)
            for name in ('prior_limit', 'retest_limit'):
                limit = inputs.get(name)
                release = getattr(limit, 'source_release', {})
                if release and dict(release) != source_release(self):
                    raise ValueError('MAOP table limit release conflicts with the selected snapshot')
        review = routes[operation](*args, **inputs)
        if operation in ('surveillance', 'maop_revision'):
            findings = review.findings
        elif operation == 'pressure_protection':
            findings = (review,)
        else:
            findings = review
        result = {'review': review, **self._ip_joint_findings(findings)}
        result['rule_evidence'] = self._linked_rule_evidence('evaluate_pl_location_change', routes[operation].__name__, result, {**inputs, 'operation': operation}, include_review_values=True)
        return result

    def evaluate_pl_pipeline_construction(self, operation, /, *args, **inputs):
        """Run a PL-3.7.2–3.7.7 construction check and return its sources."""
        from b3112 import pl372_hazard_protection as hazards
        from b3112 import pl373_buried_crossing as buried
        from b3112 import pl375_bends as bends
        from b3112 import pl376_surface as surface
        from b3112.pl377_installation import operating_hoop_stress_percent_of_smys, review_installation
        routes = {'hazard_protection': hazards.review_hazard_protection, 'cover': buried.review_cover, 'clearance': buried.review_clearance, 'casing': buried.review_casing, 'crossing_protection': buried.review_crossing_protection, 'factory_elbow': bends.review_factory_elbow, 'hot_bend': bends.review_hot_bend, 'cold_bend': bends.review_cold_bend, 'direction_change': bends.review_direction_change, 'bend_specifications': bends.review_construction_specifications, 'surface_inspection': surface.review_surface_inspection, 'dent': surface.review_dent, 'defect_repair': surface.review_defect_repair, 'installation': review_installation}
        if operation not in routes:
            raise ValueError('Unknown PL pipeline construction operation')
        handler = routes[operation]
        if operation in ('crossing_protection', 'cold_bend'):
            args = (self, *args)
        review = handler(*args, **inputs)
        if operation == 'hazard_protection':
            lines = self.clause('PL-3.7.2')['lines']
            result = {'review': review, 'findings': review, 'source_lines': {'PL-3.7.2': [line for line in lines if line['pdf_page'] in _piping_reference('b3112.snapshot:10424:75')]}}
            result['requirement_evidence'] = self._linked_rule_evidence('evaluate_pl_pipeline_construction', handler.__name__, result, {'operation': operation})
            return result
        if operation in ('crossing_protection', 'hot_bend', 'cold_bend'):
            findings = review.findings
        elif operation in ('clearance', 'factory_elbow', 'direction_change'):
            findings = (review,)
        else:
            findings = review
        result = {'review': review, **self._ip_joint_findings(findings)}
        if operation == 'dent':
            rule, = self._records('pl376_dent_rules')
            result['rule_evidence'] = rule
            result['limits'] = {'dent_depth_limit_in': surface.dent_depth_limit_in(hoop_stress=inputs['hoop_stress'], smys=inputs['smys'], nps=inputs['nps'], nominal_pipe_diameter_in=inputs.get('nominal_pipe_diameter_in'))}
        if operation == 'surface_inspection':
            clauses = {finding.clause for finding in findings}
            result['rule_evidence'] = [rule for rule in self._records('pl376_surface_inspection_rules') if rule['clause_id'] in clauses]
        if operation == 'defect_repair':
            fields = {finding.field for finding in findings}
            if 'remaining_wall_at_least_code_minimum' in fields:
                result['limits'] = {'grinding_wall_margin_in': surface.grinding_wall_margin_in(remaining_wall_in=inputs.get('remaining_wall_in'), minimum_wall_in=inputs.get('minimum_wall_in'))}
            candidate_ids = {_piping_reference_rc3('rc3:b3112.snapshot:10361:29')}
            for link in self._records('requirement_rule_links', clause_id='PL-3.7.6'):
                selectors = link.get('wrapper_inputs', {})
                if link['entry_point'] == 'review_defect_repair' and link['result_group'] == 'findings' and fields.intersection(link['result_fields']) and all((inputs.get(key) == value for key, value in selectors.items())):
                    candidate_ids.add(link['id'])
            if inputs['kind'] == 'mechanical_notch' and 'defect_repair' not in fields:
                candidate_ids.add(_piping_reference_rc3('rc3:b3112.snapshot:10370:34'))
                if inputs['method'] == 'grinding':
                    candidate_ids.add('a876133d25ed19e375efdef4')
                else:
                    candidate_ids.add('e20cd6b4877ee394f3c5c5af')
            result['rule_evidence'] = [candidate for candidate in self.requirements(clause_id='PL-3.7.6') if candidate['id'] in candidate_ids]
        if operation == 'cold_bend':
            result['limits'] = {'table_radius_in': review.table_radius_in, 'table_deflection_deg': review.table_deflection_deg}
        if operation == 'hot_bend':
            result['limits'] = {'thermal_pressure_limit': review.thermal_pressure_limit}
            if inputs.get('cold_worked_or_heat_treated') is not False:
                result['rule_evidence'] = self.pipeline_strength_rules('PL-3.7.1(b)(4)(-a)')
        if operation == 'direction_change':
            rule, = self._records('pl375_direction_change_rules', clause_id=review.clause)
            result['rule_evidence'] = rule
        if operation == 'installation':
            rule, = self._records('pl377_ditch_installation_rules')
            result['ditch_rule_evidence'] = rule
            handling_rule, = self._records('pl377_handling_rules')
            result['handling_rule_evidence'] = handling_rule
            result['handling_activity_findings'] = tuple((finding for finding in findings if finding.clause == handling_rule['clause_id'] and finding.field != 'handling_equipment_and_operations_protect_pipe'))
            result['backfill_rule_evidence'] = list(self._records('pl377_backfill_rules'))
            result['limits'] = {'ditch_hoop_stress_minimum_percent_of_smys': rule['ditch_hoop_stress_minimum_percent_of_smys'], 'operating_hoop_stress_percent_of_smys': operating_hoop_stress_percent_of_smys(operating_hoop_stress=inputs['operating_hoop_stress'], smys=inputs['smys'])}
            candidate_ids = {link['id'] for link in self._records('requirement_rule_links', clause_id='PL-3.7.7') if link['entry_point'] == 'review_installation' and link['result_group'] == 'findings'}
            result['rule_evidence'] = [candidate for candidate in self.requirements(clause_id='PL-3.7.7') if candidate['id'] in candidate_ids]
        if operation == 'bend_specifications':
            result['rule_evidence'] = self.requirements(clause_id='PL-3.7.4')
        if operation == 'factory_elbow':
            rule, = self._records('pl375_factory_elbow_rules', clause_id=review.clause)
            result['rule_evidence'] = rule
            result['limits'] = {'minimum_crotch_arc_length_in': None if review.status == 'not_applicable' else rule['minimum_crotch_arc_length_in'], 'minimum_applicable_nps': rule['minimum_applicable_nps']}
        if operation in ('cover', 'clearance'):
            clauses = {finding.clause for finding in findings}
            rules = {rule['clause_id']: rule for rule in self._records('pl373_cover_clearance_rules')}
            result['rule_evidence'] = [rule for clause, rule in rules.items() if clause in clauses]
            if operation == 'clearance':
                result['limits'] = {'minimum_clearance_in': rules[review.clause]['minimum_clearance_in']}
            else:
                rule = rules[findings[0].clause]
                if inputs['kind'] == 'main':
                    key = 'main_cover_in'
                elif inputs.get('agricultural'):
                    key = 'minimum_agricultural_cover_in' if inputs.get('converted_to_hydrogen') else 'agricultural_cover_in'
                else:
                    key = 'rock_excavation_cover_in' if inputs.get('rock_excavation') else 'normal_excavation_cover_in'
                result['limits'] = {'minimum_cover_in': rule[key]}
                if 'preferred_agricultural_cover_in' in rule:
                    result['limits']['preferred_cover_in'] = rule['preferred_agricultural_cover_in']
        if operation == 'casing':
            result['rule_evidence'] = list(self._records('pl373_casing_rules'))
        if operation == 'crossing_protection':
            fields = {finding.field for finding in findings}
            result['rule_evidence'] = [rule for rule in self._records('pl373_crossing_protection_rules') if fields.intersection(rule['finding_fields'])]
        if operation in ('cover', 'clearance', 'casing', 'crossing_protection', 'cold_bend', 'hot_bend', 'factory_elbow', 'direction_change', 'bend_specifications', 'surface_inspection', 'dent', 'defect_repair', 'installation'):
            selectors = {**inputs, 'operation': operation}
            if operation == 'cover':
                selectors.setdefault('converted_to_hydrogen', False)
                selectors.setdefault('agricultural', False)
            result['requirement_evidence'] = self._linked_rule_evidence('evaluate_pl_pipeline_construction', handler.__name__, result, selectors, include_review_values=True)
        return result

    def evaluate_pl_construction_and_startup(self, operation, /, *args, **inputs):
        """Return PL-3.8–3.12 construction, startup, and holder results with source."""
        from b3112.pl38_hot_tap import review_hot_tap
        from b3112.pl39_combustion_prevention import review_combustion_prevention
        from b3112 import pl310_construction_tests as tests
        from b3112 import pl311_commissioning as commissioning
        from b3112 import pl312_holders as holders
        if operation == 'container_clearance':
            minimum = holders.minimum_container_clearance_in(*args, **inputs)
            formula, = self._records('pl312_container_clearance_rules')
            return {'review': minimum, 'limits': {'minimum_container_clearance_in': minimum}, 'source_lines': {'PL-3.12.3': self.clause('PL-3.12.3')['lines']}, 'rule_evidence': self.requirements(candidate_id=formula['candidate_id']), 'formula_evidence': formula}
        routes = {'hot_tap': review_hot_tap, 'combustion_prevention': review_combustion_prevention, 'test_scope': tests.review_postconstruction_scope, 'strength_test': tests.review_strength_test, 'leak_test': tests.review_leak_test, 'test_records': tests.review_test_records, 'crossing_test_exception': tests.review_crossing_test_exception, 'commissioning': commissioning.review_commissioning, 'startup': commissioning.review_startup, 'permanent_records': commissioning.review_permanent_records, 'holder': holders.review_holder}
        if operation not in routes:
            raise ValueError('Unknown PL construction and startup operation')
        candidates = ()
        if operation == 'holder':
            candidates = tuple((row for row in self.requirements(clause_id='PL-3.12.3') if 'holder_fence_clearance_rule' in row))
            if candidates:
                inputs['fence_clearance_rules'] = tuple((row['holder_fence_clearance_rule'] for row in candidates))
        review = routes[operation](*args, **inputs)
        if operation == 'holder':
            findings = review.findings
        elif operation in ('test_records', 'crossing_test_exception'):
            findings = (review,)
        else:
            findings = review
        result = {'review': review, **self._ip_joint_findings(findings)}
        if operation == 'combustion_prevention':
            result['source_lines']['PL-3.9.1'] = [line for line in self.clause('PL-3.9.1')['lines'] if line['pdf_page'] in _piping_reference('b3112.snapshot:10610:39')]
            findings_by_clause = {}
            for finding in findings:
                findings_by_clause.setdefault(finding.clause, {})[finding.field] = finding
            result['rule_evidence'] = []
            for clause, by_field in findings_by_clause.items():
                candidates = {row['id']: row for row in self.requirements(clause_id=clause)}
                for link in self._records('requirement_rule_links', clause_id=clause):
                    if link['entry_point'] == 'review_combustion_prevention' and link['result_group'] == 'findings':
                        result['rule_evidence'].append({'requirement': candidates[link['id']], 'findings': tuple((by_field[field] for field in link['result_fields']))})
        if operation == 'strength_test':
            rule, = self._records('pl310_strength_test_rules')
            result['limits'] = {'minimum_test_pressure': tests.minimum_strength_test_pressure(inputs['maop']), 'minimum_test_pressure_percent_of_maop': rule['minimum_test_pressure_percent_of_maop'], 'minimum_hold_hours': rule['minimum_hold_hours']}
            result['strength_test_rule_evidence'] = rule
            result['rule_evidence'] = self.requirements(clause_id='PL-3.10.2')
            result['rule_evidence'].extend(self.requirements(clause_id='PL-3.10.3'))
            location_change = self.clause('PL-3.6')
            location_clauses = dict.fromkeys((line['clause_label'] for line in location_change['lines'] if line['clause_label'].startswith('PL-3.6.')))
            result['location_change_reference'] = {'clause_id': location_change['clause_id'], 'source_lines': location_change['lines'], 'api_links': [link for clause in location_clauses for link in self.rule_api_links(clause)]}
            if any((finding.field == 'test_hoop_stress_below_class_limit' for finding in findings)):
                cap = tests.PNEUMATIC_HOOP_STRESS_LIMITS[inputs['location_class']]
                test_pressure = inputs.get('test_pressure')
                result['limits'].update(pneumatic_hoop_stress_ceiling_percent_of_smys=100 * cap, pneumatic_hoop_stress_operator='<', pneumatic_maximum_operating_pressure=None if test_pressure is None else tests.pneumatic_maximum_operating_pressure(test_pressure))
                result['rule_evidence'].extend(self.requirements(clause_id='PL-3.10.5'))
                result['pneumatic_test_rule_evidence'] = list(self._records('pl310_pneumatic_test_rules'))
        if operation == 'test_scope':
            rule, = self._records('pl310_test_scope_rules')
            result['rule_evidence'] = rule
            if any((finding.field == 'circumferential_welds_examined_per_pl3192' for finding in findings)):
                reference = rule['examination_reference_clause']
                result['examination_reference'] = {'clause_id': reference, 'source_lines': self.clause(reference)['lines'], 'api_links': self.rule_api_links(reference)}
        if operation in ('test_records', 'crossing_test_exception'):
            result['rule_evidence'] = self.requirements(clause_id=review.clause)
        if operation in ('commissioning', 'startup', 'permanent_records'):
            result['rule_evidence'] = []
            handler_name = routes[operation].__name__
            for clause in result['source_lines']:
                candidates = {row['id']: row for row in self.requirements(clause_id=clause)}
                by_field = {finding.field: finding for finding in findings if finding.clause.split('(')[0] == clause}
                for link in self._records('requirement_rule_links', clause_id=clause):
                    if link['entry_point'] == handler_name and link['result_group'] == 'findings':
                        result['rule_evidence'].append({'requirement': candidates[link['id']], 'findings': tuple((by_field[field] for field in link['result_fields']))})
        if operation == 'commissioning':
            recommendation = next((finding for finding in findings if finding.field == 'final_valve_test_before_hydrogen_considered'))
            required = tuple((finding for finding in findings if finding is not recommendation))
            unmet = tuple((finding for finding in required if finding.status == 'not_met'))
            missing = tuple((finding for finding in required if finding.status == 'needs_evidence'))
            result['commissioning_requirements'] = {'status': 'not_met' if unmet else 'needs_evidence' if missing else 'met', 'unmet_findings': unmet, 'missing_evidence_findings': missing, 'final_valve_test_recommendation': recommendation}
        if operation == 'startup':
            unmet = tuple((finding for finding in findings if finding.status == 'not_met'))
            missing = tuple((finding for finding in findings if finding.status == 'needs_evidence'))
            result['startup_readiness'] = {'status': 'not_met' if unmet else 'needs_evidence' if missing else 'met', 'unmet_findings': unmet, 'missing_evidence_findings': missing}
        if operation == 'permanent_records':
            not_retained = tuple((finding for finding in findings if finding.status == 'not_met'))
            unverified = tuple((finding for finding in findings if finding.status == 'needs_evidence'))
            result['record_retention'] = {'status': 'not_met' if not_retained else 'needs_evidence' if unverified else 'met', 'not_retained_findings': not_retained, 'missing_evidence_findings': unverified}
        if operation == 'leak_test':
            safety_rule, = self._records('pl310_test_area_safety_rules')
            result['test_area_safety_rule_evidence'] = safety_rule
            fields = {finding.field for finding in findings}
            candidate_ids = {link['id'] for link in self._records('requirement_rule_links', clause_id='PL-3.10.7') if link['entry_point'] == 'review_leak_test' and link['result_group'] == 'findings' and fields.intersection(link['result_fields'])}
            result['rule_evidence'] = [row for row in self.requirements(clause_id='PL-3.10.7') if row['id'] in candidate_ids]
        if operation == 'leak_test' and any((finding.clause == 'PL-3.10.7(c)' for finding in findings)):
            rule, = self._records('pl310_leak_test_rules')
            result['leak_test_rule_evidence'] = rule
            result['limits'] = {'minimum_leak_test_minutes': rule['minimum_leak_test_minutes'], 'minimum_leak_test_pressure_psi': rule['minimum_leak_test_pressure_psi'], 'maximum_leak_test_pressure_psi': inputs.get('pressure_at_20_percent_smys_psi')}
        if operation in _piping_reference('b3112.snapshot:10729:24'):
            result['requirement_evidence'] = self._linked_rule_evidence('evaluate_pl_construction_and_startup', routes[operation].__name__, result, {**inputs, 'operation': operation})
        if operation == 'holder':
            result['limits'] = {'minimum_fence_clearance_ft': review.minimum_fence_clearance_ft, 'fence_clearance_margin_ft': review.fence_clearance_margin_ft, 'relief_pressure_limit': review.relief_pressure_limit, 'relief_pressure_margin': review.relief_pressure_margin}
            result['governing_requirements'] = tuple((row for row in candidates if row['holder_fence_clearance_rule']['paragraph'] == review.fence_clearance_paragraph))
            governing_ids = {row['id'] for row in result['governing_requirements']}
            result['rule_evidence'] = []
            for clause in result['source_lines']:
                requirements = {row['id']: row for row in self.requirements(clause_id=clause)}
                by_field = {finding.field: finding for finding in findings if finding.clause.split('(')[0] == clause}
                for link in self._records('requirement_rule_links', clause_id=clause):
                    if link['entry_point'] != 'review_holder' or link['result_group'] != 'findings':
                        continue
                    requirement = requirements[link['id']]
                    if 'holder_fence_clearance_rule' in requirement and link['id'] not in governing_ids:
                        continue
                    matched = tuple((by_field[field] for field in link['result_fields'] if field in by_field))
                    if matched:
                        result['rule_evidence'].append({'requirement': requirement, 'findings': matched})
            result['relief_rule_evidence'] = self.requirements(clause_id='PL-3.12.5')
            result['relief_pressure_rule'], = self._records('pl312_relief_rules')
            result['holder_installation_rule'], = self._records('pl312_installation_rules')
            if inputs['kind'] == 'pipe':
                reference = result['holder_installation_rule']['pipe_holder_strength_test_reference']
                result['strength_test_reference'] = {'clause_id': reference, 'source_lines': self.clause(reference)['lines'], 'api_links': self.rule_api_links(reference)}
        return result

    def evaluate_pl_pressure_control(self, operation, /, *args, **inputs):
        """Return a PL-3.13 pressure-control result and its positioned source."""
        from b3112 import pl313_pressure_control as control
        from b3112 import pl3135_customer_pressure as customer
        from b3112 import pl3136_relief_installation as relief
        if operation == 'maop':
            review = control.calculate_maop(*args, **inputs)
            clause = review.clause.split('(')[0]
            basis_fields = _piping_reference('b3112.snapshot:10781:27')
            candidates = {row['id']: row for row in self.requirements(clause_id=clause)}
            basis_evidence = {}
            for link in self._records('requirement_rule_links', clause_id=clause):
                if link['entry_point'] != 'calculate_maop' or link['result_group'] != 'review':
                    continue
                for basis, field in basis_fields.items():
                    if field in link['result_fields']:
                        basis_evidence[basis] = candidates[link['id']]
            test_rules = []
            limits = {'maop': review.limit}
            if review.postconstruction_test_pressure_limit is not None:
                test_rule, = self._records('pl313_maop_test_pressure_rules')
                test_rules.append(test_rule)
                limits.update(postconstruction_test_pressure_limit=review.postconstruction_test_pressure_limit, postconstruction_test_pressure_divisor=test_rule['pressure_divisor'])
            result = {'review': review, 'limits': limits, 'source_lines': {clause: self.clause(clause)['lines']}, 'basis_evidence': basis_evidence, 'governing_requirements': tuple((basis_evidence[basis] for basis in review.governing_bases if basis in basis_evidence)), 'test_pressure_rule_evidence': test_rules}
            result['requirement_evidence'] = self._linked_rule_evidence('evaluate_pl_pressure_control', 'calculate_maop', result, {**inputs, 'operation': operation}, include_review_values=True)
            return result
        routes = {'basic_protection': control.review_basic_protection, 'bottle_tight_device': control.review_bottle_tight_device, 'high_pressure_distribution': control.review_high_pressure_distribution, 'service_regulator': customer.review_service_regulator, 'customer_delivery': customer.review_customer_delivery, 'relief_installation': relief.review_installation, 'station_capacity': relief.review_station_capacity}
        if operation not in routes:
            raise ValueError('Unknown PL pressure control operation')
        review = routes[operation](*args, **inputs)
        if operation == 'bottle_tight_device':
            findings = (review,)
        elif operation == 'station_capacity':
            findings = review.findings
        else:
            findings = review
        result = {'review': review, **self._ip_joint_findings(findings)}
        if operation == 'basic_protection' and inputs.get('pipeline_pressure_control_device_used') is True or (operation == 'high_pressure_distribution' and any((finding.field == 'device_setpoint_at_most_maop' for finding in findings))):
            setpoint = inputs.get('device_setpoint')
            result['limits'] = {'maximum_setpoint': inputs['maop'], 'setpoint_margin': None if setpoint is None else control.pressure_control_setpoint_margin(maop=inputs['maop'], device_setpoint=setpoint)}
        if operation == 'service_regulator':
            evidence = args[0] if args else inputs['evidence']
            result['service_regulator_rule_evidence'], = self._records('pl313_service_regulator_rules')
            flowing = evidence.flowing_discharge_pressure
            result['limits'] = {'maximum_no_flow_discharge_pressure': None if flowing is None else customer.maximum_no_flow_discharge_pressure(flowing)}
        if operation == 'customer_delivery':
            fields = {finding.field for finding in findings}
            scope_rule, = self._records('pl313_customer_scope_rules')
            result['customer_scope_evidence'] = {**scope_rule, 'within_customer_pressure_and_demand_scope': inputs.get(scope_rule['applicability_evidence_field'])}
            if 'refer_to_high_pressure_distribution_review' in fields:
                clause = scope_rule['out_of_scope_reference_clause']
                result['distribution_review_reference'] = {'clause_id': clause, 'source_lines': result['source_lines'][clause], 'api_links': self.rule_api_links(clause)}
            if 'secondary_setpoint_at_most_60_psi' in fields:
                result['limits'] = {'maximum_secondary_setpoint_psi': customer.SECONDARY_PRESSURE_LIMIT_PSI, 'maximum_failure_inlet_pressure_psi': customer.SECONDARY_PRESSURE_LIMIT_PSI}
            elif 'recommended_inlet_at_most_125_psi' in fields:
                result['limits'] = {'manufacturer_safe_inlet_psi': inputs.get('manufacturer_safe_inlet_psi'), 'recommended_maximum_inlet_psi': customer.RECOMMENDED_OUTDOOR_RELIEF_INLET_LIMIT_PSI}
            if 'limits' in result:
                rule, = self._records('pl313_customer_delivery_rules', method=inputs['method'])
                result['customer_delivery_rule_evidence'] = rule
        if operation == 'station_capacity':
            applicable_clauses = {finding.clause for finding in findings}
            if review.maximum_remote_capacity_credit is not None:
                applicable_clauses.add('PL-3.13.6(h)(3)')
            result['capacity_rule_evidence'] = [rule for rule in self._records('pl313_station_capacity_rules') if rule['clause_id'] in applicable_clauses]
            result['limits'] = {'pressure_limit': review.pressure_limit, 'pressure_operator': '<' if inputs['low_pressure_distribution'] else '<=', 'pressure_margin': review.pressure_margin, 'maximum_remote_capacity_credit': review.maximum_remote_capacity_credit, 'remote_capacity_governing_bases': review.remote_capacity_governing_bases, 'remote_capacity_margin': review.remote_capacity_margin}
            if inputs.get('series_regulator_safety_device'):
                result['limits']['single_failure_pressure_margin'] = review.single_failure_pressure_margin
        if operation in _piping_reference('b3112.snapshot:10902:24'):
            entry_points = {routes[operation].__name__}
            if operation == 'customer_delivery':
                entry_points.add('review_service_regulator')
            by_field = {finding.field: finding for finding in findings}
            result['rule_evidence'] = []
            for clause in result['source_lines']:
                requirements = {row['id']: row for row in self.requirements(clause_id=clause)}
                for link in self._records('requirement_rule_links', clause_id=clause):
                    if link['entry_point'] not in entry_points or link['result_group'] != 'findings':
                        continue
                    if any((inputs.get(key) != value for key, value in link.get('wrapper_inputs', {}).items())):
                        continue
                    matched = tuple((by_field[field] for field in link['result_fields'] if field in by_field))
                    if matched:
                        result['rule_evidence'].append({'requirement': requirements[link['id']], 'findings': matched})
        result['requirement_evidence'] = self._linked_rule_evidence('evaluate_pl_pressure_control', routes[operation].__name__, result, {**inputs, 'operation': operation}, include_review_values=True)
        return result

    def evaluate_pl_distribution_facility(self, operation, /, *args, **inputs):
        """Return PL-3.14–3.18 facility checks and their positioned source."""
        from b3112.pl314_uprating import evaluate_uprating
        from b3112 import pl315_valves as valves
        from b3112.pl316_vaults import review_vault
        from b3112.pl317_customer_installation import review_customer_installation
        from b3112 import pl318_service_lines as service
        handlers = {'uprating': evaluate_uprating, 'transmission_spacing': valves.review_transmission_spacing, 'valve_ventilation': valves.review_valve_ventilation, 'transmission_valves': valves.review_transmission_valves, 'distribution_valves': valves.review_distribution_valves, 'vault': review_vault, 'customer_installation': review_customer_installation, 'service_test': service.review_service_test, 'service_design': service.evaluate_service_design, 'service_valve': service.review_service_valve, 'service_installation': service.review_service_installation}
        if operation not in handlers:
            raise ValueError('Unknown PL facility operation')
        governing = None
        if operation == 'transmission_spacing':
            supplied_maximum = inputs.get('nominal_maximum_miles')
            if supplied_maximum is not None and (type(supplied_maximum) is not int or supplied_maximum <= 0):
                raise ValueError('nominal_maximum_miles must be a positive integer')
            location = inputs.get('predominant_location_class')
            candidates = [candidate for candidate in self.requirements(clause_id='PL-3.15.1') if 'valve_spacing_rule' in candidate]
            if candidates and type(location) is int and (1 <= location <= 4):
                matches = [candidate for candidate in candidates if candidate['valve_spacing_rule']['predominant_location_class'] == location]
                if len(matches) != 1:
                    raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:10861:37'))
                governing, = matches
                inputs['nominal_maximum_miles'] = governing['valve_spacing_rule']['nominal_maximum_miles']
        review = handlers[operation](*args, **inputs)
        if operation == 'uprating':
            result = {'review': review.findings, **self._ip_joint_findings(review.findings), 'highest_exposure_maop_limit': review.highest_exposure_maop_limit, 'class1_new_line_maop_limit': review.class1_new_line_maop_limit}
            result['limits'] = {'common_pressure_ceiling': review.common_pressure_ceiling, 'route_pressure_ceiling': review.route_pressure_ceiling, 'known_pressure_ceiling': review.known_pressure_ceiling, 'known_pressure_margin': review.known_pressure_margin, 'governing_pressure_bases': review.governing_pressure_bases}
            if inputs['route'] == 'prior_test':
                result['limits']['prior_test_pressure_margin'] = review.prior_test_pressure_margin
            candidates = {row['id']: row for row in self.requirements(clause_id='PL-3.14')}
            by_field = {finding.field: finding for finding in review.findings}
            result['rule_evidence'] = []
            for link in self._records('requirement_rule_links', clause_id='PL-3.14'):
                if link['entry_point'] != 'evaluate_uprating' or link['result_group'] != 'findings':
                    continue
                if any((inputs.get(key) != value for key, value in link.get('wrapper_inputs', {}).items())):
                    continue
                matched = tuple((by_field[field] for field in link['result_fields'] if field in by_field))
                if link['id'] == '80eaac29b90f55000aa5bb63':
                    matched += tuple((finding for finding in review.findings if finding.clause == 'PL-3.14(e)' and re.match('increment_\\d+_', finding.field)))
                if matched:
                    result['rule_evidence'].append({'requirement': candidates[link['id']], 'findings': matched})
            governing_candidates = _piping_reference('b3112.snapshot:10993:35')
            result['governing_requirements'] = tuple((candidates[governing_candidates[basis]] for basis in review.governing_pressure_bases))
            if inputs['route'] == 'class1_impracticable_test':
                result['class1_uprating_rule_evidence'], = self._records('pl314_class1_uprating_rules')
            if review.highest_exposure_maop_limit is not None:
                source = self.clause('PL-3.13.2')
                result['source_lines']['PL-3.13.2'] = [line for line in source['lines'] if line['pdf_page'] == review.highest_exposure_maop_limit.pdf_page]
            positioned_limits = self._linked_rule_evidence('evaluate_pl_distribution_facility', evaluate_uprating.__name__, {**result, 'findings': ()}, {**inputs, 'operation': operation})
            by_candidate = {row['requirement']['id']: row for row in result['rule_evidence']}
            for row in positioned_limits:
                target = by_candidate.setdefault(row['requirement']['id'], {'requirement': row['requirement']})
                target.update(row)
            result['rule_evidence'] = list(by_candidate.values())
            return result
        if operation in ('transmission_spacing', 'service_test', 'service_design'):
            findings = review.findings
        elif operation == 'valve_ventilation':
            findings = (review,)
        else:
            findings = review
        result = {'review': findings if operation == 'service_design' else review, **self._ip_joint_findings(findings)}
        if operation == 'service_design':
            result['minimum_design_pressure_psig'] = review.minimum_design_pressure_psig
        if operation == 'transmission_spacing':
            result['governing_requirements'] = (governing,) if governing is not None else ()
            result['limits'] = {'nominal_maximum_miles': review.nominal_maximum_miles, 'nominal_spacing_margin_miles': review.nominal_spacing_margin_miles}
        findings_by_field = {finding.field: finding for finding in findings}
        rule_evidence = {}
        for clause in result['source_lines']:
            candidates = {row['id']: row for row in self.requirements(clause_id=clause)}
            for link in self._records('requirement_rule_links', clause_id=clause):
                if link['entry_point'] != handlers[operation].__name__:
                    continue
                if any((inputs.get(key) != value for key, value in link.get('wrapper_inputs', {}).items())):
                    continue
                group = link['result_group']
                fields = link['result_fields']
                candidate = candidates[link['id']]
                check_clause = link.get('check_clause')
                if check_clause and (not any((finding.clause == check_clause for finding in findings))):
                    continue
                if group == 'findings':
                    matched = tuple((findings_by_field[field] for field in fields if field in findings_by_field and (check_clause is None or findings_by_field[field].clause == check_clause)))
                    if matched:
                        record = rule_evidence.setdefault(link['id'], {'requirement': candidate})
                        record['findings'] = (*record.get('findings', ()), *matched)
                    continue
                if group == 'review':
                    values = {field: getattr(result[group], field) for field in fields}
                elif group == 'limits':
                    values = {field: result[group][field] for field in fields}
                elif group == 'minimum_design_pressure_psig':
                    values = {group: result[group]}
                else:
                    continue
                record = rule_evidence.setdefault(link['id'], {'requirement': candidate})
                record.setdefault('calculated_values', {}).update(values)
        result['rule_evidence'] = list(rule_evidence.values())
        return result

    def _linked_rule_evidence(self, wrapper, handler, result, inputs, *, candidate_ids=None, include_review_values=False, review_clause=None):
        """Resolve published requirement links for one operation."""
        evidence = {}
        for clause in result['source_lines']:
            from b3112.catalog import CatalogDataError
            from collections.abc import Mapping
            from copy import deepcopy
            rows = self.requirements(clause_id=clause)
            if not isinstance(rows, (list, tuple)) or any((not isinstance(row, Mapping) or not isinstance(row.get('id'), str) or (not row['id']) for row in rows)):
                raise CatalogDataError('INVALID_REQUIREMENT_ID', dataset='requirements', scope=clause, detail='Candidate ID/schema is invalid', field='id')
            if len({row['id'] for row in rows}) != len(rows):
                raise CatalogDataError('DUPLICATE_REQUIREMENT_ID', dataset='requirements', scope=clause, detail='Candidate IDs are not unique', field='id')
            candidates = {row['id']: deepcopy(dict(row)) for row in rows}
            for link in self._records('requirement_rule_links', clause_id=clause):
                if link['entry_point'] != handler or link.get('wrapper', wrapper) != wrapper:
                    continue
                if 'kind' in link and link['kind'] != inputs.get('kind'):
                    continue
                if candidate_ids is not None and link['id'] not in candidate_ids:
                    continue
                if any((inputs.get(key) != value for key, value in link.get('wrapper_inputs', {}).items())):
                    continue
                fields = link['result_fields']
                candidate_id = link['id']
                if candidate_id not in candidates:
                    fallback = self.requirements(candidate_id=candidate_id)
                    if len(fallback) != 1 or fallback[0].get('id') != candidate_id:
                        raise CatalogDataError('REQUIREMENT_FALLBACK_CARDINALITY_ERROR', dataset='requirements', scope=clause, detail=f'Expected exactly one candidate {candidate_id}', field='id')
                    candidate, = fallback
                    candidates[candidate_id] = deepcopy(dict(candidate))
                group = link['result_group']
                if group in _piping_reference('b3112.snapshot:11110:28'):
                    items = result.get(group, ())
                    check_clause = link.get('check_clause')
                    eligible = tuple((item for item in items if check_clause is None or getattr(item, 'clause_id', getattr(item, 'clause', None)) == check_clause))
                    matched = tuple((item for field in fields for item in eligible if getattr(item, 'field', getattr(item, 'requirement', None)) == field)) if fields else eligible
                    if handler == 'review_welding_qualification' and 'hardness_limit_established' in fields:
                        findings = {item.field: item for item in items}
                        matched += tuple((finding for field, finding in findings.items() if field.endswith('.within_hardness_limit')))
                    if matched:
                        row = evidence.setdefault(candidate_id, {'requirement': candidates[candidate_id]})
                        row[group] = (*row.get(group, ()), *matched)
                elif group == 'personnel_findings':
                    matched = tuple((item for item in result[group] if item['finding'].field in fields))
                    if matched:
                        row = evidence.setdefault(candidate_id, {'requirement': candidates[candidate_id]})
                        row[group] = (*row.get(group, ()), *matched)
                elif include_review_values and link['result_group'] == 'review' and ('check_clause' not in link or link['check_clause'] == review_clause):
                    row = evidence.setdefault(candidate_id, {'requirement': candidates[candidate_id]})
                    row.setdefault('calculated_values', {}).update({field: getattr(result['review'], field) for field in fields} if fields else {'review': result['review']})
                elif link['result_group'] in _piping_reference('b3112.snapshot:11137:45'):
                    group = link['result_group']
                    row = evidence.setdefault(candidate_id, {'requirement': candidates[candidate_id]})
                    row.setdefault('calculated_values', {})[group] = result[group]
                elif group in _piping_reference('b3112.snapshot:11145:30') and group in result:
                    row = evidence.setdefault(candidate_id, {'requirement': candidates[candidate_id]})
                    row.setdefault('calculated_values', {}).update({field: result[group][field] for field in fields})
                elif group == 'highest_exposure_maop_limit' and result.get(group) is not None:
                    row = evidence.setdefault(candidate_id, {'requirement': candidates[candidate_id]})
                    row.setdefault('calculated_values', {})[group] = {field: getattr(result[group], field) for field in fields}
                elif group == 'class1_new_line_maop_limit' and group in result:
                    row = evidence.setdefault(candidate_id, {'requirement': candidates[candidate_id]})
                    row.setdefault('calculated_values', {})[group] = result[group]
                elif link['result_group'] in _piping_reference('b3112.snapshot:11159:45'):
                    group = link['result_group']
                    if group in result:
                        values = {field: result[group][field] for field in fields if field in result[group]} if fields else result[group]
                        if not fields or values:
                            row = evidence.setdefault(candidate_id, {'requirement': candidates[candidate_id]})
                            row.setdefault('calculated_values', {})[group] = values
                elif link['result_group'] == 'hardness_limit':
                    row = evidence.setdefault(candidate_id, {'requirement': candidates[candidate_id]})
                    row.setdefault('calculated_values', {}).update({field: result['hardness_limit'][field] for field in fields})
        return list(evidence.values())

    def evaluate_pl_inspection(self, operation, /, *args, **inputs):
        """Evaluate a PL-3.19 examination or quality-control operation."""
        from b3112 import pl319_inspection as inspection
        from b3112 import pl319_quality as quality
        from b3112 import pl3198_hardness as hardness
        from b3112.pl319_nde_methods import review_nde_method
        routes = {'installation': quality.review_installation_inspection, 'daily_weld_sample': inspection.review_daily_sample, 'connection_examination': inspection.review_connection_examination, 'weld_examination': inspection.review_weld_examination, 'nde_method': review_nde_method, 'in_process_joining': quality.review_in_process_joining, 'brazement_visual': quality.review_brazement_visual, 'quality_verification': quality.review_quality_verification, 'minimum_hardness_sample': hardness.minimum_production_sample, 'hardness_sample_review': hardness.review_production_sample, 'production_hardness_survey': hardness.review_production_survey, 'as_welded_survey_requirement': hardness.review_as_welded_survey_requirement, 'welding_qualification_hardness': hardness.review_welding_qualification, 'other_hardness': hardness.review_other_hardness}
        if operation not in routes:
            raise ValueError('Unknown PL inspection operation')
        if operation == 'daily_weld_sample':
            inputs.setdefault('special_site', False)
            supplied_percentages = inputs.get('special_site_sample_percentages')
            if supplied_percentages is not None:
                inspection._validate_special_site_percentages(supplied_percentages)
        governing = ()
        if operation == 'daily_weld_sample' and inputs.get('special_site') is True:
            governing = tuple((candidate for candidate in self.requirements(clause_id='PL-3.19') if 'special_site_weld_sample_rule' in candidate))
            if governing:
                if len(governing) != 1:
                    raise ValueError('Expected one PL-3.19 special-site sampling rule')
                rule = governing[0]['special_site_weld_sample_rule']
                inputs['special_site_sample_percentages'] = (rule['full_examination_percent'], rule['minimum_percent_if_impractical'])
        if operation == 'daily_weld_sample' and (not inputs.get('special_site', False)):
            if inputs.get('engineering_sample_percent') is None:
                candidates = [candidate for candidate in self.requirements(clause_id='PL-3.19') if 'daily_weld_sample_rule' in candidate]
                location = inputs.get('location_class')
                if candidates and type(location) is int and (1 <= location <= 4):
                    governing = tuple((candidate for candidate in candidates if candidate['daily_weld_sample_rule']['location_class'] == location))
                    if len(governing) != 1:
                        raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:11114:41'))
                    inputs['engineering_sample_percent'] = governing[0]['daily_weld_sample_rule']['minimum_sample_percent']
        if operation in ('minimum_hardness_sample', 'hardness_sample_review'):
            candidates = tuple((candidate for candidate in self.requirements(clause_id='PL-3.19.8') if 'sampling_rule' in candidate))
            rules = tuple((candidate['sampling_rule'] for candidate in candidates))
            review = hardness.review_production_sample(*args, **inputs, sampling_rules=rules or None)
            governing = tuple((candidates[index] for index in review.governing_rule_indices)) if candidates else ()
            result = {'review': review if operation == 'hardness_sample_review' else review.minimum_weld_count, 'source_lines': {'PL-3.19.8': self.clause('PL-3.19.8')['lines']}, 'governing_requirements': governing}
            candidate_ids = {candidate['id'] for candidate in governing}
            if operation == 'hardness_sample_review':
                result['findings'] = (review.sample_count_finding,)
            else:
                candidate_ids.add('e1271b585a8dad2f222f723f')
            result['rule_evidence'] = self._linked_rule_evidence('evaluate_pl_inspection', routes[operation].__name__, result, inputs, candidate_ids=candidate_ids, include_review_values=True)
            return result
        qualification = hardness.evaluate_welding_qualification(*args, **inputs) if operation == 'welding_qualification_hardness' else None
        review = qualification.findings if qualification is not None else routes[operation](*args, **inputs)
        findings = review.findings if operation == 'daily_weld_sample' else review
        result = {'review': review, **self._ip_joint_findings(findings)}
        if operation == 'daily_weld_sample':
            result['governing_requirements'] = governing if review.random_sample_minimum is not None else ()
        if operation == 'production_hardness_survey':
            result['maximum_hardness_bhn'] = hardness.production_hardness_limit(inputs.get('engineering_maximum_bhn'))
            result['minimum_survey_locations'] = hardness.minimum_survey_locations(inputs['nps'])
        if qualification is not None:
            result['hardness_limit'] = {'hardness_limit': qualification.hardness_limit, 'method': qualification.method, 'hardness_limit_source': qualification.hardness_limit_source}
        candidate_ids = None
        if operation == 'daily_weld_sample':
            candidate_ids = {'6290ab5de537a5e00d26d0ac'}
            candidate_ids.update((candidate['id'] for candidate in result['governing_requirements']))
            if any((finding.field == 'all_unproof_tested_tie_ins_examined' for finding in findings)):
                candidate_ids.add('4f0782ea4cebbdf15055b479')
        result['rule_evidence'] = self._linked_rule_evidence('evaluate_pl_inspection', routes[operation].__name__, result, inputs, candidate_ids=candidate_ids, include_review_values=operation == 'daily_weld_sample')
        return result

    def evaluate_pl_integrity_conversion(self, operation, /, *args, **inputs):
        """Return PL-3.20–3.21 defective weld or service conversion results."""
        from b3112 import pl320_321_integrity as integrity
        routes = {'defective_weld': integrity.review_defective_weld, 'conversion_pressure': integrity.review_conversion_pressure, 'conversion_evidence': integrity.review_conversion_evidence, 'conversion_qualification_testing': integrity.review_conversion_qualification_testing}
        if operation not in routes:
            raise ValueError('Unknown PL integrity or conversion operation')
        review = routes[operation](*args, **inputs)
        if operation == 'conversion_qualification_testing':
            findings = (review,)
        else:
            findings = review if operation == 'defective_weld' else review.findings
        result = {'review': review, **self._ip_joint_findings(findings)}
        result['rule_evidence'] = self._linked_rule_evidence('evaluate_pl_integrity_conversion', routes[operation].__name__, result, inputs, include_review_values=operation in ('conversion_pressure', 'conversion_evidence'))
        from b3112.integrity_binding import integrity_assessment
        result['integrity_assessment'] = integrity_assessment('evaluate_pl_integrity_conversion', review, operation=operation)
        return result

    def appendix_f_api_links(self, clause_id=None):
        """Find Appendix F calculation and review wrappers by printed clause."""
        filters = {} if clause_id is None else {'clause_id': clause_id}
        return list(self._records('appendix_f_api_links', **filters))

    def review_appendix_f_extruded_contour(self, **evidence):
        """Return F-1 contour checks, positioned symbols and four source figures."""
        from b3112.app_f_extruded_geometry import review_extruded_contour
        return {**review_extruded_contour(**evidence), 'source_lines': [line for line in self.supplement('F')['lines'] if line['clause_label'] == 'F-1'], 'source_symbols': {row['symbol']: row for row in self.local_symbols(clause_id='F-1')}, 'source_figures': {label: self.figure(label) for label in ('F-1-1', 'F-1-2', 'F-1-3', 'F-1-4')}}

    def branch_examples(self, example=None):
        """Return Appendix F-2 printed values with original source lines."""
        filters = {'example': example} if example is not None else {}
        return list(self._records('branch_examples', **filters))

    def replay_branch_example(self, example):
        """Recalculate an F-2 example and compare each derived value to print."""
        from fractions import Fraction
        from b3112.appendix_f_examples import replay_branch_example
        source = {row['step']: row for row in self.branch_examples(example)}
        if not source:
            raise KeyError(example)
        steps, review = replay_branch_example(example, *(source[key]['values'] for key in ('inputs', 'header_wall', 'outlet_wall', 'added_area')))
        differences = []
        for step, values in steps.items():
            for field, calculated in values.items():
                printed = Fraction(source[step]['values'][field])
                if calculated != printed:
                    differences.append({'step': step, 'field': field, 'calculated': calculated, 'printed': printed})
        figure_labels = {'F-2.1': ('F-2.1-1', 'F-2.1.5-1'), 'F-2.2': ('F-2.2-1',)}
        return {'example': example, 'steps': steps, 'differences': differences, 'area_review': review, 'source_steps': list(source.values()), 'source_figures': {label: self.figure(label) for label in figure_labels[example]}}

    def branch_example_factor_evidence(self, example):
        """Compare printed F-2 inputs with the corresponding body tables."""
        from fractions import Fraction
        from b3112.pl371_pressure import basic_design_basis, temperature_derating_basis
        rows = {row['step']: row for row in self.branch_examples(example)}
        if not rows:
            raise KeyError(example)
        inputs = rows['inputs']['values']
        design = [basic_design_basis(self, option=option, location_class=inputs['location_class']) for option in ('A', 'B')]
        temperature = temperature_derating_basis(self, Fraction(inputs['temperature_f']))
        joint_rows = self.ip_longitudinal_joint_factors(examination='full_radiography')
        joint_values = {Fraction(row['factor']) for row in joint_rows}
        if len(joint_rows) != 2 or len(joint_values) != 1:
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:11251:29'))
        comparisons = [('F', basis.value, basis.source_row['table_label'], basis.source_row['pdf_page'], basis.source_row) for basis in design]
        comparisons.append(('T', temperature.value, 'PL-3.7.1-3', temperature.source_rows[_piping_reference_rc3('rc3:b3112.snapshot:11256:90')]['pdf_page'], temperature.source_rows))
        comparisons.append(('E', joint_values.pop(), joint_rows[_piping_reference_rc3('rc3:b3112.snapshot:11258:64')]['table_label'], joint_rows[_piping_reference_rc3('rc3:b3112.snapshot:11259:39')]['pdf_page'], joint_rows))
        factors = [{'factor': factor, 'printed': Fraction(inputs[factor]), 'table_value': value, 'matches': value == Fraction(inputs[factor]), 'table_label': label, 'pdf_page': page, 'source': evidence} for factor, value, label, page, evidence in comparisons]
        strengths = []
        for component in ('header', 'outlet'):
            organization, specification, grade = inputs[f'{component}_material'].split()
            row, = self.pipeline_yield_strengths(organization=organization, specification=specification, grade=grade)
            printed = int(rows[f'{component}_wall']['values'][f'{component}_smys_psi'])
            strengths.append({'component': component, 'printed_psi': printed, 'table_psi': row['smys_psi'], 'matches': printed == row['smys_psi'], 'source': row})
        return {'example': example, 'factors': factors, 'strengths': strengths, 'example_inputs': rows['inputs']}

    def compare_appendix_f_design_factors(self, example):
        """Compare the printed calculation with both location-class factor options."""
        from b3112.appendix_f_examples import replay_branch_example
        printed = self.replay_branch_example(example)
        evidence = self.branch_example_factor_evidence(example)
        source = {row['step']: row['values'] for row in printed['source_steps']}
        options = {}
        factors = [row for row in evidence['factors'] if row['factor'] == 'F']
        for option, factor in zip(('A', 'B'), factors, strict=True):
            inputs = {**source['inputs'], 'F': factor['table_value']}
            steps, area = replay_branch_example(example, inputs, source['header_wall'], source['outlet_wall'], source['added_area'], stop_on_wall_deficiency=True)
            options[option] = {'factor_evidence': factor, 'steps': steps, 'area_review': area, 'wall_deficiencies': tuple((component for component in ('header', 'outlet') if steps[f'{component}_wall']['excess_wall_in'] < _piping_reference_rc3('rc3:b3112.snapshot:11292:85')))}
        return {'printed_replay': printed, 'options': options, 'factor_evidence': evidence}

    def ip_longitudinal_joint_factors(self, *, joint=None, examination=None):
        """See the public API and extraction documentation."""
        filters = {key: value for key, value in {'joint': joint, 'examination': examination}.items() if value is not None}
        return list(self._records('ip_longitudinal_joint_factors', **filters))

    def casting_quality_factors(self, *, table_label=None, specification=None):
        """Return casting factor rows with their original table evidence."""
        filters = {key: value for key, value in {'table_label': table_label, 'specification': specification.strip().upper() if specification is not None else None}.items() if value is not None}
        return list(self._records('casting_quality_factors', **filters))

    def review_basic_casting_factor(self, *, specification, **evidence):
        """Review a listed IX-2 basic factor and attach the source clause."""
        from b3112.ip228_casting_quality import review_basic_casting_factor
        if not isinstance(specification, str) or not specification.strip():
            raise ValueError('Provide an ASTM specification')
        result = review_basic_casting_factor(self.casting_quality_factors(table_label='IX-2', specification=specification), **evidence)
        result['clause_evidence'] = self.clause('IP-2.2.8')
        return result

    def casting_acceptance_standard_titles(self, *, table_label='IP-2.2.8-2', organization=None, standard=None):
        """Return positioned reference standard title lines from the general note of a casting inspection table."""
        if table_label not in ('IP-2.2.8-1', 'IP-2.2.8-2'):
            raise ValueError('Select a casting inspection table')
        fragment, = self.table(table_label)
        records = []
        in_note = False
        for row in fragment['rows']:
            token = row[0]['text']
            if token == 'GENERALNOTE:':
                in_note = True
            elif token == 'NOTES:':
                break
            elif in_note and (match := re.fullmatch(_piping_reference_rc3('rc3:b3112.snapshot:11335:52'), token)):
                records.append({'organization': match[_piping_reference_rc3('rc3:b3112.snapshot:11337:42')] or 'ASTM', 'standard': match[_piping_reference_rc3('rc3:b3112.snapshot:11337:74')], 'table_label': fragment['table_label'], 'pdf_page': fragment['pdf_page'], 'title_lines_raw': [' '.join((word['text'] for word in row[_piping_reference_rc3('rc3:b3112.snapshot:11339:78'):]))], 'source_rows': [row]})
            elif in_note and records:
                records[-1]['title_lines_raw'].append(' '.join((word['text'] for word in row)))
                records[-1]['source_rows'].append(row)
        for record in records:
            compact_title = ''.join(record['title_lines_raw'])
            for line, denominator in zip(record['title_lines_raw'], record['title_lines_raw'][1:]):
                if denominator.isascii() and denominator.isdigit() and ('⁄' in line):
                    compact_title = compact_title.replace(line + denominator, re.sub('(\\d)(\\d)\\u2044', lambda match: f'{match[1]} {match[2]}/{denominator}', line, count=1), 1)
            record['title_compact'] = compact_title
        return [record for record in records if (organization is None or record['organization'] == organization) and (standard is None or record['standard'] == standard)]

    def casting_acceptance_levels(self, *, material=None, thickness=None, unit=None):
        """Select IP-2.2.8-2 rows using the printed interval in the requested unit."""
        from fractions import Fraction
        from b3112.pl231_reinforcement import _dimension
        filters = {'material': material} if material is not None else {}
        rows = list(self._records('casting_acceptance_levels', **filters))
        if thickness is None:
            if unit is not None:
                raise ValueError('Provide thickness with its unit')
            return rows
        if unit not in ('mm', 'in'):
            raise ValueError('Specify mm or in for examined thickness')
        value = _dimension(thickness, 'examined thickness')
        matches = []
        for row in rows:
            bounds = row[f'thickness_{unit}']
            if bounds is None:
                matches.append(row)
                continue
            lower, upper = bounds
            if (lower is None or Fraction(lower) < value) and value <= Fraction(upper):
                matches.append(row)
        return matches

    def review_casting_rt_report(self, *, material=None, thickness=None, unit=None, standard=None, criteria_level=None, full_coverage=None, method_complies=None, reference_comparison_passed=None, report_record=None):
        """Check a casting RT report against the applicable B31.12 table row."""
        from b3112.ip228_casting_quality import review_casting_rt_report
        from b3112.casting_rt import RTReportInput, resolve_report
        from b3112.provenance import SourceSnapshot
        inputs = RTReportInput(standard, criteria_level, full_coverage, method_complies, reference_comparison_passed)
        material, thickness, unit, inputs = resolve_report(material=material, thickness=thickness, unit=unit, report=inputs, record=report_record)
        release = dict(edition=self.edition, document_sha256=self.sha256, catalog_sha256=self.verified_catalog_sha256, staging_sha256=self.verified_staging_sha256)
        if report_record is not None and report_record.source_release:
            if any((release.get(key) != value for key, value in report_record.source_release.items())):
                raise ValueError('RT record source release conflicts with the selected snapshot')
        if not isinstance(material, str) or not material.strip():
            raise ValueError('Provide the casting material group')
        rows = self.casting_acceptance_levels(material=material, thickness=thickness, unit=unit)
        if len(rows) != 1:
            return {'status': 'needs_evidence' if rows else 'no_match', 'note_3b_met': None, 'findings': (), 'candidates': rows, 'source_row': None, 'report_inputs': inputs, 'report_record': report_record, 'report_evaluation': 'not_evaluated_no_unique_criterion', 'unused_report_fields': tuple((name for name in _piping_reference('b3112.snapshot:11518:66') if getattr(inputs, name) is not None)), 'selection_inputs': SourceSnapshot(dict(material=material, thickness=thickness, unit=unit)), 'source_release': SourceSnapshot(release), 'film_interpretation': 'caller_declaration_not_performed', 'record_authenticity': 'not_authenticated', 'engineering_approval': 'not_evaluated'}
        row, = rows
        if report_record is not None:
            result = review_casting_rt_report(row, report_record=report_record)
        else:
            result = review_casting_rt_report(row, **{name: getattr(inputs, name) for name in _piping_reference('b3112.snapshot:11525:90')})
        result.update(selection_inputs=SourceSnapshot(dict(material=material, thickness=thickness, unit=unit)), source_release=SourceSnapshot(release), source_validation='snapshot_catalog_record')
        return result

    def review_casting_rt_inventory(self, *, casting_ids, reports):
        """Review one RT report per declared casting and summarize Note (3)(b)."""
        from b3112.casting_rt import CastingRTRecord, validate_inventory
        from collections.abc import Mapping
        validate_inventory(casting_ids, reports)
        if not isinstance(reports, Mapping):
            raise ValueError('RT reports must be keyed by casting identifier')
        for casting_id, report in reports.items():
            if not isinstance(report, Mapping):
                raise ValueError('Each RT report must be a mapping of wrapper arguments')
            record = report.get('report_record')
            if record is not None and (not isinstance(record, CastingRTRecord) or record.casting_id != casting_id):
                raise ValueError('RT report record belongs to another casting')
        return self._review_casting_inventory(casting_ids, reports, self.review_casting_rt_report, 'note_3b_met')

    def review_casting_ut_inventory(self, *, casting_ids, reports):
        """Review one UT report per declared casting and summarize Note (3)(a)."""
        from b3112.ip228_casting_quality import review_casting_ut_report
        return self._review_casting_inventory(casting_ids, reports, review_casting_ut_report, 'note_3a_met')

    def review_casting_surface_inventory(self, *, casting_ids, reports):
        """Review one surface finish record per casting under Note (1)."""
        from b3112.ip228_casting_quality import review_casting_surface_finish
        return self._review_casting_inventory(casting_ids, reports, review_casting_surface_finish, 'note_1_met')

    def review_casting_surface_exam_inventory(self, *, method, casting_ids, reports):
        """See the public API and extraction documentation."""
        from functools import partial
        from b3112.ip228_casting_quality import review_casting_surface_exam
        if method not in ('MT', 'PT'):
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:11447:29'))
        code = '2a' if method == 'MT' else '2b'
        return self._review_casting_inventory(casting_ids, reports, partial(review_casting_surface_exam, method), f'note_{code}_met')

    @staticmethod
    def _review_casting_inventory(casting_ids, reports, review_report, finding_key):
        ids = tuple(casting_ids)
        if not ids or any((not isinstance(item, str) or not item.strip() for item in ids)):
            raise ValueError('Provide a nonempty list of casting identifiers')
        if len(set(ids)) != len(ids):
            raise ValueError('Casting identifiers must be unique')
        if reports.keys() - set(ids):
            raise ValueError('Reports must belong to the declared casting inventory')
        reviews = {item: review_report(**reports[item]) for item in ids if item in reports}
        missing = [item for item in ids if item not in reviews]
        states = [review[finding_key] for review in reviews.values()]
        met = False if False in states else None if missing or None in states else True
        return {finding_key: met, 'casting_ids': ids, 'missing_report_ids': missing, 'casting_reviews': reviews}

    def casting_examination_notes(self, code=None):
        """Return Table IP-2.2.8-1 examination notes and their source lines."""
        filters = {} if code is None else {'code': code}
        return list(self._records('casting_examination_notes', **filters))

    def review_supplementary_casting_factors(self, *, every_casting_examined=None, examinations=None, rt_inventory=None, ut_inventory=None, surface_inventory=None, mt_inventory=None, pt_inventory=None):
        """Evaluate increased casting factors and attach the source clause and table notes."""
        from b3112.ip228_casting_quality import review_supplementary_casting_factors
        examinations = dict(examinations) if examinations is not None else {}
        inventory_reviews = {}
        from functools import partial
        for code, name, inventory, review_inventory in (('3b', 'rt', rt_inventory, self.review_casting_rt_inventory), ('3a', 'ut', ut_inventory, self.review_casting_ut_inventory), (_piping_reference_rc3('rc3:b3112.snapshot:11486:13'), 'surface', surface_inventory, self.review_casting_surface_inventory), ('2a', 'mt', mt_inventory, partial(self.review_casting_surface_exam_inventory, method='MT')), ('2b', 'pt', pt_inventory, partial(self.review_casting_surface_exam_inventory, method='PT'))):
            if inventory is None:
                continue
            if code in examinations:
                raise ValueError(f'Provide inventory records or a summary for examination {code}')
            review = review_inventory(**inventory)
            inventory_reviews[f'{name}_inventory_review'] = review
            examinations[code] = review[f'note_{code}_met']
        if len({frozenset(review['casting_ids']) for review in inventory_reviews.values()}) > 1:
            raise ValueError('Examination inventories must cover the same casting identifiers')
        result = review_supplementary_casting_factors(self.casting_quality_factors(table_label='IP-2.2.8-1'), every_casting_examined=every_casting_examined, examinations=examinations)
        result['clause_evidence'] = self.clause('IP-2.2.8')
        result['examination_notes'] = self.casting_examination_notes()
        result['rule_evidence'] = self._linked_rule_evidence('review_supplementary_casting_factors', 'review_supplementary_casting_factors', {'limits': result, 'casting_factor_limits': result, 'source_lines': {'IX-4': [], 'IP-2.2.8': []}}, {})
        return {**result, **inventory_reviews}

    def review_casting_quality_factor(self, *, specification, every_casting_examined=None, examinations=None, rt_inventory=None, ut_inventory=None, surface_inventory=None, mt_inventory=None, pt_inventory=None, **basic_evidence):
        """See the public API and extraction documentation."""
        basic = self.review_basic_casting_factor(specification=specification, **basic_evidence)
        result = {'status': basic['status'], 'factor': basic['factor'], 'basis': None, 'basic_review': basic, 'supplementary_review': None, 'pending_higher_factors': []}
        if basic['status'] != 'met':
            return result
        row, = basic['candidates']
        result['basis'] = 'IX-2'
        if '3' not in row['note_labels']:
            return result
        supplementary = self.review_supplementary_casting_factors(every_casting_examined=every_casting_examined, examinations=examinations, rt_inventory=rt_inventory, ut_inventory=ut_inventory, surface_inventory=surface_inventory, mt_inventory=mt_inventory, pt_inventory=pt_inventory)
        result['supplementary_review'] = supplementary
        value = supplementary['factor']
        if value is not None and value > result['factor']:
            result.update(factor=value, basis='IP-2.2.8-1')
        result['pending_higher_factors'] = [factor for factor in supplementary['pending_higher_factors'] if factor > result['factor']]
        return result

    def ip_basic_joint_factor_notes(self, *, label=None):
        """See the public API and extraction documentation."""
        filters = {} if label is None else {'label': str(label)}
        return list(self._records('ix_basic_joint_notes', **filters))

    def ip_basic_joint_factors(self, *, organization=None, specification=None, material_family=None):
        """Return IX-3A factor rows, including inherited specification and footnote evidence."""
        filters = {key: value for key, value in {'organization': organization.upper() if organization is not None else None, 'specification': specification.upper() if specification is not None else None, 'material_family': material_family}.items() if value is not None}
        return list(self._records('ix_basic_joint_factors', **filters))

    def review_ip_basic_joint_factor(self, *, organization, specification, description, material_family=None, designation=None, evidence=None, full_interval_records=None):
        """See the public API and extraction documentation."""
        from b3112.ip229_basic_quality import review_basic_factor
        rows = self.ip_basic_joint_factors(organization=organization, specification=specification, material_family=material_family)
        result = review_basic_factor(rows, description=description, designation=designation, evidence=evidence, full_interval_records=full_interval_records)
        candidates = result['candidates']
        if len(candidates) == 1 and '5' in candidates[0]['note_labels']:
            stress_note, = (note for note in self.stress_notes('IX-1A') if note['group'] == 'numbered' and note['label'] == '20')
            result['related_stress_table_note'] = stress_note
        if len(candidates) == 1 and _piping_reference('b3112.snapshot:11682:36').intersection(candidates[0]['note_labels']):
            proof = self._linked_rule_evidence('review_ip_basic_joint_factor', 'review_basic_factor', {'findings': result['findings'], 'source_lines': {'IX-4': []}}, {})
            radiography_ids = {'7ac16f4c706d831cf34185b4', 'dbea1f96d53a6a14d919ca43'}
            result['radiography_rule_evidence'] = [item for item in proof if item['requirement']['id'] in radiography_ids]
            if '5' in candidates[0]['note_labels']:
                result['full_penetration_rule_evidence'] = [item for item in proof if item['requirement']['id'] not in radiography_ids]
        return result

    def review_ip_external_pressure(self, design, *, engine=None, ix1a_lookup=None, pressure_unit=None):
        """Return the IP-3.2.2 external-pressure review and source provisions."""
        from b3112.ip32_external_pressure import review_external_pressure
        design, stress_review = self._ip_external_pressure_ix1a(design, ix1a_lookup, pressure_unit)
        review = review_external_pressure(design, engine)
        lines = self._ip_external_pressure_source()
        return {'review': review, 'source_lines': lines, 'rule_evidence': self._ip_external_pressure_evidence(review, lines), **({'ix1a_stress_review': stress_review} if stress_review is not None else {})}

    def _ip_external_pressure_ix1a(self, design, ix1a_lookup, pressure_unit):
        from dataclasses import replace
        from fractions import Fraction
        from b3112.ip32_external_pressure import review_external_pressure
        stress_review = None
        if ix1a_lookup is not None:
            if pressure_unit != 'psi' or design.ix1a_allowable_stress is not None:
                raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:11603:33'))
            preliminary = review_external_pressure(design)
            if 'ix1a_allowable_stress' in preliminary.missing:
                temperature = Fraction(design.design_temperature)
                if design.temperature_unit == 'C':
                    temperature = temperature * Fraction(_piping_reference_rc3('rc3:b3112.snapshot:11608:57'), _piping_reference_rc3('rc3:b3112.snapshot:11608:60')) + 32
                stress_review = self.review_ip_allowable_stress(temperature_f=temperature, **ix1a_lookup)
                design = replace(design, ix1a_allowable_stress=stress_review['allowable_stress_psi'])
        return (design, stress_review)

    def _ip_external_pressure_evidence(self, review, lines):
        uses_stress_override = bool(review.missing) or (review.request is not None and review.request.pa2_stress_override is not None)
        return self._linked_rule_evidence('review_ip_external_pressure', 'review_external_pressure', {'review': review, 'source_lines': {review.clause: lines}}, {'uses_stress_override': uses_stress_override}, include_review_values=True)

    def _ip_external_pressure_source(self):
        lines = self.clause('IP-3.2.2')['lines']
        continuation = next((i for i, line in enumerate(lines) if line['search_text'].startswith('Division 1, UG-28 ')))
        return [*(line for line in lines[:continuation] if line['pdf_page'] == _piping_reference_rc3('rc3:b3112.snapshot:11628:75')), *lines[continuation:]]

    def review_ip_pipe_bend(self, design, *, performance_table=None, performance_inputs=None, pressure_unit=None, **inputs):
        """See the public API and extraction documentation."""
        from b3112.ip33_pipe_bend import calculate_pipe_bend, _validate_pipe_bend_inputs
        equations = self.equations(clause_id='IP-3.3.1', include_regions=True)
        performance = None
        if (performance_table is None) != (performance_inputs is None):
            raise ValueError('Provide the performance table and its evidence together')
        _validate_pipe_bend_inputs(design, **inputs, pending_fields=('material_factor',) if performance_table is not None else ())
        if performance_table is not None:
            from dataclasses import replace
            from decimal import Context, Decimal, localcontext
            if pressure_unit != 'psig':
                raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:11651:33'))
            performance = self.review_material_performance(performance_table, part='IP', design_temperature=design.temperature, design_pressure_psig=design.internal_gauge_pressure, **performance_inputs)
            basis = performance['basis']
            if basis is None:
                return {'review': None, 'performance_review': performance, 'status': performance['status'], 'source_lines': self.clause('IP-3.3.1')['lines'], 'rule_evidence': [], 'source_equation_candidates': equations}
            from b3112.exact import decimal_exact
            design = replace(design, material_factor=decimal_exact(basis.value))
        review = calculate_pipe_bend(design, **inputs)
        lines = self.clause(review.clause)['lines']
        evidence = self._linked_rule_evidence('review_ip_pipe_bend', calculate_pipe_bend.__name__, {'review': review, 'source_lines': {review.clause: lines}}, {}, include_review_values=True)
        return {'review': review, 'source_lines': lines, 'rule_evidence': evidence, 'source_equation_candidates': equations, **({'performance_review': performance} if performance is not None else {})}

    def review_ip_manufactured_elbow(self, evidence):
        """Return the IP-3.3.2 manufactured elbow route and source text."""
        from b3112.ip33_elbow import review_manufactured_elbow
        review = review_manufactured_elbow(evidence)
        lines = self.clause(review.clause)['lines']
        proof_lines = {review.clause: lines}
        if evidence.b16_9_buttweld_trim:
            proof_lines['GR-3.4.3'] = self.clause('GR-3.4.3')['lines']
        proof = self._linked_rule_evidence('review_ip_manufactured_elbow', review_manufactured_elbow.__name__, {'review': review, 'source_lines': proof_lines}, {}, include_review_values=True)
        return {'review': review, 'source_lines': lines, 'rule_evidence': proof}

    def review_ip_miter_bend(self, design):
        """Return IP-3.3.3 miter bend pressure and geometry checks with source text."""
        from b3112.ip33_miter import review_miter
        review = review_miter(design)
        lines = self.clause(review.clause)['lines']
        pressure_rule = None
        if design.offset_degrees > 3:
            pressure_rule = 'multiple' if design.joint_count > 1 else 'single_4a' if design.offset_degrees <= 45 else 'single_4c'
        proof = self._linked_rule_evidence('review_ip_miter_bend', review_miter.__name__, {'review': review, 'source_lines': {review.clause: lines}}, {'pressure_rule': pressure_rule, 'has_geometry': review.minimum_radius is not None}, include_review_values=True)
        unnumbered_regions = self.math_regions(99, clause_id=review.clause, exclude_numbered=True) if review.minimum_radius is not None else []
        extent_regions = [region for region in unnumbered_regions if region['id'] == 'math:99:0:334']
        coefficient_top, coefficient_bottom = _piping_reference('b3112.snapshot:11821:46') if design.length_unit == 'mm' else _piping_reference('b3112.snapshot:11821:92')
        return {'review': review, 'source_lines': lines, 'rule_evidence': proof, 'source_equation_candidates': self.equations(clause_id=review.clause, include_regions=True), 'source_thickness_extent_regions': extent_regions, 'source_radius_coefficient_regions': [region for region in unnumbered_regions if region['column'] == _piping_reference_rc3('rc3:b3112.snapshot:11717:39') and coefficient_top <= region['bbox'][_piping_reference_rc3('rc3:b3112.snapshot:11717:79')] < coefficient_bottom]}

    def review_ip_curved_external_pressure(self, design, *, engine=None, ix1a_lookup=None, pressure_unit=None):
        """Return the IP-3.3.4 external-pressure review with both source clauses."""
        from b3112.ip33_elbow import review_curved_external_pressure
        design, stress_review = self._ip_external_pressure_ix1a(design, ix1a_lookup, pressure_unit)
        review = review_curved_external_pressure(design, engine)
        curve_lines = self.clause(review.clause)['lines']
        procedure_lines = self._ip_external_pressure_source()
        evidence = self._linked_rule_evidence('review_ip_curved_external_pressure', review_curved_external_pressure.__name__, {'review': review, 'source_lines': {review.clause: curve_lines}}, {}, include_review_values=True)
        return {'review': review, 'source_lines': {review.clause: curve_lines, review.calculation.clause: procedure_lines}, 'rule_evidence': [*evidence, *self._ip_external_pressure_evidence(review.calculation, procedure_lines)], **({'ix1a_stress_review': stress_review} if stress_review is not None else {})}

    def calculate_ip_straight_pipe_allowances(self, **inputs):
        """Return the IP-3.2(b) allowance c and its positioned nomenclature."""
        from b3112.ip32_straight_pipe import calculate_straight_pipe_allowances
        allowance = calculate_straight_pipe_allowances(**inputs)
        lines = self.clause('IP-3.2')['lines']
        start = next((i for i, line in enumerate(lines) if line['search_text'].startswith(_piping_reference_rc3('rc3:b3112.snapshot:11747:89'))))
        end = next((i for i in range(start + 1, len(lines)) if lines[i]['search_text'].startswith(_piping_reference_rc3('rc3:b3112.snapshot:11748:97'))))
        source = lines[start:end]
        result = {'allowance': allowance, 'unit': inputs['unit'], 'source_lines': source}
        result['rule_evidence'] = self._linked_rule_evidence('calculate_ip_straight_pipe_allowances', calculate_straight_pipe_allowances.__name__, {**result, 'source_lines': {'IP-3.2': source}}, inputs)
        return result

    def review_ip_straight_pipe(self, *, pipe_inputs, quality_basis, quality_inputs, performance_table=None, performance_inputs=None, pressure_unit=None, stress_inputs=None, allowance_inputs=None, equation='3a', maximum_inside_diameter=None):
        """Evaluate a printed IP-3.2.1 equation. Allowances use the pipe dimension unit."""
        from decimal import Context, localcontext
        from fractions import Fraction
        from b3112.ip32_straight_pipe import StraightPipeInput, calculate_straight_pipe, _calculate_straight_pipe, _allowance_decimal, _structured_allowance_components
        if equation not in ('3a', '3b'):
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:11768:29'))
        reviews = {'casting': self.review_casting_quality_factor, 'basic_weld_joint': self.review_ip_basic_joint_factor, 'increased_weld_joint': self.review_ip_longitudinal_joint_increase}
        if quality_basis not in reviews:
            raise ValueError('Select a casting or longitudinal weld quality basis')
        if 'quality_factor' in pipe_inputs:
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:11778:29'))
        if (performance_table is None) != (performance_inputs is None):
            raise ValueError('Provide the performance table and its evidence together')
        if performance_table is not None and 'material_factor' in pipe_inputs:
            raise ValueError('Provide a material factor or an IX-5 table review')
        if performance_table is not None and pressure_unit != 'psig':
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:11784:29'))
        if stress_inputs is not None and (pressure_unit != 'psig' or 'allowable_stress' in pipe_inputs):
            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:11786:29'))
        allowance_review = None
        allowance_components = None
        if allowance_inputs is not None:
            direct_fields = {'mechanical_allowance', 'corrosion_allowance', 'erosion_allowance'}
            if direct_fields.intersection(pipe_inputs):
                raise ValueError('Provide structured allowances or the three direct allowances')
            allowance_review = self.calculate_ip_straight_pipe_allowances(**allowance_inputs)
            allowance_components = _structured_allowance_components(allowance_inputs)
            names = ('mechanical_allowance', 'corrosion_allowance', 'erosion_allowance')
            pipe_inputs = {**pipe_inputs, **{name: _allowance_decimal(value) for name, value in zip(names, allowance_components)}}
        review = reviews[quality_basis](**quality_inputs)
        factor = review['factor']
        result = {'quality_basis': quality_basis, 'quality_review': review, 'calculation': None, 'source_equation_candidates': self.equations(_piping_reference_rc3('rc3:b3112.snapshot:11804:31'), clause_id='IP-3.2', include_regions=True) + self.equations(equation, clause_id='IP-3.2.1', include_regions=True)}
        if allowance_review is not None:
            result['allowance_review'] = allowance_review
        if stress_inputs is not None:
            from b3112.pl25_thermal import _exact
            temperature = _exact(pipe_inputs['temperature'])
            unit = pipe_inputs['temperature_unit']
            if unit not in ('F', 'C'):
                raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:11816:33'))
            if unit == 'C':
                temperature = temperature * Fraction(_piping_reference_rc3('rc3:b3112.snapshot:11818:53'), _piping_reference_rc3('rc3:b3112.snapshot:11818:56')) + 32
            stress_review = self.review_ip_allowable_stress(temperature_f=temperature, **stress_inputs)
            result['stress_review'] = stress_review
            pipe_inputs = {**pipe_inputs, 'allowable_stress': stress_review['allowable_stress_psi']}
        if performance_table is not None:
            performance = self.review_material_performance(performance_table, part='IP', design_temperature=pipe_inputs['temperature'], design_pressure_psig=pipe_inputs['internal_gauge_pressure'], **performance_inputs)
            result['performance_review'] = performance
            basis = performance['basis']
            if basis is not None:
                from b3112.exact import decimal_exact
                material_factor = decimal_exact(basis.value)
                pipe_inputs = {**pipe_inputs, 'material_factor': material_factor}
        pending_fields = []
        if factor is None:
            pending_fields.append('quality_factor')
        if performance_table is not None and basis is None:
            pending_fields.append('material_factor')
        if stress_inputs is not None and stress_review['allowable_stress_psi'] is None:
            pending_fields.append('allowable_stress')
        if pending_fields:
            from b3112.ip32_straight_pipe import _validate_straight_pipe_input
            with localcontext(Context(prec=34)):
                validation_values = {**pipe_inputs, 'quality_factor': None if factor is None else Decimal(factor.numerator) / Decimal(factor.denominator)}
            for name in pending_fields:
                validation_values[name] = None
            _validate_straight_pipe_input(StraightPipeInput(**validation_values), pending_fields=pending_fields)
        if factor is None:
            return {**result, 'status': review['status']}
        if performance_table is not None and basis is None:
            return {**result, 'status': performance['status']}
        if stress_inputs is not None and stress_review['allowable_stress_psi'] is None:
            return {**result, 'status': stress_review['status']}
        with localcontext(Context(prec=34)):
            quality_factor = Decimal(factor.numerator) / Decimal(factor.denominator)
        request = StraightPipeInput(**pipe_inputs, quality_factor=quality_factor)
        calculation = calculate_straight_pipe(request, equation=equation) if allowance_components is None else _calculate_straight_pipe(request, equation=equation, allowance_components=allowance_components)
        source_lines = {clause: self.clause(clause)['lines'] for clause in ('IP-3.2.1', 'IP-3.2')}
        linked = self._linked_rule_evidence('review_ip_straight_pipe', calculate_straight_pipe.__name__, {'review': calculation, 'source_lines': source_lines}, {'equation': equation}, include_review_values=True)
        if maximum_inside_diameter is not None and 'design_wall_at_least_diameter_over_6' in calculation.special_considerations:
            from b3112.ip32_coefficient import _thick_wall_y
            exact_allowance = sum(allowance_components) if allowance_components is not None else sum((Fraction(getattr(request, name)) for name in ('mechanical_allowance', 'corrosion_allowance', 'erosion_allowance')))
            value = _thick_wall_y(inside_diameter=maximum_inside_diameter, outside_diameter=pipe_inputs['outside_diameter'], allowance=exact_allowance)
            result['thick_wall_coefficient_review'] = self._ip_thick_wall_y_result(value)
        return {**result, 'status': calculation.status, 'calculation': calculation, 'rule_evidence': linked, 'source_thick_wall_coefficient_lines': self._ip_thick_wall_coefficient_lines(source_lines['IP-3.2'])}

    def lookup_ip_coefficient_y(self, family, temperature, unit):
        """Return the IP-3.2-1 coefficient and its tabulated source points."""
        from b3112.ip32_coefficient import lookup_y
        return lookup_y(family, temperature, unit)

    def calculate_ip_thick_wall_y(self, *, inside_diameter, outside_diameter, allowance):
        """Return the IP-3.2 thick-wall Y coefficient and the definition's source."""
        from b3112.ip32_coefficient import calculate_thick_wall_y
        value = calculate_thick_wall_y(inside_diameter=inside_diameter, outside_diameter=outside_diameter, allowance=allowance)
        return self._ip_thick_wall_y_result(value)

    def _ip_thick_wall_y_result(self, value):
        lines = self.clause('IP-3.2')['lines']
        return {'coefficient': value, 'source_lines': self._ip_thick_wall_coefficient_lines(lines), 'source_inside_diameter_lines': [line for line in lines if line['pdf_page'] == _piping_reference_rc3('rc3:b3112.snapshot:11905:39') and line['bbox'][_piping_reference_rc3('rc3:b3112.snapshot:11905:59')] < _piping_reference_rc3('rc3:b3112.snapshot:11905:64') and (_piping_reference_rc3('rc3:b3112.snapshot:11905:72') <= line['bbox'][_piping_reference_rc3('rc3:b3112.snapshot:11905:92')] < _piping_reference_rc3('rc3:b3112.snapshot:11905:97'))]}

    @staticmethod
    def _ip_thick_wall_coefficient_lines(lines):
        return [line for line in lines if line['pdf_page'] == _piping_reference_rc3('rc3:b3112.snapshot:11912:39') and line['bbox'][0] > 300 and (486 <= line['bbox'][1] < 499)]

    def review_ip_longitudinal_joint_increase(self, *, joint, examination, evidence=None, spot_interval_records=None, full_interval_records=None):
        """See the public API and extraction documentation."""
        from fractions import Fraction
        from b3112.ip229_joint_quality import RadiographyEvidence, review_increased_factor, summarize_full_radiography, summarize_spot_radiography, validate_joint_selectors, validate_joint_row
        validate_joint_selectors(joint, examination)
        evidence = RadiographyEvidence() if evidence is None else evidence
        result = {}
        if spot_interval_records is not None:
            if examination != 'spot_radiography':
                raise ValueError('Spot interval records apply to spot radiography')
            evidence, coverage = summarize_spot_radiography(evidence, **spot_interval_records)
            result['interval_coverage'] = coverage
        if full_interval_records is not None:
            if examination != 'full_radiography':
                raise ValueError('Full interval records apply to full radiography')
            evidence, intervals = summarize_full_radiography(evidence, **full_interval_records)
            result['interval_gaps'] = intervals
        findings = review_increased_factor(examination, evidence)
        rows = self.ip_longitudinal_joint_factors(joint=joint, examination=examination)
        if len(rows) != 1:
            raise KeyError((joint, examination))
        row, = rows
        validate_joint_row(row, joint, examination)
        statuses = {finding.status for finding in findings}
        status = 'not_met' if 'not_met' in statuses else 'needs_evidence' if 'needs_evidence' in statuses else 'met'
        return {**result, 'status': status, 'factor': Fraction(row['factor']) if status == 'met' else None, 'findings': findings, 'source_row': row, 'increased_factor_requirement': self.requirements(clause_id='IP-2.2.9', candidate_id='30e949cf71597933aed1628d', include_citations=True)}

    def gr_definition_references(self, topic=None):
        """Return GR-1.5 introductory references and matching Appendix II entries."""
        references = {'welding_and_brazing': _piping_reference('b3112.snapshot:12066:35'), 'nondestructive_examination': _piping_reference('b3112.snapshot:12067:42'), 'materials': ('(c)', tuple((('ASME BPVC', f'SectionII,Part{part}') for part in 'ABD'))), 'welding_materials': _piping_reference('b3112.snapshot:12069:33')}
        if topic is not None and topic not in references:
            raise ValueError('Unknown GR-1.5 definition reference topic')
        source = {}
        for line in self.clause('GR-1.5')['lines']:
            content = line['search_text']
            if content.startswith(_piping_reference_rc3('rc3:b3112.snapshot:11963:34')):
                break
            if content.startswith(('(a)', '(b)', '(c)', '(d)')):
                paragraph = content[:3]
                source[paragraph] = []
            if source:
                source[paragraph].append(line)
        catalog = {(row['organization'], row['raw_token']): row for organization in ('ASME BPVC', 'AWS') for row in self.standards(organization)}
        return [{'topic': name, 'clause_id': 'GR-1.5' + paragraph, 'source_lines': source[paragraph], 'standards': [catalog[key] for key in keys]} for name, (paragraph, keys) in references.items() if topic is None or topic == name]

    def definitions(self, term=None, *, clause_id=None, include_external_references=False, include_internal_references=False):
        """Return glossary entries with optional source-anchored reference occurrences."""
        filters = {'clause_id': clause_id} if clause_id is not None else {}
        if term is not None:
            filters['term_key'] = ' '.join(term.casefold().split())
        entries = list(self._records('definitions', **filters))
        if not (include_external_references or include_internal_references):
            return entries
        citations_by_page = {}
        internal_by_page = {}
        for entry in entries:
            words_by_page = {}
            lines_by_page = {}
            for line in entry['source_lines']:
                page = line['pdf_page']
                ordinals = tuple(line['word_ordinals'])
                words_by_page.setdefault(page, set()).update(ordinals)
                lines_by_page.setdefault(page, set()).add(ordinals)
            if include_internal_references:
                occurrences = {}
                for page, words in words_by_page.items():
                    source = (page, entry['clause_id'])
                    if source not in internal_by_page:
                        internal_by_page[source] = self.references(pdf_page=page, clause_id=entry['clause_id'])
                    for reference in internal_by_page[source]:
                        word = reference.get('source_word')
                        if not word or word['ordinal'] not in words or reference.get('external_document') or (reference['status'] not in {'label_match', 'table_family_match', 'ambiguous'}):
                            continue
                        key = (page, word['ordinal'], word['offset'], reference['native_label'])
                        existing = occurrences.get(key)
                        if existing is None or (existing['inferred_target_kind'] is None and reference['inferred_target_kind'] is not None):
                            occurrences[key] = reference
                entry['internal_references'] = list(occurrences.values())
            if not include_external_references:
                continue
            references = []
            for page, words in words_by_page.items():
                if page not in citations_by_page:
                    citations_by_page[page] = self.external_standard_links(pdf_page=page)
                for citation in citations_by_page[page]:
                    word = citation.get('source_word')
                    evidence = citation.get('clause_evidence')
                    if word:
                        matches = word['ordinal'] in words
                    else:
                        matches = evidence is not None and evidence['pdf_page'] == page and (citation['clause_id'] == entry['clause_id']) and (tuple(evidence['word_ordinals']) in lines_by_page[page])
                    if matches:
                        references.append(citation)
            entry['external_references'] = references
        return entries

    def standards(self, organization=None):
        """Return Appendix II catalog rows and their printed edition candidates."""
        filters = {'organization': organization} if organization is not None else {}
        return list(self._records('appendix_ii_standards', **filters))

    def external_standard_links(self, pdf_page=None, *, status=None, organization=None, designation_key=None, clause_id=None):
        """Return source occurrences, optionally filtered by page or citation fields."""
        filters = {key: value for key, value in {'pdf_page': pdf_page, 'status': status, 'organization': organization, 'designation_key': designation_key, 'clause_id': clause_id}.items() if value is not None}
        return list(self._records('external_standard_links', **filters))

    def unresolved_external_standard_inventory(self, *, organization=None):
        """Group unresolved citations by organization and designation with source evidence."""
        inventory = {}
        for citation in self.external_standard_links(status='unresolved', organization=organization):
            key = (citation['organization'], citation['designation_key'])
            inventory.setdefault(key, []).append(citation)
        return [{'organization': org, 'designation_key': designation, 'occurrence_count': len(citations), 'pdf_pages': sorted({item['pdf_page'] for item in citations}), 'occurrences': citations} for (org, designation), citations in sorted(inventory.items())]

    def standard_editions(self, organization, designation):
        """Return matching Appendix II rows with their printed edition evidence.

        Normalize case and spacing while preserving designation punctuation.
        Several rows may match when the appendix lists multiple issues.
        """
        for value in (organization, designation):
            if not isinstance(value, str) or not value.strip():
                raise ValueError('Provide an organization and a designation')
        organization = ' '.join(organization.upper().split())
        designation = re.sub('\\s+', '', designation).upper()
        return [row for row in self.standards(organization) if re.sub('\\s+', '', row['designation_candidate']).upper() == designation]

    def appendix_ii_edition_basis(self, organization, designation, *, specified_on=None, edition_history=None, history_complete=False):
        """Resolve Appendix II's edition basis using documented project evidence.

        For an ASME designation, each history entry supplies an edition,
        published_on and effective_from date, and optional exclusive effective_until.
        History completeness must be attested before a dated selection is made.
        """
        if specified_on is not None and type(specified_on) is not date:
            raise ValueError('specified_on must be a date')
        if type(history_complete) is not bool:
            raise ValueError('history_complete must be bool')
        rows = self.standard_editions(organization, designation)
        options = []
        for row in rows:
            policy = row['edition_policy']
            status = _piping_reference('b3112.snapshot:12213:21').get(policy, 'needs_source_review')
            options.append({'status': status, 'catalog_row': row})
        status = 'multiple_catalog_entries' if len(options) > 1 else options[0]['status'] if options else 'not_listed'
        selection = None
        if status == 'requires_project_specification_date_and_edition_history' and specified_on is not None and (edition_history is not None) and history_complete:
            candidates = []
            for issue in edition_history:
                edition = issue['edition']
                published = issue['published_on']
                starts = issue['effective_from']
                ends = issue.get('effective_until')
                if not isinstance(edition, str) or not edition.strip():
                    raise ValueError('Edition must be a nonempty string')
                if type(published) is not date or type(starts) is not date or (ends is not None and (type(ends) is not date or ends <= starts)):
                    raise ValueError('Each edition requires valid publication and effective dates')
                if published <= specified_on and starts <= specified_on and (ends is None or specified_on < ends):
                    candidates.append(issue)
            latest = max((issue['published_on'] for issue in candidates), default=None)
            matching = [issue for issue in candidates if issue['published_on'] == latest]
            if not matching:
                status = 'no_effective_edition_in_supplied_history'
            elif len({issue['edition'] for issue in matching}) > 1:
                status = 'ambiguous_effective_edition'
            else:
                selection = dict(matching[0])
                status = 'effective_edition_selected'
        lines = self.supplement('II')['lines']
        result = {'status': status, 'options': options, 'source_lines': [line for line in lines if line['pdf_page'] == _piping_reference_rc3('rc3:b3112.snapshot:12133:81')][:_piping_reference_rc3('rc3:b3112.snapshot:12133:87')], 'organization_list_note': self._appendix_ii_organization_note(lines)}
        if selection is not None:
            result['selected_edition'] = selection
        return result

    def _appendix_ii_organization_note(self, lines):
        """Return the directory note and ANSI contact lines in source order."""
        candidate = next(iter(self.requirements(section='II', candidate_id='f46007b433fd4fcec0b17c3d')), None)
        start = next((i for i, line in enumerate(lines) if line['search_text'].startswith(_piping_reference('b3112.snapshot:12263:56'))), None)
        if candidate is None or start is None:
            return None
        note_lines = []
        for line in lines[start:]:
            if line['pdf_page'] != lines[start]['pdf_page'] or line['search_text'].startswith('SAE '):
                break
            note_lines.append(line)
        return {**candidate, 'raw_text': ' '.join((line['search_text'] for line in note_lines)), 'source_lines': note_lines}

    def _case186_bound_result(self, wrapper, result, clauses, *, pages=(), source_key=None, page_key='source_pages', text_range=None, rule_inputs=None):
        from b3112.source_binding import SourceBinding
        binding = SourceBinding(self, wrapper)
        binding.calculated(result)
        sources = {}
        for clause in clauses:
            row = binding.unique(lambda: self.case186_paragraphs(clause), dataset='case186_paragraphs', scope=clause)
            if row.get('clause_id') != clause:
                binding.fail('SOURCE_SCOPE_MISMATCH', 'Paragraph identity differs from the requested source', stage='source_validation', dataset='case186_paragraphs', scope=clause)
            sources[clause] = binding.lines(row.get('lines'), dataset='case186_paragraphs', scope=clause)
        result['source_lines'] = next(iter(sources.values())) if len(clauses) == 1 else sources
        binding.calculated(result)
        if pages:
            selected = [binding.read(lambda: self.page(page), stage='source_lookup', dataset='pages', scope=str(page)) for page in pages]
            result[page_key] = selected[0] if page_key == 'source_page' else selected
        if text_range is not None:
            page, start_marker, end_marker = text_range
            stream = binding.read(lambda: self.page(page)['text_stream'], stage='source_lookup', dataset='pages', scope=str(page))
            if not isinstance(stream, str) or stream.count(start_marker) != 1 or (end_marker is not None and stream.count(end_marker) != 1):
                binding.fail('SOURCE_MARKER_CARDINALITY_ERROR', 'Expected one occurrence of each source text marker', stage='source_text_binding', dataset='pages', scope=','.join(clauses))
            start = stream.index(start_marker)
            if end_marker is not None and stream.index(end_marker) <= start:
                binding.fail('SOURCE_MARKER_ORDER_ERROR', 'Source markers are out of order', stage='source_text_binding', dataset='pages', scope=','.join(clauses))
            result['source_text'] = stream[start:stream.index(end_marker) if end_marker is not None else None].strip()
            if wrapper != 'review_case186_ut_data_records':
                result['pdf_page'] = page
        binding.calculated(result)
        proof_sources = {source_key: sources} if source_key else sources
        result['rule_evidence'] = binding.rule_evidence(lambda: self._linked_rule_evidence(wrapper, wrapper, {**result, 'source_lines': proof_sources}, {} if rule_inputs is None else rule_inputs), scope=source_key or ','.join(clauses))
        result['requirement_binding_status'] = 'candidate_links_only'
        result['source_refs'] = tuple(binding.refs)
        return result

    def review_case186_ut_data_records(self, *, ip1012_inputs=None, **inputs):
        """Review Case 186(j) and optionally run the underlying IP-10.12 checks."""
        from b3112.case186_acceptance import review_ut_data_records
        from b3112.ip1012_records import review_test_record
        record_review = None
        if ip1012_inputs is not None:
            if 'ip1012_requirements_met' in inputs:
                raise ValueError('Provide IP-10.12 inputs or a record compliance summary')
            record_review = review_test_record(**ip1012_inputs)
            statuses = {finding.status for finding in record_review.findings}
            inputs['ip1012_requirements_met'] = False if 'not_met' in statuses else True if statuses == {'met'} else None
        result = review_ut_data_records(**inputs)
        clause = 'Case 186 (j)'
        return self._case186_bound_result('review_case186_ut_data_records', {**result, 'ip1012_review': record_review}, (clause,), text_range=(_piping_reference_rc3('rc3:b3112.snapshot:12208:75'), _piping_reference_rc3('rc3:b3112.snapshot:12208:79'), None), rule_inputs=inputs)

    def review_case186_ut_procedure_qualification(self, *, block_flaws=None, responses_by_flaw=None, target_weld_thickness=None, unit=None, **inputs):
        """Review Case 186(c) qualification block and procedure demonstration."""
        from b3112.case186_acceptance import review_ut_procedure_qualification
        from b3112.pl231_reinforcement import _dimension
        if (target_weld_thickness is None) != (unit is None):
            raise ValueError('Provide the target weld thickness with its unit')
        target = None
        if target_weld_thickness is not None:
            if unit not in ('mm', 'in'):
                raise ValueError('Select mm or in')
            target = (_dimension(target_weld_thickness, 'target weld thickness'), unit)
        size_reviews = None
        missing_response_ids = []
        if responses_by_flaw is not None and (block_flaws is None or 'responses' in inputs):
            raise ValueError('Provide block flaws and use either keyed or unkeyed responses')
        if block_flaws is not None:
            if {'flaw_positions', 'flaw_sizes_met'} & inputs.keys():
                raise ValueError('Provide block flaw records or position and size summaries')
            size_reviews = []
            for flaw in block_flaws:
                position = flaw['position']
                if position not in ('od_surface', 'id_surface', 'subsurface'):
                    raise ValueError('Unknown qualification flaw position')
                dimensions = dict(flaw['dimensions'])
                if target is not None:
                    if 'weld_thickness_inputs' in dimensions:
                        if 'weld_thickness' in dimensions:
                            raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:12240:45'))
                        dimensions['weld_thickness'] = self.case186_weld_thickness(**dimensions.pop('weld_thickness_inputs'))['weld_thickness']
                    recorded = (_dimension(dimensions.get('weld_thickness', target[_piping_reference_rc3('rc3:b3112.snapshot:12244:83')]), 'block flaw target thickness'), dimensions.get('unit', target[_piping_reference_rc3('rc3:b3112.snapshot:12245:62')]))
                    if recorded != target:
                        raise ValueError('Block flaw thickness and unit must match the examination target')
                    dimensions.update(weld_thickness=target[0], unit=target[1])
                review = self.review_case186_single_indication(**dimensions)
                expected = 'subsurface' if position == 'subsurface' else 'surface'
                if review['flaw_type'] != expected or review['figure_panel'] == 'b':
                    raise ValueError('Block flaw position conflicts with its measured geometry')
                status = review.get('table_status', review['status'])
                size_met = False if review['status'] == 'subsurface_length_limit_exceeded' else {'table_limits_met': True, 'table_limits_exceeded': False}.get(status)
                item = {'position': position, 'size_met': size_met, 'review': review}
                if 'id' in flaw:
                    item['id'] = flaw['id']
                size_reviews.append(item)
            states = [item['size_met'] for item in size_reviews]
            inputs['flaw_positions'] = [item['position'] for item in size_reviews]
            inputs['flaw_sizes_met'] = False if False in states else None if not states or None in states else True
            if responses_by_flaw is not None:
                ids = [item.get('id') for item in size_reviews]
                if any((not isinstance(value, str) or not value.strip() for value in ids)) or len(set(ids)) != len(ids):
                    raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:12266:37'))
                if responses_by_flaw.keys() - set(ids):
                    raise ValueError('Demonstration response refers to an undeclared block flaw')
                missing_response_ids = [value for value in ids if responses_by_flaw.get(value) is None]
                inputs['responses'] = [responses_by_flaw[value] for value in ids if value not in missing_response_ids]
                if missing_response_ids and inputs.get('demonstration_complete') is True:
                    inputs['demonstration_complete'] = None
        result = review_ut_procedure_qualification(**inputs)
        if size_reviews is not None:
            result['block_flaw_size_reviews'] = size_reviews
        if responses_by_flaw is not None:
            result['missing_response_ids'] = missing_response_ids
        if target is not None:
            result.update(target_weld_thickness=target[0], unit=target[1])
        return self._case186_bound_result('review_case186_ut_procedure_qualification', result, ('Case 186 (c)',), pages=(_piping_reference_rc3('rc3:b3112.snapshot:12281:37'),), page_key='source_page', rule_inputs=inputs)

    def review_case186_ut_scan_plan(self, **inputs):
        """Review Case 186(b) and return the source excerpt."""
        from b3112.case186_acceptance import review_ut_scan_plan
        result = review_ut_scan_plan(**inputs)
        clause = 'Case 186 (b)'
        return self._case186_bound_result('review_case186_ut_scan_plan', result, (clause,), text_range=(_piping_reference_rc3('rc3:b3112.snapshot:12290:24'), _piping_reference_rc3('rc3:b3112.snapshot:12290:28'), _piping_reference_rc3('rc3:b3112.snapshot:12290:59')), rule_inputs=inputs)

    def review_case186_ut_acquisition(self, **inputs):
        """Review acquisition and unprocessed data under Case 186(d)–(e)."""
        from b3112.case186_acceptance import review_ut_acquisition
        result = review_ut_acquisition(**inputs)
        labels = ('Case 186 (d)', 'Case 186 (e)')
        return self._case186_bound_result('review_case186_ut_acquisition', result, labels, pages=_piping_reference('b3112.snapshot:12417:18'), source_key='Case 186 (d)–(e)', rule_inputs=inputs)

    def review_case186_ut_personnel(self, **inputs):
        """Review UT personnel evidence and return the Case 186(f)–(h) source."""
        from b3112.case186_acceptance import review_ut_personnel
        result = review_ut_personnel(**inputs)
        labels = ('Case 186 (f)', 'Case 186 (g)', 'Case 186 (h)')
        return self._case186_bound_result('review_case186_ut_personnel', result, labels, source_key='Case 186 (f)–(h)', text_range=(_piping_reference_rc3('rc3:b3112.snapshot:12308:56'), '(f) Personnel', _piping_reference_rc3('rc3:b3112.snapshot:12308:76')), rule_inputs=inputs)

    def review_case186_ut_prerequisites(self, *, procedure_evidence=None, scan_plan_evidence=None, acquisition_evidence=None, personnel_evidence=None, sectorial_scan_evidence=None, **inputs):
        """See the public API and extraction documentation."""
        from b3112.case186_acceptance import review_alternative_ut_prerequisites
        result_evidence = {}
        if personnel_evidence is not None:
            fields = ('personnel_met', 'inspector_approval_met', 'equipment_training_and_demo_met')
            if any((field in inputs for field in fields)):
                raise ValueError('Provide detailed personnel evidence or summary findings')
            personnel = self.review_case186_ut_personnel(**personnel_evidence)
            inputs.update({field: personnel[field] for field in fields})
            result_evidence['personnel_review'] = personnel
        if acquisition_evidence is not None:
            fields = ('acquisition_met', 'unprocessed_record_met')
            if any((field in inputs for field in fields)):
                raise ValueError('Provide detailed acquisition evidence or summary findings')
            acquisition = self.review_case186_ut_acquisition(**acquisition_evidence)
            inputs.update({field: acquisition[field] for field in fields})
            result_evidence['acquisition_review'] = acquisition
        if scan_plan_evidence is not None:
            if 'scan_plan_met' in inputs:
                raise ValueError('Provide detailed scan plan evidence or a summary')
            scan_plan = self.review_case186_ut_scan_plan(**scan_plan_evidence)
            inputs['scan_plan_met'] = scan_plan['scan_plan_met']
            result_evidence['scan_plan_review'] = scan_plan
        if procedure_evidence is not None:
            if 'qualified_procedure_met' in inputs:
                raise ValueError('Provide procedure records or a qualification summary')
            procedure_inputs = dict(procedure_evidence)
            for field, value in (('target_weld_thickness', inputs['weld_thickness']), ('unit', inputs['unit'])):
                if field in procedure_inputs and procedure_inputs[field] != value:
                    raise ValueError('Procedure qualification target must match the examination target')
                procedure_inputs[field] = value
            procedure = self.review_case186_ut_procedure_qualification(**procedure_inputs)
            inputs['qualified_procedure_met'] = procedure['qualified_procedure_met']
            result_evidence['procedure_review'] = procedure
        if sectorial_scan_evidence is not None:
            scan = self.review_case186_sectorial_scan(weld_thickness=inputs['weld_thickness'], unit=inputs['unit'], **sectorial_scan_evidence)
            demonstration = scan['findings'][0].status
            qualification = inputs.get('qualified_procedure_met')
            if qualification is not None and type(qualification) is not bool:
                raise ValueError('qualified_procedure_met must be boolean or unknown')
            if demonstration == 'not_met':
                inputs['qualified_procedure_met'] = False
            elif demonstration == 'needs_evidence' and qualification is True:
                inputs['qualified_procedure_met'] = None
            result_evidence['sectorial_scan_review'] = scan
        result = review_alternative_ut_prerequisites(**inputs)
        return self._case186_bound_result('review_case186_ut_prerequisites', {**result, **result_evidence}, tuple((f'Case 186 ({letter})' for letter in 'abcdefgh')), pages=_piping_reference('b3112.snapshot:12482:73'), source_key='Case 186 (a)–(h)', rule_inputs=inputs)

    @assessed('weld', method=True)
    def review_case186_ut_weld(self, *, prerequisites, indications=None, indication_inventory_complete=None, data_records=None, flaw_groups=None, group_inventory_complete=None, validation_basis=None):
        """See the public API and extraction documentation."""
        from b3112.pl231_reinforcement import _dimension
        from collections.abc import Mapping
        if not isinstance(prerequisites, Mapping):
            raise ValueError('Weld prerequisites require a mapping')
        for name, value in (('indications', indications), ('flaw_groups', flaw_groups), ('data_records', data_records)):
            if value is not None and (not isinstance(value, Mapping)):
                raise ValueError(f'{name} requires a mapping or None')
        if any((value is not None and type(value) is not bool for value in (indication_inventory_complete, group_inventory_complete))):
            raise ValueError('Inventory completeness must be boolean or unknown')
        from .case186_validation import Case186Assembly
        partial = {'prerequisite_review': None, 'indication_reviews': {}, 'data_record_review': None, 'flaw_group_reviews': {}, 'indication_inventory_complete': indication_inventory_complete, 'group_inventory_complete': group_inventory_complete}
        assembly = Case186Assembly(self, 'review_case186_ut_weld', partial, validation_basis)
        setup = assembly.call('prerequisites', lambda: self.review_case186_ut_prerequisites(**prerequisites))
        partial['prerequisite_review'] = setup
        thickness = _dimension(prerequisites['weld_thickness'], 'target weld thickness')
        unit = prerequisites['unit']
        reviews = partial['indication_reviews']
        for identifier, item in (indications or {}).items():
            assembly.prepare('indication_input', {'identifier': identifier, 'record': item})
            if not isinstance(item, Mapping):
                raise ValueError('Indication records require mappings')
            if not isinstance(identifier, str) or not identifier.strip():
                raise ValueError('Provide nonempty indication identifiers')
            investigation = dict(item['investigation'])
            dimensions = item.get('dimensions')
            if investigation['technique'] == 'nonamplitude':
                if investigation.get('unit', unit) != unit or investigation.get('weld_thickness', thickness) != thickness:
                    raise ValueError('Indication investigation must match the weld thickness and unit')
                investigation.update(unit=unit, weld_thickness=thickness)
            if dimensions is not None:
                from .case186_geometry import indication_frame
                dimensions = indication_frame(dimensions, unit=unit, weld_thickness=thickness)
                basis = dimensions.get('weld_thickness_inputs')
                if basis is not None:
                    evaluated = self.case186_weld_thickness(**basis)['weld_thickness']
                    if evaluated != thickness:
                        raise ValueError('Flaw evaluation thickness must match the weld thickness')
            reviews[identifier] = assembly.call(f'indication:{identifier}', lambda: self.review_case186_ut_indication(investigation=investigation, classification=item.get('classification'), dimensions=dimensions))
            assembly.clear()
        records = None if data_records is None else assembly.call('data_records', lambda: self.review_case186_ut_data_records(**data_records))
        partial['data_record_review'] = records
        passed = _piping_reference('b3112.snapshot:12534:17')
        failed = _piping_reference('b3112.snapshot:12537:17')
        groups = partial['flaw_group_reviews']
        for identifier, group in (flaw_groups or {}).items():
            assembly.prepare('group_input', {'identifier': identifier, 'record': group})
            if not isinstance(group, Mapping):
                raise ValueError('Flaw group records require mappings')
            if not isinstance(group.get('indication_ids'), (tuple, list)):
                raise ValueError('Group indication_ids require an explicit list/tuple')
            if not isinstance(identifier, str) or not identifier.strip():
                raise ValueError('Provide nonempty flaw group identifiers')
            members = tuple(group['indication_ids'])
            if len(members) < 2 or len(set(members)) != len(members) or set(members) - reviews.keys():
                raise ValueError('Group members must be distinct declared indications')
            number = group['figure_number']
            evaluation = dict(group['inputs'])
            if number in _piping_reference('b3112.snapshot:12552:25'):
                projection_member_ids = evaluation.pop('projection_member_ids', None)
                figure_member_ids = evaluation.pop('figure_member_ids', None)
                from .case186_geometry import group_frame
                evaluation = group_frame(evaluation, unit=unit, weld_thickness=thickness, member_count=len(members))
                detail = assembly.call(f'group:{identifier}', lambda: self.review_case186_parallel_flaw_pair(**evaluation) if number == 3 else self.review_case186_illustrated_flaw_group(figure_number=number, **evaluation))
                partial['active_phase_result'] = detail
                assembly.phase = 'group_membership_validation'
                indication = detail['indication_review']
                group_status = indication['status'] if indication is not None else 'needs_evidence'
                if number == 3 and (not detail['combine_as_single_flaw']):
                    group_status = 'threshold_not_exceeded'
                elif number == 2 and evaluation['example'] in _piping_reference('b3112.snapshot:12564:63') and (len(members) == 2) and (detail['spacing_checks_met'] is False):
                    group_status = 'separate_indications'
                from .case186_projection_binding import projected_member_binding
                detail['projection_member_binding'] = projected_member_binding(inputs=evaluation, mapping=projection_member_ids, indications=indications, members=members, unit=unit, weld_thickness=thickness)
                if detail['projection_member_binding']['status'] == 'needs_evidence' and group_status not in failed:
                    group_status = 'needs_evidence'
                if number in _piping_reference('b3112.snapshot:12574:29'):
                    from .case186_illustrated_binding import illustrated_member_binding
                    detail['illustrated_member_binding'] = illustrated_member_binding(figure_number=number, example=evaluation['example'], mapping=figure_member_ids, inputs=evaluation, projection=detail['projection_member_binding'], indications=indications, members=members)
                    if detail['illustrated_member_binding']['status'] == 'needs_evidence' and group_status not in failed:
                        group_status = 'needs_evidence'
                elif figure_member_ids is not None:
                    raise ValueError('figure_member_ids applies to Figure2/4 only')
            elif number == 5:
                depth_term_members = evaluation.pop('depth_term_members', None)
                figure_member_ids = evaluation.pop('figure_member_ids', None)
                for name in ('alignment_geometry', 'projection_member_ids', 'interval_bounds'):
                    evaluation.pop(name, None)
                if evaluation.get('unit', unit) != unit:
                    raise ValueError('Group spacing unit must match the weld unit')
                evaluation['unit'] = unit
                if evaluation.get('table2_inputs') is not None:
                    table = dict(evaluation['table2_inputs'])
                    if table.get('unit', unit) != unit or table.get('weld_thickness', thickness) != thickness:
                        raise ValueError('Group table lookup must match the weld thickness and unit')
                    evaluation['table2_inputs'] = {**table, 'unit': unit, 'weld_thickness': thickness}
                detail = assembly.call(f'group:{identifier}', lambda: self.review_case186_aligned_flaw_depth(**evaluation))
                partial['active_phase_result'] = detail
                assembly.phase = 'group_membership_validation'
                if figure_member_ids is not None:
                    from .case186_aligned_binding import source_depth_mapping
                    source_mapping = source_depth_mapping(evaluation['note'], figure_member_ids)
                    if depth_term_members is not None and dict(depth_term_members) != source_mapping:
                        raise ValueError('Aligned depth mapping contradicts full source ordinals')
                    depth_term_members = source_mapping
                if depth_term_members is not None:
                    terms = set(detail['rule']['depth_terms'])
                    if depth_term_members.keys() != terms or len(set(depth_term_members.values())) != len(terms) or (not set(depth_term_members.values()) <= set(members)):
                        raise ValueError('Map every measured depth term to a distinct declared group member')
                    detail['depth_term_members'] = dict(depth_term_members)
                    from .case186_geometry import aligned_member_depth_binding
                    detail['depth_member_binding'] = aligned_member_depth_binding(note=evaluation['note'], mapping=depth_term_members, measured_depths=evaluation['measured_depths'], indications=indications, members=members, unit=unit, weld_thickness=thickness)
                spacing = detail['plane_spacing_review']
                if spacing is None:
                    group_status = 'needs_evidence'
                elif not spacing['combine_as_single_flaw']:
                    group_status = 'outside_aligned_plane_spacing'
                else:
                    group_status = _piping_reference('b3112.snapshot:12621:35')[detail['status']]
                if depth_term_members is not None and detail['depth_member_binding']['status'] == 'needs_evidence' and (group_status not in failed):
                    group_status = 'needs_evidence'
                from .case186_aligned_binding import aligned_source_binding
                detail['aligned_source_binding'] = aligned_source_binding(note=evaluation['note'], inputs=group['inputs'], indications=indications, members=members, unit=unit, weld_thickness=thickness, release={'edition': self.edition, 'document_sha256': self.sha256})
                if detail['aligned_source_binding']['status'] == 'needs_evidence' and group_status not in failed:
                    group_status = 'needs_evidence'
            else:
                raise ValueError('Select Figure 2, 3, 4 or 5')
            groups[identifier] = {'indication_ids': members, 'status': group_status, 'review': detail}
            assembly.clear()
        aligned = {name: row['review']['aligned_source_binding'] for name, row in groups.items() if 'aligned_source_binding' in row['review']}
        coverage = None
        if aligned:
            from .case186_aligned_binding import interval_coverage
            assembly.prepare('aligned_interval_coverage', {'group_ids': tuple(aligned)})
            coverage = interval_coverage(aligned)
            partial['aligned_interval_coverage'] = coverage
            assembly.clear()
        states = {item['status'] for item in (*reviews.values(), *groups.values())}
        if setup['status'] == 'not_met' or (records and records['status'] == 'not_met') or states & failed:
            status = 'not_met'
        elif setup['status'] != 'met' or records is None or records['status'] != 'met' or (indication_inventory_complete is not True) or (indications is None) or states - passed or ((len(reviews) > 1 or groups) and group_inventory_complete is not True) or (coverage is not None and coverage['status'] != 'complete'):
            status = 'needs_evidence'
        else:
            status = 'met'
        return {**partial, 'status': status}

    @assessed('indication', method=True)
    def review_case186_ut_indication(self, *, investigation, classification=None, dimensions=None, validation_basis=None):
        """Review one indication through the applicable Case 186(i) steps."""
        from .case186_validation import Case186Assembly
        result = {'investigation_review': None, 'classification_review': None, 'dimension_review': None}
        assembly = Case186Assembly(self, 'review_case186_ut_indication', result, validation_basis)
        screening = assembly.call('investigation', lambda: self.review_case186_indication_investigation(**investigation))
        result['investigation_review'] = screening
        assembly.prepare('classification_input', {'classification': classification})
        if classification is None or classification.get('origin') != 'flaw':
            if screening['investigation_required'] is not True:
                assembly.clear()
                return {**result, 'status': screening['status']}
        if classification is None:
            assembly.clear()
            return {**result, 'status': 'classification_evidence_required'}
        origin = assembly.call('classification', lambda: self.review_case186_geometric_indication(**classification))
        result['classification_review'] = origin
        assembly.clear()
        if origin['table_comparison_required'] is not True:
            return {**result, 'status': origin['status']}
        if dimensions is None:
            return {**result, 'status': 'flaw_dimensions_required'}
        from .case186_geometry import indication_frame
        assembly.prepare('dimension_input', {'dimensions': dimensions})
        dimensions = indication_frame(dimensions)
        if investigation['technique'] == 'nonamplitude':
            from b3112.pl231_reinforcement import _dimension
            unit = investigation['unit']
            thickness = investigation.get('weld_thickness')
            dimensions = indication_frame(dimensions, unit=unit, weld_thickness=thickness)
            if thickness is not None:
                basis = dimensions.get('weld_thickness_inputs')
                if basis is not None:
                    evaluated = self.case186_weld_thickness(**basis)['weld_thickness']
                elif dimensions.get('geometry') is not None:
                    evaluated = dimensions['geometry'].weld_thickness
                else:
                    evaluated = dimensions.setdefault('weld_thickness', thickness)
                if _dimension(evaluated, 'evaluated weld thickness') != _dimension(thickness, 'investigated weld thickness'):
                    raise ValueError('Investigation and flaw evaluation weld thicknesses must match')
        review = assembly.call('dimensions', lambda: self.review_case186_single_indication(**dimensions))
        assembly.clear()
        return {**result, 'status': review['status'], 'dimension_review': review}

    def review_case186_geometric_indication(self, **inputs):
        """Review a geometric classification and attach the two-page source excerpt."""
        from b3112.case186_acceptance import review_geometric_indication
        from b3112.case186_sources import Case186Sources
        result = review_geometric_indication(**inputs)
        sources = Case186Sources(self, 'review_case186_geometric_indication', result)
        clause = 'Case 186 (i)(2)'
        lines = sources.child(clause)
        result['source_lines'] = lines
        sources.sync()
        result['source_excerpt'] = {}
        result['source_excerpt'][261] = sources.page_lines(261, start='(2) Geometric.')
        sources.sync()
        result['source_excerpt'][262] = sources.page_lines(262, end='(3) Flaw Sizing.', skip_prefix=1)
        sources.sync()
        sources.legacy_scalars(clause)
        sources.proof({**result, 'source_lines': {clause: lines}}, inputs, source_key=clause, require_nonempty=bool(result['findings']))
        return sources.sync()

    def review_case186_indication_investigation(self, **inputs):
        """Review the UT investigation threshold and attach the printed source excerpt."""
        from b3112.case186_acceptance import review_indication_investigation
        from b3112.case186_sources import Case186Sources
        result = review_indication_investigation(**inputs)
        sources = Case186Sources(self, 'review_case186_indication_investigation', result)
        clause = 'Case 186 (i)(1)'
        positioned = sources.child(clause)
        result['positioned_source_lines'] = positioned
        sources.sync()
        result['source_lines'] = sources.page_lines(result['pdf_page'], start=_piping_reference_rc3('rc3:b3112.snapshot:12608:75'), end='(2) Geometric.')
        sources.sync()
        sources.proof({'threshold_review': result, 'source_lines': {clause: positioned}}, {'threshold_clause': result['clause'], 'technique': inputs['technique']}, source_key=clause)
        return sources.sync()

    def case186_acceptance_rows(self, table_label=None):
        """Return printed Code Case 186 flaw acceptance values with source words."""
        filters = {} if table_label is None else {'table_label': table_label}
        return list(self._records('case186_acceptance', **filters))

    @assessed('table', method=True)
    def case186_table2_length_at_depth(self, *, validation_basis=None, **inputs):
        """Calculate the Table 2 length at a fixed depth and expose Note (c)."""
        from b3112.case186_acceptance import table2_length_at_depth
        from b3112.case186_sources import Case186Sources
        label = 'Case 186 Table 2'
        result = table2_length_at_depth(self.case186_acceptance_rows(label), **inputs)
        sources = Case186Sources(self, 'case186_table2_length_at_depth', result)
        result['length_note'] = sources.table_note(2, 'c')
        result['pdf_page'] = _piping_reference_rc3('rc3:b3112.snapshot:12628:75')
        return sources.sync()

    @assessed('table', method=True)
    def case186_table2_depth_limit(self, *, validation_basis=None, **inputs):
        """Return the depth limit and the printed interpolation note for Table 2."""
        from b3112.case186_acceptance import table2_depth_limit
        from b3112.case186_sources import Case186Sources
        label = 'Case 186 Table 2'
        result = table2_depth_limit(self.case186_acceptance_rows(label), **inputs)
        sources = Case186Sources(self, 'case186_table2_depth_limit', result)
        result['interpolation_note'] = sources.table_note(2, 'd')
        return sources.sync()

    @assessed('table', method=True)
    def case186_single_indication_depth_limit(self, *, weld_thickness, unit, aspect_ratio=None, through_dimension, nearest_surface_separation, thin_weld_table2=None, validation_basis=None):
        """See the public API and extraction documentation."""
        from b3112.case186_acceptance import classify_single_indication, table1_limits
        from b3112.case186_sources import classification_sources
        from b3112.pl231_reinforcement import _dimension
        classification = classify_single_indication(through_dimension=through_dimension, nearest_surface_separation=nearest_surface_separation)
        if aspect_ratio is not None:
            aspect_ratio = _dimension(aspect_ratio, _piping_reference_rc3('rc3:b3112.snapshot:12656:52'), allow_zero=True)
        thresholds = _piping_reference('b3112.snapshot:12779:21')
        if unit not in thresholds:
            raise ValueError('Select mm or in')
        thickness = _dimension(weld_thickness, _piping_reference_rc3('rc3:b3112.snapshot:12660:47'))
        inputs = {'weld_thickness': thickness, 'unit': unit, 'flaw_type': classification['flaw_type']}
        if thin_weld_table2 is not None:
            from b3112.case186_geometry import validate_thin_exception
            thin_weld_table2 = validate_thin_exception(thin_weld_table2, weld_thickness=thickness, unit=unit)
            if thickness >= thresholds[unit]:
                raise ValueError("The thin-weld exception applies below Table 2's minimum thickness")
            approved = thin_weld_table2.get('owner_approval')
            if approved is not None and type(approved) is not bool:
                raise ValueError('Owner approval must be boolean or unknown')
            qualification_depth = thin_weld_table2.get('qualification_max_depth')
            exception = {'clause': 'Case 186 (i)(4)(-d)', 'pdf_page': _piping_reference_rc3('rc3:b3112.snapshot:12671:70'), 'owner_approval': approved, 'qualification_max_depth': None if qualification_depth is None else _dimension(qualification_depth, 'qualification maximum flaw depth')}
            if approved is not True or qualification_depth is None:
                return classification_sources(self, 'case186_single_indication_depth_limit', {'status': 'thin_weld_exception_not_approved' if approved is False else 'thin_weld_exception_evidence_required', 'thin_weld_exception': exception}, classification, 2)
            if aspect_ratio is not None and _dimension(aspect_ratio, _piping_reference_rc3('rc3:b3112.snapshot:12678:69'), allow_zero=True) > Decimal(_piping_reference_rc3('rc3:b3112.snapshot:12678:117')):
                return classification_sources(self, 'case186_single_indication_depth_limit', {'status': 'table2_aspect_ratio_requires_review', 'thin_weld_exception': exception}, classification, 2)
            label = 'Case 186 Table 2'
            result = self.case186_table2_depth_limit(**{**inputs, 'weld_thickness': thresholds[unit]}, aspect_ratio=aspect_ratio)
            result.update(allowable_depth=result['depth_ratio'] * thickness, thin_weld_exception={**exception, 'table_lookup_thickness': thresholds[unit]})
            start, end = _piping_reference('b3112.snapshot:12809:25')
        elif thickness < thresholds[unit]:
            label = 'Case 186 Table 1'
            result = table1_limits(self.case186_acceptance_rows(label), **inputs)
            start, end = _piping_reference('b3112.snapshot:12813:25')
        else:
            label = 'Case 186 Table 2'
            result = self.case186_table2_depth_limit(aspect_ratio=aspect_ratio, **inputs)
            start, end = _piping_reference('b3112.snapshot:12817:25')
        result['table_label'] = label
        return classification_sources(self, 'case186_single_indication_depth_limit', result, classification, 1 if label == 'Case 186 Table 1' else 2)

    def review_case186_flaw_sizing(self, **evidence):
        """Review sizing evidence and return the positioned Case 186 (i)(3) paragraph."""
        from b3112.case186_acceptance import review_flaw_sizing
        from b3112.case186_sources import Case186Sources
        findings = review_flaw_sizing(**evidence)
        result = {'findings': findings}
        sources = Case186Sources(self, 'review_case186_flaw_sizing', result)
        clause = 'Case 186 (i)(3)'
        result['source_lines'] = sources.child(clause)
        sources.sync()
        sources.proof({**result, 'source_lines': {clause: result['source_lines']}}, evidence, source_key=clause)
        return sources.sync()

    def case186_weld_thickness(self, **inputs):
        """Resolve weld thickness t and return both tables' General Note (a)."""
        from b3112.case186_acceptance import resolve_weld_thickness
        from b3112.case186_sources import Case186Sources
        result = resolve_weld_thickness(**inputs)
        sources = Case186Sources(self, 'case186_weld_thickness', result)
        notes = []
        result['general_notes'] = notes
        for number in _piping_reference('b3112.snapshot:12841:22'):
            label = f'Case 186 Table {number}'
            rows = sources.table_note(number, 'a')
            notes.append({'table_label': label, 'pdf_page': _piping_reference_rc3('rc3:b3112.snapshot:12722:60') + number, 'source_rows': rows})
            sources.sync()
        return sources.sync()

    @assessed('single', method=True)
    def review_case186_single_indication(self, *, weld_thickness=None, unit=None, through_dimension=None, nearest_surface_separation=None, flaw_length=None, evaluated_surface_depth=None, surface_evidence=None, thin_weld_table2=None, apply_short_length_note=False, weld_thickness_inputs=None, physical_wall_thickness=None, geometry=None, validation_basis=None):
        """See the public API and extraction documentation."""
        from b3112.case186_geometry import resolve_indication_inputs
        if geometry is not None and weld_thickness_inputs is not None:
            raise ValueError('Typed indication geometry and weld_thickness_inputs are mutually exclusive')
        if geometry is None and (weld_thickness is None) == (weld_thickness_inputs is None):
            raise ValueError('Provide weld_thickness or weld_thickness_inputs')
        basis = None if weld_thickness_inputs is None else self.case186_weld_thickness(**weld_thickness_inputs)
        if basis is not None and basis.get('unit', unit) != unit:
            raise ValueError('Weld geometry and indication units must match')
        dimensions = resolve_indication_inputs(geometry=geometry, weld_thickness=weld_thickness if basis is None else basis['weld_thickness'], unit=unit, through_dimension=through_dimension, nearest_surface_separation=nearest_surface_separation, flaw_length=flaw_length, evaluated_surface_depth=evaluated_surface_depth, physical_wall_thickness=physical_wall_thickness)
        wall = dimensions.pop('physical_wall_thickness')
        if type(apply_short_length_note) is not bool:
            raise ValueError('apply_short_length_note must be boolean')
        if thin_weld_table2 is not None:
            from b3112.case186_geometry import validate_thin_exception
            thin_weld_table2 = validate_thin_exception(thin_weld_table2, weld_thickness=dimensions['weld_thickness'], unit=dimensions['unit'])
        from b3112.case186_geometry import validate_surface_evidence
        surface_evidence = validate_surface_evidence(surface_evidence)
        method_review = None
        if surface_evidence is not None and 'method_evidence' in surface_evidence:
            surface_evidence = dict(surface_evidence)
            if 'procedure_met' in surface_evidence:
                raise ValueError('Provide method_evidence or procedure_met')
            method = surface_evidence.get('method')
            if method not in ('PT', 'MT'):
                raise ValueError(_piping_reference_rc3('rc3:b3112.snapshot:12764:33'))
            method_review = self.review_ip_positioned_examination_method(method, evidence=surface_evidence.pop('method_evidence'))
            finding, = method_review['findings']
            surface_evidence['procedure_met'] = {'met': True, 'not_met': False, 'needs_evidence': None}[finding.status]
        from b3112.case186_sources import Case186Sources
        geometry_review = dict(geometry=geometry, physical_wall_thickness=wall, physical_wall_check='not_evaluated' if wall is None else 'dimensions_fit_declared_wall', table_weld_thickness=dimensions['weld_thickness'], unit=dimensions['unit'], measurement_authenticity='not_authenticated', engineering_approval='not_evaluated')
        call_sources = Case186Sources(self, 'review_case186_single_indication')
        call_sources.result.update(input_geometry=dimensions, geometry_review=geometry_review, weld_thickness_basis=basis, surface_method_review=method_review)
        result = call_sources.call(lambda: self._review_case186_single_indication(**dimensions, surface_evidence=surface_evidence, thin_weld_table2=thin_weld_table2, apply_short_length_note=apply_short_length_note))
        result['geometry_review'] = geometry_review
        if method_review is not None:
            result['surface_method_review'] = method_review
        if basis is not None:
            result['weld_thickness_basis'] = basis
        sources = Case186Sources(self, 'review_case186_single_indication', result)
        labels = ('Case 186 (i)(3)', 'Case 186 (i)(4)')
        lines = {}
        result['positioned_source_lines'] = lines
        for label in labels:
            lines[label] = sources.child(label)
            sources.sync()
        surface = result.get('surface_review', {})
        sources.proof({'flaw_evaluation': result, 'source_lines': {'Case 186 (i)(3)–(4)': lines}}, {'surface_method': surface.get('method') if surface.get('required') else None}, source_key='Case 186 (i)(3)–(4)')
        return sources.sync()

    def _review_case186_single_indication(self, *, weld_thickness, unit, through_dimension, nearest_surface_separation, flaw_length, evaluated_surface_depth, surface_evidence, thin_weld_table2, apply_short_length_note):
        """Compare sized flaw dimensions against the applicable table criteria."""
        from b3112.case186_acceptance import classify_single_indication, review_surface_connection
        from b3112.pl231_reinforcement import _dimension
        if type(apply_short_length_note) is not bool:
            raise ValueError('apply_short_length_note must be boolean')
        dimension = _dimension(through_dimension, _piping_reference_rc3('rc3:b3112.snapshot:12807:50'))
        length = _dimension(flaw_length, _piping_reference_rc3('rc3:b3112.snapshot:12808:41'))
        classification = classify_single_indication(through_dimension=dimension, nearest_surface_separation=nearest_surface_separation)
        panel = classification['figure_panel']
        surface_result = {}
        if classification['flaw_type'] == 'surface' or surface_evidence is not None:
            evidence = {} if surface_evidence is None else surface_evidence
            if panel == 'a' and evidence.get('ut_confirms_not_connected') is True:
                raise ValueError('A surface-intersecting indication cannot be confirmed as unconnected')
            surface_result['surface_review'] = review_surface_connection(classification['flaw_type'], **evidence)
        if evaluated_surface_depth is not None and panel != 'b':
            raise ValueError('An evaluated surface depth is only needed for Fig. 1(b)')
        if panel == 'b':
            if evaluated_surface_depth is None:
                return {**classification, **surface_result, 'status': 'needs_evidence', 'missing_inputs': ('evaluated_surface_depth',)}
            depth = _dimension(evaluated_surface_depth, 'evaluated surface depth')
        else:
            depth = dimension if panel == 'a' else dimension / 2
        thickness = _dimension(weld_thickness, _piping_reference_rc3('rc3:b3112.snapshot:12828:47'))
        if unit not in ('mm', 'in'):
            raise ValueError('Select mm or in')
        aspect = depth / length
        subsurface_review = {}
        length_exceeded = panel == 'c' and length > 4 * thickness
        if panel == 'c':
            limit = 4 * thickness
            subsurface_review = {'subsurface_length_review': {'limit': limit, 'margin': limit - length, 'met': length <= limit, 'clause': 'Case 186 (i)(4)(-c)', 'pdf_page': _piping_reference_rc3('rc3:b3112.snapshot:12838:61')}}
        from fractions import Fraction
        uses_table2 = thickness >= (25 if unit == 'mm' else 1) or thin_weld_table2 is not None
        outside_aspect = uses_table2 and aspect > Fraction(_piping_reference_rc3('rc3:b3112.snapshot:12843:59'), _piping_reference_rc3('rc3:b3112.snapshot:12843:62'))
        short_length = Fraction(_piping_reference_rc3('rc3:b3112.snapshot:12844:32') if unit == 'mm' else _piping_reference_rc3('rc3:b3112.snapshot:12844:59'))
        if outside_aspect and thin_weld_table2 is None and (not apply_short_length_note or length > short_length):
            table_status = 'table2_aspect_ratio_requires_review'
            return {**classification, **subsurface_review, **surface_result, 'table_status': table_status, 'status': 'subsurface_length_limit_exceeded' if length_exceeded else table_status, 'evaluated_depth': depth, 'aspect_ratio': aspect}
        result = self.case186_single_indication_depth_limit(weld_thickness=thickness, unit=unit, aspect_ratio=Fraction(_piping_reference_rc3('rc3:b3112.snapshot:12852:34'), _piping_reference_rc3('rc3:b3112.snapshot:12852:37')) if outside_aspect and apply_short_length_note and (length <= short_length) else aspect, through_dimension=dimension, nearest_surface_separation=nearest_surface_separation, thin_weld_table2=thin_weld_table2)
        if 'allowable_depth' not in result:
            return {**result, **subsurface_review, **surface_result, 'evaluated_depth': depth, 'aspect_ratio': aspect}
        if outside_aspect:
            result['table_endpoint_depth'] = result.pop('allowable_depth')
            result.pop('depth_ratio')
        depth_margin = None if outside_aspect else result['allowable_depth'] - depth
        length_margin = result['allowable_length'] - length if 'allowable_length' in result else None
        met = depth_margin is not None and depth_margin >= 0 and (length_margin is None or length_margin >= 0)
        status = 'table2_aspect_ratio_requires_review' if outside_aspect else 'table_limits_met' if met else 'table_limits_exceeded'
        if not met and length_margin is None:
            if length <= short_length:
                lookup_thickness = result.get('thin_weld_exception', {}).get('table_lookup_thickness', thickness)
                lookup_depth = depth * lookup_thickness / thickness
                note = self.case186_table2_length_at_depth(weld_thickness=lookup_thickness, unit=unit, flaw_type=classification['flaw_type'], evaluated_depth=lookup_depth)
                if lookup_thickness != thickness:
                    if 'table_length_limit' in note:
                        note['table_length_limit'] *= thickness / lookup_thickness
                        note['note_c_available'] = note['table_length_limit'] < note['note_c_length']
                result['short_length_note_review'] = note
                if note.get('note_c_available'):
                    note['applied'] = apply_short_length_note
                    status = 'table_limits_met' if apply_short_length_note else 'table2_short_length_note_requires_review'
                    if apply_short_length_note:
                        length_margin = short_length - length
                elif note['status'] == 'depth_above_table_range':
                    status = 'table_limits_exceeded'
        evaluation = {**result, **subsurface_review, **surface_result, 'status': status, 'evaluated_depth': depth, 'aspect_ratio': aspect, 'depth_margin': depth_margin, 'length_margin': length_margin}
        if surface_result:
            surface = surface_result['surface_review']
            evaluation['table_status'] = status
            if status == 'table_limits_met':
                evaluation['status'] = _piping_reference('b3112.snapshot:13017:39')[surface['status']]
        if length_exceeded:
            evaluation.update(status='subsurface_length_limit_exceeded', table_status=status)
        return evaluation

    def review_case186_illustrated_flaw_spacing(self, *, figure_number, example, spacings, depths, surface_clearances=None):
        """Review the gap comparisons for a selected Fig. 2 or Fig. 4 example."""
        from b3112.case186_acceptance import review_illustrated_flaw_spacing, review_illustrated_surface_clearances
        from b3112.case186_sources import Case186Sources
        if figure_number not in _piping_reference('b3112.snapshot:13031:32'):
            raise ValueError('Select Figure 2 or 4')
        sources = Case186Sources(self, 'review_case186_illustrated_flaw_spacing')
        figure = sources.figure(figure_number)
        occurrence, = figure['occurrences']
        rules = [rule for rule in occurrence['flaw_spacing_rules'] if rule['example'] == example]
        if not rules:
            raise KeyError((figure_number, example))
        result = review_illustrated_flaw_spacing(rules, spacings=spacings, depths=depths)
        clearance_rules = [rule for rule in occurrence['flaw_surface_clearance_rules'] if rule['example'] == example]
        if clearance_rules or surface_clearances is not None:
            result.update(review_illustrated_surface_clearances(clearance_rules, clearances={} if surface_clearances is None else surface_clearances, depths=depths))
        sources.result.update(result, figure_evidence=figure)
        return sources.sync(calculated=True)

    @assessed('group', method=True)
    def review_case186_illustrated_flaw_group(self, *, figure_number, example, spacings, depths, projected_rectangles=None, weld_thickness=None, unit=None, surface_clearances=None, evaluated_surface_depth=None, surface_evidence=None, physical_wall_thickness=None, geometry=None, validation_basis=None):
        """Review the selected Fig. 2 or 4 grouping, then size and assess the group."""
        from b3112.case186_geometry import resolve_group_inputs, validate_group_optional_inputs
        surface_evidence = validate_group_optional_inputs(evaluated_surface_depth, surface_evidence)
        expected_count = 3 if (figure_number, example) in _piping_reference('b3112.snapshot:13057:58') else 2
        weld_thickness, unit, group, geometry_review = resolve_group_inputs(geometry=geometry, projected_rectangles=projected_rectangles, weld_thickness=weld_thickness, unit=unit, physical_wall_thickness=physical_wall_thickness, expected_count=expected_count)
        review = self.review_case186_illustrated_flaw_spacing(figure_number=figure_number, example=example, spacings=spacings, depths=depths, surface_clearances=surface_clearances)
        clause = 'Case 186 (i)(4)(-b)(-1)' if figure_number == _piping_reference_rc3('rc3:b3112.snapshot:12940:63') else 'Case 186 (i)(4)(-b)(-3)'
        review['geometry_review'] = geometry_review
        review['candidate_group_dimensions'] = group
        review.update(self._case186_flaw_group_evidence(clause, 'review_case186_illustrated_flaw_group', review))
        checks = [review['spacing_checks_met']]
        if review.get('surface_clearance_comparisons'):
            checks.append(review['surface_clearance_checks_met'])
        if False in checks or None in checks:
            return {**review, 'grouping_status': 'criteria_not_met' if False in checks else 'needs_evidence', 'group_dimensions': None, 'indication_review': None, 'unused_indication_evidence': dict(evaluated_surface_depth=evaluated_surface_depth, surface_evidence=surface_evidence)}
        from b3112.case186_sources import Case186Sources
        assembly = Case186Sources(self, 'review_case186_illustrated_flaw_group', {**review, 'grouping_status': 'criteria_met', 'group_dimensions': group})
        indication = assembly.call(lambda: self.review_case186_single_indication(weld_thickness=weld_thickness, unit=unit, through_dimension=group['through_dimension'], nearest_surface_separation=group['nearest_surface_separation'], flaw_length=group['flaw_length'], evaluated_surface_depth=evaluated_surface_depth, surface_evidence=surface_evidence, physical_wall_thickness=geometry_review['physical_wall_thickness'] if geometry_review['physical_wall_declared'] else None))
        return {**review, 'grouping_status': 'criteria_met', 'group_dimensions': group, 'indication_review': indication}

    def review_case186_parallel_flaw_spacing(self, *, plane_spacing, unit):
        """Review adjacent parallel planes and return the source figure."""
        from b3112.case186_acceptance import review_parallel_flaw_spacing
        from b3112.case186_sources import Case186Sources
        result = review_parallel_flaw_spacing(plane_spacing=plane_spacing, unit=unit)
        sources = Case186Sources(self, 'review_case186_parallel_flaw_spacing', result)
        result['figure_evidence'] = sources.figure(_piping_reference_rc3('rc3:b3112.snapshot:12970:49'))
        return sources.sync()

    @assessed('group', method=True)
    def review_case186_parallel_flaw_pair(self, *, plane_spacing, unit=None, projected_rectangles=None, weld_thickness=None, evaluated_surface_depth=None, surface_evidence=None, physical_wall_thickness=None, geometry=None, validation_basis=None):
        """Size a grouped Fig. 3 pair and evaluate the resulting indication."""
        from b3112.case186_acceptance import review_parallel_flaw_spacing
        from b3112.case186_geometry import resolve_group_inputs, validate_group_optional_inputs
        surface_evidence = validate_group_optional_inputs(evaluated_surface_depth, surface_evidence)
        weld_thickness, unit, group, geometry_review = resolve_group_inputs(geometry=geometry, projected_rectangles=projected_rectangles, weld_thickness=weld_thickness, unit=unit, physical_wall_thickness=physical_wall_thickness, expected_count=2)
        pair = review_parallel_flaw_spacing(plane_spacing=plane_spacing, unit=unit)
        pair.update(group if pair['combine_as_single_flaw'] else {'envelope': None})
        pair['geometry_review'] = geometry_review
        from b3112.case186_sources import Case186Sources
        assembly = Case186Sources(self, 'review_case186_parallel_flaw_pair', pair)
        review = None
        if pair['combine_as_single_flaw']:
            review = assembly.call(lambda: self.review_case186_single_indication(weld_thickness=weld_thickness, unit=unit, through_dimension=pair['through_dimension'], nearest_surface_separation=pair['nearest_surface_separation'], flaw_length=pair['flaw_length'], evaluated_surface_depth=evaluated_surface_depth, surface_evidence=surface_evidence, physical_wall_thickness=geometry_review['physical_wall_thickness'] if geometry_review['physical_wall_declared'] else None))
        else:
            pair['unused_indication_evidence'] = dict(evaluated_surface_depth=evaluated_surface_depth, surface_evidence=surface_evidence)
        pair['indication_review'] = review
        assembly.sync()
        proof = self._case186_flaw_group_evidence(pair['clause'], 'review_case186_parallel_flaw_pair', pair)
        result = {**pair, **proof, 'indication_review': review}
        sources = Case186Sources(self, 'review_case186_parallel_flaw_pair', result)
        result['figure_evidence'] = sources.figure(_piping_reference_rc3('rc3:b3112.snapshot:13003:49'))
        return sources.sync()

    @assessed('aligned', method=True)
    def review_case186_aligned_flaw_depth(self, *, note, measured_depths, allowable_depths=None, table2_inputs=None, plane_spacing=None, unit=None, validation_basis=None):
        """Evaluate one Fig. 5 note and attach its page reference."""
        from b3112.case186_aligned_flaws import review_aligned_flaw_depth
        from b3112.case186_acceptance import review_parallel_flaw_spacing
        from b3112.case186_sources import Case186Sources
        if table2_inputs is not None:
            table_unit = table2_inputs['unit']
            if unit is not None and unit != table_unit:
                raise ValueError('Plane spacing and Table 2 units must match')
            unit = table_unit
        spacing_review = None
        if plane_spacing is not None:
            spacing = review_parallel_flaw_spacing(plane_spacing=plane_spacing, unit=unit)
            spacing_review = {key: spacing[key] for key in ('plane_spacing', 'spacing_limit', 'unit', 'combine_as_single_flaw')}
        label = 'Case 186 Fig. 5'
        sources = Case186Sources(self, 'review_case186_aligned_flaw_depth')
        figure = sources.figure(_piping_reference_rc3('rc3:b3112.snapshot:13026:30'))
        occurrence, = figure['occurrences']
        rule = next((row for row in occurrence['aligned_flaw_rules'] if row['note'] == note), None)
        if rule is None:
            raise KeyError(note)
        if (allowable_depths is None) == (table2_inputs is None):
            raise ValueError('Provide allowable depths or Table 2 inputs')
        table_reviews = {}
        if table2_inputs is not None:
            terms = table2_inputs['aspect_ratios']
            if terms.keys() - set(rule['allowable_terms']):
                raise ValueError('An aspect ratio refers to a term outside the selected figure note')
            for term in rule['allowable_terms']:
                if terms.get(term) is None:
                    continue
                table_reviews[term] = sources.call(lambda: self.case186_table2_depth_limit(weld_thickness=table2_inputs['weld_thickness'], unit=table2_inputs['unit'], flaw_type='surface' if term.startswith('a_s') else 'subsurface', aspect_ratio=terms[term]))
            allowable_depths = {term: review['allowable_depth'] for term, review in table_reviews.items()}
        result = review_aligned_flaw_depth(rule, measured_depths=measured_depths, allowable_depths=allowable_depths)
        result['plane_spacing_review'] = spacing_review
        if table2_inputs is not None:
            result['allowable_depth_reviews'] = table_reviews
            result['unit'] = table2_inputs['unit']
        result.update(source_refs=tuple(sources.binding.refs), figure_source_bindings=sources.result['figure_source_bindings'])
        proof = self._case186_flaw_group_evidence('Case 186 (i)(4)(-b)(-4)', 'review_case186_aligned_flaw_depth', result)
        return {**result, **proof, 'figure_id': label, 'pdf_page': occurrence['pdf_page']}

    def _case186_flaw_group_evidence(self, clause, wrapper, result):
        from b3112.case186_sources import Case186Sources
        partial = dict(result)
        sources = Case186Sources(self, wrapper, partial)
        lines = sources.child(clause)
        partial['positioned_source_lines'] = lines
        sources.sync()
        sources.proof({'flaw_group': result, 'source_lines': {clause: lines}}, {}, source_key=clause)
        return {key: partial[key] for key in ('positioned_source_lines', 'rule_evidence', 'source_refs', 'requirement_binding_status')}

    def figures(self):
        """Return all indexed figures and their reviewed regions in catalog order."""
        regions_by_id = {}
        try:
            for region in self._records('figure_regions'):
                regions_by_id.setdefault(region['figure_id'], []).append(region)
        except FileNotFoundError:
            pass
        figures = list(self._records('figure_index'))
        for figure in figures:
            regions = regions_by_id.get(figure['figure_id'])
            if regions:
                figure['regions'] = regions
        return figures

    def figure_source_details(self, label, *, pdf_page=None):
        """Return full independently reviewed source notes/labels with SourceRef."""
        from .figure_source_details import figure_source_details
        return figure_source_details(self, label, pdf_page=pdf_page)

    def figure(self, label, *, apply_source_corrections=True):
        """Return page and caption evidence for an indexed figure."""
        if type(apply_source_corrections) is not bool:
            raise ValueError('apply_source_corrections must be bool')
        for row in self._records('figure_index', figure_id=label):
            try:
                regions = list(self._records('figure_regions', figure_id=label))
            except FileNotFoundError:
                regions = []
            if regions:
                row['regions'] = regions
            if apply_source_corrections:
                from .figure_metadata import corrected_figure
                row = corrected_figure(row, (getattr(self, 'edition', None), getattr(self, 'sha256', None), getattr(self, 'verified_catalog_sha256', None), getattr(self, 'verified_staging_sha256', None)))
            return row
        raise KeyError(label)

    def component_standards(self, designation=None, *, category=None):
        """See the public API and extraction documentation."""
        filters = {}
        if designation is not None:
            filters['designation'] = ' '.join(designation.upper().split())
        if category is not None:
            filters['category'] = category
        return list(self._records('component_standards', **filters))

    def review_ip_component(self, evidence):
        """Review IP-8 dimensions, rating and references using the extracted catalog."""
        from b3112.ip8_component_review import review_component
        review = review_component(evidence, self)
        return {'review': review, **self._ip_joint_rule_evidence('review_ip_component', review_component, review.findings)}
