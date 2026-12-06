"""Production hardness and brazed-joint acceptance under IP-10.4.3."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from .enum_contracts import coerce_enum
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from typing import Mapping
from .ip34_design_evidence import Finding
from .pl1_scope import _measurement
from fractions import Fraction

class HardnessScale(str, Enum):
    BRINELL = 'Brinell'
    VICKERS = 'HV'
    ROCKWELL = '15N'
LIMITS = _piping_reference('b3112.ip1043_acceptance:22:9')

@owned_record
@dataclass(frozen=True)
class ProductionHardnessReview:
    status: str
    limit: Decimal | None
    exceeded_positions: tuple[str, ...]
    source: str | None
    clause: str = 'IP-10.4.3(a)'

def review_production_hardness(group: str, scale: HardnessScale, readings: Mapping[str, Decimal], *, engineering_limit: Decimal | None=None, engineering_limit_source: str | None=None, design_limit_required: bool=False) -> ProductionHardnessReview:
    """See the public API and extraction documentation."""
    scale = coerce_enum(HardnessScale, scale, field='scale')
    if type(design_limit_required) is not bool:
        raise ValueError('design_limit_required must be bool')
    readings = _validated_readings(group, readings, engineering_limit, engineering_limit_source)
    if not isinstance(group, str) or not group.strip():
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip1043_acceptance:52:25'))
    for position, value in readings.items():
        if not isinstance(position, str) or not position.strip():
            raise ValueError('Provide a measurement position')
        if not isinstance(value, Decimal) or not value.is_finite() or value < 0:
            raise ValueError(f'Invalid hardness reading at {position}')
    if engineering_limit is not None and (not isinstance(engineering_limit, Decimal) or not engineering_limit.is_finite() or engineering_limit <= 0 or (not engineering_limit_source) or (not engineering_limit_source.strip())):
        raise ValueError('Provide a positive engineering limit and its source')
    table_row = LIMITS.get(group.strip().upper())
    if design_limit_required and engineering_limit is None:
        return ProductionHardnessReview('needs_design_limit', None, (), None, 'IP-10.4.5.7(c)')
    table_limit = None if table_row is None or design_limit_required else Decimal(table_row[tuple(HardnessScale).index(scale)])
    candidates = []
    if table_limit is not None:
        candidates.append((table_limit, 'Table IP-10.4.3-2, PDF 131'))
    if engineering_limit is not None:
        candidates.append((engineering_limit, engineering_limit_source))
    if not candidates:
        return ProductionHardnessReview('no_limit_in_table', None, (), None)
    limit, source = min(candidates, key=lambda pair: pair[0])
    exceeded = tuple((position for position, value in readings.items() if value > limit))
    status = 'not_met' if exceeded else 'met' if readings else 'needs_readings'
    return ProductionHardnessReview(status, limit, exceeded, source, 'IP-10.4.5.7(c)' if design_limit_required else 'IP-10.4.3(a)')

def _validated_readings(group, readings, engineering_limit, engineering_limit_source):
    if not isinstance(group, str) or isinstance(group, Enum) or (not group.strip()):
        raise ValueError('Provide a native material-group string role')
    if not isinstance(readings, Mapping):
        raise ValueError('Hardness readings require a mapping')
    readings = dict(readings)
    for position, value in readings.items():
        if not isinstance(position, str) or isinstance(position, Enum) or (not position.strip()):
            raise ValueError('Provide a native measurement-position string role')
        if type(value) is not Decimal or not value.is_finite() or value < 0:
            raise ValueError('Hardness readings require finite nonnegative Decimals')
    if engineering_limit_source is not None and (not isinstance(engineering_limit_source, str) or isinstance(engineering_limit_source, Enum) or (not engineering_limit_source.strip())):
        raise ValueError('Engineering limit source requires a nonempty string role')
    if engineering_limit is not None and (type(engineering_limit) is not Decimal or not engineering_limit.is_finite() or engineering_limit <= 0 or (engineering_limit_source is None)):
        raise ValueError('Provide a finite positive engineering limit with its source')
    return readings

def validate_stored_case(case):
    """Replay the five hardness result fields, including the existing survey child."""
    wrapper = case.get('wrapper')
    if wrapper not in ('review_ip_production_hardness', 'review_ip_production_hardness_survey'):
        return
    from .codec import native_codec
    inputs, args, payload = (case.get('inputs'), case.get('args', ()), case.get('result'))
    if not isinstance(inputs, Mapping) or not isinstance(args, (tuple, list)) or (not isinstance(payload, Mapping)) or case.get('provider_bindings'):
        raise ValueError('Stored production hardness shape is invalid')
    survey = wrapper == 'review_ip_production_hardness_survey'
    if survey:
        from .ip10457_survey import validate_stored_case as validate_full_survey
        return validate_full_survey(case)
    else:
        names = ('group', 'scale', 'readings')
        allowed = set(names) | {'engineering_limit', 'engineering_limit_source', 'design_limit_required'}
        if len(args) > 3 or set(inputs) - allowed or set(names[:len(args)]) & set(inputs) or (case.get('clause_id') != 'IP-10.4.3'):
            raise ValueError('Stored production hardness input/source roles are invalid')
        values = {**dict(zip(names, args)), **inputs}
        if not set(names) <= values.keys():
            raise ValueError('Stored production hardness lacks required inputs')
        expected = review_production_hardness(**values)
        actual = payload.get('review')
    if type(actual) is not ProductionHardnessReview or native_codec().dumps(actual) != native_codec().dumps(expected):
        raise ValueError('Stored production hardness fields contradict declared readings and limits')

    def has_page(lines, page):
        return isinstance(lines, (tuple, list)) and any((isinstance(line, Mapping) and type(line.get('pdf_page')) is int and (line['pdf_page'] == page) for line in lines))
    sources = payload.get('source_lines')
    if not has_page(sources, 128) or (expected.clause == 'IP-10.4.5.7(c)' and (not has_page(sources, 133))):
        raise ValueError('Stored production hardness lacks its active body source')
    tables = payload.get('hardness_table')
    if not isinstance(tables, (tuple, list)) or len(tables) != 1 or (not isinstance(tables[0], Mapping)) or (type(tables[0].get('pdf_page')) is not int) or (tables[0]['pdf_page'] != _piping_reference_rc3('rc3:b3112.ip1043_acceptance:132:84')) or (type(tables[0].get('table_label')) is not str) or (tables[0]['table_label'] != 'IP-10.4.3-2') or (not payload.get('acceptance_requirement')):
        raise ValueError('Stored production hardness lacks the declared table basis')
BRAZED_DEFECTS = _piping_reference('b3112.ip1043_acceptance:142:17')

def review_weld_internal_inclusions(symbol, *, thinner_wall, unit, maximum_length=None, maximum_width=None, maximum_cumulative_length=None, indications=None):
    """Review maxima across all indications and all windows of the returned length."""
    if symbol not in ('E', 'F') or unit not in ('mm', 'in'):
        raise ValueError('Select criterion E or F and a common unit of mm or in')
    wall = _measurement(thinner_wall, 'thinner nominal wall', 0)
    if not wall:
        raise ValueError('Provide a positive thinner nominal wall')
    relative = wall / (4 if symbol == 'E' else 3)
    width_cap = Fraction(_piping_reference_rc3('rc3:b3112.ip1043_acceptance:151:25'), _piping_reference_rc3('rc3:b3112.ip1043_acceptance:151:28')) if unit == 'mm' else Fraction(_piping_reference_rc3('rc3:b3112.ip1043_acceptance:151:61'), _piping_reference_rc3('rc3:b3112.ip1043_acceptance:151:64'))
    length_cap = Fraction(_piping_reference_rc3('rc3:b3112.ip1043_acceptance:152:26')) if unit == 'mm' else Fraction(_piping_reference_rc3('rc3:b3112.ip1043_acceptance:152:59'), _piping_reference_rc3('rc3:b3112.ip1043_acceptance:152:62'))
    limits = {'length': min(relative, length_cap) if symbol == 'E' else relative, 'width': min(relative, width_cap), 'cumulative_length': wall}
    measurements = {'length': maximum_length, 'width': maximum_width, 'cumulative_length': maximum_cumulative_length}
    window = wall * (12 if symbol == 'E' else 1)
    controlling_window = None
    if indications is not None:
        if any((value is not None for value in measurements.values())):
            raise ValueError('Provide indications or summary measurements')
        spans = []
        for start, end, width in indications:
            start = _measurement(start, 'indication start', 0)
            end = _measurement(end, 'indication end', 0)
            width = _measurement(width, 'indication width', 0)
            if None in (start, end, width) or end <= start:
                raise ValueError('Each indication requires an ordered span and measured width')
            spans.append((start, end, width))
        window_starts = {edge - offset for start, end, _ in spans for edge in (start, end) for offset in (_piping_reference_rc3('rc3:b3112.ip1043_acceptance:172:65'), window)}
        window_starts.add(0)
        cumulative, left = max(((sum((max(_piping_reference_rc3('rc3:b3112.ip1043_acceptance:175:21'), min(end, left + window) - max(start, left)) for start, end, _ in spans)), -left) for left in window_starts if left >= 0), default=_piping_reference('b3112.ip1043_acceptance:185:19'))
        if spans:
            controlling_window = (-left, -left + window)
        measurements = {'length': max((end - start for start, end, _ in spans), default=_piping_reference_rc3('rc3:b3112.ip1043_acceptance:182:76')), 'width': max((width for _, _, width in spans), default=_piping_reference_rc3('rc3:b3112.ip1043_acceptance:183:67')), 'cumulative_length': cumulative}
    checks = {}
    for name, value in measurements.items():
        measured = _measurement(value, name, 0)
        checks[name] = None if measured is None else measured <= limits[name]
    status = 'not_met' if False in checks.values() else 'needs_evidence' if None in checks.values() else 'met'
    return {'status': status, 'limits': limits, 'checks': checks, 'unit': unit, 'measurements': measurements, 'cumulative_window_length': window, 'controlling_window': controlling_window}

def review_weld_surface_finish(*, unit, roughness_average=None, reinforcement_merges_smoothly=None):
    """Review criterion K's OD roughness and its OD/ID reinforcement note."""
    limits = {'um': Fraction(_piping_reference_rc3('rc3:b3112.ip1043_acceptance:198:29'), _piping_reference_rc3('rc3:b3112.ip1043_acceptance:198:33')), 'microinch': Fraction(_piping_reference_rc3('rc3:b3112.ip1043_acceptance:198:59'))}
    if unit not in limits:
        raise ValueError('Specify um or microinch for the roughness average')
    if reinforcement_merges_smoothly is not None and type(reinforcement_merges_smoothly) is not bool:
        raise ValueError('reinforcement_merges_smoothly must be bool or None')
    measured = _measurement(roughness_average, 'OD roughness average', 0)
    limit = limits[unit]
    checks = {'od_roughness_meets_limit': None if measured is None else measured <= limit, 'od_and_id_reinforcement_merge_smoothly': reinforcement_merges_smoothly}
    status = 'not_met' if False in checks.values() else 'needs_evidence' if None in checks.values() else 'met'
    return {'status': status, 'limit': limit, 'roughness_average': measured, 'unit': unit, 'checks': checks}

