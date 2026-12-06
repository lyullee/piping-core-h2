"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .enum_contracts import coerce_enum
from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import date
from enum import Enum
from .provenance import SourceSnapshot, ProvenanceIdentity, provenance_sha256
from .report_store import valid_key, validate_release, SUPPORTED_EXECUTION_EDITIONS
from .source_binding import SourceRef

class CharpyEvidenceRole(str, Enum):
    TEST_RESULTS = 'test_results'
    PROCEDURE = 'procedure'
    QUALIFICATION = 'qualification'
    OWNER = 'owner'
    MATERIAL_IDENTITY = 'material_identity'

def release_values(value):
    if not isinstance(value, Mapping) or any((type(key) is not str for key in value)):
        raise ValueError('Charpy release requires native identity keys')
    if any((item is not None and type(item) is not str for item in value.values())):
        raise ValueError('Charpy release requires native identity values')
    value = validate_release(value)
    return {key: value.get(key) for key in ('edition', 'document_sha256', 'catalog_sha256', 'staging_sha256')}

def digest_value(value, name):
    if type(value) is not str or len(value) != 64 or any((c not in '0123456789abcdef' for c in value)):
        raise ValueError(f'{name} requires SHA-256')

def source_release_values(value, *, allow_unpinned=False):
    """Raw source inspection may retain an explicitly missing catalog digest."""
    if not allow_unpinned or not isinstance(value, Mapping) or value.get('catalog_sha256') is not None:
        return release_values(value)
    keys = ('edition', 'document_sha256', 'catalog_sha256', 'staging_sha256')
    if any((type(k) is not str for k in value)) or set(value) - set(keys) or (not set(keys[:3]) <= set(value)):
        raise ValueError('Invalid Charpy observed source identity fields')
    if type(value['edition']) is not str or value['edition'] not in SUPPORTED_EXECUTION_EDITIONS:
        raise ValueError('Unsupported Charpy observed source edition')
    digest_value(value['document_sha256'], 'Charpy observed source document')
    if value.get('staging_sha256') is not None:
        digest_value(value['staging_sha256'], 'Charpy observed source staging')
    return {key: value.get(key) for key in keys}

def _native_text(value, name):
    if type(value) is not str:
        raise ValueError(f'{name} requires a native string')
    valid_key(value, name)

def _inventory(value, name):
    if isinstance(value, (Mapping, str, bytes, bytearray, memoryview)):
        raise ValueError(f'{name} requires a sequence of native records')
    try:
        return tuple(value)
    except TypeError as error:
        raise ValueError(f'{name} requires a sequence of native records') from error

def _review_shape(kind, review):
    from . import gr213_impact as rules
    from .ip34_design_evidence import Finding
    native = {'temperature': rules.TemperatureReview, 'energy': rules.EnergyReview, 'material_tests': rules.MaterialTestReview, 'weld_energy_basis': rules.WeldImpactBasis, 'production_weld_exemption': Finding}
    if kind in native:
        valid = type(review) is native[kind]
    elif kind in ('procedure', 'weld_test_pieces'):
        valid = type(review) in (tuple, list) and bool(review) and all((type(item) is Finding for item in review))
    elif kind in ('small_specimen_exemption', 'low_stress_impact_exemption', 'bolting_impact_basis'):
        valid = isinstance(review, Mapping) and bool(review) and all((type(key) is str for key in review))
    else:
        statuses = _piping_reference('b3112.charpy_evidence:76:17')
        valid = type(review) is str and review in statuses.get(kind, ())
    if not valid:
        raise ValueError('Charpy review shape differs from its declared native operation')

def owned_inputs(value):
    if not isinstance(value, Mapping):
        raise ValueError('Charpy inputs require a mapping')
    result = dict(value)
    for name in _piping_reference('b3112.charpy_evidence:87:16'):
        if name in result and result[name] is not None and (not isinstance(result[name], (str, bytes))):
            result[name] = tuple(result[name])
    return SourceSnapshot(result)

