"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass, fields
from enum import Enum
from .ip34_design_evidence import Finding

@owned_record
@dataclass(frozen=True)
class WeldedJointEvidence:
    suitable_material_tightness_and_strength: bool | None = None
    procedure_and_personnel_qualifiable: bool | None = None
    welding_ip961: bool | None = None
    preheat_and_heat_treatment_ip99: bool | None = None
    examination_ip10: bool | None = None
    acceptance_ip1043: bool | None = None
    detrimental_backing_ring_crevice: bool | None = None
    backing_ring_removed_and_faces_smoothed: bool | None = None
    backing_ring_removal_impractical: bool | None = None
    socket_weld: bool | None = None
    crevice_corrosion_or_severe_erosion_expected: bool | None = None
    socket_weld_attaches_drain_or_bypass: bool | None = None
    socket_dimensions_meet_b165_figure4: bool | None = None
    seal_weld: bool | None = None
    seal_weld_only_prevents_threaded_joint_leakage: bool | None = None
    seal_weld_credited_for_strength: bool | None = None
    layout_minimizes_joint_stress_where_practicable: bool | None = None
    thermal_expansion_and_valve_operation_stresses_considered: bool | None = None

def review_welded_joint(evidence: WeldedJointEvidence) -> tuple[Finding, ...]:
    """Return source-linked service checks and distinguish advisory clauses."""
    if type(evidence) is not WeldedJointEvidence:
        raise ValueError('evidence must be native WeldedJointEvidence')
    for field in fields(evidence):
        value = getattr(evidence, field.name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field.name} must be bool or None')
    findings = []

    def check(field, clause):
        value = getattr(evidence, field)
        findings.append(Finding(field, clause, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], 109))
    for field, clause in _piping_reference('b3112.ip52_welded_joint:49:25'):
        check(field, clause)
    if evidence.detrimental_backing_ring_crevice is True:
        check('backing_ring_removed_and_faces_smoothed', 'IP-5.2.2(a)')
        if evidence.backing_ring_removal_impractical is True:
            findings.append(Finding('consider_alternative_backing', 'IP-5.2.2(a)', 'recommendation', 109))
    elif evidence.detrimental_backing_ring_crevice is None:
        check('detrimental_backing_ring_crevice', 'IP-5.2.2(a)')
    if evidence.socket_weld is True:
        findings.extend(review_socket_weld_service(crevice_corrosion_or_severe_erosion_expected=evidence.crevice_corrosion_or_severe_erosion_expected, socket_weld_attaches_drain_or_bypass=evidence.socket_weld_attaches_drain_or_bypass, socket_dimensions_meet_b165_figure4=evidence.socket_dimensions_meet_b165_figure4))
    elif evidence.socket_weld is None:
        check('socket_weld', 'IP-5.2.2(b)')
    if evidence.seal_weld is True:
        findings.extend(review_seal_weld_service(seal_weld_only_prevents_threaded_joint_leakage=evidence.seal_weld_only_prevents_threaded_joint_leakage, seal_weld_credited_for_strength=evidence.seal_weld_credited_for_strength))
    elif evidence.seal_weld is None:
        check('seal_weld', 'IP-5.2.2(d)')
    advisory_status = {True: 'met', False: 'recommendation_not_met', None: 'needs_evidence'}
    for field in ('layout_minimizes_joint_stress_where_practicable', 'thermal_expansion_and_valve_operation_stresses_considered'):
        findings.append(Finding(field, 'IP-5.1', advisory_status[getattr(evidence, field)], 109))
    return tuple(findings)

def review_socket_weld_service(*, crevice_corrosion_or_severe_erosion_expected=None, socket_weld_attaches_drain_or_bypass=None, socket_dimensions_meet_b165_figure4=None):
    """Review the recommendations and dimensional condition for socket welds."""
    if any((value is not None and type(value) is not bool for value in (crevice_corrosion_or_severe_erosion_expected, socket_weld_attaches_drain_or_bypass, socket_dimensions_meet_b165_figure4))):
        raise ValueError('Socket weld service evidence must be bool or None')
    findings = []
    if crevice_corrosion_or_severe_erosion_expected is True:
        findings.append(Finding('avoid_socket_weld', 'IP-5.2.2(b)(1)', 'recommendation', 109))
    elif crevice_corrosion_or_severe_erosion_expected is None:
        findings.append(Finding('crevice_corrosion_or_severe_erosion_expected', 'IP-5.2.2(b)(1)', 'needs_evidence', 109))
    if socket_weld_attaches_drain_or_bypass is True:
        status = {True: 'met', False: 'not_met', None: 'needs_evidence'}[socket_dimensions_meet_b165_figure4]
        findings.append(Finding('socket_dimensions_meet_b165_figure4', 'IP-5.2.2(b)(2)', status, 109))
    elif socket_weld_attaches_drain_or_bypass is None:
        findings.append(Finding('socket_weld_attaches_drain_or_bypass', 'IP-5.2.2(b)(2)', 'needs_evidence', 109))
    return tuple(findings)

