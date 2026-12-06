"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from .enum_contracts import coerce_enum
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum

class StressKind(str, Enum):
    TENSION = 'tension'
    COMPRESSION = 'compression'
    SHEAR = 'shear'
    BEARING = 'bearing'

@owned_record
@dataclass(frozen=True)
class LoadBasis:
    concurrent_loads_considered: bool | None = None
    refined_analysis_required: bool | None = None
    analysis_stresses_moments_and_reactions_used: bool | None = None
    liquid_weight_excluded: bool = False
    gas_or_vapor: bool | None = None
    precautions_against_liquid_entry: bool | None = None
    hydrostatic_test_expected: bool | None = None

@owned_record
@dataclass(frozen=True)
class SupportCheck:
    field: str
    status: str
    clause: str
    pdf_page: int

def review_load_basis(basis: LoadBasis) -> tuple[SupportCheck, ...]:
    if type(basis) is not LoadBasis:
        raise ValueError('Expected native LoadBasis')
    for name, value in vars(basis).items():
        if type(value) is not bool and (value is not None or name == 'liquid_weight_excluded'):
            raise ValueError(f'{name} must be bool or None')

    def check(name, value, clause):
        return SupportCheck(name, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], clause, 118)
    results = [check('concurrent_loads_considered', basis.concurrent_loads_considered, 'IP-6.2')]
    if basis.refined_analysis_required is True:
        results.append(check('analysis_results_used', basis.analysis_stresses_moments_and_reactions_used, 'IP-6.2.2'))
    elif basis.refined_analysis_required is None:
        results.append(check('refined_analysis_required', None, 'IP-6.2.2'))
    if basis.liquid_weight_excluded:
        tests = (basis.gas_or_vapor, basis.precautions_against_liquid_entry, None if basis.hydrostatic_test_expected is None else not basis.hydrostatic_test_expected)
        permitted = False if False in tests else None if None in tests else True
        results.append(check('liquid_weight_exclusion', permitted, 'IP-6.2'))
    return tuple(results)

@owned_record
@dataclass(frozen=True)
class SupportStress:
    kind: StressKind
    actual: Decimal
    stress_unit: str
    temperature: Decimal
    temperature_unit: str
    allowable_ip226: Decimal | None = None
    unknown_specification_steel: bool = False
    welded_directly_to_pressure_component: bool | None = None
    spring: bool = False
    welded_piping_component_used_as_support: bool | None = None

@owned_record
@dataclass(frozen=True)
class StressReview:
    allowable_used: Decimal | None
    findings: tuple[SupportCheck, ...]
    omittable_factors: tuple[str, ...] | None = None

def review_support_stress(design: SupportStress) -> StressReview:
    """See the public API and extraction documentation."""
    if type(design) is not SupportStress:
        raise ValueError('Expected native SupportStress')
    kind = coerce_enum(StressKind, design.kind, field='kind')
    if not isinstance(design.stress_unit, str) or not isinstance(design.temperature_unit, str) or isinstance(design.stress_unit, Enum) or isinstance(design.temperature_unit, Enum) or (design.stress_unit not in ('MPa', 'ksi')) or (design.temperature_unit not in ('C', 'F')):
        raise ValueError('Use MPa or ksi and C or F')
    for name in ('spring', 'unknown_specification_steel', 'welded_directly_to_pressure_component'):
        value = getattr(design, name)
        if type(value) is not bool and (value is not None or name != 'welded_directly_to_pressure_component'):
            raise ValueError(f'Invalid {name}')
    for name in ('actual', 'temperature', 'allowable_ip226'):
        value = getattr(design, name)
        if name == 'allowable_ip226' and value is None:
            continue
        if not isinstance(value, Decimal) or not value.is_finite() or (name == 'actual' and value < 0) or (name == 'allowable_ip226' and value <= 0):
            raise ValueError(f'Invalid {name}')
    if design.temperature < Decimal(_piping_reference_rc3('rc3:b3112.ip62_supports:110:36') if design.temperature_unit == 'C' else _piping_reference_rc3('rc3:b3112.ip62_supports:110:83')):
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip62_supports:111:25'))

    def check(name, value, clause):
        return SupportCheck(name, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], clause, 119)
    welded_support = design.welded_piping_component_used_as_support
    if welded_support is not None and type(welded_support) is not bool:
        raise ValueError('Invalid welded_piping_component_used_as_support')
    omittable_factors = None
    if design.spring or welded_support is False:
        omittable_factors = ()
    elif welded_support is True:
        omittable_factors = ('longitudinal_weld_joint_factor', 'material_performance_factor')
    results = []
    results.append(SupportCheck('support_quality_factor_omission_eligible', 'not_applicable' if design.spring else {True: 'met', False: 'not_met', None: 'needs_evidence'}[welded_support], 'IP-6.2.3', 119))
    allowable = None if design.spring else design.allowable_ip226
    if design.unknown_specification_steel:
        lo, hi = _piping_reference('b3112.ip62_supports:131:17') if design.temperature_unit == 'C' else _piping_reference('b3112.ip62_supports:131:67')
        results.append(check('temperature_within_limits', lo <= design.temperature <= hi, 'IP-6.2.4(c)'))
        welded = design.welded_directly_to_pressure_component
        results.append(check('direct_weld_excluded', None if welded is None else not welded, 'IP-6.2.4(c)'))
        if kind in (StressKind.TENSION, StressKind.COMPRESSION):
            cap = Decimal(_piping_reference_rc3('rc3:b3112.ip62_supports:138:26') if design.stress_unit == 'MPa' else _piping_reference_rc3('rc3:b3112.ip62_supports:138:65'))
            allowable = cap if allowable is None else min(cap, allowable)
            results.append(check('stress_within_unknown_steel_limit', design.actual <= allowable, 'IP-6.2.4(c)'))
    if not design.spring and (not any((check.field == 'stress_within_unknown_steel_limit' for check in results))):
        results.append(check('stress_within_allowable', None if allowable is None else design.actual <= allowable, 'IP-6.2.3'))
    return StressReview(allowable, tuple(results), omittable_factors)

