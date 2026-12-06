"""Review GR-5.6.1 method-specific conditions for a documented repair."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass, fields
from enum import Enum
from decimal import Decimal
from .repair_evidence import EvidenceCheck
from .repair_limits import GrindingLimits, PressureReduction

class Method(Enum):
    PRESSURE_REDUCTION = 'pressure_reduction'
    CYLINDER_REPLACEMENT = 'cylinder_replacement'
    HOT_TAP_REMOVAL = 'hot_tap_removal'
    EXTERNAL_DAMAGE_GRINDING = 'external_damage_grinding'
    SCC_GRINDING = 'scc_grinding'
METHOD_CHECK_FIELDS = {Method.PRESSURE_REDUCTION: ('a', ('pressure_within_limit',)), Method.CYLINDER_REPLACEMENT: ('b', ('facility_taken_out_of_service', 'cylindrical_section_removed', 'replacement_design_pressure_at_least_original')), Method.HOT_TAP_REMOVAL: ('b', ('entire_defect_removed',)), Method.EXTERNAL_DAMAGE_GRINDING: _piping_reference('b3112.repair_method:25:37'), Method.SCC_GRINDING: _piping_reference('b3112.repair_method:27:25')}

@owned_record
@dataclass(frozen=True)
class MethodEvidence:
    facility_taken_out_of_service: bool | None = None
    cylindrical_section_removed: bool | None = None
    replacement_design_pressure_at_least_original: bool | None = None
    entire_defect_removed: bool | None = None
    smooth_contour: bool | None = None
    remaining_wall_verified: bool | None = None
    crack_sensitive_surface_exam_completed: bool | None = None
    scc_grinding_length_and_depth_acceptable: bool | None = None
    remaining_wall_verified_by_ut: bool | None = None

@owned_record
@dataclass(frozen=True)
class MethodReview:
    method: Method
    temporary_measure: bool
    checks: tuple[EvidenceCheck, ...]

    def __post_init__(self):
        if not isinstance(self.method, Method) or type(self.temporary_measure) is not bool:
            raise ValueError('MethodReview requires a Method and boolean temporary_measure')
        if self.temporary_measure != (self.method is Method.PRESSURE_REDUCTION):
            raise ValueError('Only pressure reduction is the temporary repair route')
        checks = tuple(self.checks)
        if not checks or any((not isinstance(check, EvidenceCheck) for check in checks)):
            raise ValueError('MethodReview requires method checks')
        if any((type(check.status) is not str or check.status not in ('met', 'not_met', 'needs_evidence') or type(check.field) is not str or (not check.field.strip()) or (type(check.clause) is not str) or (not check.clause.startswith('GR-5.6.1(')) or (type(check.pdf_page) is not int) or (check.pdf_page != _piping_reference_rc3('rc3:b3112.repair_method:63:69')) for check in checks)):
            raise ValueError('Invalid method check identity or status')
        if len({check.field for check in checks}) != len(checks):
            raise ValueError('Duplicate repair method check')
        suffix, required = METHOD_CHECK_FIELDS[self.method]
        if {check.field for check in checks} != set(required):
            raise ValueError(_piping_reference_rc3('rc3:b3112.repair_method:67:77'))
        if any((check.clause != 'GR-5.6.1(' + suffix + ')' for check in checks)):
            raise ValueError('Repair method check clause does not match the selected method')
        object.__setattr__(self, 'checks', checks)

def review_method(method: Method, evidence: MethodEvidence=MethodEvidence(), *, grinding: GrindingLimits | None=None, pressure: PressureReduction | None=None) -> MethodReview:
    """Evaluate method-specific inputs for an already classified injurious feature."""
    if not isinstance(method, Method):
        raise ValueError('method must be a Method')
    if not isinstance(evidence, MethodEvidence):
        raise ValueError('evidence must be MethodEvidence')
    if pressure is not None and (not isinstance(pressure, PressureReduction) or type(pressure.within_limit) is not bool or pressure.permanent_repair is not False):
        raise ValueError('pressure must be a temporary PressureReduction with a boolean result')
    if pressure is not None and (not isinstance(pressure.maximum_reduced_pressure, Decimal) or not pressure.maximum_reduced_pressure.is_finite() or pressure.maximum_reduced_pressure < 0):
        raise ValueError('pressure requires a finite nonnegative Decimal limit')
    if grinding is not None and (not isinstance(grinding, GrindingLimits) or any((type(v) is not bool for v in (grinding.indentation_within_limit, grinding.depth_within_limit))) or (grinding.length_within_limit is not None and type(grinding.length_within_limit) is not bool)):
        raise ValueError('grinding must be GrindingLimits with boolean or unresolved checks')
    if grinding is not None:
        maximum = grinding.maximum_longitudinal_length
        if maximum is not None and (not isinstance(maximum, Decimal) or not maximum.is_finite() or maximum <= 0):
            raise ValueError('A supplied grinding length limit must be finite and positive')
        if grinding.depth_within_limit is False and (maximum is not None or grinding.length_within_limit is not None):
            raise ValueError('The grinding length branch is unavailable when the depth exceeds its limit')
    if grinding is not None and method is not Method.EXTERNAL_DAMAGE_GRINDING:
        raise ValueError(_piping_reference_rc3('rc3:b3112.repair_method:99:25'))
    if pressure is not None and method is not Method.PRESSURE_REDUCTION:
        raise ValueError(_piping_reference_rc3('rc3:b3112.repair_method:101:25'))
    for field in fields(evidence):
        value = getattr(evidence, field.name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field.name} must be bool or None')
    checks = []

    def add(field, clause, value):
        status = {True: 'met', False: 'not_met', None: 'needs_evidence'}[value]
        checks.append(EvidenceCheck(field, clause, 76, status))
    if method is Method.PRESSURE_REDUCTION:
        add('pressure_within_limit', 'GR-5.6.1(a)', pressure.within_limit if pressure else None)
    elif method is Method.CYLINDER_REPLACEMENT:
        add('facility_taken_out_of_service', 'GR-5.6.1(b)', evidence.facility_taken_out_of_service)
        add('cylindrical_section_removed', 'GR-5.6.1(b)', evidence.cylindrical_section_removed)
        add('replacement_design_pressure_at_least_original', 'GR-5.6.1(b)', evidence.replacement_design_pressure_at_least_original)
    elif method is Method.HOT_TAP_REMOVAL:
        add('entire_defect_removed', 'GR-5.6.1(b)', evidence.entire_defect_removed)
    elif method is Method.EXTERNAL_DAMAGE_GRINDING:
        clause = 'GR-5.6.1(c)(3)'
        dimensions = None
        if grinding is not None:
            values = (grinding.indentation_within_limit, grinding.depth_within_limit, grinding.length_within_limit)
            dimensions = False if False in values else None if None in values else True
        add('grinding_dimensional_limits', clause, dimensions)
        for field in ('smooth_contour', 'remaining_wall_verified', 'crack_sensitive_surface_exam_completed', 'entire_defect_removed'):
            add(field, clause, getattr(evidence, field))
    elif method is Method.SCC_GRINDING:
        clause = 'GR-5.6.1(c)(4)'
        for field in ('scc_grinding_length_and_depth_acceptable', 'remaining_wall_verified_by_ut', 'crack_sensitive_surface_exam_completed', 'entire_defect_removed'):
            add(field, clause, getattr(evidence, field))
    return MethodReview(method, method is Method.PRESSURE_REDUCTION, tuple(checks))
