"""Examination evidence, sequencing, and sampling under Part GR."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from datetime import date
from fractions import Fraction
from math import ceil
from enum import Enum
from collections.abc import Mapping
from .ip34_design_evidence import Finding
from .record_retention import RetentionBasis, retention_basis

def _native_id(value, name):
    if type(value) is not str or not value.strip():
        raise ValueError(name + ' requires native nonempty text')

def _inventory_ids(values, name):
    if isinstance(values, (str, bytes)):
        raise ValueError(name + ' requires an item inventory, not text')
    try:
        result = tuple(values)
    except TypeError as error:
        raise ValueError(name + ' requires an item inventory') from error
    if not result:
        raise ValueError(name + ' requires a nonempty inventory')
    for value in result:
        _native_id(value, name)
    return result

def _identity_mapping(values, name):
    if not isinstance(values, Mapping):
        raise ValueError(name + ' requires a mapping')
    for key in values:
        _native_id(key, name + ' key')

@owned_record
@dataclass(frozen=True)
class LotExaminationReview:
    lot_size: int
    minimum_complete_items: int
    confirmed_complete_items: int
    findings: tuple[Finding, ...]

def review_lot_examination(*, item_ids, completion_by_item, extent, percentage=None, examination_method, lot_agreed_before_work=None, all_radiographically_disclosable_defects_must_be_eliminated=None) -> LotExaminationReview:
    """Review one designated lot, one item kind, and one examination method under GR-4.13."""
    if type(extent) is not str or extent not in ('100_percent', 'random'):
        raise ValueError('extent must be 100_percent or random')
    if type(examination_method) is not str or not examination_method.strip():
        raise ValueError('examination_method must be a nonempty string')
    if extent == '100_percent':
        if percentage is not None:
            raise ValueError('Provide a percentage only for random examination')
        rate = Fraction(_piping_reference_rc3('rc3:b3112.gr43_examination:56:24'))
    else:
        try:
            if percentage is None or type(percentage) is bool or isinstance(percentage, Enum):
                raise ValueError
            rate = Fraction(str(percentage))
        except (ValueError, ZeroDivisionError) as exc:
            raise ValueError('Provide a valid random examination percentage') from exc
        if not 0 < rate < 100:
            raise ValueError('Random examination percentage must be between 0 and 100, exclusive')
    ids = _inventory_ids(item_ids, 'item_ids')
    _identity_mapping(completion_by_item, 'completion_by_item')
    if len(set(ids)) != len(ids) or completion_by_item.keys() - set(ids):
        raise ValueError('IDs must be distinct and completion evidence must belong to the lot')
    for value in (*completion_by_item.values(), lot_agreed_before_work, all_radiographically_disclosable_defects_must_be_eliminated):
        if value is not None and type(value) is not bool:
            raise ValueError('Evidence must be bool or None')
    minimum = ceil(len(ids) * rate / 100)
    completed = sum((value is True for value in completion_by_item.values()))
    incomplete = sum((value is False for value in completion_by_item.values()))
    coverage = 'needs_evidence'
    if completed >= minimum:
        coverage = 'met'
    elif len(ids) - incomplete < minimum:
        coverage = 'not_met'
    rt_required = all_radiographically_disclosable_defects_must_be_eliminated
    rt_status = 'needs_evidence'
    if rt_required is False:
        rt_status = 'not_applicable'
    elif rt_required is True:
        full_rt = extent == '100_percent' and examination_method.strip().upper() == 'RT'
        rt_status = 'met' if full_rt else 'not_met'
    findings = (Finding('minimum_complete_items_met', 'GR-4.13', coverage, _piping_reference_rc3('rc3:b3112.gr43_examination:91:67') if extent == '100_percent' else _piping_reference_rc3('rc3:b3112.gr43_examination:91:102')), Finding('lot_agreed_before_work', 'GR-4.13', {True: 'met', False: 'recommended_action', None: 'needs_evidence'}[lot_agreed_before_work], _piping_reference_rc3('rc3:b3112.gr43_examination:93:108')), Finding('100_percent_rt_specified_when_required', 'GR-4.13', rt_status, _piping_reference_rc3('rc3:b3112.gr43_examination:94:80')))
    return LotExaminationReview(len(ids), minimum, completed, findings)
SYSTEM_TEST_REFERENCES = {'IP': 'IP-10.5', 'PL': 'PL-3.10'}

def _testing_and_records_findings(checks):
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    findings = []
    for field, clause, value in checks:
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field}: evidence must be bool or None')
        findings.append(Finding(field, clause, statuses[value], 69))
    return tuple(findings)

def review_system_testing(*, construction_completed_before_testing=None, applicable_examinations_completed_before_testing=None, applicable_repairs_completed_before_testing=None, tested_before_initial_operation=None, tightness_verified=None, applicable_part_method_met=None, applicable_part_extent_met=None, quality_system_program_followed=None, documented_procedures_followed=None, construction_qc_examiner_verified_all_tests=None, construction_qc_examiner_maintains_all_test_records=None, owner_inspector_verified_code_compliance=None, owner_inspector_verified_design_compliance=None) -> tuple[Finding, ...]:
    """Review system test evidence under GR-4.11."""
    return _testing_and_records_findings((('construction_completed_before_testing', 'GR-4.11', construction_completed_before_testing), ('applicable_examinations_completed_before_testing', 'GR-4.11', applicable_examinations_completed_before_testing), ('applicable_repairs_completed_before_testing', 'GR-4.11', applicable_repairs_completed_before_testing), ('tested_before_initial_operation', 'GR-4.11', tested_before_initial_operation), ('tightness_verified', 'GR-4.11', tightness_verified), ('applicable_part_method_met', 'GR-4.11', applicable_part_method_met), ('applicable_part_extent_met', 'GR-4.11', applicable_part_extent_met), ('quality_system_program_followed', 'GR-4.11(a)', quality_system_program_followed), ('documented_procedures_followed', 'GR-4.11(a)', documented_procedures_followed), ('construction_qc_examiner_verified_all_tests', 'GR-4.11(b)', construction_qc_examiner_verified_all_tests), ('construction_qc_examiner_maintains_all_test_records', 'GR-4.11(b)', construction_qc_examiner_maintains_all_test_records), ('owner_inspector_verified_code_compliance', 'GR-4.11(c)', owner_inspector_verified_code_compliance), ('owner_inspector_verified_design_compliance', 'GR-4.11(c)', owner_inspector_verified_design_compliance)))

@owned_record
@dataclass(frozen=True)
class ExaminationRecordReview:
    minimum_retention_date: date | None
    findings: tuple[Finding, ...]
    retention_basis: RetentionBasis | None = None

def review_examination_records(*, responsible_parties_prepared_records=None, quality_system_records_prepared=None, code_records_prepared=None, engineering_design_records_prepared=None, applicable_section_v_nde_records_prepared=None, generated_on=None, retained_through=None, engineering_design_overrides_retention=None, design_retention_date=None, design_retention_basis=None, record_id=None, assessed_on=None) -> ExaminationRecordReview:
    """Review one record or one cohort with a common generation date under GR-4.12."""
    if engineering_design_overrides_retention is not None and type(engineering_design_overrides_retention) is not bool:
        raise ValueError('engineering_design_overrides_retention must be bool or None')
    for field, value in (('generated_on', generated_on), ('retained_through', retained_through), ('design_retention_date', design_retention_date)):
        if value is not None and type(value) is not date:
            raise ValueError(f'{field} must be a date or None')
        if generated_on is not None and value is not None and (value < generated_on):
            raise ValueError(f'{field} cannot precede record generation')
    if design_retention_date is not None and engineering_design_overrides_retention is not True:
        raise ValueError('A design retention date requires an engineering design override')
    basis = retention_basis(generated_on=generated_on, design_override=engineering_design_overrides_retention, design_date=design_retention_date, design_basis=design_retention_basis, record_id=record_id, assessed_on=assessed_on)
    if assessed_on is not None:
        if generated_on is not None and generated_on > assessed_on:
            raise ValueError('Record generation is future')
        if retained_through is not None and retained_through > assessed_on:
            raise ValueError('Future plans are not observed retention evidence')
    deadline = basis.selected_retention_date
    retained = None if None in (deadline, retained_through) else retained_through >= deadline
    if generated_on is None:
        retained = None
    if basis.selection == 'design_override' and basis.authorization_status != 'declared_accepted':
        retained = False if basis.authorization_status == 'declared_rejected' else None
    findings = _testing_and_records_findings((('responsible_parties_prepared_records', 'GR-4.12(a)', responsible_parties_prepared_records), ('quality_system_records_prepared', 'GR-4.12(a)', quality_system_records_prepared), ('code_records_prepared', 'GR-4.12(a)', code_records_prepared), ('engineering_design_records_prepared', 'GR-4.12(a)', engineering_design_records_prepared), ('applicable_section_v_nde_records_prepared', 'GR-4.12(a)', applicable_section_v_nde_records_prepared), ('minimum_retention_period_met', 'GR-4.12(b)', retained)))
    if engineering_design_overrides_retention is True:
        authorization = {'declared_accepted': True, 'declared_rejected': False}.get(basis.authorization_status)
        findings += _testing_and_records_findings((('design_retention_basis_accepted', 'GR-4.12(b)', authorization),))
    return ExaminationRecordReview(deadline, findings, basis)

@owned_record
@dataclass(frozen=True)
class RepairSamplingFollowup:
    next_action: str
    remaining_examination: str
    clause: str = 'GR-4.10(f)'

def repair_sampling_followup(*, repair_reexaminations, remaining_examination) -> RepairSamplingFollowup:
    """Follow one item with a recurring repair defect. True denotes a defect."""
    if type(remaining_examination) is not str or remaining_examination not in ('spot', 'random'):
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr43_examination:200:25'))
    results = tuple(repair_reexaminations)
    if any((type(result) is not bool for result in results)):
        raise ValueError('Each completed reexamination result must be boolean')
    if not results or not results[0] or False in results[:-1]:
        raise ValueError('Provide a recurring defect followed by any further reexaminations through acceptance')
    action = 'repair_or_replace_and_reexamine' if results[-1] else 'resume_examination_of_remaining_joints'
    return RepairSamplingFollowup(action, remaining_examination)

@owned_record
@dataclass(frozen=True)
class ProgressiveSampling:
    status: str
    additional_samples_required: int
    clause: str
    defective_samples_to_correct: int

@owned_record
@dataclass(frozen=True)
class ExaminationSample:
    item_id: str
    item_kind: str
    examination_method: str
    worker_id: str | None = None

def review_first_round_samples(original: ExaminationSample, samples: tuple[ExaminationSample, ...], *, worker_match_required: bool) -> tuple[Finding, ...]:
    """Review eligibility of additional samples selected under GR-4.10(a)."""
    if type(worker_match_required) is not bool:
        raise ValueError('worker_match_required must be bool')
    samples = tuple(samples)
    if len(samples) > 2:
        raise ValueError('Provide at most two first-round samples')
    items = (original, *samples)
    for item in items:
        if not isinstance(item, ExaminationSample):
            raise ValueError('Sample eligibility requires ExaminationSample records')
        for name in ('item_id', 'item_kind', 'examination_method', 'worker_id'):
            value = getattr(item, name)
            if name == 'worker_id' and value is None:
                continue
            if type(value) is not str or not value.strip():
                raise ValueError(f'{name} must be a nonempty string')
    if len({item.item_id for item in items}) != len(items):
        raise ValueError('Additional samples must be distinct from each other and from the original item')
    clause = 'GR-4.10(a)'
    findings = [Finding('two_additional_samples_selected', clause, 'met' if len(samples) == _piping_reference_rc3('rc3:b3112.gr43_examination:250:49') else 'needs_evidence', _piping_reference_rc3('rc3:b3112.gr43_examination:250:74'))]
    for item in samples:
        checks = {'same_item_kind': item.item_kind == original.item_kind, 'same_examination_method': item.examination_method == original.examination_method}
        if worker_match_required:
            checks['same_worker'] = None if None in (item.worker_id, original.worker_id) else item.worker_id == original.worker_id
        for name, value in checks.items():
            status = {True: 'met', False: 'not_met', None: 'needs_evidence'}[value]
            findings.append(Finding(f'{item.item_id}.{name}', clause, status, 69))
    return tuple(findings)

def review_second_round_samples(original: ExaminationSample, first_round_samples: tuple[ExaminationSample, ...], defective_first_round_ids: tuple[str, ...], samples_by_defect: dict[str, tuple[ExaminationSample, ...]]) -> tuple[Finding, ...]:
    """Review two distinct same-kind samples and the declared method continuity."""
    first = tuple(first_round_samples)
    defective_first_round_ids = _inventory_ids(defective_first_round_ids, 'defective_first_round_ids')
    _identity_mapping(samples_by_defect, 'samples_by_defect')
    if len(first) != 2:
        raise ValueError('Provide the two completed first-round samples')
    review_first_round_samples(original, first, worker_match_required=False)
    by_id = {sample.item_id: sample for sample in first}
    defects = set(defective_first_round_ids)
    if not defects or len(defects) != len(defective_first_round_ids) or (not defects <= by_id.keys()):
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr43_examination:280:25'))
    if samples_by_defect.keys() - defects:
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr43_examination:282:25'))
    used = {original.item_id, *by_id}
    findings = []
    for defect_id in defective_first_round_ids:
        samples = tuple(samples_by_defect.get(defect_id, ()))
        eligibility = review_first_round_samples(by_id[defect_id], samples, worker_match_required=False)
        if any((sample.item_id in used for sample in samples)):
            raise ValueError(_piping_reference_rc3('rc3:b3112.gr43_examination:289:29'))
        used.update((sample.item_id for sample in samples))
        findings.append(Finding(f"{defect_id}{_piping_reference_rc3('rc3:b3112.gr43_examination:291:45:f1')}", 'GR-4.10(c)', eligibility[0].status, 69))
        findings.extend((Finding(f'{defect_id}.{finding.field}', 'GR-4.10(c)', finding.status, 69) for finding in eligibility[1:] if finding.field.endswith(('.same_item_kind', '.same_examination_method'))))
    return tuple(findings)

def progressive_sampling(*, first_round=(), second_round=()) -> ProgressiveSampling:
    """See the public API and extraction documentation."""
    first, second = (tuple(first_round), tuple(second_round))
    if any((type(result) is not bool for result in (*first, *second))):
        raise ValueError('Each completed sample result must be boolean')
    if len(first) > 2:
        raise ValueError('First round takes exactly two samples')
    first_defects = sum(first)
    if len(first) < 2:
        if second:
            raise ValueError('Complete the first round before the second round')
        return ProgressiveSampling('sample_first_round', 2 - len(first), 'GR-4.10(a)', 1 + first_defects)
    required = 2 * first_defects
    if len(second) > required:
        raise ValueError('Second round takes two samples per first-round defect')
    if not required:
        return ProgressiveSampling('correct_and_reexamine_defects', 0, 'GR-4.10(b)', 1)
    if any(second):
        return ProgressiveSampling('disposition_all_represented_items', 0, 'GR-4.10(e)', 1 + first_defects + sum(second))
    if len(second) < required:
        return ProgressiveSampling('sample_second_round', required - len(second), 'GR-4.10(c)', 1 + first_defects)
    return ProgressiveSampling('correct_and_reexamine_defects', 0, 'GR-4.10(d)', 1 + first_defects)

def review_defective_work(*, defect_found=None, disposition=None, reexamined=None, same_methods=None, same_extent=None, same_acceptance_criteria=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    if disposition is not None and type(disposition) is not str:
        raise ValueError('disposition must be a string or None')
    if defect_found is not None and type(defect_found) is not bool:
        raise ValueError('defect_found must be bool or None')
    checks = (('repaired_or_replaced', None if disposition is None else disposition in ('repaired', 'replaced')), ('reexamined', reexamined), ('same_methods', same_methods), ('same_extent', same_extent), ('same_acceptance_criteria', same_acceptance_criteria))
    findings = []
    for name, evidence in checks:
        if evidence is not None and type(evidence) is not bool:
            raise ValueError(f'{name} must be bool or None')
        if defect_found is False:
            status = 'not_applicable'
        elif defect_found is None or evidence is None:
            status = 'needs_evidence'
        else:
            status = 'met' if evidence else 'not_met'
        findings.append(Finding(name, 'GR-4.9', status, 69))
    return tuple(findings)

@owned_record
@dataclass(frozen=True)
class RepresentedItemEvidence:
    fully_examined: bool | None = None
    defect_found: bool | None = None
    disposition: str | None = None
    reexamined: bool | None = None
    same_methods: bool | None = None
    same_extent: bool | None = None
    same_acceptance_criteria: bool | None = None
    reexamination_accepted: bool | None = None

def review_represented_items(*, first_round, second_round, represented_item_ids, treatment, evidence_by_item) -> tuple[Finding, ...]:
    """Review the disposition of the caller's complete represented population under GR-4.10(e)."""
    if progressive_sampling(first_round=first_round, second_round=second_round).clause != 'GR-4.10(e)':
        raise ValueError('GR-4.10(e) requires a second-round defect')
    if type(treatment) is not str or treatment not in ('repair_or_replace_all', 'fully_examine_all'):
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr43_examination:379:25'))
    ids = _inventory_ids(represented_item_ids, 'represented_item_ids')
    _identity_mapping(evidence_by_item, 'evidence_by_item')
    if len(set(ids)) != len(ids) or evidence_by_item.keys() - set(ids):
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr43_examination:383:25'))

    def status(value):
        if value is not None and type(value) is not bool:
            raise ValueError('Examination evidence must be bool or None')
        return {True: 'met', False: 'not_met', None: 'needs_evidence'}[value]
    clause = 'GR-4.10(e)(1)' if treatment == 'repair_or_replace_all' else 'GR-4.10(e)(2)'
    findings = []
    for item_id in ids:
        evidence = evidence_by_item.get(item_id, RepresentedItemEvidence())
        if not isinstance(evidence, RepresentedItemEvidence):
            raise ValueError('Each item must use RepresentedItemEvidence')
        for name in _piping_reference('b3112.gr43_examination:394:20'):
            status(getattr(evidence, name))
        repair_required = True
        if treatment == 'fully_examine_all':
            findings.append(Finding(f'{item_id}.fully_examined', clause, status(evidence.fully_examined), 69))
            findings.append(Finding(f'{item_id}.examination_result_recorded', clause, status(True if evidence.defect_found is not None else None), 69))
            repair_required = evidence.defect_found
        repair_findings = review_defective_work(defect_found=repair_required, disposition=evidence.disposition, reexamined=evidence.reexamined, same_methods=evidence.same_methods, same_extent=evidence.same_extent, same_acceptance_criteria=evidence.same_acceptance_criteria)
        findings.extend((Finding(f'{item_id}.{finding.field}', clause, finding.status, 69) for finding in repair_findings))
        acceptance = status(evidence.reexamination_accepted)
        if repair_required is False:
            acceptance = 'not_applicable'
        elif repair_required is None or (evidence.reexamined is not True and evidence.reexamination_accepted is not False):
            acceptance = 'needs_evidence'
        findings.append(Finding(f'{item_id}.reexamination_accepted', clause, acceptance, 69))
    return tuple(findings)

