"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from dataclasses import dataclass
from fractions import Fraction
from enum import Enum
from typing import Protocol
from collections.abc import Mapping
from .provenance import SourceSnapshot
from .gr35_preheat import _matches
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension
from .pl25_thermal import _exact
from .gr52_operations import _work_control_finding

def _native_exact(value):
    if isinstance(value, Enum):
        raise ValueError('PWHT quantities require native exact numbers')
    return _exact(value)

def review_heat_treatment_service_basis(*, operation, service_requires_additional_treatment=None, suitability_of_basic_practice_reviewed=None, additional_treatment_addressed=None):
    """See the public API and extraction documentation."""
    if operation not in ('bending', 'forming'):
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr36_pwht:28:25'))
    return (_work_control_finding('suitability_of_basic_practice_reviewed', 'GR-3.6', True, suitability_of_basic_practice_reviewed, advisory=True, page=_piping_reference_rc3('rc3:b3112.gr36_pwht:31:90')), _work_control_finding('additional_treatment_addressed', 'GR-3.6', service_requires_additional_treatment, additional_treatment_addressed, advisory=True, page=_piping_reference_rc3('rc3:b3112.gr36_pwht:34:50')))

class PwhtSource(Protocol):

    def postweld_heat_treatment_requirements(self) -> list[dict]:
        ...

