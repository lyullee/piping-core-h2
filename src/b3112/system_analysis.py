"""System-analysis declarations and local-calculation boundaries; no FEA solver."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import Decimal
import re
from .evaluation import CheckResult, Evaluation
from .provenance import SourceSnapshot, provenance_sha256
from .report_store import valid_key as _valid_key, validate_release
ASSUMPTIONS = _piping_reference('b3112.system_analysis:10:12')
REACTION_FIELDS = ('reaction_range', 'operating_modulus', 'displacement_stress_range', 'hot_allowable_stress')

def valid_key(value, name):
    if type(value) is not str:
        raise ValueError(f'{name} requires literal text')
    return _valid_key(value, name)

def ids(values, name):
    if isinstance(values, (str, Mapping)):
        raise ValueError(f'{name} must be an ID inventory')
    result = tuple(values)
    for value in result:
        valid_key(value, name)
    if len(set(result)) != len(result):
        raise ValueError(f'Duplicate {name}')
    return result

def refs(values):
    result = []
    for value in values:
        if not isinstance(value, Mapping):
            raise ValueError('Analysis record reference must be a mapping')
        valid_key(value.get('uri'), 'analysis record uri')
        digest(value.get('sha256'))
        result.append(SourceSnapshot(value))
    return tuple(result)

def digest(value):
    if type(value) is not str or re.fullmatch('[0-9a-f]{64}', value) is None:
        raise ValueError('Analysis identity requires a SHA256 declaration')

def decimal(value, name, *, optional=False, minimum=None):
    if value is None and optional:
        return None
    if not isinstance(value, Decimal) or not value.is_finite() or (minimum is not None and value < minimum):
        raise ValueError(f'{name} must be a finite Decimal in its declared range')
    return value

def temperature(value, context, name):
    return decimal(value, name, optional=True, minimum=Decimal(_piping_reference_rc3('rc3:b3112.system_analysis:43:60')) if context.units['temperature'] == 'C' else Decimal(_piping_reference_rc3('rc3:b3112.system_analysis:43:121')))

@dataclass(frozen=True)
class SystemAnalysisContext:
    project_id: str
    system_id: str
    model_revision: str
    model_sha256: str
    coordinate_system: str
    units: Mapping
    source_release: Mapping

    def __post_init__(self):
        for name in ('project_id', 'system_id', 'model_revision', 'coordinate_system'):
            valid_key(getattr(self, name), name)
        digest(self.model_sha256)
        choices = _piping_reference('b3112.system_analysis:57:16')
        if not isinstance(self.units, Mapping) or any((type(key) is not str for key in self.units)) or set(self.units) != set(choices) or any((type(self.units[key]) is not str or self.units[key] not in allowed for key, allowed in choices.items())):
            raise ValueError('Declare supported length/force/moment/stress/temperature units')
        release = validate_release(self.source_release)
        release.setdefault('staging_sha256', None)
        if any((type(key) is not str or (value is not None and type(value) is not str) for key, value in release.items())):
            raise ValueError('Analysis release requires literal identity fields')
        object.__setattr__(self, 'source_release', SourceSnapshot(release))
        object.__setattr__(self, 'units', SourceSnapshot(self.units))

    @property
    def binding_sha256(self):
        return provenance_sha256(self)

@dataclass(frozen=True)
class SystemAnalysisRecord:
    context: SystemAnalysisContext
    engine_identity: Mapping
    component_ids: tuple[str, ...] = ()
    restraint_ids: tuple[str, ...] = ()
    load_case_ids: tuple[str, ...] = ()
    nonstraight_component_ids: tuple[str, ...] = ()
    model_refs: tuple[Mapping, ...] = ()
    result_refs: Mapping = field(default_factory=dict)
    sif_refs: Mapping = field(default_factory=dict)
    assumptions: Mapping = field(default_factory=dict)
    engineering_qualification: str = 'not_evaluated'

    def __post_init__(self):
        if not isinstance(self.context, SystemAnalysisContext) or type(self.engineering_qualification) is not str or self.engineering_qualification != 'not_evaluated':
            raise ValueError('Expected a declared analysis context without qualification promotion')
        identity = self.engine_identity
        if not isinstance(identity, Mapping):
            raise ValueError('Declare engine identity')
        for key in ('provider_id', 'implementation_version', 'code_edition'):
            valid_key(identity.get(key), key)
        digest(identity.get('configuration_sha256'))
        if identity['code_edition'] != self.context.source_release['edition']:
            raise ValueError('Engine and analysis code editions differ')
        for name in ('component_ids', 'restraint_ids', 'load_case_ids', 'nonstraight_component_ids'):
            object.__setattr__(self, name, ids(getattr(self, name), name))
        if set(self.nonstraight_component_ids) - set(self.component_ids):
            raise ValueError('SIF component is outside the model inventory')
        for name, allowed in (('result_refs', self.load_case_ids), ('sif_refs', self.nonstraight_component_ids)):
            values = getattr(self, name)
            if not isinstance(values, Mapping) or any((type(key) is not str for key in values)) or set(values) - set(allowed):
                raise ValueError('Analysis result/SIF reference is outside the declared inventory')
            object.__setattr__(self, name, SourceSnapshot({key: refs(value) for key, value in values.items()}))
        if not isinstance(self.assumptions, Mapping) or any((type(key) is not str for key in self.assumptions)) or set(self.assumptions) - set(ASSUMPTIONS) or any((value is not None and type(value) is not bool for value in self.assumptions.values())):
            raise ValueError('Analysis assumptions require known names and bool/None declarations')
        object.__setattr__(self, 'assumptions', SourceSnapshot(self.assumptions))
        object.__setattr__(self, 'engine_identity', SourceSnapshot(identity))
        object.__setattr__(self, 'model_refs', refs(self.model_refs))

    def coverage(self):
        target = self.context.system_id
        checks = []

        def add(key, ok, detail):
            checks.append(CheckResult(target, key, 'met' if ok else 'needs_evidence', '' if ok else detail))
        add('model_reference_matches_identity', any((row['sha256'] == self.context.model_sha256 for row in self.model_refs)), 'Model URI/SHA declaration is missing or differs')
        for key in ('component_ids', 'restraint_ids', 'load_case_ids'):
            add(key, bool(getattr(self, key)), 'Model inventory is not declared')
        for key in ASSUMPTIONS:
            add(key, self.assumptions.get(key) is True, 'System assumption/coverage lacks a positive declaration')
        for key in self.load_case_ids:
            add('load_case:' + key, bool(self.result_refs.get(key)), 'Expected analysis result reference is missing')
        for key in self.nonstraight_component_ids:
            add('sif:' + key, bool(self.sif_refs.get(key)), 'Expected component SIF reference is missing')
        return Evaluation('Declared external analysis report coverage; authenticity not checked', (target,), tuple(checks))

@dataclass(frozen=True)
class ReactionCaseBasis:
    context: SystemAnalysisContext
    load_case_id: str
    location_id: str
    quantity: str
    axis: str
    temperature: Decimal | None = None
    data_refs: Mapping = field(default_factory=dict)
    reaction_range_at_reference_modulus: bool | None = None

    def __post_init__(self):
        if not isinstance(self.context, SystemAnalysisContext):
            raise ValueError('Expected reaction case context')
        valid_key(self.load_case_id, 'load_case_id')
        valid_key(self.location_id, 'location_id')
        if type(self.quantity) is not str or type(self.axis) is not str or self.quantity not in ('force', 'moment') or (self.axis not in ('X', 'Y', 'Z', 'magnitude')):
            raise ValueError('Declare one reaction force/moment channel and coordinate axis')
        temperature(self.temperature, self.context, 'reaction temperature')
        if self.reaction_range_at_reference_modulus is not None and type(self.reaction_range_at_reference_modulus) is not bool:
            raise ValueError('Reaction range basis requires bool or None')
        if not isinstance(self.data_refs, Mapping) or any((type(key) is not str for key in self.data_refs)) or set(self.data_refs) - set(REACTION_FIELDS):
            raise ValueError('Unknown reaction data source role')
        object.__setattr__(self, 'data_refs', SourceSnapshot({key: refs(value) for key, value in self.data_refs.items()}))

@dataclass(frozen=True)
class ReactionAnalysisBasis:
    context: SystemAnalysisContext
    expected_extreme_ids: tuple[str, ...] = ()
    minimum_temperature: Decimal | None = None
    maximum_temperature: Decimal | None = None
    installation_temperature: Decimal | None = None
    reference_modulus_refs: tuple[Mapping, ...] = ()
    cold_spring_refs: tuple[Mapping, ...] = ()
    inventory_refs: tuple[Mapping, ...] = ()
    extreme_inventory_complete: bool | None = None
    analysis_record: SystemAnalysisRecord | None = None
    reference_temperature: Decimal | None = None

    def __post_init__(self):
        if not isinstance(self.context, SystemAnalysisContext):
            raise ValueError('Expected reaction analysis context')
        object.__setattr__(self, 'expected_extreme_ids', ids(self.expected_extreme_ids, 'extreme ID'))
        for name in ('minimum_temperature', 'maximum_temperature', 'installation_temperature'):
            temperature(getattr(self, name), self.context, name)
        decimal(self.reference_temperature, 'reference temperature', optional=True)
        if self.reference_temperature is not None and self.reference_temperature != Decimal(_piping_reference_rc3('rc3:b3112.system_analysis:145:90') if self.context.units['temperature'] == 'C' else _piping_reference_rc3('rc3:b3112.system_analysis:145:140')):
            raise ValueError('Reference modulus temperature must use the printed 21 C or 70 F basis')
        if self.minimum_temperature is not None and self.maximum_temperature is not None and (self.minimum_temperature > self.maximum_temperature):
            raise ValueError('Reaction temperature interval is reversed')
        if self.extreme_inventory_complete is not None and type(self.extreme_inventory_complete) is not bool:
            raise ValueError('Extreme inventory completeness must be bool or None')
        for name in ('reference_modulus_refs', 'cold_spring_refs', 'inventory_refs'):
            object.__setattr__(self, name, refs(getattr(self, name)))
        if self.analysis_record is not None:
            if not isinstance(self.analysis_record, SystemAnalysisRecord) or self.analysis_record.context.binding_sha256 != self.context.binding_sha256:
                raise ValueError('Reaction and system-analysis report contexts differ')

    def coverage(self, extremes):
        checks = []
        target = self.context.system_id

        def add(key, ok, detail):
            checks.append(CheckResult(target, key, 'met' if ok else 'needs_evidence', '' if ok else detail))
        add('expected_extremes_declared', bool(self.expected_extreme_ids), 'Expected extrema inventory is empty')
        add('complete_extreme_inventory', self.extreme_inventory_complete is True and bool(self.inventory_refs), 'Extreme inventory completeness lacks a declaration/reference')
        add('reference_modulus_source', bool(self.reference_modulus_refs), 'Reference modulus source is missing')
        add('reference_modulus_temperature', self.reference_temperature is not None, 'Reference modulus temperature is missing')
        add('cold_spring_source', bool(self.cold_spring_refs), 'Cold spring source is missing')
        present = {row.name: row for row in extremes}
        temperatures = []
        for key in self.expected_extreme_ids:
            row = present.get(key)
            add('extreme:' + key, row is not None, 'Expected extreme case is missing')
            if row is None:
                continue
            meta = row.basis
            add('reference_range_basis:' + key, meta.reaction_range_at_reference_modulus is True, _piping_reference_rc3('rc3:b3112.system_analysis:165:94'))
            add('temperature:' + key, meta.temperature is not None, 'Extreme temperature is missing')
            if meta.temperature is not None:
                temperatures.append(meta.temperature)
            for role in REACTION_FIELDS:
                add(key + ':' + role, bool(meta.data_refs.get(role)), 'Reaction/property/stress source is missing')
        add('temperature_extrema_covered', self.minimum_temperature is not None and self.maximum_temperature is not None and (self.minimum_temperature in temperatures) and (self.maximum_temperature in temperatures), 'Declared low/high temperatures are not both covered')
        add('installation_temperature_declared', self.installation_temperature is not None, 'Installation temperature is missing')
        return Evaluation('Local reaction input coverage; no whole-system approval', (target,), tuple(checks))

@dataclass(frozen=True)
class AnalysisBoundary:
    calculation_kind: str
    context: SystemAnalysisContext | None = None
    analysis_record: SystemAnalysisRecord | None = None
    input_coverage: Evaluation | None = None
    pending_checks: tuple[str, ...] = ('assessment_scope_not_resolved',)
    system_analysis_performed: bool = False
    terminal_loads_verified: bool = False
    engineering_approval: str = 'not_evaluated'

    def __post_init__(self):
        if type(self.calculation_kind) is not str or self.calculation_kind not in _piping_reference('b3112.system_analysis:187:82'):
            raise ValueError('Unknown analysis calculation scope')
        if self.system_analysis_performed is not False or self.terminal_loads_verified is not False or type(self.engineering_approval) is not str or (self.engineering_approval != 'not_evaluated'):
            raise ValueError('Local calculations cannot promote system/terminal verification or engineering approval')
        if self.context is not None and (not isinstance(self.context, SystemAnalysisContext)):
            raise ValueError('Expected system analysis context')
        if self.analysis_record is not None and (not isinstance(self.analysis_record, SystemAnalysisRecord) or self.context is None or self.analysis_record.context.binding_sha256 != self.context.binding_sha256):
            raise ValueError('Analysis boundary/report context mismatch')
        if self.input_coverage is not None and (not isinstance(self.input_coverage, Evaluation)):
            raise ValueError('Analysis input coverage requires an Evaluation')
        object.__setattr__(self, 'pending_checks', ids(self.pending_checks, 'pending check'))

def boundary(kind, record=None, *, basis=None, coverage=None, pending=(), route=None):
    if record is not None and (not isinstance(record, SystemAnalysisRecord)):
        raise ValueError('analysis_record must be SystemAnalysisRecord')
    context = basis.context if basis is not None else record.context if record is not None else None
    if basis is not None:
        record = basis.analysis_record
    requirements = [] if kind == 'screening' and route == 'not_applicable' else ['terminal_loads_not_verified']
    if kind == 'system_analysis_route':
        requirements.append('whole_system_analysis_required')
    elif kind == 'screening' and route != 'not_applicable':
        requirements.append('formal_analysis_required' if route == 'formal_analysis_required' else 'analysis_recommended' if route == 'analysis_recommended' else 'screening_basis_not_independently_verified')
    elif kind == 'local_reaction_estimate':
        requirements.append('reaction_input_sources_not_independently_verified')
    elif kind == 'local_stress_postprocessing':
        requirements.append('input_moments_and_sifs_not_independently_verified')
    requirements.extend(pending)
    if record is None and kind != 'screening':
        requirements.append('upstream_analysis_record_not_linked')
    elif record is not None:
        if record.coverage().status != 'met':
            requirements.append('upstream_analysis_report_coverage_incomplete')
        requirements.append('upstream_analysis_qualification_not_evaluated')
    if coverage is not None and coverage.status != 'met':
        requirements.append('local_input_coverage_incomplete')
    return AnalysisBoundary(kind, context, record, coverage, tuple(dict.fromkeys(requirements)))

def validate_analysis_binding(*, design=None, basis=None, analysis_record=None, project_id=None, system_id=None, release=None, unit_basis=None):
    if isinstance(basis, ReactionAnalysisBasis):
        context = basis.context
    else:
        record = analysis_record if analysis_record is not None else getattr(design, 'analysis_record', None)
        if not isinstance(record, SystemAnalysisRecord):
            return
        context = record.context
    if project_id is not None and context.project_id != project_id:
        raise ValueError('Analysis belongs to another execution project')
    if system_id is not None and context.system_id != system_id:
        raise ValueError('Analysis belongs to another evaluation target')
    if release is not None:
        normalized = validate_release(release)
        normalized.setdefault('staging_sha256', None)
        if dict(context.source_release) != normalized:
            raise ValueError('Analysis code release differs from selected source')
    if unit_basis is not None and any((unit_basis.get(key) not in (None, value) for key, value in context.units.items())):
        raise ValueError('Analysis unit frame differs from evaluation context')

def read_analysis_packet(payload, *, expected_context):
    from .codec import native_codec
    record = native_codec().loads(payload)
    if not isinstance(expected_context, SystemAnalysisContext) or not isinstance(record, SystemAnalysisRecord) or record.context.binding_sha256 != expected_context.binding_sha256:
        raise ValueError('External analysis packet context mismatch')
    return record

def bind_local_result(source, wrapper, review, clauses, *, flat_sources=False, equation_lookup=None, rule_lookup=None, require_rule_evidence=True):
    from .source_binding import SourceBinding
    binding = SourceBinding(source, wrapper)
    payload = {'review': review, 'analysis_boundary': review.analysis_boundary}
    binding.calculated(payload)
    lines = {}
    for clause in clauses:
        rows = binding.read(lambda: source.clause(clause)['lines'], stage='source_lookup', dataset='clause_spans', scope=clause)
        binding.lines(rows, dataset='clause_spans', scope=clause, required_labels=(clause,))
        lines[clause] = rows
    payload.update(source_lines=next(iter(lines.values())) if flat_sources else lines, source_refs=tuple(binding.refs))
    if equation_lookup is not None:
        payload['source_equation_candidates'] = binding.read(equation_lookup, stage='equation_source_lookup', dataset='equation_candidates', scope=','.join(clauses))
    binding.calculated(payload)
    if rule_lookup is not None:
        payload['rule_evidence'] = binding.rule_evidence(lambda: rule_lookup(payload), scope=','.join(clauses), require_nonempty=require_rule_evidence)
    return payload