@dataclass(frozen=True)
class CharpyContext(ProvenanceIdentity):
    project_id: str
    target_id: str
    program_id: str
    revision: str
    source_release: Mapping
    assessed_on: date

    def __post_init__(self):
        for name in ('project_id', 'target_id', 'program_id', 'revision'):
            _native_text(getattr(self, name), name)
        if type(self.assessed_on) is not date:
            raise ValueError('Charpy assessed_on requires native date')
        object.__setattr__(self, 'source_release', SourceSnapshot(release_values(self.source_release)))

@dataclass(frozen=True)
class CharpyEvidenceRecord(ProvenanceIdentity):
    record_id: str
    context: CharpyContext
    roles: tuple[CharpyEvidenceRole, ...]
    uri: str
    sha256: str
    input_sha256: str
    issued_on: date | None = None
    issuer_id: str | None = None
    metadata: Mapping = field(default_factory=dict)

    def __post_init__(self):
        for name in ('record_id', 'uri'):
            _native_text(getattr(self, name), name)
        digest_value(self.sha256, 'Record bytes declaration')
        digest_value(self.input_sha256, 'Bound input')
        if not isinstance(self.context, CharpyContext):
            raise ValueError('Evidence requires CharpyContext')
        if not isinstance(self.roles, (list, tuple)) or not self.roles:
            raise ValueError('Evidence requires an explicit nonempty role inventory')
        roles = tuple((coerce_enum(CharpyEvidenceRole, role, field='role') for role in self.roles))
        if len(set(roles)) != len(roles):
            raise ValueError('Duplicate Charpy evidence role')
        if self.issued_on is not None:
            if type(self.issued_on) is not date or self.issued_on > self.context.assessed_on:
                raise ValueError('Evidence date must not follow the assessment')
        if self.issuer_id is not None:
            _native_text(self.issuer_id, 'issuer_id')
        object.__setattr__(self, 'roles', roles)
        object.__setattr__(self, 'metadata', SourceSnapshot(self.metadata))

def input_digest(kind, inputs):
    return provenance_sha256({'kind': kind, 'inputs': owned_inputs(inputs)})

def validate_binding(context, records=(), *, source_release=None, project_id=None, target_id=None, kind=None, inputs=None):
    if context is not None:
        if not isinstance(context, CharpyContext):
            raise ValueError('charpy_context requires CharpyContext')
        if source_release is not None and dict(context.source_release) != dict(source_release):
            raise ValueError('Charpy context release differs')
        if project_id is not None and context.project_id != project_id:
            raise ValueError('Charpy context project differs')
        if target_id is not None and context.target_id != target_id:
            raise ValueError('Charpy context target differs')
    if not isinstance(records, (list, tuple)):
        raise ValueError('evidence_records requires an explicit inventory')
    seen = set()
    for record in records:
        if not isinstance(record, CharpyEvidenceRecord) or context is None or (not record.context.same_provenance(context)):
            raise ValueError('Charpy evidence context differs or is missing')
        if record.record_id in seen:
            raise ValueError('Duplicate Charpy evidence record')
        seen.add(record.record_id)
        if kind is not None and record.input_sha256 != input_digest(kind, inputs):
            raise ValueError('Charpy evidence is bound to different inputs or kind')

def request_binding(wrapper, inputs, *, project_id=None, target_id=None, source_release=None, resolved=False):
    if wrapper != 'review_gr_charpy':
        return
    from .api import ResultRef
    context = inputs.get('charpy_context')
    records = inputs.get('evidence_records', ())
    if not resolved:
        if isinstance(context, ResultRef):
            return
        if isinstance(records, ResultRef) or (isinstance(records, (tuple, list)) and any((isinstance(row, ResultRef) for row in records))):
            return
    validate_binding(context, records, source_release=source_release, project_id=project_id, target_id=target_id)