def review_examination_responsibility(*, performing_party=None, component_only_work=None, nde_performed=None, nde_meets_chapter_requirements=None):
    """Review the QC party and Chapter GR-4 applicability under GR-4.3."""
    if performing_party not in (None, 'manufacturer', 'fabricator', 'erector', 'other'):
        raise ValueError('Unknown QC examination party')
    for value in (component_only_work, nde_performed, nde_meets_chapter_requirements):
        if value is not None and type(value) is not bool:
            raise ValueError('Examination evidence must be bool or None')
    party_ok = {None: None, 'manufacturer': component_only_work, 'fabricator': True, 'erector': True, 'other': False}[performing_party]
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    nde_status = 'not_applicable' if nde_performed is False else statuses[nde_meets_chapter_requirements if nde_performed is True else None]
    return (Finding('qc_examination_performed_by_applicable_party', 'GR-4.3', statuses[party_ok], _piping_reference_rc3('rc3:b3112.gr43_examination:436:94')), Finding('nde_meets_chapter_requirements', 'GR-4.3', nde_status, _piping_reference_rc3('rc3:b3112.gr43_examination:437:72')))

def review_examination_scope(*, code_extent_met=None, design_requires_greater_extent=None, greater_design_extent_met=None, applicable_part_acceptance_criteria_met=None, engineering_design_acceptance_criteria_met=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    checks = (('code_extent_met', 'GR-4.5', code_extent_met), ('greater_design_extent_met', 'GR-4.5', greater_design_extent_met), ('applicable_part_acceptance_criteria_met', 'GR-4.6', applicable_part_acceptance_criteria_met), ('engineering_design_acceptance_criteria_met', 'GR-4.6', engineering_design_acceptance_criteria_met))
    if design_requires_greater_extent is not None and type(design_requires_greater_extent) is not bool:
        raise ValueError('design_requires_greater_extent must be bool or None')
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    findings = []
    for name, clause, value in checks:
        if value is not None and type(value) is not bool:
            raise ValueError(f'{name} must be bool or None')
        status = statuses[value]
        if name == 'greater_design_extent_met' and design_requires_greater_extent is not True:
            status = 'not_applicable' if design_requires_greater_extent is False else 'needs_evidence'
        findings.append(Finding(name, clause, status, 69))
    return tuple(findings)

def review_examiner_qualification(*, role, training_commensurate=None, experience_commensurate=None, quality_system_qualification_and_certification_met=None, performed_production_work=None, written_practice_followed=None, section_v_article_1_met=None, certification_route=None, route_requirements_met=None, central_route_allowed_by_written_practice=None, employer_certified_records=None, qualification_dates_and_results_recorded=None, records_maintained_and_available=None) -> tuple[Finding, ...]:
    """Review one QC examiner or NDE examiner under GR-4.4."""
    if role not in ('QC', 'NDE'):
        raise ValueError('role must be QC or NDE')
    paragraph = 'GR-4.4(a)' if role == 'QC' else 'GR-4.4(b)'
    if performed_production_work is not None and type(performed_production_work) is not bool:
        raise ValueError('performed_production_work must be bool or None')
    checks = [('training_commensurate', paragraph, training_commensurate), ('experience_commensurate', paragraph, experience_commensurate), ('quality_system_qualification_and_certification_met', paragraph, quality_system_qualification_and_certification_met), ('independent_of_production_work', paragraph, None if performed_production_work is None else not performed_production_work)]
    if role == 'NDE':
        routes = _piping_reference('b3112.gr43_examination:485:17')
        route_suffix = routes.get(certification_route)
        checks.extend((('written_practice_followed', paragraph, written_practice_followed), ('section_v_article_1_met', paragraph, section_v_article_1_met), ('permitted_certification_route', paragraph, None if certification_route is None else route_suffix is not None)))
        if route_suffix:
            checks.append(('route_requirements_met', paragraph + route_suffix, route_requirements_met))
        if certification_route == 'central_certification':
            checks.append(('central_route_allowed_by_written_practice', paragraph + '(3)', central_route_allowed_by_written_practice))
    checks.extend((('employer_certified_records', 'GR-4.4(c)', employer_certified_records), ('qualification_dates_and_results_recorded', 'GR-4.4(c)', qualification_dates_and_results_recorded), ('records_maintained_and_available', 'GR-4.4(c)', records_maintained_and_available)))
    findings = []
    for name, clause, value in checks:
        if value is not None and type(value) is not bool:
            raise ValueError(f'{name} must be bool or None')
        findings.append(Finding(name, clause, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], 68))
    return tuple(findings)

