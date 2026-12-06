"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import json
import math
from collections.abc import Mapping
from dataclasses import fields, is_dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from fractions import Fraction

class TypedCodec:
    name = 'b3112.typed'
    version = 2

    def __init__(self, types=(), *, max_depth=128):
        if type(max_depth) is not int or max_depth < 1:
            raise ValueError('max_depth must be a positive integer')
        self._legacy_field_defaults = {}
        self.max_depth = max_depth
        self._types = {}
        for cls in types:
            self.register(cls)

    def register(self, cls):
        if not isinstance(cls, type) or not (issubclass(cls, Enum) or is_dataclass(cls)):
            raise TypeError('Only explicit dataclass and Enum types may be registered')
        if is_dataclass(cls) and any((not f.init for f in fields(cls))):
            raise TypeError('DTO fields must be constructor fields')
        key = f'{cls.__module__}:{cls.__qualname__}'
        if key in self._types and self._types[key] is not cls:
            raise ValueError(f'Conflicting registered type: {key}')
        self._types[key] = cls
        return key

    @property
    def registered_types(self):
        """Explicit live registrations, never a request to import names from JSON."""
        return tuple(self._types.values())

    def _type_key(self, value):
        cls = type(value)
        key = f'{cls.__module__}:{cls.__qualname__}'
        if self._types.get(key) is not cls:
            raise TypeError(f'Unregistered DTO/Enum type: {key}')
        return key

    def dumps(self, value):
        active = set()

        def encode(obj, depth):
            if depth > self.max_depth:
                raise ValueError('Typed payload exceeds maximum depth')
            if obj is None or type(obj) in (bool, int, str):
                return obj
            if type(obj) is float:
                if not math.isfinite(obj):
                    raise ValueError('Nonfinite float in typed payload')
                return obj
            ident = id(obj)
            if ident in active:
                raise ValueError('Cyclic typed payload')
            active.add(ident)
            try:

                def sub(item):
                    return encode(item, depth + 1)
                if isinstance(obj, Enum):
                    return dict(type='enum', name=self._type_key(obj), value=sub(obj.value))
                if isinstance(obj, Decimal):
                    if not obj.is_finite():
                        raise ValueError('Nonfinite Decimal in typed payload')
                    return dict(type='decimal', value=str(obj))
                if isinstance(obj, Fraction):
                    return dict(type='fraction', numerator=obj.numerator, denominator=obj.denominator)
                if type(obj) in (date, datetime):
                    return dict(type='datetime' if type(obj) is datetime else 'date', value=obj.isoformat())
                if is_dataclass(obj) and (not isinstance(obj, type)):
                    selected_fields = fields(obj)
                    legacy = self._legacy_field_defaults.get(type(obj))
                    if legacy is not None and all((getattr(obj, name) is default for name, default in legacy[1].items())):
                        selected_fields = tuple((f for f in selected_fields if f.name in legacy[0]))
                    return dict(type='dataclass', name=self._type_key(obj), fields={f.name: sub(getattr(obj, f.name)) for f in selected_fields})
                if isinstance(obj, Mapping):
                    items = [[sub(k), sub(v)] for k, v in obj.items()]
                    return dict(type='mapping', items=items)
                if type(obj) in (list, tuple):
                    return dict(type='tuple' if type(obj) is tuple else 'list', items=[sub(v) for v in obj])
                raise TypeError(f'Unsupported typed payload: {type(obj).__name__}')
            finally:
                active.remove(ident)
        return json.dumps(dict(codec=self.name, version=self.version, payload=encode(value, 0)), ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(',', ':'))

    def loads(self, payload):

        def unique(pairs):
            out = {}
            for key, value in pairs:
                if key in out:
                    raise ValueError(f'Duplicate JSON key: {key}')
                out[key] = value
            return out

        def invalid_constant(value):
            raise ValueError(f'Invalid JSON number: {value}')
        try:
            envelope = json.loads(payload, object_pairs_hook=unique, parse_constant=invalid_constant)
        except RecursionError as exc:
            raise ValueError('Typed JSON nesting is excessive') from exc
        if not isinstance(envelope, dict) or set(envelope) != {'codec', 'version', 'payload'} or envelope['codec'] != self.name or (type(envelope['version']) is not int) or (envelope['version'] != self.version):
            raise ValueError('Unsupported typed payload envelope/version')

        def decode(obj, depth):
            if depth > self.max_depth:
                raise ValueError('Typed payload exceeds maximum depth')
            if obj is None or type(obj) in (bool, int, str):
                return obj
            if type(obj) is float and math.isfinite(obj):
                return obj
            if not isinstance(obj, dict):
                raise ValueError('Expected tagged typed value')
            kind = obj.get('type')

            def shape(*keys):
                if set(obj) != {'type', *keys}:
                    raise ValueError(f'Invalid {kind} fields')

            def sub(v):
                return decode(v, depth + 1)
            if kind in ('list', 'tuple', 'mapping'):
                shape('items')
                if not isinstance(obj['items'], list):
                    raise ValueError('Expected items list')
                if kind != 'mapping':
                    items = [sub(v) for v in obj['items']]
                    return tuple(items) if kind == 'tuple' else items
                result = {}
                for pair in obj['items']:
                    if not isinstance(pair, list) or len(pair) != 2:
                        raise ValueError('Invalid mapping entry')
                    key, value = map(sub, pair)
                    try:
                        if key in result:
                            raise ValueError('Duplicate typed mapping key')
                        result[key] = value
                    except TypeError as exc:
                        raise ValueError('Unhashable typed mapping key') from exc
                return result
            if kind in ('decimal', 'date', 'datetime'):
                shape('value')
                if type(obj['value']) is not str:
                    raise ValueError('Expected textual value')
                if kind == 'decimal':
                    value = Decimal(obj['value'])
                    if not value.is_finite():
                        raise ValueError('Nonfinite Decimal in typed payload')
                    return value
                return (datetime if kind == 'datetime' else date).fromisoformat(obj['value'])
            if kind == 'fraction':
                shape('numerator', 'denominator')
                if any((type(obj[k]) is not int for k in ('numerator', 'denominator'))) or obj['denominator'] <= 0:
                    raise ValueError('Invalid exact fraction')
                return Fraction(obj['numerator'], obj['denominator'])
            if kind in ('enum', 'dataclass'):
                shape('name', 'value' if kind == 'enum' else 'fields')
                cls = self._types.get(obj['name']) if type(obj['name']) is str else None
                if cls is None:
                    raise ValueError(f"Unregistered typed name: {obj['name']!r}")
                if kind == 'enum':
                    if not issubclass(cls, Enum):
                        raise ValueError('Registered type is not an Enum')
                    value = sub(obj['value'])
                    if isinstance(value, Enum) and (not any((member.value is value for member in cls))):
                        raise ValueError('Enum value belongs to a different typed domain')
                    return cls(value)
                if not is_dataclass(cls):
                    raise ValueError(_piping_reference_rc3('rc3:b3112.codec:167:58'))
                values = obj['fields']
                expected_fields = {f.name for f in fields(cls)}
                legacy = self._legacy_field_defaults.get(cls)
                if isinstance(values, dict) and legacy is not None and (set(values) == legacy[0]):
                    values = {**values, **legacy[_piping_reference_rc3('rc3:b3112.codec:172:46')]}
                if not isinstance(values, dict) or set(values) != expected_fields:
                    raise ValueError('DTO field set differs from registered schema')
                return cls(**{key: sub(value) for key, value in values.items()})
            raise ValueError(f'Unknown typed value tag: {kind!r}')
        return decode(envelope['payload'], 0)

def native_codec(*, max_depth=128):
    """Register the checked-in native DTO/Enum allowlist, without JSON-led imports.

    Custom/external DTOs remain explicit opt-in through codec.register().
    """
    from importlib import import_module
    from .native_registry import NATIVE_TYPES
    codec = TypedCodec(max_depth=max_depth)
    for module_name, names in NATIVE_TYPES:
        module = import_module(module_name)
        for name in names:
            cls = getattr(module, name)
            if cls.__module__ != module_name:
                raise ValueError('Native type registry identity mismatch')
            codec.register(cls)
    from .ip33_pipe_bend import BendResult
    codec._legacy_field_defaults[BendResult] = (frozenset(_piping_reference('b3112.codec:198:56')), dict(design_input=None, centerline_radius=None, finished_walls=None, tangent_equation=None))
    return codec
