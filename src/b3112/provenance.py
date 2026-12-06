"""Owned source metadata that preserves ordinary dict/list value semantics."""
from collections.abc import Mapping
from copy import deepcopy
from dataclasses import fields, is_dataclass
from functools import wraps
import hashlib

class ProvenanceIdentity:
    """Compare every typed field while retaining a DTO's ordinary equality rules."""

    @property
    def provenance_sha256(self):
        return provenance_sha256(self)

    def same_provenance(self, other):
        return type(other) is type(self) and self.provenance_sha256 == other.provenance_sha256

class SourceSnapshot(Mapping):
    """See the public API and extraction documentation."""
    __slots__ = ('_values',)

    def __init__(self, values):
        if not isinstance(values, Mapping):
            raise ValueError('Source metadata must be a mapping')
        self._values = deepcopy(dict(values))

    def __getitem__(self, key):
        return deepcopy(self._values[key])

    def __iter__(self):
        return iter(self._values)

    def __len__(self):
        return len(self._values)

    def __deepcopy__(self, memo):
        return self

    def __repr__(self):
        return f'SourceSnapshot({self._values!r})'

def owned_record(cls):
    """See the public API and extraction documentation."""
    if not is_dataclass(cls) or not cls.__dataclass_params__.frozen:
        raise TypeError('owned_record requires a frozen dataclass')
    if '__getattribute__' in cls.__dict__:
        raise TypeError('A custom field reader requires an explicit ownership policy')
    names = frozenset((f.name for f in fields(cls)))
    initialize = cls.__init__
    read = cls.__getattribute__

    @wraps(initialize)
    def owned_init(self, *args, **kwargs):
        initialize(self, *deepcopy(args), **deepcopy(kwargs))
        for name in names:
            object.__setattr__(self, name, deepcopy(read(self, name)))
        object.__setattr__(self, '_owned_record_ready', True)

    def owned_getattribute(self, name):
        value = read(self, name)
        if name in names and read(self, '__dict__').get('_owned_record_ready', False):
            return deepcopy(value)
        return value
    cls.__init__ = owned_init
    cls.__getattribute__ = owned_getattribute
    return cls

def provenance_sha256(value):
    """Hash complete typed declared evidence, separately from numeric equality.

    A matching digest identifies the same declared payload, not source authority,
    engineering approval, or a cryptographic signature from a publisher.
    """
    from .codec import native_codec
    return hashlib.sha256(native_codec().dumps(value).encode('utf8')).hexdigest()
