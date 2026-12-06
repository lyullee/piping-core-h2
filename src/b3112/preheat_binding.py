"""WPS/process/window-bound verification observations for GR-3.5.

References establish declared identity, not document authority or physical
continuity of temperature control. Printed paired table values stay printed.
"""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from enum import Enum
from fractions import Fraction
import re
from .pl25_thermal import _exact
from .provenance import SourceSnapshot, ProvenanceIdentity, owned_record, provenance_sha256
from .report_store import validate_release
PHASES = ('before_welding', 'during_welding', 'interpass', 'before_restart')
PENDING = ('actual_WPS_PQR_authority_and_applicability', 'actual_temperature_records_locations_and_coverage', 'independent_engineering_approval')
WRAPPERS = ('review_preheat_temperatures', 'review_ip_construction_preheat', 'review_preheat_work_practice')

def _text(value, name):
    if type(value) is not str or not value.strip() or value != value.strip():
        raise ValueError(name + ' requires canonical nonempty text')
    return value

def number(value):
    if isinstance(value, Enum):
        raise ValueError('Temperature/selection values cannot be Enums')
    return _exact(value)

def _unit(value):
    if type(value) is not str or value not in ('C', 'F'):
        raise ValueError('Declare literal C or F temperature units')
    return value

def temperature(value, unit):
    _unit(unit)
    if value is None:
        return None
    value = number(value)
    if value < (Fraction(-_piping_reference_rc3('rc3:b3112.preheat_binding:43:24'), _piping_reference_rc3('rc3:b3112.preheat_binding:43:30')) if unit == 'C' else Fraction(-_piping_reference_rc3('rc3:b3112.preheat_binding:43:63'), _piping_reference_rc3('rc3:b3112.preheat_binding:43:69'))):
        raise ValueError(_piping_reference_rc3('rc3:b3112.preheat_binding:43:92'))
    return value

def convert(value, source_unit, target_unit):
    value = temperature(value, source_unit)
    _unit(target_unit)
    if value is None or source_unit == target_unit:
        return value
    return value * Fraction(_piping_reference_rc3('rc3:b3112.preheat_binding:50:26'), _piping_reference_rc3('rc3:b3112.preheat_binding:50:28')) + 32 if source_unit == 'C' else (value - 32) * Fraction(_piping_reference_rc3('rc3:b3112.preheat_binding:50:79'), _piping_reference_rc3('rc3:b3112.preheat_binding:50:81'))

def instant(value):
    if type(value) is str:
        if re.fullmatch(_piping_reference('b3112.preheat_binding:53:24'), value) is None:
            raise ValueError('Use an offset-aware ISO timestamp with at most six fractional digits')
        value = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError('A timestamp requires an explicit UTC offset')
    return value.astimezone(timezone.utc).isoformat(timespec='microseconds')

def _release(value):
    result = validate_release(value)
    if any((v is not None and type(v) is not str for v in result.values())):
        raise ValueError('Release fields require literal strings')
    return {k: result.get(k) for k in ('edition', 'document_sha256', 'catalog_sha256', 'staging_sha256')}

def _flag(value, name):
    if value is not None and type(value) is not bool:
        raise ValueError(name + ' requires bool or unresolved None')

