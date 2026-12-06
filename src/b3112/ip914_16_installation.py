"""See the public API and extraction documentation."""
from .provenance import owned_record
from dataclasses import dataclass, fields
from .ip34_design_evidence import Finding

def _check(field, clause, value, page=126):
    return Finding(field, clause, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], page)

def _validate(evidence, expected_type):
    if type(evidence) is not expected_type:
        raise ValueError(f'Provide a native {expected_type.__name__}')
    for item in fields(evidence):
        value = getattr(evidence, item.name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{item.name} must be bool or None')

def _conditional(evidence, selector, requirement, clause):
    applies = getattr(evidence, selector)
    if applies is False:
        return ()
    if applies is None:
        return (_check(selector, clause, None),)
    return (_check(requirement, clause, getattr(evidence, requirement)),)

@owned_record
@dataclass(frozen=True)
class ThreadedInstallation:
    ip55_met: bool | None = None
    compound_or_lubricant_used: bool | None = None
    compound_suitable_and_nonreactive: bool | None = None
    seal_welded: bool | None = None
    thread_compound_at_makeup: bool | None = None
    leaked_during_leak_test: bool | None = None
    exposed_threads_all_compound_removed: bool | None = None
    ip551f_met: bool | None = None
    straight_seat_joint_welded_or_brazed_into_assembly: bool | None = None
    seat_distortion_avoided: bool | None = None

def review_threaded_installation(evidence: ThreadedInstallation) -> tuple[Finding, ...]:
    _validate(evidence, ThreadedInstallation)
    checks = [_check('ip55_met', 'IP-9.14', evidence.ip55_met)]
    checks.extend(_conditional(evidence, 'compound_or_lubricant_used', 'compound_suitable_and_nonreactive', 'IP-9.14(a)'))
    clause = 'IP-9.14(b)'
    if evidence.seal_welded is None:
        checks.append(_check('seal_welded', clause, None))
    elif evidence.seal_welded:
        compound = evidence.thread_compound_at_makeup
        checks.append(_check('ip551f_met', clause, evidence.ip551f_met))
        if compound is True:
            checks.extend((_check('leaked_during_leak_test', clause, evidence.leaked_during_leak_test), _check('exposed_threads_all_compound_removed', clause, evidence.exposed_threads_all_compound_removed)))
        else:
            checks.append(_check('made_up_without_thread_compound', clause, None if compound is None else True))
    checks.extend(_conditional(evidence, 'straight_seat_joint_welded_or_brazed_into_assembly', 'seat_distortion_avoided', 'IP-9.14(c)'))
    return tuple(checks)

@owned_record
@dataclass(frozen=True)
class TubingInstallation:
    flared: bool
    ip553_met: bool | None = None
    flare_examined_before_assembly: bool | None = None
    imperfect_flares_rejected: bool | None = None
    manufacturer_specifies_nut_turns: bool | None = None
    turns_counted_from_finger_tight: bool | None = None

def review_tubing_installation(evidence: TubingInstallation) -> tuple[Finding, ...]:
    _validate(evidence, TubingInstallation)
    if type(evidence.flared) is not bool:
        raise ValueError('flared must be bool')
    checks = [_check('ip553_met', 'IP-9.15', evidence.ip553_met)]
    if evidence.flared:
        checks.extend((_check(field, 'IP-9.15(a)', getattr(evidence, field)) for field in ('flare_examined_before_assembly', 'imperfect_flares_rejected')))
    else:
        checks.extend(_conditional(evidence, 'manufacturer_specifies_nut_turns', 'turns_counted_from_finger_tight', 'IP-9.15(b)'))
    return tuple(checks)

@owned_record
@dataclass(frozen=True)
class ExpandedSpecialInstallation:
    ip58_met: bool | None = None
    applicable_instructions_followed: bool | None = None
    manufacturer_instructions_modified: bool | None = None
    modification_by_engineering_design: bool | None = None
    members_adequately_engaged: bool | None = None

def review_expanded_special_installation(evidence: ExpandedSpecialInstallation) -> tuple[Finding, ...]:
    _validate(evidence, ExpandedSpecialInstallation)
    clause = 'IP-9.16'
    checks = [_check(field, clause, getattr(evidence, field)) for field in ('ip58_met', 'applicable_instructions_followed')]
    if evidence.manufacturer_instructions_modified is None:
        checks.append(_check('manufacturer_instructions_modified', clause, None, 127))
    elif evidence.manufacturer_instructions_modified:
        checks.append(_check('modification_by_engineering_design', clause, evidence.modification_by_engineering_design, 127))
    checks.append(_check('members_adequately_engaged', clause, evidence.members_adequately_engaged, 127))
    return tuple(checks)

def validate_stored_case(case):
    """Replay declared installation rules and preserve the source-page boundary."""
    if case.get('wrapper') != 'review_ip_joint_installation':
        return
    from collections.abc import Mapping
    from .codec import native_codec
    inputs, args, payload = (case.get('inputs'), case.get('args', ()), case.get('result'))
    names = ('kind', 'evidence')
    if not isinstance(inputs, Mapping) or not isinstance(args, (tuple, list)) or len(args) > 2 or set(inputs) - set(names) or set(names[:len(args)]) & set(inputs) or case.get('provider_bindings') or (not isinstance(payload, Mapping)):
        raise ValueError('Stored installation input/result shape is invalid')
    values = {**dict(zip(names, args)), **inputs}
    if set(values) != set(names):
        raise ValueError('Stored installation case lacks required arguments')
    kind = values['kind']
    handlers = {'threaded': ('IP-9.14', review_threaded_installation), 'tubing': ('IP-9.15', review_tubing_installation), 'expanded_or_special': ('IP-9.16', review_expanded_special_installation)}
    if type(kind) is not str or kind not in handlers or case.get('clause_id') != handlers[kind][0]:
        raise ValueError('Stored installation kind does not match its native source clause')
    expected = handlers[kind][1](values['evidence'])
    if native_codec().dumps(payload.get('findings')) != native_codec().dumps(expected):
        raise ValueError('Stored installation findings contradict declared inputs')
    sources = payload.get('source_lines')
    if not isinstance(sources, Mapping) or not isinstance(payload.get('rule_evidence'), (tuple, list)):
        raise ValueError('Stored installation result lacks source evidence')
    for finding in expected:
        lines = sources.get(finding.clause.split('(')[0])
        if not isinstance(lines, (tuple, list)) or not any((isinstance(line, Mapping) and type(line.get('pdf_page')) is int and (line['pdf_page'] == finding.pdf_page) for line in lines)):
            raise ValueError('Stored installation result lacks an applicable source page')