def review_additional_examination(*, purpose, method_listed_in_gr434=None, design_specifies_examination=None, design_specifies_acceptance_criteria=None, criteria_exceed_part_requirements=None, required_part_acceptance_criteria_used=None) -> tuple[Finding, ...]:
    """Review special methods, supplementary examinations, and doubtful indications."""
    if purpose not in ('required', 'supplementary', 'resolve_uncertainty'):
        raise ValueError('Unknown examination purpose')
    for name, value in locals().copy().items():
        if name != 'purpose' and value is not None and (type(value) is not bool):
            raise ValueError(f'{name} must be bool or None')
    checks = []
    if method_listed_in_gr434 is not True:
        checks.append(('design_specifies_special_method_acceptance', 'GR-4.3.5', _piping_reference_rc3('rc3:b3112.gr43_examination:526:81'), design_specifies_acceptance_criteria if method_listed_in_gr434 is False else None))
    if purpose == 'supplementary':
        checks.extend((('supplementary_method_listed_in_gr434', 'GR-4.7', _piping_reference_rc3('rc3:b3112.gr43_examination:530:63'), method_listed_in_gr434), ('design_specifies_supplementary_examination', 'GR-4.7', _piping_reference_rc3('rc3:b3112.gr43_examination:531:69'), design_specifies_examination)))
        if criteria_exceed_part_requirements is not False:
            checks.append(('design_specifies_enhanced_acceptance_criteria', 'GR-4.7', _piping_reference_rc3('rc3:b3112.gr43_examination:534:86'), design_specifies_acceptance_criteria if criteria_exceed_part_requirements else None))
    if purpose == 'resolve_uncertainty':
        checks.append(('required_part_acceptance_criteria_used', 'GR-4.8', _piping_reference_rc3('rc3:b3112.gr43_examination:537:75'), required_part_acceptance_criteria_used))
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    return tuple((Finding(name, clause, statuses[value], page) for name, clause, page, value in checks))

