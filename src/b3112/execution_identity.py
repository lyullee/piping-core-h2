"""Declared runtime/build and exact typed request identity, without qualification."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from collections.abc import Mapping
import hashlib, json, platform, sqlite3, sys, types
import decimal
from pathlib import Path
from .codec import native_codec, TypedCodec

def sha(text):
    return hashlib.sha256(text.encode('utf8')).hexdigest()

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)

def _code(code):

    def literal(value):
        if isinstance(value, types.CodeType):
            return {'code': _code(value)}
        if value is None or type(value) in (str, int, bool):
            return value
        if type(value) is float:
            return {'float': value.hex()}
        if type(value) is complex:
            return {'complex': (value.real.hex(), value.imag.hex())}
        if type(value) is bytes:
            return {'bytes': value.hex()}
        if value is Ellipsis:
            return {'ellipsis': True}
        if isinstance(value, tuple):
            return {'tuple': [literal(item) for item in value]}
        if isinstance(value, frozenset):
            return {'frozenset': sorted((literal(item) for item in value), key=canonical)}
        raise TypeError('Callable contains unsupported live code constants')
    return dict(bytecode=code.co_code.hex(), constants=[literal(value) for value in code.co_consts], names=code.co_names, varnames=code.co_varnames, freevars=code.co_freevars, cellvars=code.co_cellvars, argcount=code.co_argcount, posonlyargcount=code.co_posonlyargcount, kwonlyargcount=code.co_kwonlyargcount, flags=code.co_flags, exceptiontable=code.co_exceptiontable.hex())

def callable_identity(operation):
    target = getattr(operation, '__func__', operation)
    code = getattr(target, '__code__', None)
    return dict(module=getattr(target, '__module__', type(target).__module__), qualified_name=getattr(target, '__qualname__', type(target).__qualname__), code_sha256=sha(canonical(_code(code))) if isinstance(code, types.CodeType) else None, capture_scope='python_code_only_not_globals_closures_or_hidden_state')

def engine_identity():
    units = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(Path(__file__).resolve().parent.glob('*.py'))}
    context = decimal.getcontext()
    body = dict(schema=1, api_contract='b3112.python/1', python_implementation=sys.implementation.name, python_version=platform.python_version(), sqlite_version=sqlite3.sqlite_version, python_build=sys.version, platform_system=platform.system(), platform_release=platform.release(), optimize=sys.flags.optimize, bytecode_cache_tag=sys.implementation.cache_tag, machine=platform.machine(), byte_order=sys.byteorder, mpdecimal_version=decimal.__libmpdec_version__, decimal_context={**{name: getattr(context, name) for name in ('prec', 'rounding', 'Emin', 'Emax', 'capitals', 'clamp')}, 'traps': {kind.__name__: enabled for kind, enabled in context.traps.items()}}, code_units=units, qualification_status='not_evaluated')
    return {**body, 'sha256': sha(canonical(body))}

def replay_codec(codec=None):
    result = native_codec(max_depth=codec.max_depth if isinstance(codec, TypedCodec) else 128)
    if isinstance(codec, TypedCodec):
        for cls in codec.registered_types:
            result.register(cls)
    return result

def codec_identity(codec):
    if codec is None:
        return dict(format='legacy_json', name=None, version=None)
    return dict(format='explicit_codec', name=getattr(codec, 'name', None), version=getattr(codec, 'version', None), implementation=callable_identity(type(codec).dumps), max_depth=getattr(codec, 'max_depth', None), registered_types=sorted((f'{cls.__module__}:{cls.__qualname__}' for cls in codec.registered_types)) if isinstance(codec, TypedCodec) else [])

def build_identity(snapshot, requests, wrappers, route_rows, *, codec=None, providers=None, typed=True):
    cache = replay_codec(codec)
    engine = engine_identity()
    release = dict(edition=snapshot.edition, document_sha256=snapshot.sha256, catalog_sha256=snapshot.verified_catalog_sha256, staging_sha256=getattr(snapshot, 'verified_staging_sha256', None))
    cases = [dict(case_id=case_id, clause_id=request.clause_id, table_label=request.table_label, wrapper=request.wrapper, args=request.args, inputs=request.inputs) for case_id, request in requests.items()]
    body = dict(schema=1, release=release, engine=engine, route_rows_sha256=sha(cache.dumps(route_rows)), wrappers={name: callable_identity(wrapper) for name, wrapper in wrappers.items()}, codec=codec_identity(codec), request_order_policy='exact_typed_case_and_mapping_order', engineering_approval='not_evaluated')
    if typed:
        try:
            body['requests_sha256'] = sha(cache.dumps(cases))
        except (TypeError, ValueError, RecursionError) as error:
            raise TypeError('Project inputs require a replayable typed declaration; register custom DTO/Enum types explicitly and inject live engines using ProviderRef') from error
    body['sha256'] = sha(canonical(body))
    return (body, cache)

def validate_identity(value):
    if not isinstance(value, Mapping) or value.get('schema') != 1 or type(value.get('schema')) is not int:
        raise ValueError('Unsupported execution identity schema')
    body = dict(value)
    digest = body.pop('sha256', None)
    if digest != sha(canonical(body)):
        raise ValueError('Execution identity checksum mismatch')
    engine = dict(value['engine'])
    engine_digest = engine.pop('sha256', None)
    if engine_digest != sha(canonical(engine)) or engine.get('qualification_status') != 'not_evaluated':
        raise ValueError('Engine identity mismatch')
    if value.get('engineering_approval') != 'not_evaluated':
        raise ValueError(_piping_reference_rc3('rc3:b3112.execution_identity:86:75'))
    return value