@owned_record
@dataclass(frozen=True)
class PwhtBasis:
    """A selected cycle and owned source declarations; source authority is not an approval."""
    status: str
    temperature_range: tuple[int, int] | None
    temperature_unit: str
    minimum_hold_hours: Fraction | None
    table_evidence: tuple[Mapping, ...]
    pending: tuple[str, ...] = ()
    source_kind: str = 'table'
    source_reference: str | None = None
    source_edition: str = 'B31.12-2014'

    def __post_init__(self):
        if type(self.source_kind) is not str or type(self.source_edition) is not str or self.source_kind not in ('table', 'engineering_design') or (self.source_edition != 'B31.12-2014'):
            raise ValueError('Declare a supported PWHT source kind and code edition')
        if self.source_reference is not None and (type(self.source_reference) is not str or not self.source_reference.strip()):
            raise ValueError('PWHT source_reference must be a nonempty string or None')
        if type(self.status) is not str or self.status not in {'cycle_required', 'needs_evidence', 'part_pl_exempt', 'no_cycle_in_table'}:
            raise ValueError('Unknown PWHT basis status')
        if type(self.temperature_unit) is not str or self.temperature_unit not in ('C', 'F'):
            raise ValueError(_piping_reference_rc3('rc3:b3112.gr36_pwht:64:109'))
        if not isinstance(self.pending, tuple) or any((type(x) is not str or not x.strip() for x in self.pending)):
            raise ValueError('PWHT pending inputs require a tuple of nonempty names')
        if len(set(self.pending)) != len(self.pending):
            raise ValueError('Duplicate PWHT pending inputs')
        if not isinstance(self.table_evidence, tuple) or any((not isinstance(r, Mapping) for r in self.table_evidence)):
            raise ValueError('PWHT table evidence requires a tuple of source mappings')
        rows = self.table_evidence
        if self.status == 'needs_evidence':
            if not self.pending or self.temperature_range is not None or self.minimum_hold_hours is not None:
                raise ValueError('Pending PWHT basis must declare its missing inputs and cannot declare a resolved cycle')
        else:
            if self.pending:
                raise ValueError('Resolved PWHT basis cannot retain pending inputs')
            if not rows and self.source_kind == 'table':
                raise ValueError('Resolved PWHT basis requires source evidence')
        if self.status == 'cycle_required':
            limits = self.temperature_range
            if not isinstance(limits, tuple) or len(limits) != 2:
                raise ValueError('PWHT cycle requires a lower/upper range')
            low, high = (_native_exact(x) for x in limits)
            if low > high:
                raise ValueError('PWHT cycle range is reversed')
            hours = _dimension(_native_exact(self.minimum_hold_hours), 'PWHT minimum hold hours')
            object.__setattr__(self, 'minimum_hold_hours', hours)
        elif self.temperature_range is not None or self.minimum_hold_hours is not None:
            raise ValueError(_piping_reference_rc3('rc3:b3112.gr36_pwht:85:29'))
        if self.source_kind == 'engineering_design':
            if self.status != 'cycle_required' or not self.source_reference:
                raise ValueError('A declared engineering-design cycle requires a resolved positive hold and source reference')
            absolute_zero = Fraction(-_piping_reference_rc3('rc3:b3112.gr36_pwht:89:36'), _piping_reference_rc3('rc3:b3112.gr36_pwht:89:42')) if self.temperature_unit == 'C' else Fraction(-_piping_reference_rc3('rc3:b3112.gr36_pwht:89:92'), _piping_reference_rc3('rc3:b3112.gr36_pwht:89:98'))
            if _native_exact(self.temperature_range[0]) < absolute_zero:
                raise ValueError('PWHT cycle is below absolute zero')
            object.__setattr__(self, 'table_evidence', tuple((SourceSnapshot(row) for row in rows)))
            return
        for row in rows:
            if type(row.get('table_label')) is not str or row.get('table_label') != 'GR-3.6.1-1' or type(row.get('pdf_page')) is not int or (row.get('pdf_page') != 61) or (not isinstance(row.get('source_words'), (list, tuple))) or (not row['source_words']):
                raise ValueError('PWHT table evidence lacks its required source identity/words')
            if any((not isinstance(w, Mapping) or type(w.get('ordinal')) is not int or w['ordinal'] < 0 or (type(w.get('text')) is not str) or (not w['text']) for w in row['source_words'])):
                raise ValueError('PWHT source words require ordinal/text identity')
        if self.status == 'cycle_required':
            key = f'temperature_range_{self.temperature_unit.lower()}'
            ranges = []
            minimum_holds = []
            for row in rows:
                span = row.get(key)
                if span is None:
                    continue
                if not isinstance(span, (tuple, list)) or len(span) != 2:
                    raise ValueError('Invalid source PWHT range')
                limits = tuple((_native_exact(x) for x in span))
                if limits[0] > limits[1]:
                    raise ValueError('Invalid source PWHT range order')
                ranges.append(limits)
                if isinstance(row.get('minimum_hold_hr'), (bool, float, Enum)):
                    raise ValueError('Source PWHT hold time requires an exact numeric value')
                try:
                    minimum = Fraction(row['minimum_hold_hr'])
                except (KeyError, ValueError, TypeError, ZeroDivisionError) as exc:
                    raise ValueError('Invalid source PWHT hold time') from exc
                if minimum <= 0:
                    raise ValueError('Source PWHT minimum hold must be positive')
                minimum_holds.append(minimum)
            if not ranges:
                raise ValueError('Required PWHT cycle has no tabulated range evidence')
            intersection = (max((x[_piping_reference_rc3('rc3:b3112.gr36_pwht:118:32')] for x in ranges)), min((x[_piping_reference_rc3('rc3:b3112.gr36_pwht:118:58')] for x in ranges)))
            chosen = tuple((_native_exact(x) for x in self.temperature_range))
            if chosen not in ranges and chosen != intersection:
                raise ValueError('PWHT cycle range is not supported by its supplied table evidence')
            if self.minimum_hold_hours < max(minimum_holds):
                raise ValueError(_piping_reference_rc3('rc3:b3112.gr36_pwht:122:75'))
        if self.status == 'no_cycle_in_table' and any((row.get('temperature_range_c') is not None for row in rows)):
            raise ValueError('No-cycle status conflicts with a tabulated required cycle')
        if self.status == 'part_pl_exempt' and (not any((isinstance(row.get('part_pl_exemption'), Mapping) and type(row['part_pl_exemption'].get('part')) is str and (row['part_pl_exemption'].get('part') == 'PL') for row in rows))):
            raise ValueError('Part PL exemption has no source exemption evidence')
        object.__setattr__(self, 'table_evidence', tuple((SourceSnapshot(row) for row in rows)))

def review_austenitic_welding_material(*, service_conditions_will_not_adversely_affect_weldment=None):
    """See the public API and extraction documentation."""
    evidence = service_conditions_will_not_adversely_affect_weldment
    if evidence is not None and type(evidence) is not bool:
        raise ValueError('Service condition evidence must be bool or None')
    status = {True: 'met', False: 'not_met', None: 'needs_evidence'}[evidence]
    return Finding('service_conditions_will_not_adversely_affect_weldment', 'GR-3.6.2', status, 62)

