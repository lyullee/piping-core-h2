"""SQLite key reservation, result reuse and explicit fenced recovery.

A database transaction cannot promise exactly-once external effects. Running
owners are never timed out/restarted automatically. Recovery is a caller's
recorded declaration and fences publication by the prior owner.
"""

from b3112._reference_data import reference_literal as _piping_reference
from contextlib import closing,contextmanager
from datetime import datetime,timezone
import hashlib,json,sqlite3
from pathlib import Path
from .execution_identity import canonical,validate_identity
from .report_store import valid_key

SCHEMA=1

class ExecutionKeyError(ValueError):
    def __init__(self,code,scope,detail):
        self.context=dict(code=code,storage_mode=scope[0],namespace=scope[1],project_id=scope[2],request_key=scope[3])
        super().__init__(f'{code}: {detail}')

def now():return datetime.now(timezone.utc).isoformat()
def digest(value):return hashlib.sha256(value.encode('utf8')).hexdigest()

@contextmanager
def transaction(database):
    with closing(sqlite3.connect(database,timeout=30)) as db:
        try:db.execute('BEGIN IMMEDIATE');yield db;db.commit()
        except BaseException:db.rollback();raise

def schema(db):
    db.execute('CREATE TABLE IF NOT EXISTS b31_request_schema(version INTEGER NOT NULL)')
    rows=db.execute('SELECT version FROM b31_request_schema').fetchall()
    if not rows:db.execute('INSERT INTO b31_request_schema VALUES (?)',(SCHEMA,))
    elif rows!=[(SCHEMA,)]:raise ValueError('Unsupported execution request schema; explicit migration is required')
    db.execute('''CREATE TABLE IF NOT EXISTS b31_execution_request(
        storage_mode TEXT NOT NULL,namespace TEXT NOT NULL,project_id TEXT NOT NULL,request_key TEXT NOT NULL,
        request_sha256 TEXT NOT NULL,identity_json TEXT NOT NULL,state TEXT NOT NULL,
        owner TEXT NOT NULL,revision INTEGER NOT NULL,started_at TEXT NOT NULL,updated_at TEXT NOT NULL,
        provider_started INTEGER NOT NULL DEFAULT 0,all_started_keyed INTEGER NOT NULL DEFAULT 1,
        report_packet TEXT,report_sha256 TEXT,PRIMARY KEY(storage_mode,namespace,project_id,request_key))''')
    db.execute('''CREATE TABLE IF NOT EXISTS b31_execution_recovery(
        sequence INTEGER PRIMARY KEY,storage_mode TEXT NOT NULL,namespace TEXT NOT NULL,project_id TEXT NOT NULL,request_key TEXT NOT NULL,
        revision INTEGER NOT NULL,prior_owner TEXT NOT NULL,recorded_at TEXT NOT NULL,evidence TEXT NOT NULL)''')
    expected=_piping_reference('b3112.execution_requests:44:13')
    columns=db.execute('PRAGMA table_info(b31_execution_request)').fetchall()
    if tuple(row[1] for row in columns)!=expected or tuple(row[1] for row in columns if row[5])!=expected[:4]:
        raise ValueError('Execution reservation columns/primary key differ; explicit migration is required')

def row_for(db,scope):
    db.row_factory=sqlite3.Row
    row=db.execute('SELECT * FROM b31_execution_request WHERE storage_mode=? AND namespace=? AND project_id=? AND request_key=?',scope).fetchone()
    return dict(row) if row is not None else None

def verify(row):
    identity=json.loads(row['identity_json']);validate_identity(identity)
    if identity['sha256']!=row['request_sha256']:raise ValueError('Reservation identity checksum mismatch')
    if row['state'] not in ('running','completed','failed','retry_ready'):raise ValueError('Unknown reservation state')
    valid_key(row['owner'],'reservation owner')
    if type(row['revision']) is not int or row['revision']<1 or row['provider_started'] not in _piping_reference('b3112.execution_requests:60:95') or row['all_started_keyed'] not in _piping_reference('b3112.execution_requests:60:136'):
        raise ValueError('Invalid reservation revision/effect flags')
    if row['state']=='completed':
        if not isinstance(row['report_packet'],str) or digest(row['report_packet'])!=row['report_sha256']:raise ValueError('Reservation report checksum mismatch')
    return identity

