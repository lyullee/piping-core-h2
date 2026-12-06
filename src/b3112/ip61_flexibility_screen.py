"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction
from enum import Enum
from .exact import decimal_display
from .system_analysis import SystemAnalysisRecord, AnalysisBoundary, boundary
from .gr52_operations import _work_control_finding

@owned_record
@dataclass(frozen=True)
class FlexibilityInput:
    """SI uses mm, m and MPa; US uses in, ft and ksi."""
    unit_system: str
    outside_diameter: Decimal
    displacement_resultant: Decimal
    developed_length: Decimal
    anchor_distance: Decimal
    allowable_displacement_stress_range: Decimal
    reference_modulus: Decimal
    fixation_points: int
    uniform_size: bool
    intermediate_restraints: bool
    successful_service_duplicate: bool = False
    adequate_by_analyzed_comparison: bool = False
    analysis_record: SystemAnalysisRecord | None = None

    def __post_init__(self):
        if self.unit_system not in ('SI', 'US'):
            raise ValueError('unit_system must be SI or US')
        for name in ('uniform_size', 'intermediate_restraints', 'successful_service_duplicate', 'adequate_by_analyzed_comparison'):
            if type(getattr(self, name)) is not bool:
                raise ValueError(f'{name} must be bool')
        if type(self.fixation_points) is not int or self.fixation_points < 0:
            raise ValueError('fixation_points must be a nonnegative integer')
        for name in _piping_reference('b3112.ip61_flexibility_screen:38:20'):
            value = getattr(self, name)
            if not isinstance(value, Decimal) or not value.is_finite() or value < 0:
                raise ValueError(f'Invalid {name}')
        if self.developed_length < self.anchor_distance:
            raise ValueError(_piping_reference_rc3('rc3:b3112.ip61_flexibility_screen:43:71'))
        if self.analysis_record is not None and (not isinstance(self.analysis_record, SystemAnalysisRecord)):
            raise ValueError('Expected SystemAnalysisRecord')
        if self.analysis_record is not None:
            units = self.analysis_record.context.units
            length, stress = ('mm', 'MPa') if self.unit_system == 'SI' else ('in', 'ksi')
            if units['length'] != length or units['stress'] != stress:
                raise ValueError(_piping_reference_rc3('rc3:b3112.ip61_flexibility_screen:47:83'))

@owned_record
@dataclass(frozen=True)
class FlexibilityReview:
    route: str
    lhs: Decimal | None = None
    limit: Decimal | None = None
    terminal_reactions_verified: bool = False
    caution: str | None = None
    clause: str = 'IP-6.1.5(a)'
    pdf_pages: tuple[int, int] = _piping_reference('b3112.ip61_flexibility_screen:57:33')
    exact_lhs: Fraction | None = None
    exact_limit: Fraction | None = None
    analysis_boundary: AnalysisBoundary = field(default_factory=lambda: boundary('screening'))

    def __post_init__(self):
        if self.terminal_reactions_verified is not False or not isinstance(self.analysis_boundary, AnalysisBoundary):
            raise ValueError('Screening does not verify terminal reactions')

def review_formal_analysis(screening: FlexibilityReview, *, method=None, demonstrated_configuration_range=None, nonstraight_component_sifs_included=None):
    """Review the selected formal method under IP-6.1.5(b)."""
    _validate_review(screening)
    if isinstance(method, Enum):
        raise TypeError('Formal analysis method requires its string role,not an Enum domain')
    if method not in (None, 'simplified', 'approximate', 'comprehensive'):
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip61_flexibility_screen:76:25'))
    required = screening.route == 'formal_analysis_required'
    return (_work_control_finding('formal_analysis_method_selected', 'IP-6.1.5(b)(1)', required, True if method is not None else None, page=_piping_reference_rc3('rc3:b3112.ip61_flexibility_screen:80:73')), _work_control_finding('within_demonstrated_configuration_range', 'IP-6.1.5(b)(2)', method in ('simplified', 'approximate') if method else None, demonstrated_configuration_range, page=_piping_reference_rc3('rc3:b3112.ip61_flexibility_screen:83:69')), _work_control_finding('nonstraight_component_sifs_included', 'IP-6.1.5(b)(4)', method == 'comprehensive' if method else None, nonstraight_component_sifs_included, page=_piping_reference_rc3('rc3:b3112.ip61_flexibility_screen:86:72')))

def review_system_analysis_basis(*, ip614_assumptions_followed=None, system_between_anchors_analyzed_as_whole=None, line_components_and_restraints_accounted_for=None, support_friction_accounted_for=None, displacements_over_applicable_temperature_range_accounted_for=None):
    """Review the assumptions and modeled scope under IP-6.1.5(c)."""
    checks = (('ip614_assumptions_followed', ip614_assumptions_followed), ('system_between_anchors_analyzed_as_whole', system_between_anchors_analyzed_as_whole), ('line_components_and_restraints_accounted_for', line_components_and_restraints_accounted_for), ('support_friction_accounted_for', support_friction_accounted_for), ('displacements_over_applicable_temperature_range_accounted_for', displacements_over_applicable_temperature_range_accounted_for))
    return tuple((_work_control_finding(field, 'IP-6.1.5(c)', True, value, page=115) for field, value in checks))

