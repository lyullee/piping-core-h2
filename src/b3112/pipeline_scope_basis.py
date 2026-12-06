"""Declared PL scope inventories and moisture bases, without dewpoint conversion."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from dataclasses import dataclass, field
from fractions import Fraction
from datetime import date
import re
from .provenance import SourceSnapshot, provenance_sha256
from .report_store import validate_release, valid_key as _store_key
from .evaluation import CheckResult, Evaluation
ACTIVITIES = ('materials', 'components', 'design', 'fabrication', 'assembly', 'erection', 'inspection', 'examination', 'testing', 'operation', 'maintenance')
BOUNDARIES = ('line_type', 'transport_boundary', 'vessel_boundary')
NUMBERS = _piping_reference('b3112.pipeline_scope_basis:13:8')

def valid_key(value, name):
    if type(value) is not str:
        raise ValueError(name + ' requires native text')
    _store_key(value, name)

def _release_values(value):
    if isinstance(value, Mapping):
        if any((type(key) is not str for key in value)):
            raise ValueError('Pipeline release keys require native text')
        if any((item is not None and type(item) is not str for item in value.values())):
            raise ValueError('Pipeline release values require native text or optional None')
    result = validate_release(value)
    result.setdefault('staging_sha256', None)
    return result

def references(values):
    rows = []
    for value in values:
        if not isinstance(value, Mapping):
            raise ValueError('Scope reference must be a mapping')
        valid_key(value.get('uri'), 'scope record uri')
        if type(value.get('sha256')) is not str or re.fullmatch('[0-9a-f]{64}', value['sha256']) is None:
            raise ValueError('Scope record reference requires a declared SHA256')
        rows.append(SourceSnapshot(value))
    return tuple(rows)

def number(value, name, minimum=None, maximum=None):
    from .pl1_scope import _measurement
    return _measurement(value, name, minimum, maximum)

def period(start, end):
    if any((value is not None and type(value) is not date for value in (start, end))) or (start is not None and end is not None and (start > end)):
        raise ValueError('Scope coverage period requires ordered dates')

@dataclass(frozen=True)
class PipelineScopeContext:
    project_id: str
    system_id: str
    revision: str
    source_release: Mapping
    assessed_from: date | None = None
    assessed_through: date | None = None

    def __post_init__(self):
        for name in ('project_id', 'system_id', 'revision'):
            valid_key(getattr(self, name), name)
        period(self.assessed_from, self.assessed_through)
        release = _release_values(self.source_release)
        object.__setattr__(self, 'source_release', SourceSnapshot(release))

    @property
    def binding_sha256(self):
        return provenance_sha256(self)

@dataclass(frozen=True)
class MoistureBasis:
    concentration_basis: str = 'unspecified'
    sample_basis: str = 'unspecified'
    accepted_for_pl13: bool | None = None
    acceptance_refs: tuple[Mapping, ...] = ()
    dew_point_f: Fraction | None = None
    dew_point_pressure_atm: Fraction | None = None
    dew_point_kind: str = 'unspecified'
    measurement_refs: tuple[Mapping, ...] = ()

    def __post_init__(self):
        if type(self.concentration_basis) is not str or self.concentration_basis not in ('unspecified', 'mole_fraction', 'volume_fraction', 'mass_fraction'):
            raise ValueError('Declare the ppm concentration basis')
        if type(self.sample_basis) is not str or self.sample_basis not in ('unspecified', 'wet_gas', 'dry_gas'):
            raise ValueError('Declare the gas sampling basis')
        if type(self.dew_point_kind) is not str or self.dew_point_kind not in ('unspecified', 'dew', 'frost'):
            raise ValueError('Declare dew/frost point type')
        if self.accepted_for_pl13 is not None and type(self.accepted_for_pl13) is not bool:
            raise ValueError('Moisture basis acceptance requires bool or None')
        accepted = references(self.acceptance_refs)
        measured = references(self.measurement_refs)
        if self.accepted_for_pl13 is True and (self.concentration_basis == 'unspecified' or self.sample_basis == 'unspecified' or (not accepted)):
            raise ValueError('Accepted moisture basis requires explicit concentration/sample basis and acceptance references')
        dew = number(self.dew_point_f, 'dew/frost point', Fraction(-_piping_reference_rc3('rc3:b3112.pipeline_scope_basis:80:64'), _piping_reference_rc3('rc3:b3112.pipeline_scope_basis:80:70')))
        pressure = number(self.dew_point_pressure_atm, 'dewpoint reference pressure', 0)
        if pressure == 0:
            raise ValueError('Dewpoint reference absolute pressure must be positive')
        object.__setattr__(self, 'dew_point_f', dew)
        object.__setattr__(self, 'dew_point_pressure_atm', pressure)
        object.__setattr__(self, 'acceptance_refs', accepted)
        object.__setattr__(self, 'measurement_refs', measured)

@dataclass(frozen=True)
class PipelineCondition:
    condition_id: str
    context: PipelineScopeContext
    minimum_temperature_f: Fraction | None = None
    maximum_temperature_f: Fraction | None = None
    maximum_gage_pressure_psig: Fraction | None = None
    maximum_moisture_ppm: Fraction | None = None
    minimum_hydrogen_volume_percent: Fraction | None = None
    moisture_basis: MoistureBasis | None = None
    record_refs: tuple[Mapping, ...] = ()
    description: str = ''
    covered_from: date | None = None
    covered_through: date | None = None

    def __post_init__(self):
        valid_key(self.condition_id, 'condition_id')
        if not isinstance(self.context, PipelineScopeContext):
            raise ValueError('Condition requires a pipeline scope context')
        if self.moisture_basis is not None and (not isinstance(self.moisture_basis, MoistureBasis)):
            raise ValueError('Expected MoistureBasis')
        if type(self.description) is not str:
            raise ValueError('Condition description must be text')
        period(self.covered_from, self.covered_through)
        for name in NUMBERS:
            bounds = _piping_reference('b3112.pipeline_scope_basis:105:19') if name == 'maximum_moisture_ppm' else _piping_reference('b3112.pipeline_scope_basis:105:70') if name == 'minimum_hydrogen_volume_percent' else (Fraction(-_piping_reference_rc3('rc3:b3112.pipeline_scope_basis:107:225'), _piping_reference_rc3('rc3:b3112.pipeline_scope_basis:107:231')), None) if name in ('minimum_temperature_f', 'maximum_temperature_f') else (None, None)
            object.__setattr__(self, name, number(getattr(self, name), name, *bounds))
        if self.minimum_temperature_f is not None and self.maximum_temperature_f is not None and (self.minimum_temperature_f > self.maximum_temperature_f):
            raise ValueError('Condition temperature interval is reversed')
        object.__setattr__(self, 'record_refs', references(self.record_refs))

@dataclass(frozen=True)
class PipelineLifecycleRecord:
    activity: str
    context: PipelineScopeContext
    declared_covered: bool | None = None
    record_refs: tuple[Mapping, ...] = ()
    not_applicable_reason: str | None = None

    def __post_init__(self):
        if type(self.activity) is not str or self.activity not in ACTIVITIES or (not isinstance(self.context, PipelineScopeContext)):
            raise ValueError('Unknown PL-1.2 activity or context')
        if self.declared_covered is not None and type(self.declared_covered) is not bool:
            raise ValueError('Lifecycle coverage must be bool or None')
        if self.not_applicable_reason is not None:
            valid_key(self.not_applicable_reason, 'lifecycle nonapplicability reason')
            if self.declared_covered is not None:
                raise ValueError('Use a coverage declaration or an explicit nonapplicability reason')
        object.__setattr__(self, 'record_refs', references(self.record_refs))

@dataclass(frozen=True)
class PipelineScopeBasis:
    context: PipelineScopeContext
    expected_condition_ids: tuple[str, ...] = ()
    conditions: tuple[PipelineCondition, ...] = ()
    condition_inventory_complete: bool | None = None
    inventory_refs: tuple[Mapping, ...] = ()
    boundary_refs: Mapping = field(default_factory=dict)
    lifecycle: tuple[PipelineLifecycleRecord, ...] = ()

    def __post_init__(self):
        if not isinstance(self.context, PipelineScopeContext):
            raise ValueError('Expected PipelineScopeContext')
        if isinstance(self.expected_condition_ids, str):
            raise ValueError('Condition inventory must be a sequence')
        expected = tuple(self.expected_condition_ids)
        conditions = tuple(self.conditions)
        lifecycle = tuple(self.lifecycle)
        for key in expected:
            valid_key(key, 'condition ID')
        if len(set(expected)) != len(expected):
            raise ValueError('Duplicate expected condition ID')
        if self.condition_inventory_complete is not None and type(self.condition_inventory_complete) is not bool:
            raise ValueError('Inventory completeness must be bool or None')
        ids = []
        activities = []
        for row, kind, collection, key in [(row, PipelineCondition, ids, 'condition_id') for row in conditions] + [(row, PipelineLifecycleRecord, activities, 'activity') for row in lifecycle]:
            if not isinstance(row, kind) or row.context.binding_sha256 != self.context.binding_sha256:
                raise ValueError('Pipeline scope record belongs to another project/system/revision/release')
            collection.append(getattr(row, key))
        if len(set(ids)) != len(ids) or len(set(activities)) != len(activities):
            raise ValueError('Duplicate scope condition or lifecycle activity')
        if set(ids) - set(expected):
            raise ValueError('Condition record is outside the declared inventory')
        if not isinstance(self.boundary_refs, Mapping) or any((type(key) is not str for key in self.boundary_refs)) or set(self.boundary_refs) - set(BOUNDARIES):
            raise ValueError('Unknown scope boundary reference role')
        boundaries = {name: references(rows) for name, rows in self.boundary_refs.items()}
        object.__setattr__(self, 'boundary_refs', SourceSnapshot(boundaries))
        object.__setattr__(self, 'inventory_refs', references(self.inventory_refs))
        object.__setattr__(self, 'expected_condition_ids', expected)
        object.__setattr__(self, 'conditions', conditions)
        object.__setattr__(self, 'lifecycle', lifecycle)

def validate_scope_binding(scope, *, project_id=None, target_id=None, release=None):
    from .pl1_scope import PipelineScopeInput
    if not isinstance(scope, PipelineScopeInput) or scope.basis is None:
        return
    context = scope.basis.context
    if project_id is not None:
        valid_key(project_id, 'execution project_id')
    if target_id is not None:
        valid_key(target_id, 'evaluation target_id')
    if project_id is not None and context.project_id != project_id:
        raise ValueError('Pipeline scope belongs to another execution project')
    if target_id is not None and context.system_id != target_id:
        raise ValueError('Pipeline scope belongs to another evaluation target')
    if release is not None:
        normalized = _release_values(release)
        if dict(context.source_release) != normalized:
            raise ValueError('Pipeline scope release differs from the selected source')

def assess_basis(scope):
    from .pl1_scope import PipelineScopeInput, PipelineScopeReview, review_pipeline_scope
    from .ip34_design_evidence import Finding
    basis = scope.basis
    system = 'system:' + basis.context.system_id
    targets = (system, *('condition:' + key for key in basis.expected_condition_ids))
    checks = []
    reviews = {}

    def check(target, key, met, detail):
        checks.append(CheckResult(target, key, 'met' if met else 'needs_evidence', '' if met else detail))
    check(system, 'condition_inventory_declared', bool(basis.expected_condition_ids), 'Expected operating/condition inventory is empty')
    check(system, 'assessment_period_declared', basis.context.assessed_from is not None and basis.context.assessed_through is not None, 'System assessment period is not fully declared')
    check(system, 'condition_inventory_complete', basis.condition_inventory_complete is True and bool(basis.inventory_refs), 'Complete condition coverage lacks a declaration/reference')
    for role, flag in zip(BOUNDARIES, (scope.hydrogen_transmission_distribution_or_service_line, scope.production_facility_to_final_use_service, scope.bpvc_pressure_vessel_design_or_manufacture)):
        check(system, role + '_reference', flag is not None and bool(basis.boundary_refs.get(role)), f'{role} lacks a boundary declaration/reference')
    byid = {row.condition_id: row for row in basis.conditions}
    for key in basis.expected_condition_ids:
        target = 'condition:' + key
        condition = byid.get(key)
        check(target, 'condition_record_present', condition is not None, 'Expected condition record is missing')
        if condition is None:
            continue
        check(target, 'condition_reference_declared', bool(condition.record_refs), 'Condition extrema lack record references')
        time_complete = condition.covered_from is not None and condition.covered_through is not None and (basis.context.assessed_from is not None) and (basis.context.assessed_through is not None) and (condition.covered_from <= basis.context.assessed_from) and (condition.covered_through >= basis.context.assessed_through)
        check(target, 'condition_covers_assessment_period', time_complete, 'Condition record does not cover the complete declared assessment period')
        check(target, 'condition_extrema_complete', all((getattr(condition, name) is not None for name in NUMBERS)), 'Condition temperature/pressure/composition extrema are incomplete')
        moisture_ok = condition.moisture_basis is not None and condition.moisture_basis.accepted_for_pl13 is True
        check(target, 'moisture_basis_declared_for_pl13', moisture_ok, 'ppm concentration/sampling basis lacks an explicit acceptance declaration/reference')
        values = {name: getattr(condition, name) for name in NUMBERS}
        if not moisture_ok:
            values['maximum_moisture_ppm'] = None
        local = review_pipeline_scope(PipelineScopeInput(scope.hydrogen_transmission_distribution_or_service_line, scope.production_facility_to_final_use_service, scope.bpvc_pressure_vessel_design_or_manufacture, **values))
        reviews[key] = dict(review=local, inputs=condition, moisture_basis_used=moisture_ok, dewpoint_conversion_performed=False, printed_dewpoint_reference={'pressure_atm': Fraction(_piping_reference_rc3('rc3:b3112.pipeline_scope_basis:197:100')), 'temperature_f': Fraction(-_piping_reference_rc3('rc3:b3112.pipeline_scope_basis:197:129'))}, record_authenticity='not_authenticated')
    coverage = Evaluation('PL-1 declared system and condition coverage', targets, tuple(checks))
    life = {row.activity: row for row in basis.lifecycle}
    life_checks = []
    for activity in ACTIVITIES:
        record = life.get(activity)
        status = 'needs_evidence'
        detail = 'PL-1.2 activity lacks a linked declaration/reference'
        if record is not None and record.record_refs:
            if record.not_applicable_reason is not None:
                status = 'not_applicable'
                detail = record.not_applicable_reason
            elif record.declared_covered is not None:
                status = 'met' if record.declared_covered else 'not_met'
                detail = 'Linked coverage declaration; technical compliance not evaluated'
        life_checks.append(CheckResult(activity, 'activity_record_linked', status, detail, {'record': record} if record else {}))
    lifecycle = Evaluation('PL-1.2 lifecycle documentation only', ACTIVITIES, tuple(life_checks))
    findings = []
    for index in range(7):
        local = [item['review'].findings[index] for item in reviews.values()]
        if local:
            states = [item.status for item in local]
            status = 'not_met' if 'not_met' in states else 'needs_evidence' if 'needs_evidence' in states else 'met'
            if len(reviews) < len(basis.expected_condition_ids) and status == 'met':
                status = 'needs_evidence'
            findings.append(Finding(local[0].field, local[0].clause, status, 137))
    boundary = review_pipeline_scope(PipelineScopeInput(scope.hydrogen_transmission_distribution_or_service_line, scope.production_facility_to_final_use_service, scope.bpvc_pressure_vessel_design_or_manufacture))
    if not findings:
        findings = list(boundary.findings)
    if any((item.status == 'not_met' for item in boundary.findings[:3])) or any((item.status == 'not_met' for item in findings)):
        applicable = False
    elif findings and all((item.status == 'met' for item in findings)) and (coverage.status == 'met'):
        applicable = True
    else:
        applicable = None
    return PipelineScopeReview(applicable, tuple(findings), basis, SourceSnapshot(reviews), coverage, lifecycle, 'declared_system_conditions', False, 'not_evaluated')