def claim(database,scope,identity,owner):
    for name,value in zip(('storage_mode','namespace','project_id','request_key'),scope):valid_key(value,name)
    validate_identity(identity)
    with transaction(database) as db:
        schema(db);row=row_for(db,scope)
        if row is not None:
            verify(row)
            if row['request_sha256']!=identity['sha256']:raise ExecutionKeyError('REQUEST_KEY_CONFLICT',scope,'Key is bound to different typed inputs, release, codec or implementation')
            if row['state']=='completed':return {'reused':True,'row':row}
            if row['state']!='retry_ready':raise ExecutionKeyError('REQUEST_IN_PROGRESS' if row['state']=='running' else 'REQUEST_RECOVERY_REQUIRED',scope,'Inspect the owner/attempt and explicitly reconcile before retrying')
            revision=row['revision']+1
            db.execute('UPDATE b31_execution_request SET state=?,owner=?,revision=?,started_at=?,updated_at=? WHERE storage_mode=? AND namespace=? AND project_id=? AND request_key=?',('running',owner,revision,now(),now(),*scope))
        else:
            
            table='execution_report' if scope[0]=='archive' else 'bound_execution_report'
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(table,)).fetchone():
                query=('SELECT 1 FROM execution_report WHERE project_id=? AND request_key=?' if table=='execution_report' else
                       'SELECT 1 FROM bound_execution_report WHERE namespace=? AND project_id=? AND request_key=?')
                if db.execute(query,scope[2:] if table=='execution_report' else scope[1:]).fetchone():raise ExecutionKeyError('LEGACY_UNRESERVED_KEY',scope,'Existing report has no typed request binding; use a new key or explicit migration')
            revision=1
            db.execute('INSERT INTO b31_execution_request(storage_mode,namespace,project_id,request_key,request_sha256,identity_json,state,owner,revision,started_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                (*scope,identity['sha256'],canonical(identity),'running',owner,revision,now(),now()))
        return {'reused':False,'owner':owner,'revision':revision}

def owned(db,scope,owner,revision):
    row=row_for(db,scope)
    if row is None or row['owner']!=owner or row['revision']!=revision or row['state']!='running':
        raise ExecutionKeyError('REQUEST_OWNER_FENCED',scope,'Reservation ownership changed; publication is refused')
    verify(row);return row

def publish(db,scope,owner,revision,packet):
    owned(db,scope,owner,revision)
    db.execute('UPDATE b31_execution_request SET state=?,report_packet=?,report_sha256=?,updated_at=? WHERE storage_mode=? AND namespace=? AND project_id=? AND request_key=?',
        ('completed',packet,digest(packet),now(),*scope))

def fail(database,scope,owner,revision):
    with transaction(database) as db:
        row=row_for(db,scope)
        if row and row['owner']==owner and row['revision']==revision and row['state']=='running':
            db.execute('UPDATE b31_execution_request SET state=?,updated_at=? WHERE storage_mode=? AND namespace=? AND project_id=? AND request_key=?',('failed',now(),*scope))

def provider_started(database,scope,owner,revision,*,keyed):
    with transaction(database) as db:
        row=owned(db,scope,owner,revision)
        db.execute('UPDATE b31_execution_request SET provider_started=1,all_started_keyed=?,updated_at=? WHERE storage_mode=? AND namespace=? AND project_id=? AND request_key=?',
            (int(bool(row['all_started_keyed']) and keyed),now(),*scope))

def inspect_request(database,*,storage_mode='archive',namespace='execution',project_id,request_key):
    if storage_mode not in ('archive','execution'):raise ValueError('Unknown storage mode')
    scope=(storage_mode,namespace if storage_mode=='execution' else 'archive',project_id,request_key)
    for name,value in zip(('storage_mode','namespace','project_id','request_key'),scope):valid_key(value,name)
    path=Path(database).resolve()
    if not path.exists():return None
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='b31_execution_request'").fetchone():return None
        row=row_for(db,scope)
    if row is not None:verify(row)
    return row

def list_recoveries(database,*,storage_mode='archive',namespace='execution',project_id,request_key):
    inspect_request(database,storage_mode=storage_mode,namespace=namespace,project_id=project_id,request_key=request_key)
    path=Path(database).resolve()
    if not path.exists():return []
    scope=(storage_mode,namespace if storage_mode=='execution' else 'archive',project_id,request_key)
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='b31_execution_recovery'").fetchone():return []
        db.row_factory=sqlite3.Row
        rows=db.execute('SELECT * FROM b31_execution_recovery WHERE storage_mode=? AND namespace=? AND project_id=? AND request_key=? ORDER BY sequence',scope).fetchall()
    return [{**dict(row),'evidence':json.loads(row['evidence'])} for row in rows]

def recover_request(database,*,storage_mode='archive',namespace='execution',project_id,request_key,expected_owner,expected_revision,
                    owner_stopped_confirmed,reason,evidence_reference,allow_provider_reinvoke=False):
    scope=(storage_mode,namespace if storage_mode=='execution' else 'archive',project_id,request_key)
    for name,value in zip(('storage_mode','namespace','project_id','request_key'),scope):valid_key(value,name)
    if storage_mode not in ('archive','execution'):raise ValueError('Unknown storage mode')
    for name,value in (('expected_owner',expected_owner),('reason',reason),('evidence_reference',evidence_reference)):valid_key(value,name)
    if type(expected_revision) is not int or expected_revision<1 or owner_stopped_confirmed is not True or type(allow_provider_reinvoke) is not bool:
        raise ValueError('Recovery requires the explicit observed revision and stopped-owner declaration')
    path=Path(database).resolve()
    if not path.exists():raise FileNotFoundError(path)
    with transaction(path) as db:
        row=row_for(db,scope)
        if row is None:raise ExecutionKeyError('REQUEST_NOT_FOUND',scope,'No reservation exists')
        verify(row)
        if row['owner']!=expected_owner or row['revision']!=expected_revision or row['state'] not in ('running','failed'):
            raise ExecutionKeyError('REQUEST_RECOVERY_CONFLICT',scope,'Owner, revision or state changed')
        if row['provider_started'] and not row['all_started_keyed'] and not allow_provider_reinvoke:
            raise ExecutionKeyError('EXTERNAL_EFFECTS_UNRESOLVED',scope,'A non-keyed provider may have run; explicit reconciliation/reinvoke authorization is required')
        evidence=canonical(dict(reason=reason,evidence_reference=evidence_reference,owner_stopped_confirmed=True,
            allow_provider_reinvoke=allow_provider_reinvoke,authority_status='caller_declaration_not_authenticated'))
        db.execute('INSERT INTO b31_execution_recovery(storage_mode,namespace,project_id,request_key,revision,prior_owner,recorded_at,evidence) VALUES(?,?,?,?,?,?,?,?)',(*scope,row['revision'],row['owner'],now(),evidence))
        db.execute('UPDATE b31_execution_request SET state=?,revision=revision+1,updated_at=? WHERE storage_mode=? AND namespace=? AND project_id=? AND request_key=?',('retry_ready',now(),*scope))
    return inspect_request(path,storage_mode=storage_mode,namespace=namespace,project_id=project_id,request_key=request_key)
