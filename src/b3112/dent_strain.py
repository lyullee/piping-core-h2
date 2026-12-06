"""Appendix D-2 dent strain estimation for B31.12-2014."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from dataclasses import dataclass, fields
from decimal import Decimal, localcontext, Context, ROUND_HALF_EVEN
from .ip34_design_evidence import Finding

@owned_record
@dataclass(frozen=True)
class MeasurementEvidence:
    """See the public API and extraction documentation."""
    method: str | None = None
    source_reference: str | None = None
    depth_and_shape_resolved: bool | None = None
    contour_processing_reference: str | None = None

def review_dent_measurement(evidence: MeasurementEvidence) -> tuple[Finding, ...]:
    """Review provenance for the contour measurement routes described in D-1."""
    if evidence.method is not None and (type(evidence.method) is not str or evidence.method not in ('deformation_ili', 'direct_contour_measurement')):
        raise ValueError('Unknown Appendix D contour measurement method')
    for name in ('source_reference', 'contour_processing_reference'):
        value = getattr(evidence, name)
        if value is not None and (type(value) is not str or not value.strip()):
            raise ValueError(f'{name} must be a nonempty string')
    resolved = evidence.depth_and_shape_resolved
    if resolved is not None and type(resolved) is not bool:
        raise ValueError(_piping_reference_rc3('rc3:b3112.dent_strain:30:25'))
    checks = (('contour_measurement_method_documented', 'met' if evidence.method else 'needs_evidence'), ('contour_measurement_source_documented', 'met' if evidence.source_reference else 'needs_evidence'), ('contour_resolves_depth_and_shape', {True: 'met', False: 'not_met', None: 'needs_evidence'}[resolved]))
    return tuple((Finding(field, 'D-1', status, 247) for field, status in checks))

@owned_record
@dataclass(frozen=True)
class DentGeometry:
    """All lengths use the same unit. Both curvature radii are signed."""
    nominal_outside_diameter: Decimal
    transverse_radius: Decimal
    longitudinal_radius: Decimal
    wall_thickness: Decimal
    dent_depth: Decimal
    dent_length: Decimal

@owned_record
@dataclass(frozen=True)
class DentStrain:
    """Dimensionless strains with a source location."""
    circumferential_bending: Decimal
    longitudinal_bending: Decimal
    longitudinal_extension: Decimal
    inside_surface: Decimal
    outside_surface: Decimal
    edition: str = 'B31.12-2014'
    clause: str = 'D-2'
    pdf_page: int = _piping_reference_rc3('rc3:b3112.dent_strain:64:20')
    printed_page: str = '231'
    figure: str = 'D-1-1'

def estimate_dent_strain(geometry: DentGeometry) -> DentStrain:
    """Evaluate the five expressions with the source's signed-radius convention."""
    for field in fields(geometry):
        value = getattr(geometry, field.name)
        if not isinstance(value, Decimal) or not value.is_finite():
            raise ValueError(f'{field.name} must be a finite Decimal')
    diameter = geometry.nominal_outside_diameter
    r1 = geometry.transverse_radius
    r2 = geometry.longitudinal_radius
    thickness = geometry.wall_thickness
    depth = geometry.dent_depth
    length = geometry.dent_length
    if min(diameter, thickness, length) <= 0 or depth < 0:
        raise ValueError('Diameter, thickness and length must be positive; depth must be nonnegative')
    if r1 == 0 or r2 == 0:
        raise ValueError('Both signed curvature radii must be nonzero')
    with localcontext(Context(prec=34, rounding=ROUND_HALF_EVEN)):
        r0 = diameter / 2
        e1 = thickness / 2 * (1 / r0 - 1 / r1)
        e2 = -thickness / (2 * r2)
        e3 = (depth / length) ** 2 / 2
        inside_longitudinal = e2 + e3
        outside_longitudinal = -e2 + e3
        inside = (e1 ** 2 - e1 * inside_longitudinal + inside_longitudinal ** 2).sqrt()
        outside = (e1 ** 2 + e1 * outside_longitudinal + outside_longitudinal ** 2).sqrt()
        return DentStrain(e1, e2, e3, inside, outside)