def screen_flexibility(design: FlexibilityInput) -> FlexibilityReview:
    """See the public API and extraction documentation."""
    _validate_design(design)

    def scope(route):
        return boundary('screening', design.analysis_record, route=route)
    for name in ('uniform_size', 'intermediate_restraints', 'successful_service_duplicate', 'adequate_by_analyzed_comparison'):
        if type(getattr(design, name)) is not bool:
            raise ValueError(f'{name} must be bool')
    if design.successful_service_duplicate:
        return FlexibilityReview('successful_service_record', analysis_boundary=scope('successful_service_record'))
    if design.adequate_by_analyzed_comparison:
        return FlexibilityReview('previously_analyzed_comparison', analysis_boundary=scope('previously_analyzed_comparison'))
    if type(design.fixation_points) is not int or design.fixation_points < 0:
        raise ValueError('fixation_points must be a nonnegative integer')
    if not design.uniform_size or design.fixation_points > 2 or design.intermediate_restraints:
        return FlexibilityReview('formal_analysis_required', clause='IP-6.1.5(b)', analysis_boundary=scope('formal_analysis_required'))
    constants = {'SI': Decimal(_piping_reference_rc3('rc3:b3112.ip61_flexibility_screen:124:31')), 'US': Decimal(_piping_reference_rc3('rc3:b3112.ip61_flexibility_screen:124:54'))}
    if design.unit_system not in constants:
        raise ValueError('unit_system must be SI or US')
    for name in _piping_reference('b3112.ip61_flexibility_screen:125:16'):
        value = getattr(design, name)
        if not isinstance(value, Decimal) or not value.is_finite() or value < 0 or (value == 0 and name not in ('anchor_distance', 'displacement_resultant')):
            raise ValueError(f'Invalid {name}')
    if design.developed_length < design.anchor_distance:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip61_flexibility_screen:133:25'))
    if design.developed_length == design.anchor_distance:
        return FlexibilityReview('formal_analysis_required', caution='Equation (16) is undefined at L = U.', clause='IP-6.1.5(b)', analysis_boundary=scope('formal_analysis_required'))
    exact_lhs = Fraction(design.outside_diameter) * Fraction(design.displacement_resultant) / (Fraction(design.developed_length) - Fraction(design.anchor_distance)) ** 2
    exact_limit = Fraction(constants[design.unit_system]) * Fraction(design.allowable_displacement_stress_range) / Fraction(design.reference_modulus)
    meets = exact_lhs <= exact_limit
    lhs, limit = map(decimal_display, (exact_lhs, exact_limit))
    return FlexibilityReview('empirical_screen_met' if meets else 'formal_analysis_required', lhs, limit, caution=_piping_reference_rc3('rc3:b3112.ip61_flexibility_screen:145:17'), clause='IP-6.1.5(a)(3)' if meets else 'IP-6.1.5(b)', exact_lhs=exact_lhs, exact_limit=exact_limit, analysis_boundary=scope('empirical_screen_met' if meets else 'formal_analysis_required'))

def _validate_design(design):
    if type(design) is not FlexibilityInput:
        raise ValueError('Expected native FlexibilityInput')
    if isinstance(design.unit_system, Enum):
        raise TypeError('unit_system requires its SI/US string role,not an Enum domain')
    FlexibilityInput.__post_init__(design)
    if design.analysis_record is not None and type(design.analysis_record) is not SystemAnalysisRecord:
        raise ValueError('Expected native SystemAnalysisRecord')