def _reference(value, role, expected):
    if not isinstance(value, Mapping):
        raise ValueError('A preheat reference requires a mapping')
    row = dict(value)
    if type(row.get('role')) is not str or row['role'] != role:
        raise ValueError('Wrong preheat evidence role')
    _text(row.get('uri'), 'source URI')
    if type(row.get('sha256')) is not str or re.fullmatch('[0-9a-f]{64}', row['sha256']) is None:
        raise ValueError('A preheat reference requires SHA-256')
    for k, v in (('record_authority', 'not_authenticated'), ('engineering_approval', 'not_evaluated')):
        if type(row.get(k, v)) is not str or row.get(k, v) != v:
            raise ValueError('A declared record cannot grant authority or approval')
    for key, value in expected.items():
        if key not in row:
            raise ValueError('Missing preheat reference ' + key)
        actual = row[key]
        if key in _piping_reference('b3112.preheat_binding:81:18') and actual is not None:
            actual = instant(actual)
        elif key in ('temperature', 'minimum_preheat', 'maximum_interpass') and actual is not None:
            actual = number(actual)
        elif key == 'source_release':
            actual = _release(actual)
        elif key == 'basis_inputs':
            actual = selectors(actual)
        elif key == 'measurement_locations':
            if not isinstance(actual, (tuple, list)):
                raise ValueError('Measurement locations require a sequence')
            actual = tuple((_text(v, 'measurement location') for v in actual))
        elif key == 'phase_locations':
            all_locations = tuple(sorted({v for points in value.values() for v in points}))
            actual = location_plan(actual, all_locations)
        elif key == 'observation_inventory':
            if not isinstance(actual, (tuple, list)):
                raise ValueError('Observation inventory requires a sequence')
            entries = []
            for entry in actual:
                if not isinstance(entry, Mapping) or set(entry) != {'observation_id', 'source_sha256'}:
                    raise ValueError('Invalid observation inventory entry')
                _text(entry['observation_id'], 'observation identity')
                if type(entry['source_sha256']) is not str or re.fullmatch('[0-9a-f]{64}', entry['source_sha256']) is None:
                    raise ValueError('Observation inventory requires SHA-256')
                entries.append(SourceSnapshot(entry))
            actual = tuple(entries)
        if type(value) is str and type(actual) is not str:
            raise ValueError('Literal text required in preheat reference ' + key)
        if value is None and actual is not None or (type(value) is bool and type(actual) is not bool) or actual != value:
            raise ValueError('Preheat reference differs in ' + key)
        row[key] = actual
    return SourceSnapshot(row)

@owned_record
@dataclass(frozen=True)
class WpsTemperatureRecord(ProvenanceIdentity):
    wps_id: str
    revision: str
    process_id: str
    minimum_preheat: object | None
    maximum_interpass: object | None
    unit: str
    record_ref: Mapping

    def __post_init__(self):
        for key in ('wps_id', 'revision', 'process_id'):
            _text(getattr(self, key), key)
        low = temperature(self.minimum_preheat, self.unit)
        high = temperature(self.maximum_interpass, self.unit)
        if low is not None and high is not None and (low > high):
            raise ValueError('WPS minimum exceeds maximum interpass')
        object.__setattr__(self, 'minimum_preheat', low)
        object.__setattr__(self, 'maximum_interpass', high)
        expected = {k: getattr(self, k) for k in ('wps_id', 'revision', 'process_id', 'minimum_preheat', 'maximum_interpass', 'unit')}
        object.__setattr__(self, 'record_ref', _reference(self.record_ref, 'wps_temperature_limits', expected))

@owned_record
@dataclass(frozen=True)
class TemperatureObservation(ProvenanceIdentity):
    observation_id: str
    phase: str
    location_id: str
    observed_at: str
    temperature: object
    unit: str
    record_ref: Mapping

    def __post_init__(self):
        for key in ('observation_id', 'phase', 'location_id'):
            _text(getattr(self, key), key)
        if self.phase not in PHASES:
            raise ValueError('Unknown temperature verification phase')
        object.__setattr__(self, 'observed_at', instant(self.observed_at))
        value = temperature(self.temperature, self.unit)
        if value is None:
            raise ValueError('An observation requires an actual exact temperature')
        object.__setattr__(self, 'temperature', value)
        expected = {k: getattr(self, k) for k in ('observation_id', 'phase', 'location_id', 'observed_at', 'temperature', 'unit')}
        object.__setattr__(self, 'record_ref', _reference(self.record_ref, 'temperature_observation', expected))

