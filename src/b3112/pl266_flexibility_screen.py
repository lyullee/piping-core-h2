"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from dataclasses import dataclass, field
from fractions import Fraction
from .pl231_reinforcement import _dimension
from .system_analysis import SystemAnalysisRecord, AnalysisBoundary, boundary

def _validated_geometry(value):
    for name in ('uniform_size', 'intermediate_restraints', 'severe_cyclic_service'):
        if type(getattr(value, name)) is not bool:
            raise ValueError('Empirical applicability flags must be bool')
    if type(value.fixation_points) is not int or value.fixation_points < 0:
        raise ValueError('fixation_points must be a nonnegative integer')
    names = ('outside_diameter_in', 'displacement_in', 'developed_length_ft', 'anchor_separation_ft')
    dimensions = tuple((_dimension(getattr(value, name), name, allow_zero=name in ('displacement_in', 'anchor_separation_ft')) for name in names))
    if dimensions[2] < dimensions[3]:
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl266_flexibility_screen:22:25'))
    return dimensions

@owned_record
@dataclass(frozen=True)
class EmpiricalGeometry:
    """PL-2.6.6(a)(3) uses inches for D and Y and feet for L and U."""
    outside_diameter_in: Fraction
    displacement_in: Fraction
    developed_length_ft: Fraction
    anchor_separation_ft: Fraction
    fixation_points: int
    uniform_size: bool
    intermediate_restraints: bool
    severe_cyclic_service: bool

    def __post_init__(self):
        for name, value in zip(('outside_diameter_in', 'displacement_in', 'developed_length_ft', 'anchor_separation_ft'), _validated_geometry(self)):
            object.__setattr__(self, name, value)

@owned_record
@dataclass(frozen=True)
class FlexibilityScreen:
    status: str
    clause: str
    ratio: Fraction | None = None
    limit: Fraction | None = None
    pdf_page: int = _piping_reference_rc3('rc3:b3112.pl266_flexibility_screen:53:20')
    cautions: tuple[str, ...] = ()
    analysis_boundary: AnalysisBoundary = field(default_factory=lambda: boundary('screening'))

def screen_flexibility(*, unrestrained: bool | None=None, duplicates_successful_system_without_significant_change: bool | None=None, adequate_by_previously_analyzed_comparison: bool | None=None, empirical: EmpiricalGeometry | None=None, analysis_record: SystemAnalysisRecord | None=None) -> FlexibilityScreen:
    """Return a documented exemption route or the analysis recommendation."""
    if analysis_record is not None and (not isinstance(analysis_record, SystemAnalysisRecord)):
        raise ValueError('Expected SystemAnalysisRecord')
    if analysis_record is not None and analysis_record.context.units['length'] != 'in':
        raise ValueError('PL empirical screen requires an explicit native inch/foot geometry basis')

    def scope(route):
        return boundary('screening', analysis_record, route=route)
    if empirical is not None and (not isinstance(empirical, EmpiricalGeometry)):
        raise ValueError('Expected EmpiricalGeometry')
    dimensions = None if empirical is None else _validated_geometry(empirical)
    prior = duplicates_successful_system_without_significant_change
    comparison = adequate_by_previously_analyzed_comparison
    for value in (unrestrained, prior, comparison):
        if value is not None and type(value) is not bool:
            raise ValueError('Applicability and comparison evidence must be bool or None')
    if unrestrained is not True:
        status = 'not_applicable' if unrestrained is False else 'needs_evidence'
        return FlexibilityScreen(status, 'PL-2.6.6(a)', analysis_boundary=scope(status))
    if prior is True:
        return FlexibilityScreen('successful_service_record', 'PL-2.6.6(a)(1)', analysis_boundary=scope('successful_service_record'))
    if comparison is True:
        return FlexibilityScreen('previously_analyzed_comparison', 'PL-2.6.6(a)(2)', analysis_boundary=scope('previously_analyzed_comparison'))
    clause = 'PL-2.6.6(a)(3)'
    ratio = None
    limit = Fraction(_piping_reference_rc3('rc3:b3112.pl266_flexibility_screen:86:21'), _piping_reference_rc3('rc3:b3112.pl266_flexibility_screen:86:24'))
    cautions = ()
    if empirical is not None:
        d, y, length, separation = dimensions
        if empirical.severe_cyclic_service:
            cautions = (_piping_reference_rc3('rc3:b3112.pl266_flexibility_screen:91:24'),)
        elif empirical.uniform_size and empirical.fixation_points <= 2 and (not empirical.intermediate_restraints):
            if length == separation:
                cautions = ('The empirical equation is undefined at L = U.',)
            else:
                ratio = d * y / (length - separation) ** 2
                cautions = (_piping_reference_rc3('rc3:b3112.pl266_flexibility_screen:98:20'), 'Evaluate terminal reactions separately.')
                if ratio <= limit:
                    return FlexibilityScreen('empirical_screen_met', clause, ratio, limit, cautions=cautions, analysis_boundary=scope('empirical_screen_met'))
    if empirical is None or prior is None or comparison is None:
        return FlexibilityScreen('needs_evidence', 'PL-2.6.6(a)', ratio, limit, cautions=cautions, analysis_boundary=scope('needs_evidence'))
    return FlexibilityScreen('analysis_recommended', 'PL-2.6.6(b)', ratio, limit, cautions=cautions, analysis_boundary=scope('analysis_recommended'))
