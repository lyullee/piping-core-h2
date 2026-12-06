"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass, field
from decimal import Context, Decimal, localcontext
from fractions import Fraction
from collections.abc import Mapping
from enum import Enum
from .exact import decimal_display
from .provenance import SourceSnapshot
from .system_analysis import ReactionCaseBasis, ReactionAnalysisBasis, AnalysisBoundary, boundary
from .gr52_operations import _work_control_finding

def review_reaction_basis(*, extreme_displacement_reaction_range_used=None, applicable_temperature_range_used=None, reference_modulus_used=None, original_and_extreme_maxima_considered=None):
    """See the public API and extraction documentation."""
    evidence = {'extreme_displacement_reaction_range_used': extreme_displacement_reaction_range_used, 'applicable_temperature_range_used': applicable_temperature_range_used, 'reference_modulus_used': reference_modulus_used, 'original_and_extreme_maxima_considered': original_and_extreme_maxima_considered}
    return tuple((_work_control_finding(field, 'IP-6.1.6', True, value, page=117) for field, value in evidence.items()))

@owned_record
@dataclass(frozen=True)
class Extreme:
    """See the public API and extraction documentation."""
    name: str
    reaction_range: Decimal
    operating_modulus: Decimal
    displacement_stress_range: Decimal
    hot_allowable_stress: Decimal
    basis: ReactionCaseBasis | None = None

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError('Extreme case requires a name')
        for name in ('reaction_range', 'operating_modulus', 'displacement_stress_range', 'hot_allowable_stress'):
            value = getattr(self, name)
            if not isinstance(value, Decimal) or not value.is_finite() or value < 0 or (value == 0 and name in ('operating_modulus', 'hot_allowable_stress')):
                raise ValueError(f'Invalid {name} for {self.name}')
        if self.basis is not None and (not isinstance(self.basis, ReactionCaseBasis)):
            raise ValueError('Expected ReactionCaseBasis')

@owned_record
@dataclass(frozen=True)
class ReactionEstimate:
    case: str
    extreme_reaction: Decimal
    original_reaction: Decimal
    relaxation_factor: Decimal
    exact_extreme_reaction: Fraction | None = None
    exact_original_reaction: Fraction | None = None
    exact_relaxation_factor: Fraction | None = None

@owned_record
@dataclass(frozen=True)
class ReactionReview:
    status: str
    cases: tuple[ReactionEstimate, ...] = ()
    maximum_extreme: Decimal | None = None
    maximum_original: Decimal | None = None
    clause: str = 'IP-6.1.6(a)'
    pdf_pages: tuple[int, int] = _piping_reference('b3112.ip61_reactions:71:33')
    analysis_boundary: AnalysisBoundary = field(default_factory=lambda: boundary('local_reaction_estimate'))
    inputs: Mapping = field(default_factory=dict)
    unused_input_fields: tuple[str, ...] = ()
    missing_extreme_ids: tuple[str, ...] = ()

    def __post_init__(self):
        if not isinstance(self.analysis_boundary, AnalysisBoundary):
            raise ValueError('Expected reaction analysis boundary')
        object.__setattr__(self, 'inputs', SourceSnapshot(self.inputs))
        object.__setattr__(self, 'cases', tuple(self.cases))
        object.__setattr__(self, 'unused_input_fields', tuple(self.unused_input_fields))
        object.__setattr__(self, 'missing_extreme_ids', tuple(self.missing_extreme_ids))