def selectors(value):
    keys = {'material_group', 'thickness', 'tensile_strength', 'unit_system'}
    if not isinstance(value, Mapping) or set(value) != keys:
        raise ValueError('Declare the complete preheat table selection')
    group = _text(value['material_group'], 'material_group').upper()
    system = value['unit_system']
    if type(system) is not str or system not in ('SI', 'US'):
        raise ValueError('Preheat selection requires SI or US')
    thick = number(value['thickness'])
    strength = number(value['tensile_strength'])
    if thick <= 0 or strength <= 0:
        raise ValueError('Thickness and specified strength must be positive')
    return dict(material_group=group, thickness=thick, tensile_strength=strength, unit_system=system)

def location_plan(value, locations):
    if value is None:
        return {phase: tuple(locations) for phase in PHASES}
    if not isinstance(value, Mapping) or set(value) != set(PHASES) or any((type(k) is not str for k in value)):
        raise ValueError('Declare the verification location plan for every phase')
    result = {}
    for phase in PHASES:
        points = value[phase]
        if not isinstance(points, (tuple, list)):
            raise ValueError('Phase locations require a list/tuple')
        points = tuple((_text(v, 'phase measurement location') for v in points))
        if len(points) != len(set(points)) or not set(points) <= set(locations):
            raise ValueError('Duplicate or foreign phase measurement location')
        result[phase] = points
    if {v for points in result.values() for v in points} != set(locations):
        raise ValueError(_piping_reference_rc3('rc3:b3112.preheat_binding:172:90'))
    return result

