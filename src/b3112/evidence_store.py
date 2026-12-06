"""Project-scoped, append-only evidence snapshots and a SQLite reference adapter.

Stored declarations and payload checksums establish software identity only.
Source references/URIs are retained, not downloaded or technically approved.
No operation changes an existing snapshot or evidence payload in place.
"""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import sqlite3
from typing import Protocol
from .codec import native_codec
from .provenance import SourceSnapshot
from .report_store import validate_release, valid_key as _store_key

def valid_key(value, name):
    if type(value) is not str:
        raise ValueError(f'{name} must be native text')
    _store_key(value, name)

def _release(values):
    if isinstance(values, Mapping):
        if any((type(key) is not str for key in values)):
            raise ValueError('Release identity keys must be native text')
        if any((value is not None and type(value) is not str for value in values.values())):
            raise ValueError('Release identity values must be native text or optional None')
    normalized = validate_release(values)
    normalized.setdefault('staging_sha256', None)
    return normalized

@dataclass(frozen=True)
class ProjectSnapshot:
    project_id: str
    snapshot_id: str
    release: Mapping
    context: Mapping = field(default_factory=dict)

    def __post_init__(self):
        valid_key(self.project_id, 'project_id')
        valid_key(self.snapshot_id, 'snapshot_id')
        object.__setattr__(self, 'release', SourceSnapshot(_release(self.release)))
        object.__setattr__(self, 'context', SourceSnapshot(self.context))

@dataclass(frozen=True)
class Evidence:
    evidence_id: str
    kind: str
    payload: Mapping
    source_refs: tuple[Mapping, ...] = ()
    external_refs: tuple[Mapping, ...] = ()

    def __post_init__(self):
        valid_key(self.evidence_id, 'evidence_id')
        valid_key(self.kind, 'kind')
        object.__setattr__(self, 'payload', SourceSnapshot(self.payload))
        object.__setattr__(self, 'source_refs', tuple((SourceSnapshot(row) for row in self.source_refs)))
        object.__setattr__(self, 'external_refs', tuple((SourceSnapshot(row) for row in self.external_refs)))

class EvidenceStore(Protocol):

    def get(self, evidence_id: str, *, snapshot_id: str) -> Evidence | None:
        ...

    def put(self, evidence: Evidence, *, snapshot_id: str) -> bool:
        ...

    def get_snapshot(self, snapshot_id: str) -> ProjectSnapshot:
        ...

class EvidenceConflictError(ValueError):
    """An immutable key already has different contents; use a new snapshot/ID."""

class EvidenceStoreError(RuntimeError):

    def __init__(self, context, cause):
        self.context = dict(context, cause_type=type(cause).__name__)
        super().__init__(f"Evidence store {self.context['operation']} failed at {self.context['phase']} for {self.context['project_id']}/{self.context.get('snapshot_id')}/{self.context.get('evidence_id')}: {cause}")
_COLUMNS = _piping_reference('b3112.evidence_store:82:9')
_PRIMARY_KEYS = _piping_reference('b3112.evidence_store:88:14')

