"""Evidence checks for IP-3.4.3(h) and IP-3.4.4."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass, fields

@owned_record
@dataclass(frozen=True)
class Finding:
    field: str
    clause: str
    status: str
    pdf_page: int = _piping_reference_rc3('rc3:b3112.ip34_design_evidence:15:20')

@owned_record
@dataclass(frozen=True)
class BranchDesignEvidence:
    external_forces_and_movements_addressed: bool | None = None
    small_branch_from_large_run: bool | None = None
    flexibility_provided: bool | None = None
    separate_analysis_on_stiffer_run: bool | None = None
    junction_linear_and_angular_movement_established: bool | None = None
    directly_welded: bool | None = None
    branch_size_approaches_run: bool | None = None
    repetitive_stress_expected: bool | None = None
    stiffeners_credited_as_reinforcement: bool | None = None
    ribs_or_gussets_used_for_pressure_strengthening: bool | None = None
    ip382_qualified: bool | None = None
    meets_ip34b: bool | None = None

@owned_record
@dataclass(frozen=True)
class HeaderIdentification:
    design_pressure_established_and_marked: bool | None = None
    design_temperature_established_and_marked: bool | None = None
    b3112_symbol_marked: bool | None = None
    manufacturer_name_or_trademark_marked: bool | None = None

def _validate(evidence, expected_type):
    if type(evidence) is not expected_type:
        raise ValueError(f'evidence must be a native {expected_type.__name__}')
    for field in fields(evidence):
        value = getattr(evidence, field.name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field.name} must be bool or None')

def _finding(name, clause, value):
    return Finding(name, clause, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value])

def review_header_identification(evidence: HeaderIdentification) -> tuple[Finding, ...]:
    _validate(evidence, HeaderIdentification)
    return tuple((_finding(field.name, 'IP-3.4.3(h)', getattr(evidence, field.name)) for field in fields(evidence)))

def review_branch_design(evidence: BranchDesignEvidence) -> tuple[Finding, ...]:
    """Keep engineering judgments and advisory design choices as explicit evidence."""
    _validate(evidence, BranchDesignEvidence)
    results = [_finding('external_forces_and_movements_addressed', 'IP-3.4.4(a)', evidence.external_forces_and_movements_addressed)]

    def conditional(selector, requirement, clause):
        active = getattr(evidence, selector)
        if active is None:
            results.append(_finding(selector, clause, None))
        elif active:
            results.append(_finding(requirement, clause, getattr(evidence, requirement)))
    conditional('small_branch_from_large_run', 'flexibility_provided', 'IP-3.4.4(c)')
    conditional('separate_analysis_on_stiffer_run', 'junction_linear_and_angular_movement_established', 'IP-3.4.4(c)')
    credited = evidence.stiffeners_credited_as_reinforcement
    results.append(_finding('stiffeners_excluded_from_area', 'IP-3.4.4(d)', None if credited is None else not credited))
    conditional('ribs_or_gussets_used_for_pressure_strengthening', 'ip382_qualified', 'IP-3.4.4(d)')
    if evidence.directly_welded is None:
        results.append(_finding('directly_welded', 'IP-3.4.4(b)', None))
    elif evidence.directly_welded:
        for field, item in _piping_reference('b3112.ip34_design_evidence:84:27'):
            value = getattr(evidence, field)
            clause = f'IP-3.4.4(b)({item})'
            if value is True:
                results.append(Finding(field, clause, 'recommendation'))
            elif value is None:
                results.append(_finding(field, clause, None))
    if evidence.meets_ip34b is False:
        results.append(Finding('consider_alternative_reinforcement', 'IP-3.4.4(e)', 'recommendation'))
    elif evidence.meets_ip34b is None:
        results.append(_finding('meets_ip34b', 'IP-3.4.4(e)', None))
    return tuple(results)

def _branch_evidence_link_groups(wrapper, findings):
    if wrapper == 'review_ip_extruded_header_identification':
        return {'9944e8e6b48eae7033b4f56c': findings}
    selectors = _piping_reference('b3112.ip34_design_evidence:101:16')
    groups = {}
    for key, prefixes in selectors.items():
        selected = tuple((f for f in findings if any((f.clause.startswith(prefix) for prefix in prefixes))))
        if selected:
            groups[key] = selected
    return groups

def validate_branch_evidence_stored_case(case):
    """Replay local branch/header findings, without restricting global Finding users."""
    from collections.abc import Mapping
    from inspect import signature
    from .codec import native_codec
    handlers = {'review_ip_branch_design': (review_branch_design, 'IP-3.4.4', {_piping_reference_rc3('rc3:b3112.ip34_design_evidence:117:79')}), 'review_ip_extruded_header_identification': (review_header_identification, 'IP-3.4.3', _piping_reference('b3112.ip34_design_evidence:125:103'))}
    wrapper, payload = (case.get('wrapper'), case.get('result'))
    if wrapper not in handlers:
        if case.get('clause_id') in ('IP-3.4.4', 'IP-3.4.3') and isinstance(payload, Mapping) and isinstance(payload.get('findings'), (tuple, list)) and any((type(f) is Finding and isinstance(f.clause, str) and (f.clause.startswith('IP-3.4.4') or f.clause == 'IP-3.4.3(h)') for f in payload['findings'])):
            raise ValueError('Branch/header findings are paired with the wrong stored operation')
        return
    handler, clause, pages = handlers[wrapper]
    values, args = (case.get('inputs'), case.get('args', ()))
    if case.get('clause_id') != clause or case.get('provider_bindings') or (not isinstance(values, Mapping)) or (not isinstance(args, (tuple, list))) or (not isinstance(payload, Mapping)):
        raise ValueError('Stored branch/header findings have invalid clause, provider, input or result roles')
    try:
        signature(handler).bind(*args, **values)
    except TypeError as exc:
        raise ValueError('Stored branch/header inputs do not match their callable') from exc
    expected = handler(*args, **values)
    codec = native_codec()
    if codec.dumps(payload.get('findings')) != codec.dumps(expected):
        raise ValueError('Stored branch/header findings contradict their declared evidence')

    def source_pages(lines, expected_pages):
        return isinstance(lines, (tuple, list)) and bool(lines) and all((isinstance(row, Mapping) and type(row.get('pdf_page')) is int and (row['pdf_page'] in expected_pages) for row in lines)) and ({row['pdf_page'] for row in lines} == expected_pages)
    if not source_pages(payload.get('source_lines'), pages):
        raise ValueError('Stored branch/header findings lack their applicable source pages')
    rows, groups = (payload.get('rule_evidence'), _branch_evidence_link_groups(wrapper, expected))
    if not isinstance(rows, (tuple, list)) or len(rows) != len(groups):
        raise ValueError('Stored branch/header findings have an incomplete linked rule set')
    seen = set()
    for row in rows:
        requirement = row.get('requirement') if isinstance(row, Mapping) else None
        key = requirement.get('id') if isinstance(requirement, Mapping) else None
        if not isinstance(key, str) or key not in groups or key in seen:
            raise ValueError('Stored branch/header findings have the wrong linked requirement identity')
        seen.add(key)
        if requirement.get('clause_id') != clause or not source_pages(requirement.get('sources'), {_piping_reference_rc3('rc3:b3112.ip34_design_evidence:155:100')}) or codec.dumps(row.get('findings')) != codec.dumps(groups[key]) or (row.get('calculated_values') is not None):
            raise ValueError('Stored branch/header linked findings or sources contradict their native result')