def estimate_reactions(extremes: tuple[Extreme, ...], *, anchors: int, intermediate_restraints: bool, reference_modulus: Decimal, cold_spring_factor: Decimal, basis: ReactionAnalysisBasis | None=None) -> ReactionReview:
    """See the public API and extraction documentation."""
    if type(anchors) is not int or anchors < 1 or type(intermediate_restraints) is not bool:
        raise ValueError('Invalid anchor count or restraint flag')
    try:
        extremes = tuple(extremes)
    except TypeError as exc:
        raise ValueError('Provide an iterable of native Extreme DTOs') from exc
    for case in extremes:
        if type(case) is not Extreme:
            raise ValueError('Extreme cases must be native Extreme DTOs')
        Extreme.__post_init__(case)
        if isinstance(case.name, Enum):
            raise ValueError('Extreme name requires its string identity role')
        if case.basis is not None and type(case.basis) is not ReactionCaseBasis:
            raise ValueError('Expected native ReactionCaseBasis')
    if len({case.name for case in extremes}) != len(extremes) or any((not case.name.strip() for case in extremes)):
        raise ValueError('Provide uniquely named extreme displacement cases')
    if not isinstance(reference_modulus, Decimal) or not reference_modulus.is_finite() or reference_modulus <= 0:
        raise ValueError('reference_modulus must be a positive finite Decimal')
    c = cold_spring_factor
    if not isinstance(c, Decimal) or not c.is_finite() or (not 0 <= c <= 1):
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip61_reactions:110:25'))
    if basis is not None and type(basis) is not ReactionAnalysisBasis:
        raise ValueError('basis must be native ReactionAnalysisBasis')
    coverage = None
    missing = ()
    if basis is not None:
        if any((case.name not in basis.expected_extreme_ids for case in extremes)):
            raise ValueError('Extreme case is outside the declared inventory')
        channels = set()
        for case in extremes:
            meta = case.basis
            if meta is None or meta.context.binding_sha256 != basis.context.binding_sha256:
                raise ValueError('Reaction case belongs to another model/system/unit/release basis')
            channels.add((meta.location_id, meta.quantity, meta.axis))
            if basis.analysis_record is not None and meta.load_case_id not in basis.analysis_record.load_case_ids:
                raise ValueError('Reaction load case is outside the analysis report')
        if len(channels) > 1:
            raise ValueError('A reaction maximum requires one location, force/moment channel and axis')
        coverage = basis.coverage(extremes)
        missing = tuple((key for key in basis.expected_extreme_ids if key not in {case.name for case in extremes}))
    elif any((case.basis is not None for case in extremes)):
        raise ValueError('Scoped reaction cases require an explicit ReactionAnalysisBasis')
    captured = dict(extremes=extremes, anchors=anchors, intermediate_restraints=intermediate_restraints, reference_modulus=reference_modulus, cold_spring_factor=cold_spring_factor, basis=basis)
    if anchors != 2 or intermediate_restraints:
        return ReactionReview('system_analysis_required', clause='IP-6.1.6(b)', analysis_boundary=boundary('system_analysis_route', basis=basis, coverage=coverage), inputs=captured, unused_input_fields=('extremes', 'reference_modulus', 'cold_spring_factor'), missing_extreme_ids=missing)
    if not extremes:
        raise ValueError('Provide uniquely named extreme displacement cases')
    results = []
    with localcontext(Context(prec=34)):
        for case in extremes:
            for name in ('reaction_range', 'operating_modulus', 'displacement_stress_range', 'hot_allowable_stress'):
                value = getattr(case, name)
                if not isinstance(value, Decimal) or not value.is_finite() or value < 0 or (value == 0 and name in ('operating_modulus', 'hot_allowable_stress')):
                    raise ValueError(f'Invalid {name} for {case.name}')
            r = case.reaction_range
            em = case.operating_modulus
            se = case.displacement_stress_range
            if se == 0 and r != 0:
                return ReactionReview('relaxation_requires_review', tuple(results), analysis_boundary=boundary('relaxation_unresolved', basis=basis, coverage=coverage, pending=('stress_range_reaction_inconsistency_requires_review',)), inputs=captured, unused_input_fields=tuple(('extremes.' + row.name for row in extremes[len(results):])), missing_extreme_ids=missing)
            c1 = max(Fraction(_piping_reference_rc3('rc3:b3112.ip61_reactions:146:28')), 1 - Fraction(case.hot_allowable_stress) * Fraction(reference_modulus) / (Fraction(se) * Fraction(em))) if se else Fraction(_piping_reference_rc3('rc3:b3112.ip61_reactions:146:146'))
            rm = Fraction(r) * (1 - 2 * Fraction(c) / 3) * Fraction(em) / Fraction(reference_modulus)
            ra = max(Fraction(c), c1) * Fraction(r)
            results.append(ReactionEstimate(case.name, decimal_display(rm), decimal_display(ra), decimal_display(c1), rm, ra, c1))
    complete = basis is None or coverage.status == 'met'
    return ReactionReview('estimated' if complete else 'incomplete_extremes', tuple(results), decimal_display(max((row.exact_extreme_reaction for row in results))) if complete else None, decimal_display(max((row.exact_original_reaction for row in results))) if complete else None, analysis_boundary=boundary('local_reaction_estimate', basis=basis, coverage=coverage), inputs=captured, missing_extreme_ids=missing)