@owned_record
@dataclass(frozen=True)
class PreheatRunBinding(ProvenanceIdentity):
    project_id: str
    target_id: str
    weld_id: str
    run_id: str
    process_id: str
    period_start: str
    period_end: str
    basis_inputs: Mapping
    measurement_locations: tuple[str, ...]
    observations: tuple[TemperatureObservation, ...]
    source_release: Mapping
    record_ref: Mapping
    wps: WpsTemperatureRecord | None = None
    observation_inventory_complete: bool | None = None
    welding_started_at: str | None = None
    welding_interrupted: bool | None = None
    restart_at: str | None = None
    phase_locations: Mapping | None = None
    schema: str = 'b3112.preheat-run/1'
    record_authority: str = 'not_authenticated'
    engineering_approval: str = 'not_evaluated'

    def __post_init__(self):
        for key in ('project_id', 'target_id', 'weld_id', 'run_id', 'process_id'):
            _text(getattr(self, key), key)
        for key in ('period_start', 'period_end', 'welding_started_at', 'restart_at'):
            if getattr(self, key) is not None:
                object.__setattr__(self, key, instant(getattr(self, key)))
        if self.period_start is None or self.period_end is None or self.period_start > self.period_end:
            raise ValueError('Invalid preheat assessment period')
        for key in ('welding_started_at', 'restart_at'):
            value = getattr(self, key)
            if value is not None and (not self.period_start <= value <= self.period_end):
                raise ValueError('Weld/restart time lies outside the assessment period')
        if self.welding_started_at is not None and self.restart_at is not None and (self.restart_at < self.welding_started_at):
            raise ValueError('Restart precedes welding start')
        for key in ('observation_inventory_complete', 'welding_interrupted'):
            _flag(getattr(self, key), key)
        if self.restart_at is not None and self.welding_interrupted is not True:
            raise ValueError('A restart requires declared interrupted welding')
        for key, value in _piping_reference('b3112.preheat_binding:210:25'):
            if type(getattr(self, key)) is not str or getattr(self, key) != value:
                raise ValueError('Unsupported preheat schema/authority claim')
        object.__setattr__(self, 'basis_inputs', SourceSnapshot(selectors(self.basis_inputs)))
        object.__setattr__(self, 'source_release', SourceSnapshot(_release(self.source_release)))
        if not isinstance(self.measurement_locations, (tuple, list)) or not self.measurement_locations:
            raise ValueError('Declare the verification location population')
        locations = tuple((_text(v, 'measurement location') for v in self.measurement_locations))
        if len(locations) != len(set(locations)):
            raise ValueError('Duplicate verification location')
        object.__setattr__(self, 'measurement_locations', locations)
        object.__setattr__(self, 'phase_locations', SourceSnapshot(location_plan(self.phase_locations, locations)))
        if self.wps is not None:
            if type(self.wps) is not WpsTemperatureRecord:
                raise ValueError('WPS requires WpsTemperatureRecord or unresolved None')
            wps = replace(self.wps)
            if wps.process_id != self.process_id:
                raise ValueError('WPS belongs to another welding process')
            object.__setattr__(self, 'wps', wps)
        if not isinstance(self.observations, (tuple, list)) or any((type(o) is not TemperatureObservation for o in self.observations)):
            raise ValueError('Declare an explicit TemperatureObservation inventory')
        observations = tuple((replace(o) for o in self.observations))
        common = {k: getattr(self, k) for k in ('project_id', 'target_id', 'weld_id', 'run_id', 'process_id', 'period_start', 'period_end', 'source_release')}
        common.update(wps_id=None if self.wps is None else self.wps.wps_id, wps_revision=None if self.wps is None else self.wps.revision)
        expected = dict(common, basis_inputs=self.basis_inputs, measurement_locations=locations, phase_locations=self.phase_locations, observation_inventory_complete=self.observation_inventory_complete, welding_started_at=self.welding_started_at, welding_interrupted=self.welding_interrupted, restart_at=self.restart_at, wps_record_sha256=None if self.wps is None else self.wps.record_ref['sha256'], observation_inventory=tuple((SourceSnapshot(dict(observation_id=o.observation_id, source_sha256=o.record_ref['sha256'])) for o in observations)))
        object.__setattr__(self, 'record_ref', _reference(self.record_ref, 'preheat_run_context', expected))
        records = []
        seen = set()
        for item in observations:
            if item.observation_id in seen:
                raise ValueError('Duplicate temperature observation identity')
            seen.add(item.observation_id)
            if item.location_id not in locations:
                raise ValueError('Observation is from another measurement location')
            if item.location_id not in self.phase_locations[item.phase]:
                raise ValueError('Observation is outside its phase verification location plan')
            if not self.period_start <= item.observed_at <= self.period_end:
                raise ValueError('Observation is outside the assessment period')
            object.__setattr__(item, 'record_ref', _reference(item.record_ref, 'temperature_observation', common))
            if self.welding_started_at is not None:
                if item.phase == 'before_welding' and item.observed_at > self.welding_started_at:
                    raise ValueError('Before-welding observation follows welding start')
                if item.phase != 'before_welding' and item.observed_at < self.welding_started_at:
                    raise ValueError('During/interpass/restart observation precedes welding start')
            if item.phase == 'before_restart':
                if self.welding_interrupted is False:
                    raise ValueError('Restart observation contradicts uninterrupted welding')
                if self.restart_at is not None and item.observed_at > self.restart_at:
                    raise ValueError('Restart observation follows restart')
            records.append(item)
        object.__setattr__(self, 'observations', tuple(records))

def assessment(binding, target_unit):
    if type(binding) is not PreheatRunBinding:
        raise ValueError('preheat_binding requires PreheatRunBinding')
    binding = replace(binding)
    _unit(target_unit)
    groups = {p: tuple((o for o in binding.observations if o.phase == p)) for p in PHASES}
    values = {}
    coverage = {}
    for phase, items in groups.items():
        observations = [convert(o.temperature, o.unit, target_unit) for o in items]
        values[phase] = (max(observations) if phase == 'interpass' else min(observations)) if observations else None
        covered = {o.location_id for o in items}
        expected = set(binding.phase_locations[phase])
        known = binding.welding_started_at is not None and (phase != 'before_restart' or binding.restart_at is not None)
        coverage[phase] = dict(locations=tuple(sorted(covered)), expected_locations=tuple(sorted(expected)), complete=binding.observation_inventory_complete is True and bool(expected) and (covered == expected) and known)
    return dict(binding=binding, binding_sha256=provenance_sha256(binding), unit=target_unit, wps_minimum_preheat=None if binding.wps is None else convert(binding.wps.minimum_preheat, binding.wps.unit, target_unit), wps_maximum_interpass=None if binding.wps is None else convert(binding.wps.maximum_interpass, binding.wps.unit, target_unit), observed_values=values, phase_coverage=coverage, pending=PENDING, engineering_approval='not_evaluated')

