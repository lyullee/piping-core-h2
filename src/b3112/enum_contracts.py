"""Explicit Enum lookup boundaries and constructor descriptions.

Native Enum constructors keep Python's behavior. Consumers that accept exact
literal values use coerce_enum to reject a foreign Enum before its string value
can erase the domain. No case folding, whitespace trimming, or type inference
is performed here.
"""
from enum import Enum
from inspect import signature


def reject_foreign_enum(enum_type, value, *, field='value'):
    """Preserve a value after checking an explicitly declared Enum domain."""
    if not isinstance(enum_type, type) or not issubclass(enum_type, Enum):
        raise TypeError('enum_type must be an explicit Enum class')
    if isinstance(value, Enum) and not isinstance(value, enum_type):
        raise TypeError(f'{field} requires {enum_type.__module__}.{enum_type.__qualname__}; '
                        f'got {type(value).__module__}.{type(value).__qualname__}')
    return value


def coerce_enum(enum_type, value, *, field='value'):
    """Accept the declared Enum or its exact native lookup literal.

Invalid ordinary values retain the native constructor's exception behavior.
Foreign Enum objects raise TypeError even when they share an accepted token.
"""
    return enum_type(reject_foreign_enum(enum_type, value, field=field))


def enum_constructor_schema(enum_type):
    """Describe value lookup without mistaking signature binding for a call.

This describes native value lookup and coerce_enum separately. Consumers with
an Enum-only contract remain Enum-only; this schema does not widen those APIs.
"""
    reject_foreign_enum(enum_type, None)
    if not enum_type.__members__:
        raise ValueError('A value-lookup schema requires an Enum with members')
    members={name:member.value for name,member in enum_type.__members__.items()}
    if any(type(value) not in (str,int,float,bool,type(None)) for value in members.values()):
        raise TypeError('Constructor schemas describe primitive-valued Enum domains')
    inspected=signature(enum_type)
    try:
        inspected.bind()
        bind_accepts_no_args=True
    except TypeError:
        bind_accepts_no_args=False
    return dict(schema_version=1,kind='enum_value_lookup',
        domain=f'{enum_type.__module__}:{enum_type.__qualname__}',
        members=members,values=[member.value for member in enum_type],
        native_constructor=dict(value_required=True,accepts_no_arguments=False,
            positional_value=True,keyword_value=True,inspection_signature=str(inspected),
            inspection_bind_accepts_no_arguments=bind_accepts_no_args,
            signature_binding_proves_construction=False,
            foreign_enum_policy='Python native value equality; may accept a different string Enum'),
        coerce_enum=dict(contract_version=1,foreign_enum_policy='reject',
            literal_normalization='none',exact_domain_or_native_literal=True,
            foreign_enum_error='TypeError',invalid_literal_error='native constructor error'),
        compatibility='Existing tokens and native Enum constructors are unchanged; consumer-level domain checks are explicit.')
