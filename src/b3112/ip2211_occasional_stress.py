"""IP-2.2.11 occasional-load stress limits."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from fractions import Fraction
from enum import Enum
from .ip106_hydrostatic import _number

@owned_record
@dataclass(frozen=True)
class OccasionalStressReview:
    allowable_stress: Fraction | None
    meets_limit: bool | None
    basis: str
    concurrent_wind_and_earthquake_required: bool = False
    casting_quality_factor_applied: Fraction | None = None
    longitudinal_weld_quality_factor_required: bool = False

def review_occasional_stress(*, route, combined_stress=None, hot_allowable=None, material_performance_factor=None, casting_quality_factor=None, temperature_unit=None, metal_temperature=None, ductile_behavior=None, yield_at_temperature=None, austenitic_stainless_steel=None, strength_reduction_factor=None, reduced_allowable_per_ip227c=None, is_casting: bool | None=None) -> OccasionalStressReview:
    """Check one load combination using basic hot allowable stress before quality factors.

    Set is_casting when construction is known. Existing callers can identify a
    casting by supplying its quality factor alone.
    """
    _validate_occasional_selectors(route, temperature_unit)
    if route not in ('test', 'operation', 'short_duration'):
        raise ValueError('Unknown IP-2.2.11 route')
    for field, value in (('ductile_behavior', ductile_behavior), ('austenitic_stainless_steel', austenitic_stainless_steel), ('is_casting', is_casting)):
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')

    def positive(value, field):
        return None if value is None else _occasional_number(value, field, positive=True)

    def factor(value, field):
        result = positive(value, field)
        if result is not None and result > 1:
            raise ValueError(f'{field} cannot exceed one')
        return result
    actual = None if combined_stress is None else _occasional_number(combined_stress, _piping_reference_rc3('rc3:b3112.ip2211_occasional_stress:52:86'))
    if actual is not None and actual < 0:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip2211_occasional_stress:54:25'))
    hot = positive(hot_allowable, 'hot allowable stress')
    performance = factor(material_performance_factor, _piping_reference_rc3('rc3:b3112.ip2211_occasional_stress:56:54'))
    casting = factor(casting_quality_factor, _piping_reference_rc3('rc3:b3112.ip2211_occasional_stress:57:45'))
    if is_casting is False and casting is not None:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip2211_occasional_stress:59:25'))
    strength = positive(yield_at_temperature, 'yield at temperature')
    reduction = factor(strength_reduction_factor, _piping_reference_rc3('rc3:b3112.ip2211_occasional_stress:61:50'))
    reduced = positive(reduced_allowable_per_ip227c, 'reduced allowable per IP-2.2.7(c)')
    standard = None if None in (hot, performance) else Fraction(_piping_reference_rc3('rc3:b3112.ip2211_occasional_stress:63:64'), _piping_reference_rc3('rc3:b3112.ip2211_occasional_stress:63:69')) * hot * (casting or 1) * performance
    thresholds = _piping_reference('b3112.ip2211_occasional_stress:62:17')
    if temperature_unit is not None and temperature_unit not in thresholds:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip2211_occasional_stress:66:25'))
    temperature = None if metal_temperature is None else _occasional_number(metal_temperature, _piping_reference_rc3('rc3:b3112.ip2211_occasional_stress:67:95'))
    if temperature is not None and temperature_unit is None:
        raise ValueError('Metal temperature requires temperature_unit')
    if route == 'test':
        return OccasionalStressReview(None, None, 'test_loads_ip226_exempt')
    high_temperature = temperature is not None and temperature > thresholds[temperature_unit]
    applied_casting = None
    if route == 'operation' or high_temperature or ductile_behavior is False:
        limit, basis = (standard, 'standard_operation')
        if is_casting is True and casting is None:
            limit, basis = (None, 'casting_quality_factor_required')
        if limit is not None:
            applied_casting = casting
    else:
        if reduction is None and austenitic_stainless_steel is not None:
            reduction = 1 if austenitic_stainless_steel else Fraction(_piping_reference_rc3('rc3:b3112.ip2211_occasional_stress:82:70'), _piping_reference_rc3('rc3:b3112.ip2211_occasional_stress:82:73'))
        limit = None
        basis = 'short_duration_ductile'
        if ductile_behavior is True and None not in (temperature, strength, performance, reduction):
            limit = reduction * Fraction(_piping_reference_rc3('rc3:b3112.ip2211_occasional_stress:86:41'), _piping_reference_rc3('rc3:b3112.ip2211_occasional_stress:86:44')) * strength * performance
    if limit is not None and strength is None:
        limit, basis = (None, 'yield_at_temperature_required')
    elif limit is not None and limit > Fraction(_piping_reference_rc3('rc3:b3112.ip2211_occasional_stress:89:48'), _piping_reference_rc3('rc3:b3112.ip2211_occasional_stress:89:51')) * strength:
        basis = 'ip227c_reduction'
        if reduced is not None and reduced >= limit:
            raise ValueError('The IP-2.2.7(c) reduced allowable must reduce the applicable unreduced limit')
        limit = None if reduced is None else min(limit, reduced)
    return OccasionalStressReview(limit, None if None in (actual, limit) else actual <= limit, basis, casting_quality_factor_applied=applied_casting)

def _validate_occasional_selectors(route, temperature_unit):
    if not isinstance(route, str) or isinstance(route, Enum):
        raise ValueError('Occasional route requires a string outside Enum domains')
    if temperature_unit is not None and (not isinstance(temperature_unit, str) or isinstance(temperature_unit, Enum)):
        raise ValueError('Occasional temperature unit requires C/F outside Enum domains')

def _occasional_number(value, field, *, positive=False):
    if isinstance(value, Enum):
        raise ValueError(f'{field} requires an exact quantity outside Enum domains')
    return _number(value, field, positive=positive)

def _validate_occasional_links(rows, expected, route, codec):
    from collections.abc import Mapping
    if route == 'test':
        if codec.dumps(rows) != codec.dumps([]):
            raise ValueError('Stored occasional test exemption has unrelated operation rules')
        return
    groups = {'f13338b2545150d168b2ad14': ('allowable_stress', 'basis', 'concurrent_wind_and_earthquake_required'), 'b5d23376bf92f2015f670109': ('allowable_stress', 'basis', 'casting_quality_factor_applied', 'longitudinal_weld_quality_factor_required'), '4bd1cd6ac18086da967482c6' if route == 'operation' else _piping_reference_rc3('rc3:b3112.ip2211_occasional_stress:122:64'): ('allowable_stress', 'basis', 'meets_limit')}
    if not isinstance(rows, (tuple, list)) or len(rows) != 3:
        raise ValueError('Stored occasional review lacks its three linked rule groups')
    seen = set()
    for row in rows:
        requirement = row.get('requirement') if isinstance(row, Mapping) else None
        key = requirement.get('id') if isinstance(requirement, Mapping) else None
        if not isinstance(key, str) or key not in groups or key in seen or (requirement.get('clause_id') != 'IP-2.2.11'):
            raise ValueError('Stored occasional review has the wrong linked rule identity')
        seen.add(key)
        sources = requirement.get('sources')
        pages = _piping_reference('b3112.ip2211_occasional_stress:132:16') if key == 'f13338b2545150d168b2ad14' else {_piping_reference_rc3('rc3:b3112.ip2211_occasional_stress:134:118')}
        if not isinstance(sources, (tuple, list)) or not sources or any((not isinstance(line, Mapping) or type(line.get('pdf_page')) is not int or line['pdf_page'] not in pages for line in sources)) or ({line['pdf_page'] for line in sources} != pages):
            raise ValueError('Stored occasional rule lacks its applicable source pages')
        values = {name: getattr(expected, name) for name in groups[key]}
        if codec.dumps(row.get('calculated_values')) != codec.dumps(values):
            raise ValueError('Stored occasional linked values contradict the native review')

def validate_occasional_stored_case(case):
    """Replay all six result fields and existing test/operation/short-duration routes."""
    from collections.abc import Mapping
    from inspect import signature
    from .codec import native_codec
    payload = case.get('result')
    if case.get('wrapper') != 'review_ip_occasional_stress':
        if isinstance(payload, Mapping) and isinstance(payload.get('review'), OccasionalStressReview):
            raise ValueError('Occasional review is paired with the wrong stored operation')
        return
    values, args = (case.get('inputs'), case.get('args', ()))
    if case.get('clause_id') != 'IP-2.2.11' or case.get('provider_bindings') or (not isinstance(payload, Mapping)) or (not isinstance(values, Mapping)) or (not isinstance(args, (tuple, list))):
        raise ValueError('Stored occasional review has the wrong clause/input/result/provider roles')
    try:
        signature(review_occasional_stress).bind(*args, **values)
    except TypeError as exc:
        raise ValueError('Stored occasional inputs do not match the callable') from exc
    expected = review_occasional_stress(*args, **values)
    codec = native_codec()
    if codec.dumps(payload.get('review')) != codec.dumps(expected):
        raise ValueError('Stored occasional review contradicts its declared inputs')
    lines = payload.get('source_lines')
    pages = {_piping_reference_rc3('rc3:b3112.ip2211_occasional_stress:168:13')} if values['route'] == 'test' else _piping_reference('b3112.ip2211_occasional_stress:166:51')
    if not isinstance(lines, (tuple, list)) or not lines or any((not isinstance(line, Mapping) or type(line.get('pdf_page')) is not int or line['pdf_page'] not in pages for line in lines)) or ({line['pdf_page'] for line in lines} != pages):
        raise ValueError('Stored occasional review lacks its applicable source pages')
    markers = ('b',) if values['route'] == 'test' else ('a', 'b')
    for letter in markers:
        if sum((isinstance(line.get('search_text'), str) and line['search_text'].startswith(f'({letter}) ') for line in lines)) != 1:
            raise ValueError('Stored occasional review lacks its operation/test source sections')
    _validate_occasional_links(payload.get('rule_evidence'), expected, values['route'], codec)
