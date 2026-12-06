"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from dataclasses import dataclass
from decimal import Context, Decimal, localcontext
from fractions import Fraction
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension

@owned_record
@dataclass(frozen=True)
class RiskAssessmentReview:
    potential_impact_radius_ft: Decimal
    buildings_within_radius: int
    full_assessment_required: bool | None
    finding: Finding
    potential_impact_radius_squared_ft2: Fraction | None = None

def review_risk_assessment(*, maop_psi, nominal_diameter_in, occupied_building_distances_ft: tuple=(), survey_complete: bool | None=None, full_risk_assessment_completed: bool | None=None) -> RiskAssessmentReview:
    """Screen a proposed segment using surveyed shortest distances to that segment.

    The caller establishes occupancy and the survey geometry per B31.8S.
    Include a building touching the boundary. A positive hit triggers assessment
    even when the survey is incomplete.
    """
    for name, value in (('survey_complete', survey_complete), ('full_risk_assessment_completed', full_risk_assessment_completed)):
        if value is not None and type(value) is not bool:
            raise ValueError(f'{name} must be bool or None')
    pressure = _dimension(maop_psi, 'MAOP')
    diameter = _dimension(nominal_diameter_in, _piping_reference_rc3('rc3:b3112.pl35_risk:37:47'))
    if type(occupied_building_distances_ft) not in (tuple, list):
        raise ValueError('Occupied building distances must be a tuple or list')
    radius_squared = Fraction(_piping_reference_rc3('rc3:b3112.pl35_risk:40:30'), _piping_reference_rc3('rc3:b3112.pl35_risk:40:34')) ** 2 * pressure * diameter ** 2
    hits = sum((_dimension(distance, 'building distance', allow_zero=True) ** 2 <= radius_squared for distance in occupied_building_distances_ft))
    required = True if hits else False if survey_complete is True else None
    if required is False:
        status = 'not_applicable'
    elif required is None:
        status = 'needs_evidence'
    else:
        status = {True: 'met', False: 'not_met', None: 'needs_evidence'}[full_risk_assessment_completed]
    with localcontext(Context(prec=34)):
        radius = (Decimal(radius_squared.numerator) / Decimal(radius_squared.denominator)).sqrt()
    return RiskAssessmentReview(radius, hits, required, Finding('full_risk_assessment', 'PL-3.5(b)', status, 148), radius_squared)