def review_nde_method(selection, *, section_v_article_followed=None, part_gr_requirements_met=None, specific_part_requirements_met=None, castings_clause_requirements_met=None, in_process_visual_records=None, final_visual_records=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    route = selection['route_evidence']
    status = selection['status']
    if status == 'no_subject_route_in_paragraph':
        return (Finding('method_subject_route', route['clause_id'], 'needs_evidence', route['pdf_page']),)
    if status == 'casting_reference':
        target = selection['selected_reference']
        checks = [('castings_clause_requirements_met', target['clause_id'], castings_clause_requirements_met, target['heading_source']['pdf_page'])]
    elif status == 'article_reference':
        clause, page = (route['clause_id'], route['pdf_page'])
        checks = [('section_v_article_followed', clause, section_v_article_followed, page)]
        if route['article_role'] == 'requirements':
            checks.extend((('part_gr_requirements_met', clause, part_gr_requirements_met, page), ('specific_part_requirements_met', clause, specific_part_requirements_met, page)))
        if route['individual_visual_records_required']:
            checks.extend((('in_process_visual_records', clause, in_process_visual_records, page), ('final_visual_records', clause, final_visual_records, page)))
    else:
        raise ValueError(f'Unknown GR-4.3.4 route status: {status!r}')
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    findings = []
    for name, clause, value, page in checks:
        if value is not None and type(value) is not bool:
            raise ValueError(f'{name}: evidence must be bool or None')
        findings.append(Finding(name, clause, statuses[value], page))
    return tuple(findings)

def review_examination_quality_control(*, quality_control_examinations_performed=None, section_v_article_14_met=None, applicable_nde_methods_met=None, astm_e1212_met=None, code_nde_system_requirements_met=None, nde_procedures_qualified=None, nde_personnel_qualified_and_certified=None, materials_components_and_workmanship_conform=None, required_examinations_and_tests_performed=None, suitable_records_prepared_for_inspector=None, quality_system_coverage=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    coverage = {} if quality_system_coverage is None else quality_system_coverage
    domains = ('materials', 'products', 'components', 'workmanship', 'quality_documents', 'procedure_qualifications', 'personnel_qualifications', 'construction', 'subcontract_services')
    unknown = set(coverage).difference(domains)
    if unknown:
        raise ValueError(f'Unknown quality system coverage fields: {sorted(unknown)}')
    checks = (('quality_control_examinations_performed', '(a)', quality_control_examinations_performed), ('section_v_article_14_met', '(b)', section_v_article_14_met), ('applicable_nde_methods_met', '(b)', applicable_nde_methods_met), ('astm_e1212_met', '(b)', astm_e1212_met), ('code_nde_system_requirements_met', '(b)', code_nde_system_requirements_met), ('nde_procedures_qualified', '(c)', nde_procedures_qualified), ('nde_personnel_qualified_and_certified', '(c)', nde_personnel_qualified_and_certified), ('materials_components_and_workmanship_conform', '(d)', materials_components_and_workmanship_conform), ('required_examinations_and_tests_performed', '(e)', required_examinations_and_tests_performed), ('suitable_records_prepared_for_inspector', '(f)', suitable_records_prepared_for_inspector))
    evidence = [(name, 'GR-4.3.1' + suffix, value, _piping_reference_rc3('rc3:b3112.gr43_examination:601:51')) for name, suffix, value in checks]
    evidence.extend(((name, 'GR-4.3.3', coverage.get(name), _piping_reference_rc3('rc3:b3112.gr43_examination:602:59')) for name in domains))
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    findings = []
    for name, clause, value, page in evidence:
        if value is not None and type(value) is not bool:
            raise ValueError(f'{name}: evidence must be bool or None')
        findings.append(Finding(name, clause, statuses[value], page))
    return tuple(findings)

def review_examination_sequence(*, examined_before_initial_operation=None, applicable_examination_extent_met=None, weld_outside_required_extent=None, visual_exam_passed=None, leak_test_passed=None, pwht_required=None, final_rt_or_ut_required=None, final_rt_or_ut_after_heat_treatment=None, branch_pad_or_saddle_added=None, pressure_weld_exam_and_repairs_completed_before_reinforcement=None, conforming_written_procedure_used=None, procedure_records_certified=None, qualification_dates_and_results_recorded=None, records_maintained_and_available=None, written_procedure_basis=None, written_procedure_basis_requirements_met=None) -> tuple[Finding, ...]:
    """Review sequencing, the fallback weld acceptance path, and procedure records."""
    for value in (pwht_required, final_rt_or_ut_required):
        if value is not None and type(value) is not bool:
            raise ValueError('PWHT and final RT/UT applicability must be bool or None')
    conditions = (pwht_required, final_rt_or_ut_required)
    final_exam_after_pwht_applies = False if False in conditions else None if None in conditions else True
    checks = (('examined_before_initial_operation', '', examined_before_initial_operation, True, _piping_reference_rc3('rc3:b3112.gr43_examination:628:91')), ('applicable_examination_extent_met', '', applicable_examination_extent_met, True, _piping_reference_rc3('rc3:b3112.gr43_examination:629:91')), ('visual_exam_passed', '', visual_exam_passed, weld_outside_required_extent, _piping_reference_rc3('rc3:b3112.gr43_examination:630:85')), ('leak_test_passed', '', leak_test_passed, weld_outside_required_extent, _piping_reference_rc3('rc3:b3112.gr43_examination:631:81')), ('final_rt_or_ut_after_heat_treatment', '(a)', final_rt_or_ut_after_heat_treatment, final_exam_after_pwht_applies, _piping_reference_rc3('rc3:b3112.gr43_examination:633:40')), ('pressure_weld_exam_and_repairs_completed_before_reinforcement', '(b)', pressure_weld_exam_and_repairs_completed_before_reinforcement, branch_pad_or_saddle_added, _piping_reference_rc3('rc3:b3112.gr43_examination:635:100')), ('conforming_written_procedure_used', '(c)', conforming_written_procedure_used, True, _piping_reference_rc3('rc3:b3112.gr43_examination:636:94')), ('procedure_records_certified', '(d)', procedure_records_certified, True, _piping_reference_rc3('rc3:b3112.gr43_examination:637:82')), ('qualification_dates_and_results_recorded', '(d)', qualification_dates_and_results_recorded, True, _piping_reference_rc3('rc3:b3112.gr43_examination:638:108')), ('records_maintained_and_available', '(d)', records_maintained_and_available, True, _piping_reference_rc3('rc3:b3112.gr43_examination:639:92')))
    findings = []
    for name, paragraph, evidence, applies, page in checks:
        if any((value is not None and type(value) is not bool for value in (evidence, applies))):
            raise ValueError(f'{name}: evidence and applicability must be bool or None')
        if applies is False:
            status = 'not_applicable'
        elif applies is None or evidence is None:
            status = 'needs_evidence'
        else:
            status = 'met' if evidence else 'not_met'
        findings.append(Finding(name, f'GR-4.3.2{paragraph}', status, page))
    if written_procedure_basis is None and written_procedure_basis_requirements_met is None:
        return tuple(findings)
    routes = {'quality_system': '(1)', 'code_nde': '(2)'}
    if not isinstance(written_procedure_basis, str) or written_procedure_basis not in routes:
        raise ValueError('written_procedure_basis must be quality_system or code_nde')
    if written_procedure_basis_requirements_met is not None and type(written_procedure_basis_requirements_met) is not bool:
        raise ValueError('written_procedure_basis_requirements_met must be bool or None')
    status = {True: 'met', False: 'not_met', None: 'needs_evidence'}[written_procedure_basis_requirements_met]
    findings.append(Finding('written_procedure_basis_requirements_met', 'GR-4.3.2(c)' + routes[written_procedure_basis], status, 68))
    return tuple(findings)
