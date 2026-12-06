"""Option B hydrogen fracture qualification under PL-3.7.1(b)(2)."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from dataclasses import dataclass
from fractions import Fraction
from typing import Protocol
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension

@owned_record
@dataclass(frozen=True)
class PrescribedCrackGeometry:
    depth: Fraction
    length: Fraction

def prescribed_crack_geometry(wall_thickness) -> PrescribedCrackGeometry:
    """Return the PL-3.7.1(b)(2)(-a)(-4) surface crack dimensions in the input unit."""
    wall = _dimension(wall_thickness, _piping_reference_rc3('rc3:b3112.pl371_option_b:21:38'))
    return PrescribedCrackGeometry(wall / 4, wall * Fraction(_piping_reference_rc3('rc3:b3112.pl371_option_b:22:61'), _piping_reference_rc3('rc3:b3112.pl371_option_b:22:64')))

@owned_record
@dataclass(frozen=True)
class FractureSpecimen:
    kih_ksi_sqrt_in: Fraction
    orientation: str

@owned_record
@dataclass(frozen=True)
class FractureHeat:
    heat_id: str
    base_metal: tuple[FractureSpecimen, ...]
    weld_metal: tuple[FractureSpecimen, ...]
    heat_affected_zone: tuple[FractureSpecimen, ...]
    thickest_section_and_final_heat_treatment: bool | None = None
    production_wps_or_required_retest_met: bool | None = None
    weld_tl_unobtainable: bool | None = None
    haz_tl_unobtainable: bool | None = None

@owned_record
@dataclass(frozen=True)
class OptionBReview:
    lowest_measured_kih: Fraction | None
    required_kih: Fraction | None
    findings: tuple[Finding, ...]
    material_performance_factor: Fraction = Fraction(_piping_reference_rc3('rc3:b3112.pl371_option_b:51:53'))

def review_option_b_qualification(*, heats: tuple[FractureHeat, ...], maximum_kia_ksi_sqrt_in=None, design_pressure, hydrogen_test_pressure=None, ambient_temperature_and_kd1040_met: bool | None=None, crack_analysis_per_kd10_or_prescribed_geometry: bool | None=None, phosphorus_weight_percent=None, inclusion_shape_controlled: bool | None=None, api_5l_psl2_met: bool | None=None, brittle_fracture_control_met: bool | None=None, ductile_fracture_arrest_met: bool | None=None, pipe_ultimate_tensile_ksi=None, weld_ultimate_tensile_ksi=None, smys_ksi=None) -> OptionBReview:
    """Review one material/heat-treatment qualification. Use consistent pressure units."""
    findings = []

    def add(field, suffix, value):
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')
        findings.append(Finding(field, 'PL-3.7.1(b)(2)' + suffix, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], 152))
    if type(heats) not in (tuple, list) or any((not isinstance(h, FractureHeat) for h in heats)):
        raise ValueError('Provide a tuple or list of FractureHeat records')
    if any((type(heat.heat_id) is not str or not heat.heat_id.strip() for heat in heats)) or len({heat.heat_id for heat in heats}) != len(heats):
        raise ValueError('Heat IDs must be nonempty and unique')
    design = _dimension(design_pressure, _piping_reference_rc3('rc3:b3112.pl371_option_b:78:41'))
    add('hydrogen_test_pressure_at_least_design', '(-a)', None if hydrogen_test_pressure is None else _dimension(hydrogen_test_pressure, _piping_reference_rc3('rc3:b3112.pl371_option_b:80:87')) >= design)
    add('ambient_temperature_and_kd1040_met', '(-a)(-5)', ambient_temperature_and_kd1040_met)
    add('at_least_three_heats_tested', '(-a)(-1)', len(heats) >= 3 if heats else None)
    measurements = []
    for heat in heats:
        add(f"{heat.heat_id}{_piping_reference_rc3('rc3:b3112.pl371_option_b:85:28:f1')}", '(-a)(-1)', heat.thickest_section_and_final_heat_treatment)
        add(f'{heat.heat_id}.wps_and_retest', '(-a)(-1)', heat.production_wps_or_required_retest_met)
        for zone, lt_exception in (('base_metal', False), ('weld_metal', heat.weld_tl_unobtainable), ('heat_affected_zone', heat.haz_tl_unobtainable)):
            if lt_exception is not None and type(lt_exception) is not bool:
                raise ValueError('TL availability must be bool or None')
            specimens = getattr(heat, zone)
            if type(specimens) not in (tuple, list) or any((not isinstance(x, FractureSpecimen) for x in specimens)):
                raise ValueError('Provide a tuple or list of FractureSpecimen records')
            add(f'{heat.heat_id}.{zone}.three_specimens', '(-a)(-1)', len(specimens) >= 3)
            for index, specimen in enumerate(specimens, 1):
                if type(specimen.orientation) is not str or specimen.orientation not in ('TL', 'LT'):
                    raise ValueError('Orientation must be TL or LT')
                add(f'{heat.heat_id}.{zone}.{index}.orientation', '(-a)(-1)', True if specimen.orientation == 'TL' else lt_exception)
                measurements.append(_dimension(specimen.kih_ksi_sqrt_in, 'measured KIH'))
    lowest = min(measurements, default=None)
    kia = None if maximum_kia_ksi_sqrt_in is None else _dimension(maximum_kia_ksi_sqrt_in, _piping_reference_rc3('rc3:b3112.pl371_option_b:105:33'), allow_zero=True)
    required = None if kia is None else max(Fraction(_piping_reference_rc3('rc3:b3112.pl371_option_b:106:53')), kia)
    add('crack_analysis_per_kd10_or_prescribed_geometry', '(-a)(-4)', crack_analysis_per_kd10_or_prescribed_geometry)
    adequate = None
    if lowest is not None:
        if lowest < 50:
            adequate = False
        elif required is not None:
            adequate = lowest >= required
    add('minimum_measured_kih_meets_threshold', '(-a)(-6)', adequate)
    add('phosphorus_at_most_0_015_weight_percent', '(-b)', None if phosphorus_weight_percent is None else _dimension(phosphorus_weight_percent, 'phosphorus weight percent', allow_zero=True) <= Fraction(_piping_reference_rc3('rc3:b3112.pl371_option_b:116:104'), _piping_reference_rc3('rc3:b3112.pl371_option_b:116:108')))
    add('inclusion_shape_controlled', '(-b)', inclusion_shape_controlled)
    add('api_5l_psl2_met', '(-c)', api_5l_psl2_met)
    add('brittle_fracture_control_met', '(-d)', brittle_fracture_control_met)
    add('ductile_fracture_arrest_met', '(-e)', ductile_fracture_arrest_met)
    for field, clause, value, ceiling in (('pipe_ultimate_tensile_ksi', '(-f)', pipe_ultimate_tensile_ksi, _piping_reference_rc3('rc3:b3112.pl371_option_b:122:73')), ('weld_ultimate_tensile_ksi', '(-g)', weld_ultimate_tensile_ksi, _piping_reference_rc3('rc3:b3112.pl371_option_b:123:73')), ('smys_ksi', '(-h)', smys_ksi, _piping_reference_rc3('rc3:b3112.pl371_option_b:124:39'))):
        add(field, clause, None if value is None else _dimension(value, field) <= ceiling)
    return OptionBReview(lowest, required, tuple(findings))

class ChemistrySource(Protocol):

    def pl371_chemistry(self) -> list[dict]:
        ...

@owned_record
@dataclass(frozen=True)
class PipeChemistry:
    family: str
    carbon_percent: Fraction
    sulfur_percent: Fraction

def chemistry_group(source: ChemistrySource, chemistry: PipeChemistry) -> str | None:
    """See the public API and extraction documentation."""
    row = chemistry_group_basis(source, chemistry)
    return row['group'] if row is not None else None

def _validated_chemistry(chemistry: PipeChemistry):
    if not isinstance(chemistry, PipeChemistry):
        raise ValueError('Provide a PipeChemistry record')
    if type(chemistry.family) is not str or chemistry.family not in ('C-Mn', 'HSLA'):
        raise ValueError('Select C-Mn or HSLA')
    carbon = _dimension(chemistry.carbon_percent, 'carbon weight percent', allow_zero=True)
    sulfur = _dimension(chemistry.sulfur_percent, 'sulfur weight percent', allow_zero=True)
    if carbon + sulfur > 100:
        raise ValueError('Combined carbon and sulfur weight percent must not exceed 100')
    return (carbon, sulfur)

def chemistry_group_basis(source: ChemistrySource, chemistry: PipeChemistry) -> dict | None:
    """Return the matching Table PL-3.7.1-4 row with its source evidence."""
    carbon, sulfur = _validated_chemistry(chemistry)

    def contains(value, lower, upper):
        return (lower is None or value > Fraction(lower)) and (upper is None or value <= Fraction(upper))
    matches = [row for row in source.pl371_chemistry() if row['family'] == chemistry.family and contains(carbon, row['carbon_gt'], row['carbon_le']) and contains(sulfur, row['sulfur_gt'], row['sulfur_le'])]
    if len(matches) > 1:
        raise ValueError('Overlapping Table PL-3.7.1-4 bands')
    return matches[0] if matches else None

def review_qualification_transfer(source: ChemistrySource, *, same_specification_and_grade: bool | None=None, similar_specification_and_grade: bool | None=None, qualified_chemistry: PipeChemistry | None=None, candidate_chemistry: PipeChemistry | None=None, same_heat_treatment: bool | None=None, welded_joints_meet_qualified_wps: bool | None=None, qualified_tensile=None, candidate_tensile=None, qualified_yield=None, candidate_yield=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    for value in (same_specification_and_grade, similar_specification_and_grade, same_heat_treatment, welded_joints_meet_qualified_wps):
        if value is not None and type(value) is not bool:
            raise ValueError('Transfer evidence must be bool or None')
    for chemistry in (qualified_chemistry, candidate_chemistry):
        if chemistry is not None:
            _validated_chemistry(chemistry)
    for value in (qualified_tensile, candidate_tensile, qualified_yield, candidate_yield):
        if value is not None:
            _dimension(value, 'transfer strength')
    composition_match = None
    if qualified_chemistry is not None and candidate_chemistry is not None:
        qualified_group = chemistry_group(source, qualified_chemistry)
        candidate_group = chemistry_group(source, candidate_chemistry)
        composition_match = qualified_group is not None and qualified_group == candidate_group
    similar_route = (similar_specification_and_grade, composition_match)
    similar_ok = False if False in similar_route else None if None in similar_route else True
    routes = (same_specification_and_grade, similar_ok)
    material_ok = True if True in routes else None if None in routes else False

    def strength_ok(candidate, qualified):
        if candidate is None or qualified is None:
            return None
        return 100 * _dimension(candidate, 'candidate strength') <= 105 * _dimension(qualified, 'qualified strength')
    return tuple((Finding(field, 'PL-3.7.1(b)(2)(-a)(-3)', {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], 152) for field, value in (('same_grade_or_similar_grade_with_matching_chemistry', material_ok), ('same_heat_treatment', same_heat_treatment), ('candidate_tensile_at_most_105_percent', strength_ok(candidate_tensile, qualified_tensile)), ('candidate_yield_at_most_105_percent', strength_ok(candidate_yield, qualified_yield)), ('welded_joints_meet_qualified_wps', welded_joints_meet_qualified_wps))))