def validate_stored_case(case, *, project_id, release):
    """Recalculate local reactions and retain incomplete/system-analysis states."""
    if case.get('wrapper') != 'estimate_ip_reactions':
        return
    from .codec import native_codec
    from .system_analysis import validate_analysis_binding
    inputs, args, payload = (case.get('inputs'), case.get('args', ()), case.get('result'))
    names = _piping_reference('b3112.ip61_reactions:161:10')
    if not isinstance(inputs, Mapping) or not isinstance(args, (tuple, list)) or len(args) > 1 or (args and 'extremes' in inputs) or set(inputs) - names or (not isinstance(payload, Mapping)) or case.get('provider_bindings') or (case.get('clause_id') != 'IP-6.1.6'):
        raise ValueError('Stored reaction case has invalid input/source/result shape')
    bound = {**({'extremes': args[_piping_reference_rc3('rc3:b3112.ip61_reactions:168:31')]} if args else {}), **inputs}
    if not names - {'basis'} <= bound.keys():
        raise ValueError('Stored reaction case lacks required inputs')
    validate_analysis_binding(basis=bound.get('basis'), project_id=project_id, release=release)
    expected = estimate_reactions(**bound)
    actual = payload.get('review')
    if type(actual) is not ReactionReview or type(actual.status) is not str or type(actual.clause) is not str or (type(actual.cases) is not tuple) or (type(actual.pdf_pages) is not tuple) or any((type(p) is not int for p in actual.pdf_pages)) or (type(actual.analysis_boundary) is not AnalysisBoundary) or (not isinstance(actual.inputs, Mapping)):
        raise ValueError('Stored reaction review requires native metadata roles')
    for name in ('unused_input_fields', 'missing_extreme_ids'):
        value = getattr(actual, name)
        if type(value) is not tuple or any((type(v) is not str for v in value)):
            raise ValueError('Stored reaction inventories require string tuples')
    for value in (actual.maximum_extreme, actual.maximum_original):
        if value is not None and (not isinstance(value, Decimal) or not value.is_finite() or value < 0):
            raise ValueError('Stored reaction maximum is invalid')
    for row in actual.cases:
        if type(row) is not ReactionEstimate or type(row.case) is not str:
            raise ValueError('Stored reaction case requires native roles')
        for name in ('extreme_reaction', 'original_reaction', 'relaxation_factor'):
            value = getattr(row, name)
            if not isinstance(value, Decimal) or not value.is_finite() or value < 0:
                raise ValueError('Stored reaction display is invalid')
        for name in ('exact_extreme_reaction', 'exact_original_reaction', 'exact_relaxation_factor'):
            if type(getattr(row, name)) is not Fraction:
                raise ValueError('Stored reaction result requires exact rational values')
    codec = native_codec()
    if actual != expected or codec.dumps(actual.inputs) != codec.dumps(expected.inputs) or codec.dumps(actual.analysis_boundary) != codec.dumps(expected.analysis_boundary) or (codec.dumps(payload.get('analysis_boundary')) != codec.dumps(expected.analysis_boundary)):
        raise ValueError('Stored reaction values/status/inventory/boundary contradict declared inputs')
    if any((not payload.get(k) for k in ('source_lines', 'source_refs'))):
        raise ValueError('Stored reaction result lacks source evidence')
    equations = payload.get('source_equation_candidates')
    if not isinstance(equations, (tuple, list)) or not _piping_reference('b3112.ip61_reactions:195:53') <= {r.get('equation_label') for r in equations if isinstance(r, Mapping)}:
        raise ValueError('Stored reaction result lacks equation22/23 source context')
