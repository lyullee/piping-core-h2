"""Ultrasonic examination reviews for the 2014 edition, IP-10.4.5.6."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from enum import Enum
from .ip34_design_evidence import Finding
CLAUSE = 'IP-10.4.5.6'

def _finding(field, paragraph, value, page=132):
    if value is not None and type(value) is not bool:
        raise ValueError(f'{field} must be bool or None')
    return Finding(field, CLAUSE + paragraph, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], page)

def _quantity(value, name, *, positive=False):
    if value is None:
        return None
    if type(value) not in (Decimal, int) or not Decimal(value).is_finite():
        raise ValueError(f'{name} must be a finite Decimal or int')
    if value < 0 or (positive and (not value)):
        raise ValueError(f"{name}{_piping_reference_rc3('rc3:b3112.ip10456_ultrasonic:30:33:f1')}{('positive' if positive else 'nonnegative')}")
    return Fraction(value)

def review_calibration(*, use_transfer, section_v_article_5_followed=None, nps=None, eligible_block_without_required_heat_treatment=None, same_reflector_responses_correlated=None, v_notch_used=None, v_notch_removed=None, required_frequency_met=None, groups_separated_by_material_size_and_wall=None, at_least_twice_per_joint_type=None, monitoring_reference_level_corrected=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    if type(use_transfer) is not bool:
        raise ValueError('use_transfer must be bool')
    checks = [('section_v_article_5_followed_as_applicable', '(a)', section_v_article_5_followed)]
    if use_transfer:
        size = _quantity(nps, 'nps', positive=True)
        checks.extend((('eligible_block_without_required_heat_treatment', '(a)', eligible_block_without_required_heat_treatment), ('same_reflector_responses_correlated', '(a)', same_reflector_responses_correlated)))
        if v_notch_used is not None and type(v_notch_used) is not bool:
            raise ValueError('v_notch_used must be bool or None')
        if v_notch_used is None:
            checks.append(('reflector_type_documented', '(a)', None))
        elif v_notch_used:
            checks.append(('v_notch_removed', '(a)', v_notch_removed))
        if size is None or size in _piping_reference('b3112.ip10456_ultrasonic:59:35'):
            checks.append(('transfer_frequency_basis_resolved', '(a)', None))
        elif size < 2:
            checks.append(('transfer_once_per_ten_examined_joints', '(a)(1)', required_frequency_met))
        elif size < 18:
            checks.append(('transfer_once_per_1500_mm_or_5_ft_examined', '(a)(2)', required_frequency_met))
        else:
            checks.append(('transfer_once_per_examined_joint', '(a)(3)', required_frequency_met))
        checks.extend((('groups_separated_by_material_size_and_wall', '(a)(4)', groups_separated_by_material_size_and_wall), ('at_least_twice_per_joint_type', '(a)(4)', at_least_twice_per_joint_type), ('monitoring_reference_level_corrected', '(a)(5)', monitoring_reference_level_corrected)))
    return tuple((_finding(*check) for check in checks))

def _unit_limits(unit):
    if unit == 'mm':
        return (Fraction(_piping_reference_rc3('rc3:b3112.ip10456_ultrasonic:79:24')), Fraction(_piping_reference_rc3('rc3:b3112.ip10456_ultrasonic:79:38')), Fraction(_piping_reference_rc3('rc3:b3112.ip10456_ultrasonic:79:52')), Fraction(_piping_reference_rc3('rc3:b3112.ip10456_ultrasonic:79:65')))
    if unit == 'in':
        return (Fraction(_piping_reference_rc3('rc3:b3112.ip10456_ultrasonic:81:24')), Fraction(_piping_reference_rc3('rc3:b3112.ip10456_ultrasonic:81:42')), Fraction(_piping_reference_rc3('rc3:b3112.ip10456_ultrasonic:81:60')), Fraction(_piping_reference_rc3('rc3:b3112.ip10456_ultrasonic:81:78')))
    raise ValueError('unit must be mm or in')

def review_transfer_indication(*, unit, linear_type=None, wall_thickness=None, length=None, amplitude=None, corrected_reference_level=None) -> Finding:
    """See the public API and extraction documentation."""
    low, high, short, _ = _unit_limits(unit)
    wall = _quantity(wall_thickness, 'wall_thickness', positive=True)
    length = _quantity(length, 'length')
    amplitude = _quantity(amplitude, 'amplitude')
    reference = _quantity(corrected_reference_level, 'corrected_reference_level', positive=True)
    if linear_type is False:
        return Finding('linear_indication', CLAUSE + '(a)(6)', 'not_applicable', 132)
    if linear_type is not None and linear_type is not True:
        raise ValueError('linear_type must be bool or None')
    value = None
    if linear_type and None not in (wall, length, amplitude, reference):
        limit = short if wall <= low else wall / 3 if wall <= high else low
        value = amplitude <= reference or length <= limit
    return _finding('linear_indication_within_limits', '(a)(6)', value)

@owned_record
@dataclass(frozen=True)
class ReferenceNotch:
    depth: Decimal | None = None
    length: Decimal | None = None

def review_longitudinal_exam(*, unit, specimen_thickness=None, representative_sample=None, notch_geometry_per_e213=None, inner_notch=None, outer_notch=None, both_directions_per_e213_s1=None, reinforcement_removal_needed=None, reinforcement_removed=None, indication_and_reference_pairs=None, all_indications_accounted_for=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    _validate_longitudinal_inputs(unit, (inner_notch, outer_notch), {'representative_sample': representative_sample, 'notch_geometry_per_e213': notch_geometry_per_e213, 'both_directions_per_e213_s1': both_directions_per_e213_s1, 'reinforcement_removal_needed': reinforcement_removal_needed, 'reinforcement_removed': reinforcement_removed, 'all_indications_accounted_for': all_indications_accounted_for})
    _, _, _, floor = _unit_limits(unit)
    wall = _quantity(specimen_thickness, 'specimen_thickness', positive=True)
    findings = [_finding('representative_sample', '(b)(1)', representative_sample), _finding('notch_geometry_per_e213', '(b)(1)', notch_geometry_per_e213)]
    for surface, notch in (('inner', inner_notch), ('outer', outer_notch)):
        notch = ReferenceNotch() if notch is None else notch
        depth = _quantity(notch.depth, f'{surface}_depth', positive=True)
        length = _quantity(notch.length, f'{surface}_length', positive=True)
        depth_ok = None if depth is None or wall is None else depth <= max(floor, wall / 25)
        length_ok = None if length is None or depth is None else length <= 10 * depth
        findings.extend((_finding(f'{surface}_notch_depth', '(b)(1)', depth_ok), _finding(f'{surface}_notch_length', '(b)(1)', length_ok)))
    findings.append(_finding('both_directions_per_e213_s1', '(b)(2)', both_directions_per_e213_s1, 133))
    if reinforcement_removal_needed is True:
        findings.append(_finding('reinforcement_removed', '(b)(2)', reinforcement_removed, 133))
    elif reinforcement_removal_needed is not False:
        findings.append(_finding('reinforcement_removal_need_assessed', '(b)(2)', reinforcement_removal_needed, 133))
    findings.append(_finding('all_indications_accounted_for', '(b)(3)', all_indications_accounted_for, 133))
    comparisons = []
    for indication, reference in indication_and_reference_pairs or ():
        indication = _quantity(indication, 'indication')
        reference = _quantity(reference, 'notch_response', positive=True)
        comparisons.append(None if None in (indication, reference) else indication <= reference)
    acceptable = False if False in comparisons else True if all_indications_accounted_for is True and indication_and_reference_pairs is not None and (None not in comparisons) else None
    findings.append(_finding('indications_at_or_below_notch_response', '(b)(3)', acceptable, 133))
    return tuple(findings)

def _validate_longitudinal_inputs(unit, notches, flags):
    if not isinstance(unit, str) or isinstance(unit, Enum):
        raise ValueError('Longitudinal notch unit requires its string role')
    for name, value in flags.items():
        if value is not None and type(value) is not bool:
            raise ValueError(f'{name} must be bool or None')
    for notch in notches:
        if notch is not None:
            if type(notch) is not ReferenceNotch:
                raise ValueError('Provide native ReferenceNotch records or None')
            _quantity(notch.depth, _piping_reference_rc3('rc3:b3112.ip10456_ultrasonic:169:35'), positive=True)
            _quantity(notch.length, 'notch length', positive=True)

def validate_context(wrapper, inputs, args, unit_basis):
    """Check an explicit project length basis against the selected notch unit."""
    longitudinal = wrapper == 'review_ip_ut_longitudinal_exam' or (wrapper == 'review_ip_positioned_ut' and args and (args[0] == 'longitudinal_exam'))
    if longitudinal and unit_basis.get('length') not in (None, inputs.get('unit')):
        raise ValueError('Longitudinal notch length unit conflicts with the evaluation length basis')

def validate_stored_case(case):
    """Replay native and positioned UT paths so their selected operation agrees."""
    wrapper = case.get('wrapper')
    if wrapper not in ('review_ip_ut_longitudinal_exam', 'review_ip_positioned_ut'):
        return
    from collections.abc import Mapping
    from inspect import signature
    from .codec import native_codec
    inputs, args = (case.get('inputs'), case.get('args', ()))
    if not isinstance(inputs, Mapping) or not isinstance(args, (tuple, list)) or case.get('provider_bindings') or (case.get('clause_id') != CLAUSE):
        raise ValueError('Stored UT requires its native input and clause roles')
    values = dict(inputs)
    if wrapper == 'review_ip_ut_longitudinal_exam':
        if args:
            raise ValueError('Stored longitudinal examination has no positional arguments')
        handler = review_longitudinal_exam
    else:
        routes = {'calibration': review_calibration, 'longitudinal_exam': review_longitudinal_exam}
        if len(args) != 1 or not isinstance(args[0], str) or args[0] not in routes:
            raise ValueError('Stored positioned UT requires its selected operation')
        handler = routes[args[0]]
    try:
        signature(handler).bind(**values)
    except TypeError as exc:
        raise ValueError('Stored UT inputs do not match its operation') from exc
    expected = handler(**values)
    payload = case.get('result')
    if wrapper == 'review_ip_positioned_ut':
        if not isinstance(payload, Mapping):
            raise ValueError('Stored positioned UT requires its findings and source envelope')
        findings = payload.get('findings')
    else:
        findings = payload
    if native_codec().dumps(findings) != native_codec().dumps(expected):
        raise ValueError('Stored UT findings contradict the selected operation and inputs')
    if wrapper == 'review_ip_positioned_ut':
        sources = payload.get('source_lines')
        lines = sources.get(CLAUSE) if isinstance(sources, Mapping) else None
        if not isinstance(lines, (tuple, list)) or any((not any((isinstance(line, Mapping) and type(line.get('pdf_page')) is int and (line['pdf_page'] == page) for line in lines)) for page in {finding.pdf_page for finding in expected})):
            raise ValueError('Stored positioned UT lacks an applicable source page')
