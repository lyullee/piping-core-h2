"""Displacement stress ranges and local fatigue evidence under PL-2.6.7–8."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from decimal import Context, Decimal, localcontext
from fractions import Fraction
from collections.abc import Mapping
from .provenance import SourceSnapshot
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension
from .pl25_thermal import _exact

@owned_record
@dataclass(frozen=True)
class StressCycleBin:
    stress_range: Fraction
    cycles: int

@owned_record
@dataclass(frozen=True)
class CyclicStressReview:
    maximum_stress_range: Fraction
    equivalent_cycles: Fraction
    effective_cycles: Fraction
    stress_range_factor: Decimal
    allowable_stress_range: Decimal
    equation: str
    meets_limit: bool
    clauses: tuple[str, str] = ('PL-2.6.7', 'IP-2.2.10(d)')
    pdf_pages: tuple[int, int] = _piping_reference('b3112.pl267_cyclic_stress:33:33')
    utilization_to_tenth: Fraction | None = None

def review_cyclic_stress(spectrum: tuple[StressCycleBin, ...], *, cold_allowable, hot_allowable, hydrogen_cycle_multiplier_applies: bool, sustained_longitudinal_stress=None) -> CyclicStressReview:
    """See the public API and extraction documentation."""
    if type(hydrogen_cycle_multiplier_applies) is not bool:
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl267_cyclic_stress:51:25'))
    if not isinstance(spectrum, (tuple, list)) or not spectrum or any((not isinstance(bin_, StressCycleBin) or type(bin_.cycles) is not int or bin_.cycles <= 0 for bin_ in spectrum)):
        raise ValueError('Provide a nonempty spectrum with positive integer cycle counts')
    bins = tuple(((_dimension(bin_.stress_range, _piping_reference_rc3('rc3:b3112.pl267_cyclic_stress:56:48'), allow_zero=True), bin_.cycles) for bin_ in spectrum))
    peak = max((stress for stress, _ in bins))
    equivalent = sum((stress * cycles for stress, cycles in bins), Fraction()) / peak if peak else Fraction(_piping_reference_rc3('rc3:b3112.pl267_cyclic_stress:59:108'))
    effective = equivalent * (10 if hydrogen_cycle_multiplier_applies else 1)
    cold = _dimension(cold_allowable, 'cold allowable stress')
    hot = _dimension(hot_allowable, 'hot allowable stress')
    base = (5 * cold + hot) / 4
    equation = '(1a)'
    if sustained_longitudinal_stress is not None:
        sustained = _exact(sustained_longitudinal_stress)
        if sustained < 0:
            raise ValueError('Negative signed sustained stress cannot supply an unqualified (1b) credit; establish a nonnegative SL basis')
        if hot > sustained:
            base += hot - sustained
            equation = '(1b)'
    required_factor = peak / base
    minimum_factor = Fraction(_piping_reference_rc3('rc3:b3112.pl267_cyclic_stress:74:30'), _piping_reference_rc3('rc3:b3112.pl267_cyclic_stress:74:33'))
    meets = required_factor <= 1 and (required_factor <= minimum_factor or effective * required_factor ** 5 <= 6 ** 5)
    with localcontext(Context(prec=34)) as context:

        def as_decimal(value):
            return Decimal(value.numerator) / Decimal(value.denominator)
        factor = Decimal(_piping_reference_rc3('rc3:b3112.pl267_cyclic_stress:82:25'))
        if effective > 6 ** 5:
            factor = max(Decimal(_piping_reference_rc3('rc3:b3112.pl267_cyclic_stress:84:33')), 6 * context.power(as_decimal(effective), Decimal(_piping_reference_rc3('rc3:b3112.pl267_cyclic_stress:84:91'))))
        allowable = factor * as_decimal(base)
    factor_to_fifth = min(Fraction(_piping_reference_rc3('rc3:b3112.pl267_cyclic_stress:86:35')), max(minimum_factor ** 5, 6 ** 5 / effective)) if effective else Fraction(_piping_reference_rc3('rc3:b3112.pl267_cyclic_stress:86:112'))
    utilization_to_tenth = required_factor ** 10 / factor_to_fifth ** 2
    return CyclicStressReview(peak, equivalent, effective, factor, allowable, equation, meets, utilization_to_tenth=utilization_to_tenth)

def cyclic_calculation_basis(review, spectrum, inputs, release, *, route):
    """Versioned, conditional software profile, separate from engineering review.

    Keep the legacy numeric DTO intact. Wrappers and strict execution storage
    carry this explicit source/interpretation and owned-input declaration.
    """
    original_document = _piping_reference_rc3('rc3:b3112.pl267_cyclic_stress:98:22')
    values = dict(inputs)
    values.setdefault('sustained_longitudinal_stress', None)
    if route == 'IP':
        values.setdefault('casting_quality_factor', None)
    elif route != 'PL':
        raise ValueError('Unknown cyclic calculation route')
    return SourceSnapshot(dict(schema='b3112.cyclic-calculation-basis/1', profile_id='B31.12-2014/printed-1c-linear-1d/1', route=route, source_release=release, source_anchors=('IP-2.2.10(d):PDF95:equations(1a)-(1d)', 'PL-2.6.7:PDF145') if route == 'PL' else ('IP-2.2.10(d):PDF95:equations(1a)-(1d)',), equivalent_cycle_rule=_piping_reference_rc3('rc3:b3112.pl267_cyclic_stress:109:30'), hydrogen_multiplier=10 if values['hydrogen_cycle_multiplier_applies'] else 1, factor_profile=dict(equation='(1c)', minimum=Fraction(_piping_reference_rc3('rc3:b3112.pl267_cyclic_stress:111:61'), _piping_reference_rc3('rc3:b3112.pl267_cyclic_stress:111:63')), maximum=Fraction(_piping_reference_rc3('rc3:b3112.pl267_cyclic_stress:111:84')), coefficient=6, power=Fraction(-_piping_reference_rc3('rc3:b3112.pl267_cyclic_stress:111:117'), _piping_reference_rc3('rc3:b3112.pl267_cyclic_stress:111:119'))), applied_allowable_equation=review.equation, input_snapshot=dict(spectrum=tuple(spectrum), **values), internal_formula_review_status='printed_source_checked_independent_numeric_oracles' if release.get('document_sha256') == original_document else 'not_requalified_for_declared_document', independent_engineering_formula_review='not_evaluated', interpretation_status='authority_pending_SQ004_printed_1c_cap_1_vs_nearby_fm_1p2', actual_spectrum_and_allowable_evidence='not_authenticated', source_profile_adoption='not_approved_for_actual_project', numeric_comparison_under_profile=review.meets_limit, engineering_approval='not_evaluated'))

def validate_cyclic_stored_case(case, release):
    """Recompute the declared profile and numeric result; checksum alone is insufficient."""
    from inspect import signature
    wrapper = case.get('wrapper')
    args = tuple(case.get('args', ()))
    values = dict(case.get('inputs', {}))
    operation = args[0] if args else values.get('operation')
    if wrapper == 'review_ip_displacement_stress':
        from .ip2210_sustained_stress import review_displacement_stress
        handler = review_displacement_stress
        route = 'IP'
        native_args = args
    elif wrapper == 'evaluate_pl_stress' and operation == 'cyclic':
        handler = review_cyclic_stress
        route = 'PL'
        native_args = args[1:] if args else ()
        values.pop('operation', None)
    else:
        result = case.get('result')
        if isinstance(result, Mapping) and 'cyclic_calculation_basis' in result:
            raise ValueError('Unexpected cyclic calculation basis on another operation')
        return
    bound = signature(handler).bind(*native_args, **values)
    bound.apply_defaults()
    expected = handler(*bound.args, **bound.kwargs)
    inputs = dict(bound.arguments)
    spectrum = inputs.pop('spectrum')
    basis = cyclic_calculation_basis(expected, spectrum, inputs, release, route=route)
    result = case.get('result')
    if not isinstance(result, Mapping) or result.get('review') != expected or result.get('cyclic_calculation_basis') != basis:
        raise ValueError('Stored cyclic result or source/formula profile differs from its inputs')

def review_local_stress_evaluation(*, engineer_requires_evaluation: bool | None=None, evaluation_completed: bool | None=None) -> Finding:
    """Record the engineering disposition for PL-2.6.8(a) local stresses."""
    if any((value is not None and type(value) is not bool for value in (engineer_requires_evaluation, evaluation_completed))):
        raise ValueError('Local stress evaluation evidence must be bool or None')
    status = {True: {True: 'met', False: 'not_met', None: 'needs_evidence'}[evaluation_completed], False: 'not_applicable', None: 'needs_evidence'}[engineer_requires_evaluation]
    return Finding('engineering_local_stress_evaluation', 'PL-2.6.8(a)', status, 145)

def review_local_fatigue(*, periodic_or_repetitive_local_load: bool | None=None, engineering_determination_further_limits_required: bool | None=None, further_fatigue_limits_met: bool | None=None) -> Finding:
    """Track the engineering determination under PL-2.6.8(c)."""
    flags = (periodic_or_repetitive_local_load, engineering_determination_further_limits_required, further_fatigue_limits_met)
    if any((value is not None and type(value) is not bool for value in flags)):
        raise ValueError('Local fatigue evidence must be bool or None')
    if periodic_or_repetitive_local_load is False or (periodic_or_repetitive_local_load is True and engineering_determination_further_limits_required is False):
        status = 'not_applicable'
    elif periodic_or_repetitive_local_load is None or engineering_determination_further_limits_required is None:
        status = 'needs_evidence'
    else:
        status = {True: 'met', False: 'not_met', None: 'needs_evidence'}[further_fatigue_limits_met]
    return Finding('further_local_fatigue_limits', 'PL-2.6.8(c)', status, 145)