def review_heat_treatment_departure(*, route, experience_warrants_departure=None, service_conditions_warrant_departure=None, **route_evidence):
    """See the public API and extraction documentation."""
    routes = {'less_stringent': review_less_stringent_heat_treatment, 'more_stringent': review_more_stringent_heat_treatment, 'alternative': review_alternative_heat_treatment}
    if route not in routes:
        raise ValueError('route must be less_stringent, more_stringent, or alternative')
    bases = (experience_warrants_departure, service_conditions_warrant_departure)
    if any((value is not None and type(value) is not bool for value in bases)):
        raise ValueError('Departure basis must be bool or None')
    warranted = True if True in bases else None if None in bases else False
    return _heat_treatment_findings('GR-3.7', (('departure_warranted_by_experience_or_service_conditions', warranted),)) + routes[route](**route_evidence)

def review_more_stringent_heat_treatment(*, specified_in_engineering_design=None, additional_heat_treatment_met=None, additional_hardness_limits_met=None):
    """See the public API and extraction documentation."""
    return _heat_treatment_findings('GR-3.7.1', (('specified_in_engineering_design', specified_in_engineering_design), ('additional_heat_treatment_met', additional_heat_treatment_met), ('additional_hardness_limits_met', additional_hardness_limits_met)))

def review_alternative_heat_treatment(*, treatment, engineering_design_approved=None, weld_properties_meet_specification=None, base_metal_properties_meet_specification=None) -> tuple[Finding, ...]:
    """Review a proposed substitution under GR-3.7.2."""
    if not isinstance(treatment, str) or not treatment.strip():
        raise ValueError('treatment must be a nonempty string')
    allowed = treatment in {'normalizing', 'normalizing_and_tempering', 'annealing'}
    return _heat_treatment_findings('GR-3.7.2', (('permitted_substitute_treatment', allowed), ('engineering_design_approved', engineering_design_approved), ('weld_properties_meet_specification', weld_properties_meet_specification), ('base_metal_properties_meet_specification', base_metal_properties_meet_specification)))