def bind_temperatures(basis, values, binding):
    unit = _unit(basis.temperature_unit)
    if binding is None:
        return (dict(values), None)
    if type(binding) is not PreheatRunBinding:
        raise ValueError('preheat_binding requires PreheatRunBinding')
    expected_unit = 'C' if binding.basis_inputs['unit_system'] == 'SI' else 'F'
    if unit != expected_unit:
        raise ValueError('Table basis unit differs from the run selection')
    group = binding.basis_inputs['material_group']
    if not basis.table_evidence or any((group not in {str(v).upper() for v in row.get('material_groups', ())} for row in basis.table_evidence)):
        raise ValueError('Table basis material differs from the run selection')
    key = 'minimum_preheat_c' if unit == 'C' else 'minimum_preheat_f'
    if any((key not in row for row in basis.table_evidence)):
        raise ValueError('Bound preheat requires the printed temperature cells')
    printed = max((temperature(row[key], unit) for row in basis.table_evidence))
    if temperature(basis.minimum_preheat, unit) != printed:
        raise ValueError('Preheat basis value differs from its printed cells')
    review = assessment(binding, unit)
    result = dict(values)
    expected = {k: review[k] for k in ('wps_minimum_preheat', 'wps_maximum_interpass')}
    expected.update(observed_before_welding=review['observed_values']['before_welding'], observed_minimum_during_welding=review['observed_values']['during_welding'], observed_maximum_interpass=review['observed_values']['interpass'])
    for key, value in expected.items():
        if result.get(key) is not None and temperature(result[key], unit) != value:
            raise ValueError('Supplied ' + key + ' differs from its WPS/observation inventory')
        result[key] = value
    return (result, review)

def bind_restart(unit_system, values, binding):
    if type(unit_system) is not str or unit_system not in ('SI', 'US'):
        raise ValueError('Restart unit system requires literal SI or US')
    if binding is None:
        return (dict(values), None)
    if type(binding) is not PreheatRunBinding:
        raise ValueError('preheat_binding requires PreheatRunBinding')
    if binding.basis_inputs['unit_system'] != unit_system:
        raise ValueError('Restart unit system differs from run selection')
    review = assessment(binding, 'C' if unit_system == 'SI' else 'F')
    result = dict(values)
    expected = dict(wps_minimum_preheat=review['wps_minimum_preheat'], temperature_before_restart=review['observed_values']['before_restart'], welding_interrupted=review['binding'].welding_interrupted)
    for key, value in expected.items():
        if key == 'welding_interrupted':
            _flag(result.get(key), key)
            if result.get(key) is not None and result[key] is not value:
                raise ValueError('Interruption applicability differs from run evidence')
        elif result.get(key) is not None and temperature(result[key], review['unit']) != value:
            raise ValueError('Restart temperature/WPS differs from its run evidence')
        result[key] = value
    return (result, review)

