"""Append-only historical report archive, separate from executable reports."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import base64, hashlib, json, sqlite3
from .historical_codec import HistoricalDocument, decode_historical, strict_json, verify_historical_view
from .codec import native_codec
from .report_store import valid_key
_COLUMNS = _piping_reference('b3112.historical_store:11:9')

def digest(value):
    return hashlib.sha256(value.encode('utf8')).hexdigest()

class HistoricalReportStore:

    def __init__(self, database, *, namespace, project_id, read_only=False):
        for name, value in (('namespace', namespace), ('project_id', project_id)):
            valid_key(value, name)
        if type(read_only) is not bool:
            raise ValueError('read_only requires bool')
        self.database = Path(database).resolve()
        self.namespace = namespace
        self.project_id = project_id
        self.read_only = read_only

    def _connect(self, write=False):
        if write and self.read_only:
            raise ValueError('Historical archive is read-only')
        if not write and (not self.database.exists()):
            raise FileNotFoundError(self.database)
        return sqlite3.connect(self.database if write else self.database.as_uri() + '?mode=ro', uri=not write)

    def _schema(self, db):
        if db.execute('SELECT version FROM b31_history_schema').fetchall() != [(_piping_reference_rc3('rc3:b3112.historical_store:29:78'),)]:
            raise ValueError('Unsupported historical archive schema')
        for table, expected in _COLUMNS.items():
            columns = db.execute(f'PRAGMA table_info({table})').fetchall()
            if tuple((row[1] for row in columns)) != expected:
                raise ValueError('Historical archive column mismatch')
            primary = tuple((row[1] for row in sorted(columns, key=lambda row: row[5]) if row[5]))
            if primary != (('namespace', 'project_id', 'artifact_id') if table == 'b31_history_artifact' else ('sequence',) if table == 'b31_history_audit' else ()):
                raise ValueError('Historical archive primary key mismatch')

    def initialize(self):
        with closing(self._connect(True)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if 'b31_history_schema' in tables:
                self._schema(db)
                return False
            if tables.intersection(_COLUMNS):
                raise ValueError('Partial historical schema requires explicit repair')
            db.execute('CREATE TABLE b31_history_schema(version INTEGER NOT NULL CHECK(version=1))')
            db.execute('CREATE TABLE b31_history_artifact(\n                namespace TEXT NOT NULL,project_id TEXT NOT NULL,artifact_id TEXT NOT NULL,\n                source_locator TEXT NOT NULL,source_sha256 TEXT NOT NULL,source_format TEXT NOT NULL,\n                packet TEXT NOT NULL,packet_sha256 TEXT NOT NULL,created_at TEXT NOT NULL,\n                PRIMARY KEY(namespace,project_id,artifact_id))')
            db.execute('CREATE TABLE b31_history_audit(sequence INTEGER PRIMARY KEY,\n                namespace TEXT NOT NULL,project_id TEXT NOT NULL,artifact_id TEXT NOT NULL,\n                source_sha256 TEXT NOT NULL,recorded_at TEXT NOT NULL)')
            db.execute('INSERT INTO b31_history_schema VALUES(1)')
            self._schema(db)
            return True

    def put(self, artifact_id, document, *, source_locator):
        valid_key(artifact_id, 'artifact_id')
        valid_key(source_locator, 'source_locator')
        if not isinstance(document, HistoricalDocument):
            raise ValueError('Store a decoded HistoricalDocument, not a current ExecutionReport')
        verify_historical_view(document)
        packet = native_codec().dumps({'namespace': self.namespace, 'project_id': self.project_id, 'artifact_id': artifact_id, 'source_locator': source_locator, 'document': document})
        values = (self.namespace, self.project_id, artifact_id, source_locator, document.source_sha256, document.source_format, packet, digest(packet))
        with closing(self._connect(True)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            self._schema(db)
            row = db.execute('SELECT namespace,project_id,artifact_id,source_locator,source_sha256,source_format,packet,packet_sha256 FROM b31_history_artifact WHERE namespace=? AND project_id=? AND artifact_id=?', values[:3]).fetchone()
            if row is not None:
                if tuple(row) != values:
                    raise ValueError('Historical artifact ID already contains different data/decoder analysis')
                return False
            timestamp = datetime.now(timezone.utc).isoformat()
            db.execute('INSERT INTO b31_history_artifact VALUES(?,?,?,?,?,?,?,?,?)', (*values, timestamp))
            db.execute('INSERT INTO b31_history_audit(namespace,project_id,artifact_id,source_sha256,recorded_at) VALUES(?,?,?,?,?)', (*values[:_piping_reference_rc3('rc3:b3112.historical_store:70:143')], document.source_sha256, timestamp))
            return True

    def get(self, artifact_id):
        valid_key(artifact_id, 'artifact_id')
        with closing(self._connect()) as db:
            self._schema(db)
            row = db.execute('SELECT source_locator,source_sha256,source_format,packet,packet_sha256 FROM b31_history_artifact WHERE namespace=? AND project_id=? AND artifact_id=?', (self.namespace, self.project_id, artifact_id)).fetchone()
        if row is None:
            return None
        if digest(row[3]) != row[4]:
            raise ValueError('Historical stored packet checksum mismatch')
        decoded = native_codec().loads(row[3])
        for key, value in (('namespace', self.namespace), ('project_id', self.project_id), ('artifact_id', artifact_id), ('source_locator', row[_piping_reference_rc3('rc3:b3112.historical_store:81:136')])):
            if decoded.get(key) != value:
                raise ValueError('Historical stored identity mismatch')
        document = decoded.get('document')
        if not isinstance(document, HistoricalDocument) or document.source_sha256 != row[1] or document.source_format != row[2]:
            raise ValueError('Historical stored document metadata mismatch')
        return verify_historical_view(document)

    def list_artifacts(self):
        with closing(self._connect()) as db:
            self._schema(db)
            return [row[0] for row in db.execute('SELECT artifact_id FROM b31_history_artifact WHERE namespace=? AND project_id=? ORDER BY artifact_id', (self.namespace, self.project_id))]

    def import_packet(self, payload, *, artifact_id, source_locator, source_claims=None, expected_sha256=None, quarantine_invalid=False):
        document = decode_historical(payload, source_claims=source_claims, expected_sha256=expected_sha256, quarantine_invalid=quarantine_invalid)
        return self.put(artifact_id, document, source_locator=source_locator)

    def import_report(self, source_database, *, source_project_id, source_request_key, artifact_id, table='execution_report', source_namespace='execution', quarantine_invalid=False):
        source = Path(source_database).resolve()
        if source == self.database:
            raise ValueError('Historical source and destination must be separate databases')
        for name, value in (('source_project_id', source_project_id), ('source_request_key', source_request_key), ('source_namespace', source_namespace)):
            valid_key(value, name)
        if not source.is_file():
            raise FileNotFoundError(source)
        if table not in ('execution_report', 'bound_execution_report'):
            raise ValueError('Only explicit known report tables may be imported')
        with closing(sqlite3.connect(source.as_uri() + '?mode=ro', uri=True)) as db:
            db.execute('BEGIN')
            if table == 'execution_report':
                rows = db.execute('SELECT payload FROM execution_report WHERE project_id=? AND request_key=?', (source_project_id, source_request_key)).fetchall()
                expected = None
                release = None
            else:
                rows = db.execute('SELECT payload,payload_sha256,release FROM bound_execution_report WHERE namespace=? AND project_id=? AND request_key=?', (source_namespace, source_project_id, source_request_key)).fetchall()
                expected = rows[0][1] if len(rows) == 1 else None
                release = rows[0][2] if len(rows) == 1 else None
                if len(rows) == 1 and (not isinstance(expected, str) or len(expected) != 64 or any((c not in '0123456789abcdef' for c in expected))):
                    raise ValueError('Historical bound report requires its stored SHA256')
            if len(rows) != 1 or not isinstance(rows[0][0], str):
                raise ValueError('Expected exactly one textual historical report')
            payload = rows[0][0]
            claims = {'database': str(source), 'table': table, 'source_project_id': source_project_id, 'source_request_key': source_request_key, 'source_namespace': source_namespace if table == 'bound_execution_report' else None, 'release_row_text': release, 'source_checksum_status': 'verified_stored_payload_sha256' if expected else 'computed_row_text_sha256', 'capture_scope': 'selected_sqlite_read_transaction_row_text'}
        document = decode_historical(payload, source_claims=claims, expected_sha256=expected, quarantine_invalid=quarantine_invalid)
        value = document.value
        if isinstance(value, Mapping):
            for key, expected_value in (('project_id', source_project_id), ('request_key', source_request_key)):
                if key in value and value[key] != expected_value:
                    raise ValueError('Historical payload identity conflicts with selected source row')
            if table == 'bound_execution_report' and 'namespace' in value and (value['namespace'] != source_namespace):
                raise ValueError('Historical source namespace mismatch')
        locator = f"{source.as_posix()}#{table}/{(source_namespace if table == 'bound_execution_report' else 'archive')}/{source_project_id}/{source_request_key}"
        return self.put(artifact_id, document, source_locator=locator)