class SqliteEvidenceStore:
    """Injected project/release-bound adapter; call migrate() explicitly before writing.

    One database may contain multiple projects and namespaces. Read operations
    never create a database or run migrations. Unknown schema versions are errors.
    """

    def __init__(self, database, *, project_id, expected_release, namespace='evidence', read_only=False, codec=None):
        valid_key(project_id, 'project_id')
        valid_key(namespace, 'namespace')
        if type(read_only) is not bool:
            raise ValueError('read_only must be bool')
        self._database = Path(database).resolve()
        self._project_id = project_id
        self._namespace = namespace
        self._expected_release = SourceSnapshot(_release(expected_release))
        self._read_only = read_only
        self._codec = native_codec() if codec is None else codec

    def _context(self, operation, phase, keys):
        return dict(database=str(self._database), project_id=self._project_id, namespace=self._namespace, operation=operation, phase=phase, **keys)

    def _fail(self, operation, phase, keys, cause):
        return EvidenceStoreError(self._context(operation, phase, keys), cause)

    @contextmanager
    def _connection(self, operation, *, write=False, **keys):
        if write and self._read_only:
            raise PermissionError('Evidence store is read-only')
        db = None
        try:
            db = sqlite3.connect(self._database if write else self._database.as_uri() + '?mode=ro', uri=not write, timeout=5)
            db.execute('PRAGMA foreign_keys=ON')
            db.row_factory = sqlite3.Row
            if write:
                db.execute('BEGIN IMMEDIATE')
            else:
                db.execute('BEGIN')
            yield db
            if write:
                db.commit()
        except (sqlite3.Error, OSError) as error:
            raise self._fail(operation, 'database', keys, error) from error
        finally:
            if db is not None:
                db.close()

    def _schema(self, db, operation, keys):
        try:
            for table, expected in _COLUMNS.items():
                columns = db.execute(f'PRAGMA table_info({table})').fetchall()
                actual = tuple((row[1] for row in columns))
                if actual != expected:
                    raise ValueError(f'Missing/incompatible {table}; initialize/migrate the evidence store')
                primary = tuple((row[1] for row in sorted(columns, key=lambda row: row[5]) if row[5]))
                if primary != _PRIMARY_KEYS[table]:
                    raise ValueError(f'Incompatible primary key: {table}')
                foreign = {(row[_piping_reference_rc3('rc3:b3112.evidence_store:135:30')], row[_piping_reference_rc3('rc3:b3112.evidence_store:135:37')], row[_piping_reference_rc3('rc3:b3112.evidence_store:135:44')], row[_piping_reference_rc3('rc3:b3112.evidence_store:135:51')]) for row in db.execute(f'PRAGMA foreign_key_list({table})')}
                required = {('b31_evidence_snapshot', col, col, i) for i, col in enumerate(('namespace', 'project_id', 'snapshot_id'))}
                if foreign != (required if table in ('b31_evidence_item', 'b31_evidence_audit') else set()):
                    raise ValueError(f'Incompatible project snapshot foreign key: {table}')
            versions = db.execute('SELECT version FROM b31_evidence_schema').fetchall()
            if len(versions) != 1 or type(versions[0][0]) is not int or versions[0][0] != 1:
                raise ValueError('Unsupported evidence schema version')
        except (sqlite3.Error, ValueError) as error:
            raise self._fail(operation, 'schema', keys, error) from error

    def migrate(self):
        """Atomically initialize schema 1, or verify it. No old payload is inferred."""
        with self._connection('migrate', write=True) as db:
            existing = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if 'b31_evidence_schema' in existing:
                self._schema(db, 'migrate', {})
                return False
            if existing.intersection(_COLUMNS):
                raise self._fail('migrate', 'schema', {}, ValueError('Reserved evidence tables exist without a schema marker'))
            db.execute('CREATE TABLE b31_evidence_schema(version INTEGER NOT NULL CHECK(version=1),installed_at TEXT NOT NULL)')
            db.execute('CREATE TABLE b31_evidence_snapshot(\n                namespace TEXT NOT NULL,project_id TEXT NOT NULL,snapshot_id TEXT NOT NULL,\n                payload TEXT NOT NULL,payload_sha256 TEXT NOT NULL,recorded_at TEXT NOT NULL,\n                PRIMARY KEY(namespace,project_id,snapshot_id))')
            db.execute('CREATE TABLE b31_evidence_item(\n                namespace TEXT NOT NULL,project_id TEXT NOT NULL,snapshot_id TEXT NOT NULL,evidence_id TEXT NOT NULL,\n                payload TEXT NOT NULL,payload_sha256 TEXT NOT NULL,recorded_at TEXT NOT NULL,\n                PRIMARY KEY(namespace,project_id,snapshot_id,evidence_id),\n                FOREIGN KEY(namespace,project_id,snapshot_id) REFERENCES b31_evidence_snapshot(namespace,project_id,snapshot_id))')
            db.execute("CREATE TABLE b31_evidence_audit(\n                sequence INTEGER PRIMARY KEY AUTOINCREMENT,namespace TEXT NOT NULL,project_id TEXT NOT NULL,\n                snapshot_id TEXT NOT NULL,evidence_id TEXT,event TEXT NOT NULL CHECK(event IN ('snapshot_created','evidence_added')),\n                payload_sha256 TEXT NOT NULL,recorded_at TEXT NOT NULL,\n                FOREIGN KEY(namespace,project_id,snapshot_id) REFERENCES b31_evidence_snapshot(namespace,project_id,snapshot_id))")
            db.execute('INSERT INTO b31_evidence_schema VALUES(1,?)', (self._now(),))
            self._schema(db, 'migrate', {})
            return True

    @staticmethod
    def _now():
        return datetime.now(timezone.utc).isoformat()

    def _encode(self, value, *, snapshot_id):
        packet = dict(namespace=self._namespace, project_id=self._project_id, snapshot_id=snapshot_id, value=value)
        payload = self._codec.dumps(packet)
        return (payload, hashlib.sha256(payload.encode('utf8')).hexdigest())

    def _decode(self, row, cls, operation, keys):
        try:
            if not isinstance(row['payload'], str) or hashlib.sha256(row['payload'].encode('utf8')).hexdigest() != row['payload_sha256']:
                raise ValueError('Stored payload checksum differs')
        except (TypeError, ValueError, AttributeError, UnicodeError) as error:
            raise self._fail(operation, 'checksum', keys, error) from error
        try:
            packet = self._codec.loads(row['payload'])
            if not isinstance(packet, Mapping) or set(packet) != {'namespace', 'project_id', 'snapshot_id', 'value'}:
                raise ValueError('Stored payload is missing its binding envelope')
            value = packet['value']
            if type(value) is not cls:
                raise ValueError('Stored payload has the wrong DTO type')
        except (TypeError, ValueError, AttributeError, UnicodeError) as error:
            raise self._fail(operation, 'decode', keys, error) from error
        if packet['namespace'] != self._namespace or packet['project_id'] != self._project_id or packet['snapshot_id'] != keys['snapshot_id']:
            raise self._fail(operation, 'binding', keys, ValueError('Stored envelope conflicts with its project/snapshot/namespace key'))
        return value

    def _snapshot(self, db, snapshot_id, operation):
        keys = dict(snapshot_id=snapshot_id)
        row = db.execute('SELECT * FROM b31_evidence_snapshot WHERE namespace=? AND project_id=? AND snapshot_id=?', (self._namespace, self._project_id, snapshot_id)).fetchone()
        if row is None:
            raise KeyError(f'Unknown project snapshot: {self._project_id}/{snapshot_id}')
        value = self._decode(row, ProjectSnapshot, operation, keys)
        if value.project_id != self._project_id or value.snapshot_id != snapshot_id or value.release != self._expected_release:
            raise self._fail(operation, 'binding', keys, ValueError('Snapshot project/ID/release does not match the store'))
        return (value, row)

    def _audit(self, db, snapshot_id, evidence_id, event, digest, now):
        db.execute('INSERT INTO b31_evidence_audit(namespace,project_id,snapshot_id,evidence_id,event,payload_sha256,recorded_at)\n                    VALUES(?,?,?,?,?,?,?)', (self._namespace, self._project_id, snapshot_id, evidence_id, event, digest, now))

    def create_snapshot(self, snapshot_id, *, context=None):
        snapshot = ProjectSnapshot(self._project_id, snapshot_id, self._expected_release, {} if context is None else context)
        payload, digest = self._encode(snapshot, snapshot_id=snapshot_id)
        now = self._now()
        with self._connection('create_snapshot', write=True, snapshot_id=snapshot_id) as db:
            self._schema(db, 'create_snapshot', dict(snapshot_id=snapshot_id))
            exists = db.execute('SELECT 1 FROM b31_evidence_snapshot WHERE namespace=? AND project_id=? AND snapshot_id=?', (self._namespace, self._project_id, snapshot_id)).fetchone()
            if exists:
                old, row = self._snapshot(db, snapshot_id, 'create_snapshot')
                if row['payload'] != payload:
                    raise EvidenceConflictError('Snapshot key already has different context; create a new snapshot ID')
                return False
            db.execute('INSERT INTO b31_evidence_snapshot VALUES(?,?,?,?,?,?)', (self._namespace, self._project_id, snapshot_id, payload, digest, now))
            self._audit(db, snapshot_id, None, 'snapshot_created', digest, now)
            return True

    def get_snapshot(self, snapshot_id):
        valid_key(snapshot_id, 'snapshot_id')
        with self._connection('get_snapshot', snapshot_id=snapshot_id) as db:
            self._schema(db, 'get_snapshot', dict(snapshot_id=snapshot_id))
            return self._snapshot(db, snapshot_id, 'get_snapshot')[0]

    def put(self, evidence, *, snapshot_id):
        valid_key(snapshot_id, 'snapshot_id')
        if type(evidence) is not Evidence:
            raise ValueError('put requires an Evidence DTO')
        payload, digest = self._encode(evidence, snapshot_id=snapshot_id)
        now = self._now()
        keys = dict(snapshot_id=snapshot_id, evidence_id=evidence.evidence_id)
        with self._connection('put', write=True, **keys) as db:
            self._schema(db, 'put', keys)
            self._snapshot(db, snapshot_id, 'put')
            row = db.execute('SELECT * FROM b31_evidence_item WHERE namespace=? AND project_id=? AND snapshot_id=? AND evidence_id=?', (self._namespace, self._project_id, snapshot_id, evidence.evidence_id)).fetchone()
            if row:
                old = self._decode(row, Evidence, 'put', keys)
                if old.evidence_id != evidence.evidence_id:
                    raise self._fail('put', 'binding', keys, ValueError('Evidence ID conflicts with its storage key'))
                if row['payload'] != payload:
                    raise EvidenceConflictError('Evidence key already has different payload; use a new evidence ID')
                return False
            db.execute('INSERT INTO b31_evidence_item VALUES(?,?,?,?,?,?,?)', (self._namespace, self._project_id, snapshot_id, evidence.evidence_id, payload, digest, now))
            self._audit(db, snapshot_id, evidence.evidence_id, 'evidence_added', digest, now)
            return True

    def get(self, evidence_id, *, snapshot_id):
        valid_key(evidence_id, 'evidence_id')
        valid_key(snapshot_id, 'snapshot_id')
        keys = dict(snapshot_id=snapshot_id, evidence_id=evidence_id)
        with self._connection('get', **keys) as db:
            self._schema(db, 'get', keys)
            self._snapshot(db, snapshot_id, 'get')
            row = db.execute('SELECT * FROM b31_evidence_item WHERE namespace=? AND project_id=? AND snapshot_id=? AND evidence_id=?', (self._namespace, self._project_id, snapshot_id, evidence_id)).fetchone()
            if row is None:
                return None
            value = self._decode(row, Evidence, 'get', keys)
            if value.evidence_id != evidence_id:
                raise self._fail('get', 'binding', keys, ValueError('Evidence ID conflicts with its storage key'))
            return value

    def list_evidence_ids(self, *, snapshot_id):
        valid_key(snapshot_id, 'snapshot_id')
        with self._connection('list_evidence_ids', snapshot_id=snapshot_id) as db:
            self._schema(db, 'list_evidence_ids', dict(snapshot_id=snapshot_id))
            self._snapshot(db, snapshot_id, 'list_evidence_ids')
            return tuple((row[0] for row in db.execute('SELECT evidence_id FROM b31_evidence_item\n                WHERE namespace=? AND project_id=? AND snapshot_id=? ORDER BY evidence_id', (self._namespace, self._project_id, snapshot_id))))

    def audit_log(self, *, snapshot_id):
        """See the public API and extraction documentation."""
        valid_key(snapshot_id, 'snapshot_id')
        with self._connection('audit_log', snapshot_id=snapshot_id) as db:
            self._schema(db, 'audit_log', dict(snapshot_id=snapshot_id))
            self._snapshot(db, snapshot_id, 'audit_log')
            return tuple((dict(row) for row in db.execute('SELECT * FROM b31_evidence_audit\n                WHERE namespace=? AND project_id=? AND snapshot_id=? ORDER BY sequence', (self._namespace, self._project_id, snapshot_id))))