def _validate_review(review):
    if type(review) is not FlexibilityReview:
        raise ValueError('Expected native FlexibilityReview')
    routes = {'successful_service_record', 'previously_analyzed_comparison', 'empirical_screen_met', 'formal_analysis_required'}
    if isinstance(review.route, Enum) or review.route not in routes:
        raise ValueError('Unknown flexibility screening route')
    if review.terminal_reactions_verified is not False or type(review.analysis_boundary) is not AnalysisBoundary:
        raise ValueError('Screening cannot verify terminal reactions or use a foreign boundary')
    if review.pdf_pages != _piping_reference('b3112.ip61_flexibility_screen:167:25') or type(review.pdf_pages) is not tuple:
        raise ValueError('Screening source pages differ')
    if review.caution is not None and (not isinstance(review.caution, str) or not review.caution.strip()):
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip61_flexibility_screen:171:25'))
    clause = 'IP-6.1.5(b)' if review.route == 'formal_analysis_required' else 'IP-6.1.5(a)(3)' if review.route == 'empirical_screen_met' else 'IP-6.1.5(a)'
    if review.clause != clause:
        raise ValueError('Screening clause and route differ')
    values = (review.lhs, review.limit, review.exact_lhs, review.exact_limit)
    if any((v is not None for v in values)):
        if not all((isinstance(v, Decimal) and v.is_finite() and (v >= 0) for v in values[:2])) or not all((isinstance(v, Fraction) and v >= 0 for v in values[2:])) or review.exact_limit <= 0 or (review.route not in {'empirical_screen_met', 'formal_analysis_required'}):
            raise ValueError('Screening exact/display values require a complete nonnegative calculation')
        if (review.lhs, review.limit) != tuple(map(decimal_display, values[2:])):
            raise ValueError('Screening display and exact values differ')
        if (review.exact_lhs <= review.exact_limit) != (review.route == 'empirical_screen_met'):
            raise ValueError('Screening route contradicts exact comparison')
    elif review.route == 'empirical_screen_met':
        raise ValueError('Empirical screening requires its exact calculation')
    if review.analysis_boundary != boundary('screening', review.analysis_boundary.analysis_record, route=review.route):
        raise ValueError('Screening analysis boundary contradicts its route or record')

def validate_call_scope(wrapper, inputs, args, *, project_id=None, system_id=None, release=None, unit_basis=None, unit_system=None):
    if wrapper not in {'review_ip_flexibility_screen', 'review_ip_formal_flexibility_analysis'}:
        return
    design = args[0] if args else inputs.get('design')
    if not isinstance(design, FlexibilityInput):
        return
    _validate_design(design)
    from .system_analysis import validate_analysis_binding
    validate_analysis_binding(design=design, project_id=project_id, system_id=system_id, release=release, unit_basis=unit_basis)
    if unit_system is not None and design.unit_system != unit_system:
        raise ValueError('Flexibility screening unit system conflicts with evaluation context')
    if unit_basis is not None:
        length, span, stress = ('mm', 'm', 'MPa') if design.unit_system == 'SI' else ('in', 'ft', 'ksi')
        for dimension, unit in [('length', length), ('outside_diameter', length), ('displacement_resultant', length), ('developed_length', span), ('anchor_distance', span), ('stress', stress), ('allowable_displacement_stress_range', stress), ('reference_modulus', stress)]:
            if unit_basis.get(dimension) not in (None, unit):
                raise ValueError('Flexibility screening native unit axes conflict with evaluation context')

def validate_stored_case(case, *, project_id, release):
    wrapper = case.get('wrapper')
    if wrapper not in {'review_ip_flexibility_screen', 'review_ip_formal_flexibility_analysis'}:
        return
    from collections.abc import Mapping
    from .codec import native_codec
    inputs, args, payload = (case.get('inputs'), case.get('args', ()), case.get('result'))
    allowed = {'design'} | ({'method', 'demonstrated_configuration_range', 'nonstraight_component_sifs_included'} if wrapper == 'review_ip_formal_flexibility_analysis' else set())
    if not isinstance(inputs, Mapping) or not isinstance(args, (tuple, list)) or (not isinstance(payload, Mapping)) or (len(args) > 1) or (args and 'design' in inputs) or set(inputs) - allowed or case.get('provider_bindings') or (case.get('clause_id') != 'IP-6.1.5'):
        raise ValueError('Stored flexibility screening case has invalid source/input/result shape')
    validate_call_scope(wrapper, inputs, args, project_id=project_id, release=release)
    design = args[0] if args else inputs.get('design')
    expected = screen_flexibility(design)
    codec = native_codec()
    _validate_review(expected)
    actual = payload.get('review' if wrapper == 'review_ip_flexibility_screen' else 'screening')
    _validate_review(actual)
    if codec.dumps(actual) != codec.dumps(expected) or codec.dumps(payload.get('analysis_boundary')) != codec.dumps(expected.analysis_boundary):
        raise ValueError('Stored flexibility review/boundary contradicts declared design')
    if wrapper == 'review_ip_formal_flexibility_analysis':
        findings = review_formal_analysis(expected, **{k: v for k, v in inputs.items() if k != 'design'})
        if codec.dumps(payload.get('findings')) != codec.dumps(findings):
            raise ValueError('Stored formal method findings contradict declared inputs')
        sources = payload.get('source_lines')
        if not isinstance(sources, Mapping) or not sources.get('IP-6.1.5'):
            raise ValueError('Stored formal review lacks source group')
    elif not payload.get('source_lines') or not payload.get('source_refs'):
        raise ValueError('Stored screening lacks source lines/references')
    elif expected.lhs is not None and (not payload.get('source_equation_candidates') or not payload.get('rule_evidence')):
        raise ValueError('Stored empirical calculation lacks equation/rule source evidence')
