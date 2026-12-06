"""Pipeline flange, bolting and gasket checks under PL-2.2.3."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass, fields
from fractions import Fraction
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension
from .pl25_thermal import _exact

def _finding(field, paragraph, value, page=139):
    if value is not None and type(value) is not bool:
        raise ValueError(f'{field} must be bool or None')
    return Finding(field, f'PL-2.2.3{paragraph}', {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], page)

@owned_record
@dataclass(frozen=True)
class FlangeEvidence:
    type_and_facing: bool | None = None
    cast_or_ductile_iron: bool | None = None
    welding_neck_bore_matches_pipe: bool | None = None
    welding_neck_end_detail_met: bool | None = None
    rectangular_section_slip_on: bool | None = None
    rectangular_section_equivalent_strength_verified: bool | None = None

def review_flange(kind: str, evidence: FlangeEvidence) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    if type(kind) is not str:
        raise ValueError('kind must be a native flange kind string')
    for field in fields(evidence):
        value = getattr(evidence, field.name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field.name} must be bool or None')
    paragraph = _piping_reference('b3112.pl223_flange:38:16').get(kind)
    if paragraph is None:
        raise ValueError('Unknown flange kind')
    iron = evidence.cast_or_ductile_iron
    if iron is not None and type(iron) is not bool:
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl223_flange:45:25'))
    findings = [_finding('type_and_facing_conformance', paragraph, evidence.type_and_facing, _piping_reference_rc3('rc3:b3112.pl223_flange:47:85')), _finding('free_of_cast_or_ductile_iron', '(a)(6)', None if iron is None else not iron, _piping_reference_rc3('rc3:b3112.pl223_flange:48:95'))]
    if kind == 'slip_on':
        rectangular = evidence.rectangular_section_slip_on
        if rectangular is not None and type(rectangular) is not bool:
            raise ValueError('rectangular_section_slip_on must be bool or None')
        field = 'rectangular_section_equivalent_strength_verified'
        if rectangular is False:
            findings.append(Finding(field, 'PL-2.2.3(a)(4)', 'not_applicable', 138))
        else:
            findings.append(_finding(field, '(a)(4)', evidence.rectangular_section_equivalent_strength_verified if rectangular else None, 138))
    if kind == 'welding_neck':
        bore = evidence.welding_neck_bore_matches_pipe
        if bore is not None and type(bore) is not bool:
            raise ValueError('welding_neck_bore_matches_pipe must be bool or None')
        findings.extend((Finding('recommended_bore_matches_pipe', 'PL-2.2.3(a)(5)', {True: 'met', False: 'recommendation_not_met', None: 'needs_evidence'}[bore], _piping_reference_rc3('rc3:b3112.pl223_flange:66:98')), _finding('weld_end_detail_per_gr345', '(a)(5)', evidence.welding_neck_end_detail_met, _piping_reference_rc3('rc3:b3112.pl223_flange:67:98'))))
    return tuple(findings)

def bolting_thread_series(*, alloy_steel: bool, nominal_diameter, diameter_unit: str) -> str | None:
    """See the public API and extraction documentation."""
    if type(alloy_steel) is not bool or diameter_unit not in ('mm', 'in'):
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl223_flange:75:25'))
    if isinstance(nominal_diameter, (float, bool, str)):
        raise ValueError('Provide an exact nominal diameter')
    diameter = Fraction(nominal_diameter)
    if diameter <= 0:
        raise ValueError('Nominal diameter must be positive')
    coarse_max, eight_min = _piping_reference('b3112.pl223_flange:82:28') if diameter_unit == 'mm' else (_piping_reference_rc3('rc3:b3112.pl223_flange:81:105'), Fraction(_piping_reference_rc3('rc3:b3112.pl223_flange:81:117'), _piping_reference_rc3('rc3:b3112.pl223_flange:81:120')))
    if not alloy_steel or diameter <= coarse_max:
        return 'coarse'
    return '8-thread' if diameter >= eight_min else None

def review_bolting(*, engagement_met: bool | None=None, permitted_material_and_grade: bool | None=None, undersized_insulating_flange_bolting: bool | None=None, alloy_steel_a193_or_a354: bool | None=None, bolt_standard: str | None=None, nut_standard: str | None=None, bolt_thread_series_and_classes_met: bool | None=None, heads_and_nut_dimensions_met: bool | None=None, alloy_steel: bool | None=None, nominal_diameter=None, diameter_unit: str | None=None, actual_thread_series: str | None=None, bolt_thread_class: str | None=None, nut_thread_class: str | None=None, nut_end_clearance_in_thread_pitches=None) -> tuple[Finding, ...]:
    """Positive nut-end clearance indicates shortfall; negative clearance indicates protrusion."""
    if engagement_met is not None and type(engagement_met) is not bool:
        raise ValueError('engagement_met must be bool or None')
    if nut_end_clearance_in_thread_pitches is not None:
        measured_engagement_met = _exact(nut_end_clearance_in_thread_pitches) <= 1
        if engagement_met is not None and engagement_met != measured_engagement_met:
            raise ValueError('Nut engagement evidence conflicts with the measured clearance')
        engagement_met = measured_engagement_met
    if undersized_insulating_flange_bolting is not None and type(undersized_insulating_flange_bolting) is not bool:
        raise ValueError('undersized_insulating_flange_bolting must be bool or None')
    thread_ok = bolt_thread_series_and_classes_met
    if thread_ok is not None and type(thread_ok) is not bool:
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl223_flange:111:25'))
    if alloy_steel is not None and type(alloy_steel) is not bool:
        raise ValueError('alloy_steel must be bool or None')
    required_series = None
    if alloy_steel is False:
        required_series = 'coarse'
    elif alloy_steel is True and nominal_diameter is not None and (diameter_unit is not None):
        required_series = bolting_thread_series(alloy_steel=True, nominal_diameter=nominal_diameter, diameter_unit=diameter_unit)
    comparisons = (None if required_series is None or actual_thread_series is None else actual_thread_series == required_series, None if bolt_thread_class is None else bolt_thread_class == '2A', None if nut_thread_class is None else nut_thread_class == '2B')
    if False in comparisons:
        thread_ok = False
    elif all(comparisons) and thread_ok is None:
        thread_ok = True
    nut_ok = None
    if nut_standard is not None:
        nut_ok = nut_standard in ('ASTM A194', 'ASTM A307')
        if nut_standard == 'ASTM A307':
            nut_ok = None if bolt_standard is None else bolt_standard == 'ASTM A307'
    findings = [_finding('nut_engagement_met', '(b)(1)', engagement_met), _finding('permitted_bolting_material_and_grade', '(b)(2)', permitted_material_and_grade), _finding('permitted_nut_material', '(b)(4)', nut_ok), _finding('thread_series_and_2a_2b_classes_met', '(b)(5)', thread_ok), _finding('heads_and_nut_dimensions_met', '(b)(6)', heads_and_nut_dimensions_met)]
    if undersized_insulating_flange_bolting is not False:
        findings.append(_finding('undersized_insulating_bolting_material_met', '(b)(3)', alloy_steel_a193_or_a354 if undersized_insulating_flange_bolting else None))
    return tuple(findings)

def review_gasket(*, pressure_and_credible_service_seal_met: bool | None=None, fire_seal_recommendation_met: bool | None=None, under_pressure_above_250f: bool | None=None, noncombustible: bool | None=None, flat_ring_with_od_inside_bolt_holes: bool=False, raised_face_or_lapped_steel: bool | None=None, ring_joint: bool=False, b1620_dimensions_and_service_suitability_met: bool | None=None, ring_softer_than_flange: bool | None=None, insulating: bool=False, insulating_material_suitable: bool | None=None, gasket_under_pressure: bool | None=None, gasket_temperature_f=None, ring_hardness_bhn=None, flange_hardness_bhn=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    for flag in (flat_ring_with_od_inside_bolt_holes, ring_joint, insulating):
        if type(flag) is not bool:
            raise ValueError('Gasket type flags must be bool')
    for flag in (under_pressure_above_250f, fire_seal_recommendation_met, gasket_under_pressure):
        if flag is not None and type(flag) is not bool:
            raise ValueError('Gasket evidence must be bool or None')
    fire_status = {True: 'met', False: 'recommendation_not_met', None: 'needs_evidence'}
    findings = [_finding('pressure_and_credible_service_seal_met', '(c)(1)', pressure_and_credible_service_seal_met), Finding('recommended_fire_seal_design', 'PL-2.2.3(c)(1)', fire_status[fire_seal_recommendation_met], _piping_reference_rc3('rc3:b3112.pl223_flange:168:109'))]
    hot = None if gasket_temperature_f is None else _exact(gasket_temperature_f) > 250
    conditions = (gasket_under_pressure, hot)
    measured_applicability = False if False in conditions else None if None in conditions else True
    applies = under_pressure_above_250f
    if measured_applicability is not None:
        if applies is not None and applies != measured_applicability:
            raise ValueError(_piping_reference_rc3('rc3:b3112.pl223_flange:176:29'))
        applies = measured_applicability
    if applies is False:
        findings.append(Finding('noncombustible_material', 'PL-2.2.3(c)(2)', 'not_applicable', 139))
    else:
        findings.append(_finding('noncombustible_material', '(c)(2)', noncombustible if applies else None))
    if flat_ring_with_od_inside_bolt_holes:
        findings.append(_finding('raised_face_or_lapped_steel', '(c)(3)', raised_face_or_lapped_steel))
    if ring_joint:
        if ring_softer_than_flange is not None and type(ring_softer_than_flange) is not bool:
            raise ValueError('ring_softer_than_flange must be bool or None')
        if ring_hardness_bhn is not None and flange_hardness_bhn is not None:
            measured = _dimension(ring_hardness_bhn, 'ring BHN') < _dimension(flange_hardness_bhn, 'flange BHN')
            if ring_softer_than_flange is not None and ring_softer_than_flange != measured:
                raise ValueError('Ring hardness measurements conflict with supplied evidence')
            ring_softer_than_flange = measured
        findings.extend((_finding('b1620_dimensions_and_service_suitability_met', '(c)(4)', b1620_dimensions_and_service_suitability_met), _finding('ring_softer_than_flange', '(c)(4)', ring_softer_than_flange)))
    if insulating:
        findings.append(_finding('insulating_material_suitable', '(c)(5)', insulating_material_suitable))
    return tuple(findings)