def review_fillet_weld_use(*, purpose=None):
    """Identify whether IP-5.2.2(c) expressly permits the stated use."""
    primary_attachment = ('attach_socket_welding_component', 'attach_slip_on_flange')
    other_uses = _piping_reference('b3112.ip52_welded_joint:111:17')
    if isinstance(purpose, Enum):
        raise TypeError('Fillet weld purpose requires its string role, not an Enum domain')
    if purpose is not None and (not isinstance(purpose, str) or not purpose.strip()):
        raise ValueError('Fillet weld purpose must be a nonempty string or None')
    if purpose in primary_attachment:
        return Finding('fillet_weld_use', 'IP-5.2.2(c)(1)', 'permitted', 109)
    if purpose in other_uses:
        return Finding('fillet_weld_use', 'IP-5.2.2(c)(2)', 'permitted', 109)
    status = 'needs_evidence' if purpose is None else 'not_covered'
    return Finding('fillet_weld_use', 'IP-5.2.2(c)', status, 109)

def review_seal_weld_service(*, seal_weld_only_prevents_threaded_joint_leakage=None, seal_weld_credited_for_strength=None):
    """Review the permissible purpose and strength credit of a threaded seal weld."""
    leakage_only = seal_weld_only_prevents_threaded_joint_leakage
    strength_credit = seal_weld_credited_for_strength
    if any((value is not None and type(value) is not bool for value in (leakage_only, strength_credit))):
        raise ValueError('Seal weld service evidence must be bool or None')
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    return (Finding('seal_weld_only_prevents_threaded_joint_leakage', 'IP-5.2.2(d)', statuses[leakage_only], _piping_reference_rc3('rc3:b3112.ip52_welded_joint:128:105')), Finding('seal_weld_credited_for_strength', 'IP-5.2.2(d)', statuses[None if strength_credit is None else not strength_credit], _piping_reference_rc3('rc3:b3112.ip52_welded_joint:130:84')))

def validate_stored_case(case):
    """Recheck IP5.1/5.2 findings, leaving GR construction checks separately scoped."""
    wrapper = case.get('wrapper')
    if wrapper not in {'review_ip_welded_joint', 'review_ip_construction_fillet_socket_weld', 'review_ip_construction_seal_weld'}:
        return
    from collections.abc import Mapping
    from .codec import native_codec
    inputs, args, payload = (case.get('inputs'), case.get('args', ()), case.get('result'))
    if not isinstance(inputs, Mapping) or not isinstance(args, (tuple, list)) or (not isinstance(payload, Mapping)) or case.get('provider_bindings'):
        raise ValueError('Stored welded-joint service case has invalid input/result shape')
    if wrapper == 'review_ip_welded_joint':
        if len(args) > 1 or (args and 'evidence' in inputs) or set(inputs) - {'evidence'}:
            raise ValueError('Stored welded-joint inputs do not match their Wrapper')
        if case.get('clause_id') not in {'IP-5.1', 'IP-5.2', 'IP-5.2.1', 'IP-5.2.2'}:
            raise ValueError('Stored welded-joint source scope differs')
        expected = review_welded_joint(args[0] if args else inputs.get('evidence'))
    elif wrapper == 'review_ip_construction_fillet_socket_weld':
        if args or set(inputs) - _piping_reference('b3112.ip52_welded_joint:158:31'):
            raise ValueError('Stored socket/fillet inputs do not match their Wrapper')
        kind = inputs.get('kind')
        service = inputs.get('socket_service')
        purpose = inputs.get('fillet_purpose')
        if kind not in {'fillet', 'double_welded_slip_on_flange', 'other_socket'}:
            raise ValueError(_piping_reference_rc3('rc3:b3112.ip52_welded_joint:154:29'))
        expected = ()
        if kind == 'other_socket':
            if service is not None and (not isinstance(service, Mapping)):
                raise ValueError('Socket service requires a mapping')
            expected = review_socket_weld_service(**{} if service is None else service)
        elif service is not None:
            raise ValueError('Socket service evidence requires other_socket')
        if kind == 'fillet' or purpose is not None:
            expected += (review_fillet_weld_use(purpose=purpose),)
    else:
        allowed = {'all_exposed_threads_covered', 'liquid_hydrogen_service', 'seal_weld_only_prevents_threaded_joint_leakage', 'seal_weld_credited_for_strength'}
        if args or set(inputs) - allowed:
            raise ValueError('Stored seal-weld inputs do not match their Wrapper')
        expected = review_seal_weld_service(**{k: v for k, v in inputs.items() if k.startswith('seal_weld_')})
    if native_codec().dumps(payload.get('findings')) != native_codec().dumps(expected):
        raise ValueError('Stored welded-joint service findings contradict their declared input')
    sources = payload.get('source_lines')
    required = {f.clause.split('(')[0] for f in expected} if wrapper == 'review_ip_welded_joint' else {'IP-5.2.2(b)', 'IP-5.2.2(c)'} if wrapper == 'review_ip_construction_fillet_socket_weld' else {'IP-5.2.2(d)'}
    if not isinstance(sources, Mapping) or not required <= sources.keys():
        raise ValueError('Stored welded-joint service result lacks its applicable source groups')