def review_weld_undercut_depth(*, thinner_wall, unit, od_depth=None, id_depth=None):
    """See the public API and extraction documentation."""
    absolute_limits = {'mm': Fraction(_piping_reference_rc3('rc3:b3112.ip1043_acceptance:213:38')), 'in': Fraction(_piping_reference_rc3('rc3:b3112.ip1043_acceptance:213:57'), _piping_reference_rc3('rc3:b3112.ip1043_acceptance:213:60'))}
    if unit not in absolute_limits:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip1043_acceptance:215:25'))
    wall = _measurement(thinner_wall, 'thinner nominal wall', 0)
    if not wall:
        raise ValueError('Provide a positive thinner nominal wall')
    limit = min(absolute_limits[unit], wall / 4)
    depths = {'od': _measurement(od_depth, 'OD undercut depth', _piping_reference_rc3('rc3:b3112.ip1043_acceptance:220:64')), 'id': _measurement(id_depth, 'ID undercut depth', _piping_reference_rc3('rc3:b3112.ip1043_acceptance:221:64'))}
    checks = {surface: None if depth is None else depth <= limit for surface, depth in depths.items()}
    status = 'not_met' if False in checks.values() else 'needs_evidence' if None in checks.values() else 'met'
    return {'status': status, 'limit': limit, 'unit': unit, 'depths': depths, 'checks': checks}

