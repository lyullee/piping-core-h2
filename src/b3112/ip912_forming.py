"""Written procedure and finished-product review under IP-9.12."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from .enum_contracts import coerce_enum
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from typing import Mapping
from .ip34_design_evidence import Finding

class Operation(str, Enum):
    BENDING = 'bending'
    FORMING = 'forming'
BENDING_ITEMS = _piping_reference('b3112.ip912_forming:18:16')
FORMING_ITEMS = _piping_reference('b3112.ip912_forming:25:16')

@owned_record
@dataclass(frozen=True)
class ProcedureItem:
    applicable: bool | None = None
    addressed: bool | None = None

@owned_record
@dataclass(frozen=True)
class FormingEvidence:
    written_procedure_followed: bool | None = None
    gr39_met: bool | None = None
    gr391_heat_treatment_met: bool | None = None
    crack_and_buckle_free: bool | None = None
    temperature_range_suitable: bool | None = None
    finished_minimum_wall: Decimal | None = None
    design_required_wall: Decimal | None = None

def _check(name, clause, page, value):
    if value is not None and type(value) is not bool:
        raise ValueError(f'{name} must be bool or None')
    return Finding(name, clause, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], page)

def review_forming_procedure(operation: Operation, evidence: FormingEvidence, items: Mapping[str, ProcedureItem]) -> tuple[Finding, ...]:
    """Review applicable written-procedure items and measured finished wall in common units."""
    operation = coerce_enum(Operation, operation, field='operation')
    bending = operation is Operation.BENDING
    names = BENDING_ITEMS if bending else FORMING_ITEMS
    _validate_inputs(evidence, items)
    if (unknown := (items.keys() - set(names))):
        raise ValueError(f'Unknown procedure items: {sorted(unknown)}')
    page = 125 if bending else 126
    clause = 'IP-9.12(a)' if bending else 'IP-9.12(b)'
    checks = [_check('gr39_met', 'IP-9.12', _piping_reference_rc3('rc3:b3112.ip912_forming:62:38'), evidence.gr39_met), _check('written_procedure_followed', clause, _piping_reference_rc3('rc3:b3112.ip912_forming:63:53'), evidence.written_procedure_followed), _check('gr391_heat_treatment_met', 'IP-9.12(c)', _piping_reference_rc3('rc3:b3112.ip912_forming:64:57'), evidence.gr391_heat_treatment_met)]
    if bending:
        checks.append(_check('crack_and_buckle_free', clause, page, evidence.crack_and_buckle_free))
    else:
        checks.append(_check('temperature_range_suitable', clause, page, evidence.temperature_range_suitable))
        actual, required = (evidence.finished_minimum_wall, evidence.design_required_wall)
        for name, value in (('finished_minimum_wall', actual), ('design_required_wall', required)):
            if value is not None and (not isinstance(value, Decimal) or not value.is_finite() or value < 0 or (name == 'design_required_wall' and value == 0)):
                raise ValueError(f'Invalid {name}')
        checks.append(_check('finished_wall_within_design', clause, page, None if actual is None or required is None else actual >= required))
    for i, name in enumerate(names, 1):
        item = items.get(name, ProcedureItem())
        if item.applicable is not None and type(item.applicable) is not bool:
            raise ValueError(f'{name}.applicable must be bool or None')
        item_clause = f'{clause}({i})'
        if item.applicable is False:
            checks.append(Finding(name, item_clause, 'not_applicable', page))
        else:
            checks.append(_check(name, item_clause, page, item.addressed if item.applicable else None))
    return tuple(checks)

def _validate_inputs(evidence, items):
    """Validate supplied facts before selecting active requirements."""
    if type(evidence) is not FormingEvidence:
        raise ValueError('Provide a native FormingEvidence')
    for name in _piping_reference('b3112.ip912_forming:101:16'):
        value = getattr(evidence, name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{name} must be bool or None')
    for name in ('finished_minimum_wall', 'design_required_wall'):
        value = getattr(evidence, name)
        if value is not None and (type(value) is not Decimal or not value.is_finite() or value < 0 or (name == 'design_required_wall' and value == 0)):
            raise ValueError(f'Invalid {name}')
    if not isinstance(items, Mapping):
        raise ValueError('Procedure items require a mapping')
    for name, item in items.items():
        if not isinstance(name, str) or isinstance(name, Enum) or (not name.strip()):
            raise ValueError('Procedure item keys require nonempty string roles')
        if type(item) is not ProcedureItem:
            raise ValueError('Provide native ProcedureItem values')
        for field in ('applicable', 'addressed'):
            value = getattr(item, field)
            if value is not None and type(value) is not bool:
                raise ValueError(f'{name}.{field} must be bool or None')

def validate_stored_case(case):
    """Recompute declared procedure findings without asserting actual qualification."""
    if case.get('wrapper') != 'review_ip_forming_procedure':
        return
    from .codec import native_codec
    inputs, args, payload = (case.get('inputs'), case.get('args', ()), case.get('result'))
    names = ('operation', 'evidence', 'items')
    if not isinstance(inputs, Mapping) or not isinstance(args, (tuple, list)) or len(args) > 3 or set(inputs) - set(names) or set(names[:len(args)]) & set(inputs) or case.get('provider_bindings') or (case.get('clause_id') != 'IP-9.12') or (not isinstance(payload, Mapping)):
        raise ValueError('Stored forming input/source/result shape is invalid')
    values = {**dict(zip(names, args)), **inputs}
    if set(values) != set(names):
        raise ValueError('Stored forming case lacks required arguments')
    expected = review_forming_procedure(**values)
    if native_codec().dumps(payload.get('findings')) != native_codec().dumps(expected):
        raise ValueError('Stored forming findings contradict declared inputs')
    sources = payload.get('source_lines')
    if not isinstance(sources, Mapping) or not sources.get('IP-9.12') or (not isinstance(payload.get('rule_evidence'), (tuple, list))):
        raise ValueError('Stored forming result lacks applicable source evidence')