@dataclass(frozen=True)
class CharpyAssessment(ProvenanceIdentity):
    kind: str
    context: CharpyContext | None
    inputs: Mapping
    review: object
    records: tuple[CharpyEvidenceRecord, ...]
    source_refs: tuple[SourceRef, ...]
    table_selection: Mapping
    record_authority: str = 'not_authenticated'
    full_impact_program_compliance: str = 'not_evaluated'
    engineering_approval: str = 'not_evaluated'

    def __post_init__(self):
        from .charpy_profile import BODY_LINK_SHA256
        if type(self.kind) is not str or self.kind not in BODY_LINK_SHA256:
            raise ValueError('Unknown Charpy assessment kind')
        values = owned_inputs(self.inputs)
        records = _inventory(self.records, 'records')
        refs = _inventory(self.source_refs, 'source_refs')
        validate_binding(self.context, records, kind=self.kind, inputs=values)
        if not refs or any((not isinstance(ref, SourceRef) for ref in refs)):
            raise ValueError('Charpy assessment requires positioned source references')
        releases = tuple((source_release_values(ref.release, allow_unpinned=self.context is None) for ref in refs))
        if any((release != releases[0] for release in releases[1:])):
            raise ValueError('Charpy source references mix release identities')
        if len({provenance_sha256(ref) for ref in refs}) != len(refs):
            raise ValueError(_piping_reference_rc3('rc3:b3112.charpy_evidence:183:85'))
        if self.context is not None and any((dict(ref.release) != dict(self.context.source_release) for ref in refs)):
            raise ValueError('Charpy source and evidence releases differ')
        _review_shape(self.kind, self.review)
        selection = self.table_selection
        if not isinstance(selection, Mapping) or type(selection.get('include_table_data')) is not bool or (not isinstance(selection.get('selected_table_labels'), tuple)) or (not isinstance(selection.get('required_source_table_labels'), tuple)):
            raise ValueError('Charpy assessment requires explicit typed table selection')
        from .charpy_sources import REQUIRED_TABLES
        for name in ('selected_table_labels', 'required_source_table_labels'):
            labels = selection[name]
            for label in labels:
                _native_text(label, name)
            if len(set(labels)) != len(labels):
                raise ValueError(_piping_reference_rc3('rc3:b3112.charpy_evidence:194:62'))
        if selection['required_source_table_labels'] != REQUIRED_TABLES[self.kind]:
            raise ValueError('Charpy required table inventory differs from its operation')
        expected_status = 'selected' if selection['selected_table_labels'] else 'no_optional_table_for_this_route'
        if type(selection.get('selection_status')) is not str or selection.get('selection_status') != expected_status:
            raise ValueError('Charpy table selection status differs from its inventory')
        interpretation = selection.get('interpretation')
        if type(interpretation) is not str or interpretation != 'presentation_selection_does_not_disable_required_sources':
            raise ValueError('Charpy table presentation must retain required source acquisition')
        if any((type(getattr(self, name)) is not str for name in ('record_authority', 'full_impact_program_compliance', 'engineering_approval'))):
            raise ValueError('Charpy authority states require native declarations')
        if self.record_authority != 'not_authenticated' or self.full_impact_program_compliance != 'not_evaluated' or self.engineering_approval != 'not_evaluated':
            raise ValueError('Charpy declarations cannot establish engineering approval')
        object.__setattr__(self, 'inputs', values)
        object.__setattr__(self, 'review', SourceSnapshot(self.review) if isinstance(self.review, Mapping) else deepcopy(self.review))
        object.__setattr__(self, 'records', records)
        object.__setattr__(self, 'source_refs', refs)
        object.__setattr__(self, 'table_selection', SourceSnapshot(selection))

    def __getattribute__(self, name):
        value = object.__getattribute__(self, name)
        return deepcopy(value) if name == 'review' else value

    @property
    def input_sha256(self):
        return input_digest(self.kind, self.inputs)

    @property
    def supplied_roles(self):
        return tuple((role for role in CharpyEvidenceRole if any((role in record.roles for record in self.records))))

    @property
    def missing_roles(self):
        return tuple((role for role in CharpyEvidenceRole if role not in self.supplied_roles))

    @property
    def pending(self):
        result = ['actual_test_record_authority_not_authenticated', 'all_atomic_impact_requirements_not_evaluated', 'external_specifications_and_owner_acceptance_not_authenticated']
        if any((ref.release.get('catalog_sha256') is None for ref in self.source_refs)):
            result.append('charpy_source_catalog_not_pinned')
        if self.kind == 'procedure' and 'api5l_annex_g' in self.inputs:
            from .gr213_pipeline_alternative import review_permission
            alternative = review_permission(self.inputs['api5l_annex_g'])
            if alternative['status'] != 'not_selected':
                result.append('api5l_annex_g:' + alternative['status'])
        if self.context is None:
            result.append('charpy_project_context_missing')
        result.extend(('evidence_role_not_supplied:' + role.value for role in self.missing_roles))
        return tuple(result)

    def coverage(self):
        return dict(input_sha256=self.input_sha256, supplied_roles=tuple((role.value for role in self.supplied_roles)), missing_roles=tuple((role.value for role in self.missing_roles)), pending=self.pending, coverage_scope='declared_evidence_roles_not_atomic_code_requirements', record_authority=self.record_authority, full_impact_program_compliance=self.full_impact_program_compliance, engineering_approval=self.engineering_approval)

