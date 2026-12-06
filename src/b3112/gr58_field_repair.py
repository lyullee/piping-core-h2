"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .ip34_design_evidence import Finding

def _checks(clause, required, evidence, advisory=()):
    fields = {field for _, field in (*required, *advisory)}
    unknown = evidence.keys() - fields
    if unknown:
        raise ValueError(f"{_piping_reference_rc3('rc3:b3112.gr58_field_repair:11:27:f0')}{sorted(unknown)}")
    findings = []
    for paragraph, field in (*required, *advisory):
        value = evidence.get(field)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')
        status = {True: 'met', False: 'not_met', None: 'needs_evidence'}[value]
        if value is False and (paragraph, field) in advisory:
            status = 'recommended_action'
        findings.append(Finding(field, clause + paragraph, status, 77))
    return tuple(findings)
_REPLACEMENT = _piping_reference('b3112.gr58_field_repair:22:15')
_SLEEVE = _piping_reference('b3112.gr58_field_repair:27:10')

def review_leak_or_corrosion_repair(*, route, defect_kind, evidence=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    if defect_kind not in ('nonleaking_corrosion', 'corrosion_pit_leak', 'other_leak'):
        raise ValueError('Unknown GR-5.8 defect kind')
    evidence = {} if evidence is None else evidence
    advisory = ()
    if route == 'replacement':
        checks = _REPLACEMENT
    elif route == 'split_sleeve':
        checks = _SLEEVE
        if defect_kind != 'nonleaking_corrosion':
            checks += (('(b)', 'circumferential_fillets_installed'),)
    elif route == 'bolt_on_clamp':
        checks = (('(c)', 'leak_clamp_properly_designed_and_installed'),)
    elif route == 'nipple_closure':
        checks = _piping_reference('b3112.gr58_field_repair:48:17')
    elif route == 'deposited_weld_metal':
        checks = _piping_reference('b3112.gr58_field_repair:54:17')
        advisory = (('(e)', 'pipe_not_suspected_of_brittle_fracture'),)
    else:
        raise ValueError('Unknown GR-5.8 repair route')
    if route != 'bolt_on_clamp':
        checks += (('(f)', 'gr510_tests_and_examinations_passed'),)
    findings = _checks('GR-5.8', checks, evidence, advisory)
    eligibility = {'bolt_on_clamp': ('(c)', defect_kind == 'corrosion_pit_leak'), 'nipple_closure': ('(d)', defect_kind != 'nonleaking_corrosion')}
    if route in eligibility:
        paragraph, allowed = eligibility[route]
        findings = (Finding('defect_kind_eligible', 'GR-5.8' + paragraph, 'met' if allowed else 'not_met', _piping_reference_rc3('rc3:b3112.gr58_field_repair:59:61')), *findings)
    return findings

def review_cracking_field_repair(*, route, defect_kind, evidence=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    if defect_kind not in ('stress_corrosion_cracking', 'flat_hard_spot', 'other_hard_spot'):
        raise ValueError('Unknown GR-5.9 defect kind')
    evidence = {} if evidence is None else evidence
    if route == 'replacement':
        checks = _REPLACEMENT
    elif route == 'split_sleeve':
        checks = _SLEEVE
    else:
        raise ValueError('Unknown GR-5.9 repair route')
    checks += (('(c)', 'gr510_tests_and_examinations_passed'),)
    if route != 'split_sleeve' or defect_kind != 'flat_hard_spot':
        return _checks('GR-5.9', checks, evidence)
    options = ('hardenable_filler_protects_flat_hard_spot', 'fillet_welded_sleeve_pressurized')
    option_checks = tuple((('(b)', field) for field in options))
    findings = _checks('GR-5.9', checks + option_checks, evidence)
    values = tuple((evidence.get(field) for field in options))
    status = 'met' if True in values else 'needs_evidence' if None in values else 'not_met'
    return findings[:-len(options)] + (Finding('flat_hard_spot_protected', 'GR-5.9(b)', status, _piping_reference_rc3('rc3:b3112.gr58_field_repair:83:96')),)
