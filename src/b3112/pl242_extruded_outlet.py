"""Steel integral extruded outlet checks under PL-2.4.2 and Appendix F."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from dataclasses import dataclass
from decimal import Context, Decimal, localcontext
from fractions import Fraction
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension
from .pl241_multiple_openings import CombinedReview, MetalRegion, Opening, OpeningPair, review_combined_reinforcement
from .evaluation import owned_area_tuple, Evaluation, CheckResult, STATUSES

@owned_record
@dataclass(frozen=True)
class ExtrudedOutlet:
    run_od: Fraction
    branch_od: Fraction
    corroded_opening_id: Fraction
    net_run_wall: Fraction
    net_branch_wall: Fraction
    net_outlet_wall: Fraction
    required_run_wall: Fraction
    required_branch_wall: Fraction
    lip_height: Fraction
    contour_radius: Fraction
    steel_with_integral_reinforcement: bool | None = None
    axes_intersect_perpendicularly: bool | None = None
    geometry_limits_per_gr349_and_appendix_f_met: bool | None = None

@owned_record
@dataclass(frozen=True)
class ExtrudedOutletReview:
    findings: tuple[Finding, ...]
    k: Fraction | None = None
    zone_height: Decimal | None = None
    required_area: Decimal | None = None
    available_areas: tuple[Decimal, Decimal, Decimal] | None = None
    margin: Decimal | None = None
    exact_required_area: Fraction | None = None

    def __post_init__(self):
        object.__setattr__(self, 'available_areas', owned_area_tuple(self.available_areas, 3, 'ExtrudedOutletReview.available_areas'))
        object.__setattr__(self, 'findings', tuple(self.findings))

    def evaluate_area(self, target_id):
        checks = []
        for finding in self.findings:
            status = finding.status if finding.status in STATUSES else 'error'
            checks.append(CheckResult(target_id, finding.field, status, f'{finding.clause}: {finding.status}' if status in ('needs_evidence', 'not_applicable', 'error') else '', {'clause': finding.clause, 'pdf_page': finding.pdf_page}))
        if self.available_areas is None or self.exact_required_area is None:
            checks.append(CheckResult(target_id, 'calculated_area_basis', 'needs_evidence', 'Area calculation is unavailable until method prerequisites are established.'))
        return Evaluation('PL-2.4.2_area_and_method_prerequisites', (target_id,), tuple(checks))

    @property
    def run_wall_area(self) -> Decimal | None:
        return None if self.available_areas is None else self.available_areas[0]

    @property
    def branch_wall_area(self) -> Decimal | None:
        return None if self.available_areas is None else self.available_areas[1]

    @property
    def outlet_lip_area(self) -> Decimal | None:
        return None if self.available_areas is None else self.available_areas[2]

def review_extruded_outlet(outlet: ExtrudedOutlet) -> ExtrudedOutletReview:
    """Use consistent dimensions and pressure-design wall requirements excluding corrosion."""
    d = _dimension(outlet.branch_od, 'branch OD')
    run_od = _dimension(outlet.run_od, 'run OD')
    opening = _dimension(outlet.corroded_opening_id, 'corroded opening ID')
    radius = _dimension(outlet.contour_radius, _piping_reference_rc3('rc3:b3112.pl242_extruded_outlet:77:47'))
    height = _dimension(outlet.lip_height, 'lip height')
    run = _dimension(outlet.net_run_wall, 'net run wall')
    branch = _dimension(outlet.net_branch_wall, 'net branch wall')
    lip = _dimension(outlet.net_outlet_wall, 'net outlet wall')
    tr = _dimension(outlet.required_run_wall, 'required run wall')
    tb = _dimension(outlet.required_branch_wall, 'required branch wall')
    geometry = (('steel_with_integral_reinforcement', '(a)-(b)', outlet.steel_with_integral_reinforcement), ('axes_intersect_perpendicularly', '(c)', outlet.axes_intersect_perpendicularly), ('lip_height_at_least_contour_radius', '(a)', height >= radius), ('geometry_limits_per_gr349_and_appendix_f_met', '(d)', outlet.geometry_limits_per_gr349_and_appendix_f_met))
    findings = []
    for field, paragraph, value in geometry:
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')
        findings.append(Finding(field, 'PL-2.4.2' + paragraph, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], 142))
    if any((f.status != 'met' for f in findings)):
        status = 'not_applicable' if any((f.status == 'not_met' for f in findings)) else 'needs_evidence'
        findings.extend((Finding('run_and_branch_pressure_walls_meet', 'PL-2.4.2(f)', status, _piping_reference_rc3('rc3:b3112.pl242_extruded_outlet:99:81')), Finding('available_area_at_least_required', 'PL-2.4.2(e)-(f)', status, _piping_reference_rc3('rc3:b3112.pl242_extruded_outlet:100:83'))))
        return ExtrudedOutletReview(tuple(findings))
    ratio = d / run_od
    k = Fraction(_piping_reference_rc3('rc3:b3112.pl242_extruded_outlet:105:18'), _piping_reference_rc3('rc3:b3112.pl242_extruded_outlet:105:21')) if ratio <= Fraction(_piping_reference_rc3('rc3:b3112.pl242_extruded_outlet:105:46'), _piping_reference_rc3('rc3:b3112.pl242_extruded_outlet:105:49')) else Fraction(_piping_reference_rc3('rc3:b3112.pl242_extruded_outlet:105:67')) if ratio >= Fraction(_piping_reference_rc3('rc3:b3112.pl242_extruded_outlet:106:30'), _piping_reference_rc3('rc3:b3112.pl242_extruded_outlet:106:33')) else Fraction(_piping_reference_rc3('rc3:b3112.pl242_extruded_outlet:106:50'), _piping_reference_rc3('rc3:b3112.pl242_extruded_outlet:106:53')) + Fraction(_piping_reference_rc3('rc3:b3112.pl242_extruded_outlet:106:67'), _piping_reference_rc3('rc3:b3112.pl242_extruded_outlet:106:70')) * ratio
    required = k * tr * opening
    a1 = opening * (run - tr)
    a3 = 2 * radius * (lip - tb)
    zone_squared = Fraction(_piping_reference_rc3('rc3:b3112.pl242_extruded_outlet:110:28'), _piping_reference_rc3('rc3:b3112.pl242_extruded_outlet:110:32')) * d * lip
    a2_factor = 2 * (branch - tb)
    residual = required - a1 - a3
    squared_a2 = a2_factor ** 2 * zone_squared
    if a2_factor >= 0:
        area_ok = residual <= 0 or squared_a2 >= residual ** 2
    else:
        area_ok = residual < 0 and squared_a2 <= residual ** 2
    findings.extend((Finding('run_and_branch_pressure_walls_meet', 'PL-2.4.2(f)', 'met' if min(run - tr, branch - tb) >= _piping_reference_rc3('rc3:b3112.pl242_extruded_outlet:120:108') else 'not_met', _piping_reference_rc3('rc3:b3112.pl242_extruded_outlet:120:126')), Finding('available_area_at_least_required', 'PL-2.4.2(e)-(f)', 'met' if area_ok else 'not_met', _piping_reference_rc3('rc3:b3112.pl242_extruded_outlet:121:104'))))
    with localcontext(Context(prec=34)):

        def decimal(value):
            return Decimal(value.numerator) / Decimal(value.denominator)
        zone = decimal(zone_squared).sqrt()
        areas = (decimal(a1), decimal(a2_factor) * zone, decimal(a3))
        margin = areas[1] - decimal(residual)
        return ExtrudedOutletReview(tuple(findings), k, zone, decimal(required), areas, margin, required)

def review_combined_extruded_outlets(outlets: dict[str, ExtrudedOutlet], pairs: tuple[OpeningPair, ...], regions: tuple[MetalRegion, ...]) -> CombinedReview:
    """See the public API and extraction documentation."""
    openings = []
    for identifier, outlet in outlets.items():
        review = review_extruded_outlet(outlet)
        if review.exact_required_area is None:
            raise ValueError(f'Outlet {identifier!r} has unresolved or ineligible geometry')
        openings.append(Opening(identifier, outlet.corroded_opening_id, review.exact_required_area))
    return review_combined_reinforcement(tuple(openings), pairs, regions)

def review_outlet_marking(*, pressure_and_temperature_established_and_marked: bool | None=None, code_basis_marked: bool | None=None, manufacturer_name_or_trademark_marked: bool | None=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    findings = []
    for field, value in (('pressure_and_temperature_established_and_marked', pressure_and_temperature_established_and_marked), ('code_basis_marked', code_basis_marked), ('manufacturer_name_or_trademark_marked', manufacturer_name_or_trademark_marked)):
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')
        findings.append(Finding(field, 'PL-2.4.2(h)', {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], 142))
    return tuple(findings)