def validate_context(wrapper, inputs, args, unit_basis):
    """Bind explicit stress/temperature units on child and construction routes."""
    if wrapper == 'review_ip_support_stress':
        design = args[0] if args else inputs.get('design')
    elif wrapper == 'evaluate_ip_construction_support' and args and (args[0] == 'stress'):
        design = args[1] if len(args) > 1 else inputs.get('design')
    else:
        return
    if type(design) is SupportStress:
        for dimension, unit in (('stress', design.stress_unit), ('temperature', design.temperature_unit)):
            if unit_basis.get(dimension) not in (None, unit):
                raise ValueError(_piping_reference_rc3('rc3:b3112.ip62_supports:157:33'))

def validate_stored_case(case):
    """Replay local support load/stress evidence, including construction routes."""
    wrapper = case.get('wrapper')
    if wrapper not in ('review_ip_support_load_basis', 'review_ip_support_stress', 'evaluate_ip_construction_support'):
        return
    from collections.abc import Mapping
    from .codec import native_codec
    inputs, args, payload = (case.get('inputs'), case.get('args', ()), case.get('result'))
    if not isinstance(inputs, Mapping) or not isinstance(args, (tuple, list)):
        raise ValueError('Stored support case has invalid input shape')
    parent = wrapper == 'evaluate_ip_construction_support'
    if parent:
        links = case.get('catalog_links')
        if not args or type(args[0]) is not str or (not isinstance(links, (tuple, list))) or (not links) or any((not isinstance(link, Mapping) or link.get('operation') not in (None, args[_piping_reference_rc3('rc3:b3112.ip62_supports:173:95')]) for link in links)):
            raise ValueError('Stored construction support operation contradicts catalog provenance')
        if args[0] not in ('load_basis', 'stress'):
            local_fields = _piping_reference('b3112.ip62_supports:174:25')
            if isinstance(payload, Mapping) and (type(payload.get('review')) is StressReview or any((type(f) is SupportCheck and f.field in local_fields for f in payload.get('findings', ())))):
                raise ValueError('Stored support findings do not belong to this construction operation')
            return
        operation, args = (args[_piping_reference_rc3('rc3:b3112.ip62_supports:181:28')], args[_piping_reference_rc3('rc3:b3112.ip62_supports:181:36'):])
        clauses = {'IP-9.17'}
    else:
        operation = 'load_basis' if wrapper == 'review_ip_support_load_basis' else 'stress'
        clauses = {'IP-6.2', 'IP-6.2.2'} if operation == 'load_basis' else {'IP-6.2.3', 'IP-6.2.4'}
    name = 'basis' if operation == 'load_basis' else 'design'
    if len(args) > 1 or (args and name in inputs) or set(inputs) - {name} or (not isinstance(payload, Mapping)) or case.get('provider_bindings') or (case.get('clause_id') not in clauses):
        raise ValueError('Stored support case has invalid source/input/result shape')
    value = args[0] if args else inputs.get(name)
    codec = native_codec()
    if operation == 'load_basis':
        expected = review_load_basis(value)
    else:
        expected_review = review_support_stress(value)
        actual = payload.get('review')
        if type(actual) is not StressReview or type(actual.findings) is not tuple or (actual.allowable_used is not None and (not isinstance(actual.allowable_used, Decimal) or not actual.allowable_used.is_finite())) or (actual.omittable_factors is not None and (type(actual.omittable_factors) is not tuple or any((type(v) is not str for v in actual.omittable_factors)))):
            raise ValueError('Stored support review requires native field roles')
        if actual != expected_review or codec.dumps(actual.findings) != codec.dumps(expected_review.findings):
            raise ValueError('Stored support allowable/factors/findings contradict declared design')
        expected = expected_review.findings
    if codec.dumps(payload.get('findings')) != codec.dumps(expected):
        raise ValueError('Stored support findings contradict declared inputs')
    sources = payload.get('source_lines')
    needed = {f.clause.split('(')[0] for f in expected}
    if operation == 'stress':
        needed.add('IP-6.2.3')
    if parent:
        needed.add('IP-9.17')
    if not isinstance(sources, Mapping) or any((not sources.get(k) for k in needed)) or (not payload.get('rule_evidence')):
        raise ValueError('Stored support case lacks applicable source evidence')
