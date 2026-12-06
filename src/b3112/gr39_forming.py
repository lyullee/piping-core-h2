"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from fractions import Fraction
from enum import Enum
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension

def _forming_dimension(value, name, *, allow_zero=False):
    if isinstance(value, Enum):
        raise ValueError(name + ' requires a native exact number')
    return _dimension(value, name, allow_zero=allow_zero)

def review_forming_condition(*, surface_free_of_cracks=None, surface_substantially_free_of_buckling=None, finished_thickness=None, required_design_thickness=None, hydrogen_service=True, cold_work_effects_considered=None, bend_process=None, ferritic=None, bend_below_transformation_range=None, bend_above_transformation_range=None, bend_temperature_suitable=None, qualified_bend_design_required=None, conforms_to_qualified_bend_design=None, method_suitable_for_material=None, method_suitable_for_service=None, method_suitable_for_forming_severity=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    if bend_process not in (None, 'hot', 'cold'):
        raise ValueError('bend_process must be hot, cold, or None for forming only')
    if type(hydrogen_service) is not bool:
        raise ValueError('hydrogen_service must be bool')
    thickness = None if finished_thickness is None else _dimension(finished_thickness, _piping_reference_rc3('rc3:b3112.gr39_forming:33:87'))
    required = None if required_design_thickness is None else _dimension(required_design_thickness, _piping_reference_rc3('rc3:b3112.gr39_forming:34:100'))
    checks = [('surface_free_of_cracks', 'GR-3.9', surface_free_of_cracks), ('surface_substantially_free_of_buckling', 'GR-3.9', surface_substantially_free_of_buckling), ('finished_thickness_meets_design', 'GR-3.9', None if thickness is None or required is None else thickness >= required), ('method_suitable_for_material', 'GR-3.9', method_suitable_for_material), ('method_suitable_for_service', 'GR-3.9', method_suitable_for_service), ('method_suitable_for_forming_severity', 'GR-3.9', method_suitable_for_forming_severity)]
    for flag in (ferritic, qualified_bend_design_required):
        if flag is not None and type(flag) is not bool:
            raise ValueError('Applicability flags must be bool or None')
    if hydrogen_service:
        checks.append(('cold_work_effects_considered', 'GR-3.9', cold_work_effects_considered))
    if bend_process == 'cold' and ferritic is not False:
        checks.append(('bend_below_transformation_range', 'GR-3.9.1(b)(1)', bend_below_transformation_range if ferritic is True else None))
    if bend_process == 'hot':
        checks.extend((('bend_above_transformation_range', 'GR-3.9.1(b)(2)', bend_above_transformation_range), ('bend_temperature_suitable', 'GR-3.9.1(b)(2)', bend_temperature_suitable)))
    if bend_process is not None and qualified_bend_design_required is not False:
        checks.append(('conforms_to_qualified_bend_design', 'GR-3.9.1(c)', conforms_to_qualified_bend_design if qualified_bend_design_required is True else None))
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    for name, _, value in checks:
        if value is not None and type(value) is not bool:
            raise ValueError(f'{name} must be bool or None')
    return tuple((Finding(name, clause, statuses[value], 66) for name, clause, value in checks))

@owned_record
@dataclass(frozen=True)
class BendFlatteningReview:
    measured_fraction: Fraction | None
    allowable_fraction: Fraction
    findings: tuple[Finding, ...]

def review_bend_flattening(*, nominal_od, pressure_service, maximum_diameter=None, minimum_diameter=None, metal_removed_to_achieve_limit=None) -> BendFlatteningReview:
    """See the public API and extraction documentation."""
    limits = {'internal': Fraction(_piping_reference_rc3('rc3:b3112.gr39_forming:78:35'), _piping_reference_rc3('rc3:b3112.gr39_forming:78:38')), 'external': Fraction(_piping_reference_rc3('rc3:b3112.gr39_forming:78:65'), _piping_reference_rc3('rc3:b3112.gr39_forming:78:68')), 'both': Fraction(_piping_reference_rc3('rc3:b3112.gr39_forming:78:91'), _piping_reference_rc3('rc3:b3112.gr39_forming:78:94'))}
    if type(pressure_service) is not str or pressure_service not in limits:
        raise ValueError('pressure_service must be internal, external, or both')
    if metal_removed_to_achieve_limit is not None and type(metal_removed_to_achieve_limit) is not bool:
        raise ValueError('metal_removed_to_achieve_limit must be bool or None')
    nominal = _forming_dimension(nominal_od, _piping_reference_rc3('rc3:b3112.gr39_forming:83:45'))
    maximum = None if maximum_diameter is None else _forming_dimension(maximum_diameter, 'maximum diameter')
    minimum = None if minimum_diameter is None else _forming_dimension(minimum_diameter, 'minimum diameter')
    measured = None
    if maximum is not None and minimum is not None:
        if maximum < minimum:
            raise ValueError(_piping_reference_rc3('rc3:b3112.gr39_forming:89:29'))
        measured = (maximum - minimum) / nominal
    limit = limits[pressure_service]
    statuses = {None: 'needs_evidence', True: 'met', False: 'not_met'}
    checks = (('flattening_within_limit', None if measured is None else measured <= limit), ('no_metal_removed_to_achieve_limit', None if metal_removed_to_achieve_limit is None else not metal_removed_to_achieve_limit))
    findings = tuple((Finding(name, 'GR-3.9.1(a)', statuses[met], 66) for name, met in checks))
    return BendFlatteningReview(measured, limit, findings)

@owned_record
@dataclass(frozen=True)
class FormingHeatTreatment:
    required: bool | None
    reasons: tuple[str, ...]
    pending: tuple[str, ...]
    treatment_table: str = 'GR-3.6.1-1'

def review_forming_post_heat_treatment(basis: FormingHeatTreatment, *, performed_in_accordance_with_gr36=None, gr36_findings: tuple[Finding, ...]=()) -> Finding:
    """See the public API and extraction documentation."""
    gr36_findings = tuple(gr36_findings)
    if not isinstance(basis, FormingHeatTreatment) or (basis.required is not None and type(basis.required) is not bool):
        raise ValueError('Forming treatment basis requires a native bool or unknown requirement')
    if type(basis.treatment_table) is not str or basis.treatment_table != 'GR-3.6.1-1':
        raise ValueError('Unsupported forming treatment table')
    for values in (basis.reasons, basis.pending):
        if not isinstance(values, (tuple, list)) or any((type(value) is not str or not value.strip() for value in values)):
            raise ValueError('Forming basis reasons and pending inputs require native nonempty text')
    if performed_in_accordance_with_gr36 is not None and type(performed_in_accordance_with_gr36) is not bool:
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr39_forming:124:25'))
    if any((not isinstance(finding, Finding) or type(finding.clause) is not str or type(finding.status) is not str or (finding.status not in _piping_reference('b3112.gr39_forming:124:71')) or (not finding.clause.startswith(('GR-3.6.', 'GR-3.6(')) and finding.clause != 'GR-3.6') for finding in gr36_findings)):
        raise ValueError('Provide findings from GR-3.6 only')
    statuses = {finding.status for finding in gr36_findings}
    if 'error' in statuses:
        status = 'error'
    elif basis.required is False:
        status = 'not_applicable'
    elif basis.required is None:
        status = 'needs_evidence'
    elif performed_in_accordance_with_gr36 is False or 'not_met' in statuses:
        status = 'not_met'
    elif performed_in_accordance_with_gr36 is None or 'needs_evidence' in statuses:
        status = 'needs_evidence'
    else:
        status = 'met'
    return Finding('post_heat_treatment_conforms_to_gr36', 'GR-3.9.2', status, 66)

def forming_heat_treatment(*, process, p_number, fiber_elongation_percent=None, basic_minimum_elongation_percent=None, retained_elongation_demonstrated_percent=None, impact_testing_required=None, engineering_design_requires_treatment=None) -> FormingHeatTreatment:
    """See the public API and extraction documentation."""
    if type(process) is not str or process not in ('hot', 'cold') or type(p_number) is not str or (not p_number.strip()):
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr39_forming:153:25'))
    for flag in (impact_testing_required, engineering_design_requires_treatment):
        if flag is not None and type(flag) is not bool:
            raise ValueError('Applicability evidence must be bool or None')
    for name, value in (('fiber_elongation_percent', fiber_elongation_percent), ('basic_minimum_elongation_percent', basic_minimum_elongation_percent), ('retained_elongation_demonstrated_percent', retained_elongation_demonstrated_percent)):
        if value is not None:
            _forming_dimension(value, name, allow_zero=name != 'basic_minimum_elongation_percent')
    group = p_number.strip().upper()
    if process == 'hot':
        required = group in _piping_reference('b3112.gr39_forming:161:28')
        return FormingHeatTreatment(required, ('GR-3.9.1(d)',) if required else (), ())
    for flag in (impact_testing_required, engineering_design_requires_treatment):
        if flag is not None and type(flag) is not bool:
            raise ValueError('Applicability evidence must be bool or None')
    fiber = None if fiber_elongation_percent is None else _dimension(fiber_elongation_percent, 'fiber elongation percent', allow_zero=True)
    reasons = []
    pending = []
    if group in _piping_reference('b3112.gr39_forming:171:16'):
        retained = None if retained_elongation_demonstrated_percent is None else _dimension(retained_elongation_demonstrated_percent, 'demonstrated retained elongation', allow_zero=True)
        if retained is None or retained < 10:
            if fiber is None or basic_minimum_elongation_percent is None:
                if fiber is None:
                    pending.append('fiber_elongation_percent')
                if basic_minimum_elongation_percent is None:
                    pending.append('basic_minimum_elongation_percent')
            elif 2 * fiber > _dimension(basic_minimum_elongation_percent, _piping_reference_rc3('rc3:b3112.gr39_forming:182:74')):
                reasons.append('GR-3.9.1(e)(1)')
    if impact_testing_required is not False and (fiber is None or fiber > 5):
        if impact_testing_required is True and fiber is not None:
            reasons.append('GR-3.9.1(e)(2)')
        else:
            if impact_testing_required is None:
                pending.append('impact_testing_required')
            if fiber is None:
                pending.append('fiber_elongation_percent')
    if engineering_design_requires_treatment is True:
        reasons.append('GR-3.9.1(e)(3)')
    elif engineering_design_requires_treatment is None:
        pending.append('engineering_design_requires_treatment')
    required = True if reasons else None if pending else False
    return FormingHeatTreatment(required, tuple(reasons), tuple(dict.fromkeys(pending)))