def review_weld_criterion_presence(symbol: str, *, imperfection_present: bool | None=None) -> Finding:
    """See the public API and extraction documentation."""
    if imperfection_present is not None and type(imperfection_present) is not bool:
        raise ValueError('imperfection_present must be bool or None')
    if symbol == 'N/A':
        status = 'not_applicable'
    elif symbol in ('A', 'B', 'C', 'G', 'I'):
        status = {True: 'not_met', False: 'met', None: 'needs_evidence'}[imperfection_present]
    elif symbol in ('D', 'E', 'F', 'H', 'J', 'K', 'L'):
        status = 'requires_separate_review'
    else:
        raise ValueError('Unknown weld acceptance criterion')
    return Finding(symbol, 'Table IP-10.4.3-3', status, 131)

def review_brazed_defects(observed: Mapping[str, bool | None]) -> tuple[Finding, ...]:
    """Each supplied flag reports whether that defect is present."""
    if (unknown := (observed.keys() - set(BRAZED_DEFECTS))):
        raise ValueError(f'Unknown defect keys: {sorted(unknown)}')
    findings = []
    for number, defect in enumerate(BRAZED_DEFECTS, 1):
        value = observed.get(defect)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{defect} must be bool or None')
        status = {True: 'not_met', False: 'met', None: 'needs_evidence'}[value]
        findings.append(Finding(defect, f'IP-10.4.3(b)({number})', status, 128))
    return tuple(findings)
