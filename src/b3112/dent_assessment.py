"""GR-5.6 dent classification for the 2014 edition."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from decimal import Context, Decimal, localcontext
from enum import Enum
from fractions import Fraction
from .dent_strain import DentGeometry, DentStrain, estimate_dent_strain
from .ip34_design_evidence import Finding

class WeldImpact(Enum):
    NONE = 'none'
    DUCTILE = 'ductile'
    NONDUCTILE = 'nonductile'
    UNKNOWN = 'unknown'

class Status(Enum):
    INJURIOUS = 'injurious'
    NOT_INJURIOUS = 'not_injurious'
    NEEDS_REVIEW = 'needs_review'

@owned_record
@dataclass(frozen=True)
class Observations:
    external_mechanical_damage: bool | None
    cracks: bool | None
    corrosion_exceeds_gr532: bool | None
    weld: WeldImpact
    ductile_weld_analysis_safe: bool | None = None
    device_passage_safe: bool | None = None

@owned_record
@dataclass(frozen=True)
class Assessment:
    status: Status
    findings: tuple[str, ...]
    missing: tuple[str, ...]
    depth_ratio: Decimal
    strains: DentStrain
    device_passage_safe: bool | None
    source_pages: tuple[int, int] = _piping_reference('b3112.dent_assessment:46:36')

def review_device_passage(*, plain_dent: bool | None, passage_required: bool | None, passage_safe: bool | None, dent_removed_before_passage: bool | None=None) -> tuple[Finding, ...]:
    """Review GR-5.6(a) passage separately from the injury classification."""
    values = (plain_dent, passage_required, passage_safe, dent_removed_before_passage)
    if any((value is not None and type(value) is not bool for value in values)):
        raise ValueError('Device passage evidence must be bool or None')
    applies = False if False in values[:2] else None if None in values[:2] else True
    if applies is False:
        assessment = removal = 'not_applicable'
    elif applies is None or passage_safe is None:
        assessment = removal = 'needs_evidence'
    else:
        assessment = 'met'
        removal = 'not_applicable' if passage_safe else {True: 'met', False: 'recommended_action', None: 'needs_evidence'}[dent_removed_before_passage]
    return (Finding('device_passage_safety_assessed', 'GR-5.6(a)', assessment, _piping_reference_rc3('rc3:b3112.dent_assessment:70:75')), Finding('unsafe_dent_removed_before_device_passage', 'GR-5.6(a)', removal, _piping_reference_rc3('rc3:b3112.dent_assessment:71:83')))

def assess_dent(geometry: DentGeometry, observed: Observations) -> Assessment:
    if not isinstance(observed, Observations) or not isinstance(observed.weld, WeldImpact):
        raise ValueError('Dent observations require an explicit WeldImpact Enum')
    for name in _piping_reference('b3112.dent_assessment:76:16'):
        value = getattr(observed, name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{name} must be bool or None')
    strain = estimate_dent_strain(geometry)
    d, r1, r2, t, depth, length = map(Fraction, (geometry.nominal_outside_diameter, geometry.transverse_radius, geometry.longitudinal_radius, geometry.wall_thickness, geometry.dent_depth, geometry.dent_length))
    e1 = t / 2 * (2 / d - 1 / r1)
    e2 = -t / (2 * r2)
    e3 = (depth / length) ** 2 / 2
    inside = e2 + e3
    outside = -e2 + e3
    excessive_strain = max(e1 ** 2 - e1 * inside + inside ** 2, e1 ** 2 + e1 * outside + outside ** 2) > Fraction(_piping_reference_rc3('rc3:b3112.dent_assessment:89:89'), _piping_reference_rc3('rc3:b3112.dent_assessment:89:91'))
    with localcontext(Context(prec=34)):
        ratio = geometry.dent_depth / geometry.nominal_outside_diameter
    deep_plain = Fraction(geometry.dent_depth) * 100 > Fraction(geometry.nominal_outside_diameter) * 6
    deep_weld = Fraction(geometry.dent_depth) * 100 > Fraction(geometry.nominal_outside_diameter) * 2
    findings, missing = ([], [])
    for field, clause in _piping_reference('b3112.dent_assessment:94:25'):
        value = getattr(observed, field)
        if value is True:
            findings.append(clause)
        elif value is not False:
            missing.append(field)
    if observed.weld is WeldImpact.NONDUCTILE:
        findings.append('GR-5.6(f)')
    elif observed.weld is WeldImpact.DUCTILE and deep_weld:
        if excessive_strain or observed.ductile_weld_analysis_safe is False:
            findings.append('GR-5.6(e)')
        elif observed.ductile_weld_analysis_safe is not True:
            missing.append('ductile_weld_analysis_safe')
    elif observed.weld is WeldImpact.NONE and deep_plain and excessive_strain:
        findings.append('GR-5.6(a)')
    elif observed.weld not in (WeldImpact.NONE, WeldImpact.DUCTILE):
        missing.append('weld_impact')
    status = Status.INJURIOUS if findings else Status.NEEDS_REVIEW if missing else Status.NOT_INJURIOUS
    return Assessment(status, tuple(findings), tuple(missing), ratio, strain, observed.device_passage_safe)