def request_binding(wrapper, inputs, args=(), *, project_id, target_id=None, source_release=None, resolved=False, unit_basis=None, unit_system=None):
    if 'preheat_binding' not in inputs:
        return
    if type(wrapper) is not str or wrapper not in WRAPPERS:
        raise ValueError('Preheat binding belongs to a literal temperature/restart operation')
    from .api import ResultRef
    binding = inputs['preheat_binding']
    if binding is None or (not resolved and isinstance(binding, ResultRef)):
        return
    if type(binding) is not PreheatRunBinding:
        raise ValueError('preheat_binding requires PreheatRunBinding')
    if project_id is not None:
        _text(project_id, 'project_id')
    if target_id is not None:
        _text(target_id, 'target_id')
    if project_id is not None and binding.project_id != project_id:
        raise ValueError('Preheat run belongs to another project')
    if target_id is not None and binding.target_id != target_id:
        raise ValueError('Preheat run belongs to another target')
    if source_release is not None and dict(binding.source_release) != _release(source_release):
        raise ValueError('Preheat run belongs to another release')
    if unit_system is not None and (type(unit_system) is not str or unit_system != binding.basis_inputs['unit_system']):
        raise ValueError('Evaluation unit system differs from preheat run selection')
    selected = inputs.get('basis_inputs')
    deferred = not resolved and (isinstance(selected, ResultRef) or (isinstance(selected, Mapping) and any((isinstance(v, ResultRef) for v in selected.values()))))
    if selected is not None and (not deferred):
        if selectors(selected) != dict(binding.basis_inputs):
            raise ValueError('Preheat table selectors differ from run evidence')
    unit = 'C' if binding.basis_inputs['unit_system'] == 'SI' else 'F'
    if unit_basis is not None:
        if not isinstance(unit_basis, Mapping):
            raise ValueError('Evaluation unit basis requires a mapping')
        if any((type(k) is not str or type(v) is not str or v != unit for k, v in unit_basis.items() if k == 'temperature')):
            raise ValueError('Evaluation temperature unit differs from run selection')

def preheat_pending(result):
    if isinstance(result, Mapping) and result.get('preheat_assessment') is not None:
        return PENDING
    return ()

def validate_stored_case(case, release, project_id):
    wrapper = case.get('wrapper')
    result = case.get('result')
    if wrapper not in WRAPPERS:
        if isinstance(result, Mapping) and 'preheat_assessment' in result:
            raise ValueError('Preheat assessment belongs to another operation')
        return
    inputs = case['inputs']
    binding = inputs.get('preheat_binding')
    request_binding(wrapper, inputs, case.get('args', ()), project_id=project_id, source_release=release, resolved=True)
    if not isinstance(result, Mapping):
        raise ValueError('Preheat result requires a mapping')
    from .gr35_preheat import evaluate_preheat_temperatures, evaluate_preheat_work_practice
    if wrapper in ('review_preheat_temperatures', 'review_ip_construction_preheat'):
        evidence = dict(inputs['temperature_evidence'])
        expected = evaluate_preheat_temperatures(result['basis'], **evidence, preheat_binding=binding)
        for key in ('preheat_temperature_review', 'preheat_assessment'):
            if result.get(key) != expected.get(key):
                raise ValueError('Stored preheat evidence/result differs')
        if wrapper == 'review_preheat_temperatures' and result.get('findings') != expected['findings']:
            raise ValueError('Stored preheat findings differ')
        if wrapper == 'review_ip_construction_preheat':
            from .gr35_preheat import review_temperature_verification
            work = dict(inputs.get('work_practice_evidence') or {})
            work.setdefault('wps_minimum_preheat', evidence.get('wps_minimum_preheat'))
            practice = evaluate_preheat_work_practice(unit_system=inputs['basis_inputs']['unit_system'], **work, preheat_binding=binding)
            findings = expected['findings'] + review_temperature_verification(**inputs.get('verification_evidence') or {}) + practice['findings']
            if result.get('findings') != findings:
                raise ValueError('Stored IP preheat/restart findings differ')
            for key in ('restart_temperatures', 'preheat_zone'):
                if result.get(key) != practice.get(key):
                    raise ValueError('Stored restart/zone result differs')
    else:
        evidence = dict(inputs)
        evidence.pop('preheat_binding', None)
        expected = evaluate_preheat_work_practice(**evidence, preheat_binding=binding)
        for key in ('findings', 'restart_temperatures', 'preheat_zone', 'preheat_assessment'):
            if result.get(key) != expected.get(key):
                raise ValueError('Stored preheat work-practice result differs')
