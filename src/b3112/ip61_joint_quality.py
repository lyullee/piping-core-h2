"""Additional joint examination under B31.12-2014 IP-6.1.5(e)."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from .enum_contracts import coerce_enum
from dataclasses import dataclass
from enum import Enum
from .ip34_design_evidence import Finding
from .ip61_displacement import DisplacementReview

class WeldKind(str, Enum):
    CIRCUMFERENTIAL_BUTT = 'circumferential_butt'
    MITER_GROOVE = 'miter_groove'
    SOCKET = 'socket'
    BRANCH = 'branch'
    OTHER = 'other'

@owned_record
@dataclass(frozen=True)
class JointExamination:
    kind: WeldKind
    all_fabrication_examined: bool | None = None
    all_joints_visually_examined: bool | None = None
    erection_and_movement_clearances_verified: bool | None = None
    rt_100_percent: bool | None = None
    ut_specified_by_design: bool | None = None
    ut_100_percent: bool | None = None
    radiographed: bool | None = None
    mt_or_pt_completed: bool | None = None
    in_process_substitution_used: bool = False
    substitution_specified_or_inspector_authorized: bool | None = None
    in_process_with_supplementary_nde_completed: bool | None = None
    certification_and_records_available: bool | None = None
    acceptance_criteria_met: bool | None = None
    engineering_extent_met: bool | None = None

def review_joint_quality(stress: DisplacementReview, evidence: JointExamination) -> tuple[Finding, ...]:
    """Check the additional examination extent for one joint and its piping scope."""
    return review_joint_examination(_declared_trigger(stress), evidence)

def _declared_trigger(stress):
    """See the public API and extraction documentation."""
    try:
        trigger = stress.full_examination_required
    except AttributeError as exc:
        raise ValueError('Expected a declared full_examination_required flag') from exc
    if trigger is not None and type(trigger) is not bool:
        raise ValueError('full_examination_required must be bool or None')
    if type(stress) is DisplacementReview:
        from .system_analysis import AnalysisBoundary, SystemAnalysisRecord, boundary
        from .codec import native_codec
        scope = stress.analysis_boundary
        if type(scope) is not AnalysisBoundary or (scope.analysis_record is not None and type(scope.analysis_record) is not SystemAnalysisRecord) or native_codec().dumps(scope) != native_codec().dumps(boundary('local_stress_postprocessing', scope.analysis_record)):
            raise ValueError('Declared stress review must retain its local analysis boundary')
    return trigger

def review_joint_examination(trigger: bool | None, evidence: JointExamination) -> tuple[Finding, ...]:
    """Apply IP-6.1.5(e) examination rules using the governing stress trigger."""
    if trigger is not None and type(trigger) is not bool:
        raise ValueError('Examination trigger must be bool or None')
    if type(evidence) is not JointExamination:
        raise ValueError('Expected native JointExamination')
    kind = coerce_enum(WeldKind, evidence.kind, field='kind')
    for field, value in vars(evidence).items():
        if field != 'kind' and (value is not None or field == 'in_process_substitution_used'):
            if type(value) is not bool:
                raise ValueError(f'{field} must be bool or None')
    if trigger is False:
        return (Finding('additional_examination_trigger', 'IP-6.1.5(e)', 'not_applicable', _piping_reference_rc3('rc3:b3112.ip61_joint_quality:80:91')),)
    if trigger is None:
        return (Finding('additional_examination_trigger', 'IP-6.1.5(e)', 'needs_evidence', _piping_reference_rc3('rc3:b3112.ip61_joint_quality:82:91')),)
    findings = []

    def add(field, item, page, value):
        findings.append(Finding(field, f'IP-6.1.5(e){item}', {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], page))
    for field, item, page in _piping_reference('b3112.ip61_joint_quality:88:29'):
        add(field, item, page, getattr(evidence, field))
    if evidence.in_process_substitution_used:
        if kind is WeldKind.OTHER:
            raise ValueError(_piping_reference_rc3('rc3:b3112.ip61_joint_quality:94:29'))
        for field in ('substitution_specified_or_inspector_authorized', 'in_process_with_supplementary_nde_completed'):
            add(field, '(3)', 117, getattr(evidence, field))
    elif kind in (WeldKind.CIRCUMFERENTIAL_BUTT, WeldKind.MITER_GROOVE):
        if evidence.ut_specified_by_design is True:
            add('ut_100_percent', '(2)', 117, evidence.ut_100_percent)
        elif evidence.ut_specified_by_design is False or evidence.rt_100_percent is True:
            add('rt_100_percent', '(2)', 117, evidence.rt_100_percent)
        else:
            add('ut_specified_by_design', '(2)', 117, None)
    elif kind in (WeldKind.SOCKET, WeldKind.BRANCH):
        if evidence.radiographed is False:
            add('mt_or_pt_completed', '(2)', 117, evidence.mt_or_pt_completed)
        elif evidence.radiographed is None and evidence.mt_or_pt_completed is not True:
            add('radiographed', '(2)', 117, None)
    return tuple(findings)

def validate_stored_case(case, *, project_id, release):
    """See the public API and extraction documentation."""
    standalone = 'review_ip_displacement_joint_quality'
    coupled = 'review_ip_displacement_and_examination'
    wrapper = case.get('wrapper')
    if wrapper not in (standalone, coupled):
        return
    from collections.abc import Mapping
    from .codec import native_codec
    from .ip61_displacement import displacement_stress, validate_call_scope, validate_stored_case as validate_stress_case
    inputs, args, payload = (case.get('inputs'), case.get('args', ()), case.get('result'))
    names = ('stress' if wrapper == standalone else 'design', 'evidence')
    if not isinstance(inputs, Mapping) or not isinstance(args, (tuple, list)) or len(args) > 2 or (not isinstance(payload, Mapping)) or set(inputs) - set(names) or set(names[:len(args)]) & set(inputs) or case.get('provider_bindings') or (case.get('clause_id') != 'IP-6.1.5'):
        raise ValueError('Stored examination case has invalid input/source/result shape')
    bound = {**dict(zip(names, args)), **inputs}
    if set(bound) != set(names):
        raise ValueError('Stored examination case lacks stress/design or evidence')
    validate_call_scope(wrapper, inputs, args, project_id=project_id, release=release)
    stress = bound['stress'] if wrapper == standalone else displacement_stress(bound['design'])
    if type(stress) is not DisplacementReview:
        raise ValueError('Stored examination stress requires native DisplacementReview')
    expected = review_joint_quality(stress, bound['evidence'])
    codec = native_codec()
    if codec.dumps(payload.get('findings')) != codec.dumps(expected):
        raise ValueError('Stored examination findings contradict the declared inputs')
    if wrapper == coupled:
        validate_stress_case({**case, 'wrapper': 'calculate_ip_displacement_from_moments', 'inputs': {'design': bound['design']}, 'args': ()}, project_id=project_id, release=release)
        source_keys = ('examination_source_lines', 'examination_rule_evidence')
        basis = 'local_displacement_calculation'
    else:
        if codec.dumps(payload.get('analysis_boundary')) != codec.dumps(stress.analysis_boundary):
            raise ValueError('Stored examination lost its declared stress boundary')
        source_keys = ('source_lines', 'rule_evidence')
        basis = 'declared_stress_flag'
    if payload.get('trigger_basis') != basis or any((not payload.get(key) for key in source_keys)):
        raise ValueError('Stored examination lacks trigger/source evidence')