def review_less_stringent_heat_treatment(*, specified_in_engineering_design=None, owner_satisfied=None, comparable_service_experience_demonstrates_adequacy=None, adverse_effects_of_required_treatment_demonstrated=None, appropriate_tests_conducted=None, wps_qualification_tests_conducted=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    routes = (comparable_service_experience_demonstrates_adequacy, adverse_effects_of_required_treatment_demonstrated)
    if any((value is not None and type(value) is not bool for value in routes)):
        raise ValueError('Adequacy evidence must be bool or None')
    adequacy = True if True in routes else None if None in routes else False
    return _heat_treatment_findings('GR-3.7.1', (('specified_in_engineering_design', specified_in_engineering_design), ('owner_satisfied', owner_satisfied), ('one_adequacy_route_demonstrated', adequacy), ('appropriate_tests_conducted', appropriate_tests_conducted), ('wps_qualification_tests_conducted', wps_qualification_tests_conducted), ('comparable_service_experience_demonstrates_adequacy', routes[_piping_reference_rc3('rc3:b3112.gr36_pwht:203:71')]), ('adverse_effects_of_required_treatment_demonstrated', routes[_piping_reference_rc3('rc3:b3112.gr36_pwht:204:70')])))

def _heat_treatment_findings(clause, checks):
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    findings = []
    for name, value in checks:
        if value is not None and type(value) is not bool:
            raise ValueError(f'{name} must be bool or None')
        findings.append(Finding(name, clause, statuses[value], 63))
    return tuple(findings)

def select_dissimilar_pwht(ferritic_bases: tuple[PwhtBasis, ...], *, includes_austenitic: bool, engineering_design_override: PwhtBasis | None=None) -> PwhtBasis:
    """Select the joint temperature range from resolved material bases under GR-3.6.3."""
    if type(includes_austenitic) is not bool or not ferritic_bases:
        raise ValueError('Provide ferritic material bases and the austenitic applicability flag')
    unit = ferritic_bases[0].temperature_unit
    if any((basis.temperature_unit != unit for basis in ferritic_bases)):
        raise ValueError('All material bases must use the same temperature unit')
    if engineering_design_override is not None:
        if engineering_design_override.source_kind != 'engineering_design':
            raise ValueError('An engineering design override must declare its source kind/reference')
        if not includes_austenitic or engineering_design_override.temperature_unit != unit:
            raise ValueError(_piping_reference_rc3('rc3:b3112.gr36_pwht:232:29'))
        return engineering_design_override
    evidence = tuple((row for basis in ferritic_bases for row in basis.table_evidence))
    pending = tuple(dict.fromkeys((name for basis in ferritic_bases for name in basis.pending)))
    if any((basis.status == 'needs_evidence' for basis in ferritic_bases)):
        return PwhtBasis('needs_evidence', None, unit, None, evidence, pending)
    cycles = [basis for basis in ferritic_bases if basis.status == 'cycle_required']
    if not cycles:
        status = 'part_pl_exempt' if all((b.status == 'part_pl_exempt' for b in ferritic_bases)) else 'no_cycle_in_table'
        return PwhtBasis(status, None, unit, None, evidence)
    highest = max((basis.temperature_range for basis in cycles))
    hold = max((basis.minimum_hold_hours for basis in cycles))
    return PwhtBasis('cycle_required', highest, unit, hold, evidence)

@owned_record
@dataclass(frozen=True)
class PwhtRateReview:
    threshold_temperature: int
    maximum_rate_per_hour: Fraction
    temperature_unit: str
    findings: tuple[Finding, ...]
    cooling_cycle_finding: Finding | None = None

def review_pwht_rates(*, maximum_thickness_in, unit_system, observed_heating_rate=None, observed_cooling_rate=None, cooling_cycle_provides_required_rate=None) -> PwhtRateReview:
    """Compare peak rate magnitudes measured above the printed temperature threshold."""
    if type(unit_system) is not str or unit_system not in ('SI', 'US'):
        raise ValueError('unit_system must be SI or US')
    if cooling_cycle_provides_required_rate is not None and type(cooling_cycle_provides_required_rate) is not bool:
        raise ValueError('cooling_cycle_provides_required_rate must be bool or None')
    thickness = _dimension(_native_exact(maximum_thickness_in), _piping_reference_rc3('rc3:b3112.gr36_pwht:267:64'))
    threshold, unit = (_piping_reference_rc3('rc3:b3112.gr36_pwht:268:23'), 'C') if unit_system == 'SI' else (_piping_reference_rc3('rc3:b3112.gr36_pwht:268:62'), 'F')
    limit = min(Fraction(threshold), Fraction(_piping_reference_rc3('rc3:b3112.gr36_pwht:269:46') * threshold) / thickness)
    findings = []
    for name, value in (('heating_rate', observed_heating_rate), ('cooling_rate', observed_cooling_rate)):
        if value is None:
            status = 'needs_evidence'
        else:
            rate = _dimension(_native_exact(value), name, allow_zero=True)
            status = 'met' if rate <= limit else 'not_met'
        findings.append(Finding(name, 'GR-3.6.5', status, 63))
    cycle_status = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    cycle_finding = Finding('cooling_cycle_provides_required_rate', 'GR-3.6.5', cycle_status[cooling_cycle_provides_required_rate], 63)
    return PwhtRateReview(threshold, limit, unit, tuple(findings), cycle_finding)

def review_pwht_work_practice(**inputs) -> tuple[Finding, ...]:
    """Return the PWHT work-practice findings."""
    return evaluate_pwht_work_practice(**inputs)['findings']

def evaluate_pwht_work_practice(*, unit_system, temperature_cycle_recorded=None, suitable_monitoring_method=None, cooled_before_treatment=None, controlled_cooling_or_protection=None, multiple_furnace_heats=None, minimum_overlap=None, outside_assembly_protected=None) -> dict:
    """Review temperature monitoring, delayed treatment and successive furnace heats."""
    if unit_system not in ('SI', 'US'):
        raise ValueError('unit_system must be SI or US')
    evidence = {'temperature_cycle_recorded': temperature_cycle_recorded, 'suitable_monitoring_method': suitable_monitoring_method, 'cooled_before_treatment': cooled_before_treatment, 'controlled_cooling_or_protection': controlled_cooling_or_protection, 'multiple_furnace_heats': multiple_furnace_heats, 'outside_assembly_protected': outside_assembly_protected}
    for name, value in evidence.items():
        if value is not None and type(value) is not bool:
            raise ValueError(f'{name} must be bool or None')
    status = {True: 'met', False: 'not_met', None: 'needs_evidence'}

    def when_applicable(applies, value):
        if applies is False:
            return 'not_applicable'
        return status[value if applies is True else None]
    overlap_ok = None
    overlap = None
    if multiple_furnace_heats is True:
        required = 300 if unit_system == 'SI' else 12
        measured = None if minimum_overlap is None else _dimension(minimum_overlap, 'minimum overlap', allow_zero=True)
        overlap_ok = None if measured is None else measured >= required
        overlap = {'measured_minimum_overlap': measured, 'required_minimum_overlap': required, 'unit': 'mm' if unit_system == 'SI' else 'in'}
    findings = (Finding('temperature_cycle_recorded', 'GR-3.6.6', status[temperature_cycle_recorded], _piping_reference_rc3('rc3:b3112.gr36_pwht:324:94')), Finding('suitable_monitoring_method', 'GR-3.6.6', status[suitable_monitoring_method], _piping_reference_rc3('rc3:b3112.gr36_pwht:325:94')), Finding('controlled_cooling_or_protection', 'GR-3.6.7', when_applicable(cooled_before_treatment, controlled_cooling_or_protection), _piping_reference_rc3('rc3:b3112.gr36_pwht:327:92')), Finding('successive_heats_overlap', 'GR-3.6.8', when_applicable(multiple_furnace_heats, overlap_ok), _piping_reference_rc3('rc3:b3112.gr36_pwht:328:109')), Finding('outside_assembly_protected', 'GR-3.6.8', when_applicable(multiple_furnace_heats, outside_assembly_protected), _piping_reference_rc3('rc3:b3112.gr36_pwht:330:85')))
    return {'findings': findings, **({'furnace_overlap': overlap} if overlap is not None else {})}

def review_pwht_heating_method(*, method, heat_source=None, required_temperature_maintained=None, temperature_uniformity_maintained=None, temperature_control_maintained=None, direct_flame_impingement=None, furnace_heating_practical=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    allowed = {'furnace': {'fuel_gas', 'electric'}, 'local': {'fuel_gas', 'electrical_induction', 'electrical_resistance'}}
    if method not in allowed:
        raise ValueError('method must be furnace or local')
    if heat_source is not None and (not isinstance(heat_source, str) or not heat_source.strip()):
        raise ValueError('heat_source must be a nonempty string or None')
    paragraph = '(a)' if method == 'furnace' else '(b)'
    checks = [('required_temperature_maintained', '', required_temperature_maintained), ('temperature_uniformity_maintained', '', temperature_uniformity_maintained), ('temperature_control_maintained', '', temperature_control_maintained), ('permitted_heat_source', paragraph, None if heat_source is None else heat_source in allowed[method])]
    if direct_flame_impingement is not None and type(direct_flame_impingement) is not bool:
        raise ValueError('direct_flame_impingement must be bool or None')
    if furnace_heating_practical is not None and type(furnace_heating_practical) is not bool:
        raise ValueError('furnace_heating_practical must be bool or None')
    if method == 'furnace':
        checks.append(('no_direct_flame_impingement', '(a)(3)', None if direct_flame_impingement is None else not direct_flame_impingement))
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    findings = []
    for name, suffix, value in checks:
        if value is not None and type(value) is not bool:
            raise ValueError(f'{name} must be bool or None')
        findings.append(Finding(name, 'GR-3.6.4' + suffix, statuses[value], 62))
    if method == 'furnace':
        recommendation = 'met'
    else:
        recommendation = {True: 'recommendation_not_met', False: 'not_applicable', None: 'needs_evidence'}[furnace_heating_practical]
    findings.append(Finding('furnace_heating_when_practical', 'GR-3.6.4(a)(1)', recommendation, 62))
    return tuple(findings)

def review_local_pwht_band(**inputs) -> tuple[Finding, ...]:
    """Return the local heating band findings."""
    return evaluate_local_pwht_band(**inputs)['findings']

def evaluate_local_pwht_band(*, weld_type, unit_system, governing_wall, fully_circumferential=None, girth_weld_centered=None, heated_width=None, extension_each_side=None, includes_adjacent_girth_weld_or_formed_section=None, extension_beyond_each_end=None) -> dict:
    """Review GR-3.6.4(b) geometry using the minimum measured extensions."""
    if weld_type not in ('girth', 'nozzle_or_attachment') or unit_system not in ('SI', 'US'):
        raise ValueError('Select a supported weld type and SI or US')
    wall = _dimension(governing_wall, 'governing wall thickness')
    findings = []
    dimensions = {}

    def add(name, paragraph, value):
        if value is not None and type(value) is not bool:
            raise ValueError(f'{name} must be bool or None')
        findings.append(Finding(name, 'GR-3.6.4' + paragraph, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], 62))

    def meets(field, value, minimum):
        measured = None if value is None else _dimension(value, 'heated band dimension', allow_zero=True)
        dimensions[field] = {'measured': measured, 'minimum': minimum, 'unit': 'mm' if unit_system == 'SI' else 'in'}
        return None if measured is None else measured >= minimum
    if weld_type == 'girth':
        add('fully_circumferential_band', '(b)(1)', fully_circumferential)
        add('girth_weld_centered', '(b)(1)', girth_weld_centered)
        add('heated_width', '(b)(1)', meets('heated_width', heated_width, 3 * wall))
    else:
        add('fully_circumferential_band', '(b)(2)', fully_circumferential)
        add('extension_each_side', '(b)(2)', meets('extension_each_side', extension_each_side, 2 * wall))
        adjacent = includes_adjacent_girth_weld_or_formed_section
        if adjacent is not None and type(adjacent) is not bool:
            raise ValueError('Adjacent section applicability must be bool or None')
        if adjacent is not False:
            add('extension_beyond_each_end', '(b)(3)', meets('extension_beyond_each_end', extension_beyond_each_end, 25 if unit_system == 'SI' else 1) if adjacent else None)
    return {'findings': tuple(findings), 'band_dimensions': dimensions}

def select_pwht(source: PwhtSource, *, material_group, thickness, tensile_strength, unit_system, part, chromium_percent=None, carbon_percent=None) -> PwhtBasis:
    """Select table requirements using the supplied governing thickness and material data."""
    if type(unit_system) is not str or type(part) is not str or unit_system not in {'SI', 'US'} or (part not in {'IP', 'PL'}):
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr36_pwht:425:25'))
    if type(material_group) is not str or not material_group.strip():
        raise ValueError('material_group requires native nonempty text')
    for name, value in (('chromium_percent', chromium_percent), ('carbon_percent', carbon_percent)):
        if value is not None and (not 0 <= _dimension(_native_exact(value), name, allow_zero=True) <= 100):
            raise ValueError(name + ' must be between zero and100')
    thickness = _dimension(_native_exact(thickness), _piping_reference_rc3('rc3:b3112.gr36_pwht:430:53'))
    strength = _dimension(_native_exact(tensile_strength), _piping_reference_rc3('rc3:b3112.gr36_pwht:431:59'))
    group = material_group.strip().upper()
    unit = 'C' if unit_system == 'SI' else 'F'
    rows = tuple((row for row in source.postweld_heat_treatment_requirements() if group in row['material_groups'] and _matches(thickness, row['criteria'][unit_system]['thickness']) and _matches(strength, row['criteria'][unit_system]['tensile_strength'])))
    if not rows:
        raise ValueError(f'No GR-3.6.1-1 row for material group {material_group!r}')
    exemption = rows[0]['part_pl_exemption']
    thickness_key = 'maximum_thickness_mm' if unit_system == 'SI' else 'maximum_thickness_in'
    if part == 'PL' and exemption and (thickness <= Fraction(exemption[thickness_key])):
        return PwhtBasis('part_pl_exempt', None, unit, None, rows)
    if any((row['composition_criteria'] for row in rows)):
        inputs = {'chromium_percent': chromium_percent, 'carbon_percent': carbon_percent}
        criteria = rows[0]['composition_criteria']
        exceeds = []
        pending = []
        for key, value in inputs.items():
            if value is None:
                pending.append(key)
                continue
            percentage = _dimension(value, key, allow_zero=True)
            if percentage > 100:
                raise ValueError(f'{key} must not exceed 100')
            exceeds.append(percentage > Fraction(criteria[f'{key}_limit']))
        if pending and (not any(exceeds)):
            return PwhtBasis('needs_evidence', None, unit, None, rows, tuple(pending))
        mode = 'above_either_limit' if any(exceeds) else 'at_or_below_both_limits'
        rows = tuple((row for row in rows if row['composition_criteria']['mode'] == mode))
        if not rows:
            raise ValueError('No matching GR-3.6.1-1 composition row')
    cycles = [row for row in rows if row['temperature_range_c'] is not None]
    if not cycles:
        return PwhtBasis('no_cycle_in_table', None, unit, None, rows)
    ranges = [row[f'temperature_range_{unit.lower()}'] for row in cycles]
    lower, upper = (max((r[_piping_reference_rc3('rc3:b3112.gr36_pwht:469:25')] for r in ranges)), min((r[_piping_reference_rc3('rc3:b3112.gr36_pwht:469:52')] for r in ranges)))
    if lower > upper:
        raise ValueError('Conflicting GR-3.6.1-1 temperature ranges')
    hold = max((max(Fraction(row['minimum_hold_hr']), thickness * (Fraction(row['hold_min_per_mm']) / 60 if unit_system == 'SI' else Fraction(row['hold_hr_per_in']))) for row in cycles))
    return PwhtBasis('cycle_required', (lower, upper), unit, hold, rows)

def review_pwht_cycle(basis: PwhtBasis, *, observed_minimum_temperature=None, observed_maximum_temperature=None, holding_hours=None, wps_pqr_supports_cycle=None, production_pwht_performed=None, applicable_part_pwht_requirements_met=None, engineering_design_pwht_requirements_met=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    minimum = None if observed_minimum_temperature is None else _native_exact(observed_minimum_temperature)
    maximum = None if observed_maximum_temperature is None else _native_exact(observed_maximum_temperature)
    hours = None if holding_hours is None else _dimension(_native_exact(holding_hours), 'holding hours', allow_zero=True)
    absolute_zero = Fraction(-_piping_reference_rc3('rc3:b3112.gr36_pwht:488:28'), _piping_reference_rc3('rc3:b3112.gr36_pwht:488:34')) if basis.temperature_unit == 'C' else Fraction(-_piping_reference_rc3('rc3:b3112.gr36_pwht:488:85'), _piping_reference_rc3('rc3:b3112.gr36_pwht:488:91'))
    if any((value is not None and value < absolute_zero for value in (minimum, maximum))):
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr36_pwht:490:25'))
    if minimum is not None and maximum is not None and (minimum > maximum):
        raise ValueError('Observed minimum temperature exceeds observed maximum')
    if wps_pqr_supports_cycle is not None and type(wps_pqr_supports_cycle) is not bool:
        raise ValueError('wps_pqr_supports_cycle must be bool or None')
    if production_pwht_performed is not None and type(production_pwht_performed) is not bool:
        raise ValueError('production_pwht_performed must be bool or None')
    production_findings = ()
    if production_pwht_performed is True:
        status = {True: 'met', False: 'not_met', None: 'needs_evidence'}[wps_pqr_supports_cycle]
        production_findings = (Finding('production_pwht_qualified', 'GR-3.6.1(b)', status, _piping_reference_rc3('rc3:b3112.gr36_pwht:500:91')),)
    for field, evidence in (('applicable_part_pwht_requirements_met', applicable_part_pwht_requirements_met), ('engineering_design_pwht_requirements_met', engineering_design_pwht_requirements_met)):
        if evidence is not None and type(evidence) is not bool:
            raise ValueError(f'{field} must be bool or None')
        if evidence is not None or production_pwht_performed is True:
            status = {True: 'met', False: 'not_met', None: 'needs_evidence'}[evidence]
            production_findings += (Finding(field, 'GR-3.6.1(a)', status, _piping_reference_rc3('rc3:b3112.gr36_pwht:509:74')),)
    if basis.status == 'needs_evidence':
        return tuple((Finding(name, 'GR-3.6.1-1', 'needs_evidence', 61) for name in basis.pending)) + production_findings
    if basis.status in {'part_pl_exempt', 'no_cycle_in_table'}:
        return (Finding('table_required_pwht_cycle', 'GR-3.6.1-1', 'not_applicable', _piping_reference_rc3('rc3:b3112.gr36_pwht:513:85')),) + production_findings
    if basis.status != 'cycle_required':
        raise ValueError(f'Unknown PWHT basis status: {basis.status}')
    lower, upper = basis.temperature_range
    if any((value is not None and (not lower <= value <= upper) for value in (minimum, maximum))):
        temperature_ok = False
    else:
        temperature_ok = None if minimum is None or maximum is None else True
    duration_ok = None if hours is None else hours >= basis.minimum_hold_hours
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    return tuple((Finding(name, clause, statuses[check], 61) for name, clause, check in (('hold_temperature_range', 'GR-3.6.1-1', temperature_ok), ('minimum_hold_time', 'GR-3.6.1-1', duration_ok), ('wps_pqr_supports_cycle', 'GR-3.6.1-1 General Note (a)', wps_pqr_supports_cycle)))) + production_findings