def make_assessment(kind, context, inputs, records, result):
    return CharpyAssessment(kind, context, inputs, result['review'], tuple(records), tuple(result['source_refs']), result['table_selection'])

def validate_stored_case(case, release, project_id):
    from .gr213_pipeline_alternative import validate_stored_case as validate_pipeline_alternative
    validate_pipeline_alternative(case)
    from .gr213_impact import validate_charpy_temperature_stored_result
    validate_charpy_temperature_stored_result(case)
    from .gr213_impact import validate_charpy_energy_stored_result
    validate_charpy_energy_stored_result(case)
    from .gr213_impact import validate_charpy_lateral_stored_result
    validate_charpy_lateral_stored_result(case)
    from .gr213_impact import validate_weld_impact_basis_stored_result
    validate_weld_impact_basis_stored_result(case)
    from .gr213_impact import validate_material_impact_tests_stored_result
    validate_material_impact_tests_stored_result(case)
    from .gr213_impact import validate_weld_impact_pieces_stored_result
    validate_weld_impact_pieces_stored_result(case)
    from .gr213_impact import validate_bolting_impact_basis_stored_result
    validate_bolting_impact_basis_stored_result(case)
    from .gr213_impact import validate_charpy_procedure_stored_result
    validate_charpy_procedure_stored_result(case)
    from .gr213_impact import validate_low_stress_impact_stored_result
    validate_low_stress_impact_stored_result(case, release, project_id)
    from .gr213_impact import validate_small_specimen_stored_result
    validate_small_specimen_stored_result(case)
    from .gr213_impact import validate_erratic_impact_stored_result
    validate_erratic_impact_stored_result(case)
    from .gr213_impact import validate_production_weld_impact_stored_result
    validate_production_weld_impact_stored_result(case)
    result = case.get('result')
    if not isinstance(result, Mapping) or not isinstance(result.get('charpy_assessment'), CharpyAssessment):
        return
    if case.get('wrapper') != 'review_gr_charpy' or len(case.get('args', ())) != 1:
        raise ValueError('Charpy assessment requires its exact wrapper invocation')
    values = dict(case['inputs'])
    context = values.pop('charpy_context', None)
    records = values.pop('evidence_records', ())
    selected = values.pop('include_table_data', False)
    kind = case['args'][0]
    validate_binding(context, records, source_release=release, project_id=project_id, kind=kind, inputs=values)
    rebuilt = make_assessment(kind, context, owned_inputs(values), records, result)
    if rebuilt.provenance_sha256 != result['charpy_assessment'].provenance_sha256:
        raise ValueError('Stored Charpy inputs, context, records or assessment differ')
    if provenance_sha256(result['charpy_inputs']) != provenance_sha256(owned_inputs(values)) or provenance_sha256(result['charpy_context']) != provenance_sha256(context) or provenance_sha256(result['evidence_records']) != provenance_sha256(tuple(records)) or (provenance_sha256(result['evidence_coverage']) != provenance_sha256(rebuilt.coverage())):
        raise ValueError('Stored Charpy invocation or evidence coverage differs')
    if type(selected) is not bool or selected is not result['table_selection']['include_table_data']:
        raise ValueError('Stored Charpy table selection differs')
    from .charpy_sources import validate_result
    validate_result(kind, result, release)
