"""IP-4 valve routing and component bolting evidence."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from fractions import Fraction
from .exact import decimal_display
from decimal import Context, Decimal, localcontext
from .ip34_design_evidence import Finding
PAGE = 108

def _check(field, clause, value):
    if value is not None and type(value) is not bool:
        raise ValueError(f'{field} must be bool or None')
    return Finding(field, clause, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], PAGE)

@owned_record
@dataclass(frozen=True)
class ValveEvidence:
    listed: bool | None = None
    b1634_rating_established: bool | None = None
    ip224_met: bool | None = None
    bolted_bonnet: bool | None = None
    bonnet_bolt_count: int | None = None
    u_bolt: bool | None = None
    other_pressure_containing_component: bool = False
    applicable_valve_requirements_met: bool | None = None

def review_valve(evidence: ValveEvidence) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    if type(evidence) is not ValveEvidence:
        raise ValueError('evidence must be native ValveEvidence')
    _check('applicable_valve_requirements_met', 'IP-4.1', evidence.applicable_valve_requirements_met)
    for name in _piping_reference('b3112.ip4_components:38:16'):
        _check(name, 'IP-4.1', getattr(evidence, name))
    count = evidence.bonnet_bolt_count
    if count is not None and (type(count) is not int or count < 0):
        raise ValueError('bonnet_bolt_count must be a nonnegative integer')
    checks = []
    if type(evidence.other_pressure_containing_component) is not bool:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip4_components:47:25'))
    if evidence.other_pressure_containing_component:
        checks.append(_check('applicable_valve_requirements_met', 'IP-4.1', evidence.applicable_valve_requirements_met))
    if evidence.listed is True:
        checks.append(_check('listed_standard', 'IP-4.1.1(a)', True))
    elif evidence.listed is False:
        paths = (evidence.b1634_rating_established, evidence.ip224_met)
        checks.append(_check('unlisted_valve_rating_path', 'IP-4.1.1(b)', True if True in paths else None if None in paths else False))
    else:
        checks.append(_check('listed_status', 'IP-4.1.1', None))
    if evidence.bolted_bonnet is not False:
        if evidence.u_bolt is True or (count is not None and count < 4):
            suitable = False if evidence.bolted_bonnet is True else None
        else:
            suitable = True if evidence.bolted_bonnet and count is not None and (evidence.u_bolt is False) else None
        checks.append(_check('bonnet_fastening', 'IP-4.1.2', suitable))
    return tuple(checks)

@owned_record
@dataclass(frozen=True)
class BoltingEvidence:
    listed_component: bool
    pressure_retaining_tapped_holes_in_metallic_component: bool
    listed_standard_specifies_bolting: bool | None = None
    bolting_meets_listed_standard: bool | None = None
    nominal_thread_diameter: Decimal | None = None
    thread_engagement: Decimal | None = None

@owned_record
@dataclass(frozen=True)
class BoltingReview:
    findings: tuple[Finding, ...]
    minimum_thread_engagement: Decimal | None

def _validate_bolting_evidence(evidence):
    if type(evidence) is not BoltingEvidence:
        raise ValueError('evidence must be native BoltingEvidence')
    for name in ('listed_component', 'pressure_retaining_tapped_holes_in_metallic_component'):
        if type(getattr(evidence, name)) is not bool:
            raise ValueError(f'{name} must be bool')
    for name in ('listed_standard_specifies_bolting', 'bolting_meets_listed_standard'):
        _check(name, 'IP-4.2(a)', getattr(evidence, name))
    for name in ('nominal_thread_diameter', 'thread_engagement'):
        value = getattr(evidence, name)
        if value is not None and (not isinstance(value, Decimal) or not value.is_finite() or value < 0 or (name == 'nominal_thread_diameter' and value == 0)):
            raise ValueError(f'Invalid {name}')

def review_bolting(evidence: BoltingEvidence) -> BoltingReview:
    """See the public API and extraction documentation."""
    _validate_bolting_evidence(evidence)
    checks = []
    minimum = None
    if evidence.listed_component:
        specified = evidence.listed_standard_specifies_bolting
        if specified is None:
            checks.append(_check('listed_standard_specifies_bolting', 'IP-4.2(a)', None))
        elif type(specified) is not bool:
            raise ValueError('listed_standard_specifies_bolting must be bool or None')
        elif specified:
            checks.append(_check('bolting_meets_listed_standard', 'IP-4.2(a)', evidence.bolting_meets_listed_standard))
    if evidence.pressure_retaining_tapped_holes_in_metallic_component:
        diameter, length = (evidence.nominal_thread_diameter, evidence.thread_engagement)
        with localcontext(Context(prec=34)):
            if diameter is not None:
                exact_minimum = Fraction(diameter) * Fraction(_piping_reference_rc3('rc3:b3112.ip4_components:121:62'), _piping_reference_rc3('rc3:b3112.ip4_components:121:64'))
                minimum = decimal_display(exact_minimum)
            sufficient = None if minimum is None or length is None else Fraction(length) >= exact_minimum
        checks.append(_check('thread_engagement', 'IP-4.2(b)', sufficient))
    return BoltingReview(tuple(checks), minimum)

def validate_stored_case(case):
    """Recheck IP4 reviews and the shared IP5.3.6 tapped-hole finding only."""
    wrapper = case.get('wrapper')
    if wrapper not in {'review_ip_valve', 'review_ip_component_bolting', 'review_ip_flange_joint'}:
        return
    from collections.abc import Mapping
    from .codec import native_codec
    inputs, args, payload = (case.get('inputs'), case.get('args', ()), case.get('result'))
    if not isinstance(inputs, Mapping) or not isinstance(payload, Mapping) or (not isinstance(args, (tuple, list))) or (len(args) > 1):
        raise ValueError('Stored valve/bolting case has invalid input/result shape')
    codec = native_codec()
    if wrapper == 'review_ip_flange_joint':
        tapped = inputs.get('tapped_holes')
        findings = payload.get('findings')
        if not isinstance(findings, (tuple, list)) or any((type(f) is not Finding for f in findings)):
            raise ValueError('Stored flange findings require native Finding values')
        actual = tuple((f for f in findings if f.field == 'thread_engagement' or f.clause == 'IP-5.3.6'))
        if tapped is None:
            expected = ()
        else:
            _validate_bolting_evidence(tapped)
            result = review_bolting(BoltingEvidence(False, True, nominal_thread_diameter=tapped.nominal_thread_diameter, thread_engagement=tapped.thread_engagement))
            expected = (Finding('thread_engagement', 'IP-5.3.6', result.findings[_piping_reference_rc3('rc3:b3112.ip4_components:148:77')].status, _piping_reference_rc3('rc3:b3112.ip4_components:148:87')),)
        if codec.dumps(actual) != codec.dumps(expected):
            raise ValueError('Stored flange tapped-hole finding contradicts its shared bolting input')
        return
    if args and 'evidence' in inputs or set(inputs) - {'evidence'} or case.get('provider_bindings'):
        raise ValueError('Stored valve/bolting inputs do not match their Wrapper')
    evidence = args[0] if args else inputs.get('evidence')
    if wrapper == 'review_ip_valve':
        if case.get('clause_id') not in {'IP-4.1', 'IP-4.1.1', 'IP-4.1.2'}:
            raise ValueError('Stored valve source scope differs')
        if codec.dumps(payload.get('findings')) != codec.dumps(review_valve(evidence)):
            raise ValueError('Stored valve findings contradict declared evidence')
    else:
        expected = review_bolting(evidence)
        if case.get('clause_id') != 'IP-4.2' or codec.dumps(payload.get('review')) != codec.dumps(expected) or codec.dumps(payload.get('findings')) != codec.dumps(expected.findings):
            raise ValueError('Stored bolting review/findings contradict declared evidence')
