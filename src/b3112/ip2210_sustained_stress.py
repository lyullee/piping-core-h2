"""Sustained-load checks under IP-2.2.10(a)–(c)."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from dataclasses import dataclass
from fractions import Fraction
from enum import Enum
from .gr52_operations import _work_control_finding
from .ip34_design_evidence import Finding
from .pl267_cyclic_stress import CyclicStressReview, StressCycleBin, review_cyclic_stress
from .pl1_scope import _measurement

def review_displacement_stress(spectrum: tuple[StressCycleBin, ...], *, cold_allowable, hot_allowable, hydrogen_cycle_multiplier_applies: bool, casting_quality_factor=None, sustained_longitudinal_stress=None) -> CyclicStressReview:
    """See the public API and extraction documentation."""
    cold = _measurement(cold_allowable, _piping_reference_rc3('rc3:b3112.ip2210_sustained_stress:24:40'), 0)
    hot = _measurement(hot_allowable, _piping_reference_rc3('rc3:b3112.ip2210_sustained_stress:25:38'), 0)
    if cold is None or hot is None or min(cold, hot) <= 0:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip2210_sustained_stress:27:25'))
    casting = _measurement(casting_quality_factor, _piping_reference_rc3('rc3:b3112.ip2210_sustained_stress:28:51'), 0, 1)
    if casting == 0:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip2210_sustained_stress:30:25'))
    factor = 1 if casting is None else casting
    sustained = _measurement(sustained_longitudinal_stress, 'sustained longitudinal stress', 0)
    return review_cyclic_stress(spectrum, cold_allowable=cold * factor, hot_allowable=hot * factor, hydrogen_cycle_multiplier_applies=hydrogen_cycle_multiplier_applies, sustained_longitudinal_stress=sustained)

@owned_record
@dataclass(frozen=True)
class SustainedStressReview:
    net_wall_thickness: Fraction | None
    longitudinal_stress_limit: Fraction | None
    findings: tuple[Finding, ...]

def review_sustained_stress(*, internal_pressure_applies=None, internal_wall_and_reinforcement_meet_ip32=None, external_pressure_applies=None, external_wall_and_stiffening_meet_ip32=None, hot_allowable=None, material_performance_factor=None, sustained_longitudinal_stress=None, nominal_wall_thickness=None, total_wall_allowance=None, stress_calculation_wall_thickness=None, nominal_thickness_used_for_weight=None, rigorous_weight_analysis_justifies_alternative=None, case178_used=None, case178_accepted_by_engineering_design=None) -> SustainedStressReview:
    """Review reported stress and its basis. Use consistent stress and thickness units."""
    hot = _sustained_measurement(hot_allowable, 'hot allowable stress', 0)
    factor = _sustained_measurement(material_performance_factor, _piping_reference_rc3('rc3:b3112.ip2210_sustained_stress:58:65'), 0, 1)
    actual = _sustained_measurement(sustained_longitudinal_stress, 'sustained longitudinal stress', 0)
    nominal = _sustained_measurement(nominal_wall_thickness, _piping_reference_rc3('rc3:b3112.ip2210_sustained_stress:60:61'), 0)
    allowance = _sustained_measurement(total_wall_allowance, 'total wall allowance', 0)
    basis = _sustained_measurement(stress_calculation_wall_thickness, 'stress calculation wall thickness', 0)
    if 0 in (hot, factor, nominal, basis):
        raise ValueError('Allowable stress, performance factor and supplied wall thicknesses must be positive')
    limit = None if None in (hot, factor) else hot * factor
    net = None if None in (nominal, allowance) else nominal - allowance
    if net is not None and net <= 0:
        raise ValueError('Wall allowances must leave a positive net wall thickness')
    weight_evidence = (nominal_thickness_used_for_weight, rigorous_weight_analysis_justifies_alternative)
    if any((value is not None and type(value) is not bool for value in weight_evidence)):
        raise ValueError('Weight basis evidence must be bool or None')
    weight_ok = True if True in weight_evidence else None if None in weight_evidence else False
    checks = (('internal_wall_and_reinforcement_meet_ip32', '(a)', internal_pressure_applies, internal_wall_and_reinforcement_meet_ip32, False), ('external_wall_and_stiffening_meet_ip32', '(b)', external_pressure_applies, external_wall_and_stiffening_meet_ip32, False), ('sustained_longitudinal_stress_within_limit', '(c)', True, None if None in (actual, limit) else actual <= limit, False), ('stress_calculation_uses_net_wall_thickness', '(c)', True, None if None in (net, basis) else net == basis, False), ('weight_basis_uses_nominal_wall_or_justified_analysis', '(c)', True, weight_ok, True), ('case178_accepted_by_engineering_design', '(c)', case178_used, case178_accepted_by_engineering_design, False))
    findings = tuple((_work_control_finding(field, 'IP-2.2.10' + suffix, applies, value, advisory=advisory, page=95) for field, suffix, applies, value, advisory in checks))
    return SustainedStressReview(net, limit, findings)

def _sustained_measurement(value, field, minimum=None, maximum=None):
    if isinstance(value, Enum):
        raise ValueError(f'{field} requires an exact quantity outside Enum domains')
    return _measurement(value, field, minimum, maximum)

def _validate_sustained_links(rows, expected, codec):
    from collections.abc import Mapping
    groups = {_piping_reference_rc3('rc3:b3112.ip2210_sustained_stress:99:8'): expected.findings[:_piping_reference_rc3('rc3:b3112.ip2210_sustained_stress:99:55')], 'c06d0df51edcccdf2f7c7a54': expected.findings[_piping_reference_rc3('rc3:b3112.ip2210_sustained_stress:100:54'):_piping_reference_rc3('rc3:b3112.ip2210_sustained_stress:100:56')], 'd7cd4cbc6570d268a14f31a4': expected.findings[_piping_reference_rc3('rc3:b3112.ip2210_sustained_stress:101:54'):]}
    if not isinstance(rows, (tuple, list)) or len(rows) != len(groups):
        raise ValueError('Stored sustained review lacks its three linked rule groups')
    seen = set()
    for row in rows:
        requirement = row.get('requirement') if isinstance(row, Mapping) else None
        key = requirement.get('id') if isinstance(requirement, Mapping) else None
        if not isinstance(key, str) or key not in groups or key in seen or (requirement.get('clause_id') != 'IP-2.2.10'):
            raise ValueError('Stored sustained review has the wrong linked rule identity')
        seen.add(key)
        sources = requirement.get('sources')
        if not isinstance(sources, (tuple, list)) or not sources or any((not isinstance(line, Mapping) or type(line.get('pdf_page')) is not int or line['pdf_page'] != _piping_reference_rc3('rc3:b3112.ip2210_sustained_stress:114:106') for line in sources)):
            raise ValueError('Stored sustained rule lacks its applicable source page')
        if codec.dumps(row.get('findings')) != codec.dumps(groups[key]):
            raise ValueError('Stored sustained linked findings contradict the native review')
        if 'calculated_values' in row:
            values = row['calculated_values']
            if not isinstance(values, Mapping) or not values or any((name not in {'review', 'net_wall_thickness', 'longitudinal_stress_limit', 'findings'} or codec.dumps(value) != codec.dumps(expected if name == 'review' else getattr(expected, name)) for name, value in values.items())):
                raise ValueError('Stored sustained linked values contradict the native review')

def validate_sustained_stored_case(case):
    """Replay the existing sustained wrapper and all three native result fields."""
    from collections.abc import Mapping
    from inspect import signature
    from .codec import native_codec
    payload = case.get('result')
    if case.get('wrapper') != 'review_ip_sustained_stress':
        if isinstance(payload, Mapping) and isinstance(payload.get('review'), SustainedStressReview):
            raise ValueError('Sustained review is paired with the wrong stored operation')
        return
    values, args = (case.get('inputs'), case.get('args', ()))
    if case.get('clause_id') != 'IP-2.2.10' or case.get('provider_bindings') or (not isinstance(payload, Mapping)) or (not isinstance(values, Mapping)) or (not isinstance(args, (tuple, list))):
        raise ValueError('Stored sustained review has the wrong clause/input/result/provider roles')
    try:
        signature(review_sustained_stress).bind(*args, **values)
    except TypeError as exc:
        raise ValueError('Stored sustained inputs do not match the callable') from exc
    expected = review_sustained_stress(*args, **values)
    codec = native_codec()
    if codec.dumps(payload.get('review')) != codec.dumps(expected):
        raise ValueError('Stored sustained review contradicts its declared inputs')
    lines = payload.get('source_lines')
    if not isinstance(lines, (tuple, list)) or not lines or any((not isinstance(line, Mapping) or type(line.get('pdf_page')) is not int or line['pdf_page'] != _piping_reference_rc3('rc3:b3112.ip2210_sustained_stress:154:102') for line in lines)):
        raise ValueError('Stored sustained review lacks its applicable source page')
    for letter in 'abc':
        if sum((isinstance(line.get('search_text'), str) and line['search_text'].startswith(f'({letter}) ') for line in lines)) != 1:
            raise ValueError('Stored sustained review lacks its pressure/longitudinal source sections')
    if any((isinstance(line.get('search_text'), str) and line['search_text'].startswith('(d) ') for line in lines)):
        raise ValueError('Stored sustained review mixes the displacement source section')
    _validate_sustained_links(payload.get('rule_evidence'), expected, codec)
