"""Installation inspection and quality verification under PL-3.19.1 and .3."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from collections.abc import Mapping
from dataclasses import dataclass, fields, replace
from .ip1043_acceptance import review_brazed_defects, BRAZED_DEFECTS
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension
from .pl319_inspection import _check
INSTALLATION_STAGES = _piping_reference('b3112.pl319_quality:13:22')
JOINING_STAGES = _piping_reference('b3112.pl319_quality:21:17')

def _validate(evidence, keys):
    if not isinstance(evidence, Mapping) or any((type(key) is not str for key in evidence)):
        raise ValueError('Evidence requires a mapping with native string keys')
    if (unknown := (evidence.keys() - set(keys))):
        raise ValueError(f'Unknown evidence keys: {sorted(unknown)}')
    for key, value in evidence.items():
        if value is not None and type(value) is not bool:
            raise ValueError(f'{key} must be bool or None')

def review_installation_inspection(*, operating_hoop_stress, smys, offshore: bool, procedures_and_personnel_per_gr4_and_gr6: bool | None=None, stages: Mapping[str, bool | None], procedures_and_personnel_per_gr4: bool | None=None, procedures_and_personnel_per_gr6: bool | None=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    if type(offshore) is not bool:
        raise ValueError('offshore must be bool')
    _validate(stages, INSTALLATION_STAGES)
    hoop = _dimension(operating_hoop_stress, _piping_reference_rc3('rc3:b3112.pl319_quality:41:45'), allow_zero=True)
    strength = _dimension(smys, 'SMYS')
    separate_evidence = {'procedures_and_personnel_per_gr4': procedures_and_personnel_per_gr4, 'procedures_and_personnel_per_gr6': procedures_and_personnel_per_gr6}
    _validate(separate_evidence, separate_evidence)
    qualified = procedures_and_personnel_per_gr4_and_gr6
    if qualified is not None and type(qualified) is not bool:
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl319_quality:50:25'))
    if False in separate_evidence.values():
        qualified = False
    elif qualified is None and all(separate_evidence.values()):
        qualified = True
    findings = [_check('procedures_and_personnel_per_gr4_and_gr6', 'PL-3.19.1(a)', qualified, _piping_reference_rc3('rc3:b3112.pl319_quality:56:34'))]
    findings.extend((_check(field, 'PL-3.19.1(a)', value, 166) for field, value in separate_evidence.items()))
    for index, stage in enumerate(INSTALLATION_STAGES, 1):
        clause = f'PL-3.19.1(b)({index})'
        page = 166 if index == 1 else 167
        if 5 * hoop < strength or (offshore and index == 5):
            findings.append(Finding(stage, clause, 'not_applicable', page))
        else:
            findings.append(_check(stage, clause, stages.get(stage), page))
    return tuple(findings)

def review_in_process_joining(*, kind: str, stages: Mapping[str, bool | None]) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    if type(kind) is not str or kind not in ('welding', 'brazing'):
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl319_quality:72:25'))
    _validate(stages, JOINING_STAGES)
    excluded = (_piping_reference_rc3('rc3:b3112.pl319_quality:74:16'),) if kind == 'welding' else _piping_reference('b3112.pl319_quality:84:46')
    findings = []
    for index, stage in enumerate(JOINING_STAGES, 1):
        clause = f'PL-3.19.3(h)({index})'
        if index in excluded:
            findings.append(Finding(stage, clause, 'not_applicable', 167))
        else:
            findings.append(_check(stage, clause, stages.get(stage), 167))
    return tuple(findings)

def review_brazement_visual(*, postbraze_cleaned: bool | None=None, observed_defects: Mapping[str, bool | None]) -> tuple[Finding, ...]:
    """Review cleaning and reject the listed visual defects."""
    _validate(observed_defects, BRAZED_DEFECTS)
    defects = review_brazed_defects(observed_defects)
    return (_check('postbraze_cleaned', 'PL-3.19.3(j)', postbraze_cleaned, _piping_reference_rc3('rc3:b3112.pl319_quality:91:75')), *(replace(finding, clause=f'PL-3.19.3(j)({index})', pdf_page=_piping_reference_rc3('rc3:b3112.pl319_quality:92:67')) for index, finding in enumerate(defects, _piping_reference_rc3('rc3:b3112.pl319_quality:93:49'))))

@owned_record
@dataclass(frozen=True)
class QualityVerificationEvidence:
    visual_method_per_gr1_and_bpvc_v_article_9: bool | None = None
    materials_components_and_products_verified: bool | None = None
    all_weldments_and_brazements_visually_examined: bool | None = None
    fabrication_longitudinal_welds_present: bool | None = None
    all_fabrication_longitudinal_welds_visually_examined: bool | None = None
    mechanical_joints_present: bool | None = None
    mechanical_joint_assembly_conforms_to_pl22: bool | None = None
    leak_test_planned: bool | None = None
    all_mechanical_joints_examined: bool | None = None
    erection_alignment_supports_and_applicable_cold_spring_examined: bool | None = None
    erected_piping_examined_for_defects_and_design_deviations: bool | None = None
    nonodorized_hydrogen_joints_in_public_areas_present: bool | None = None
    all_nonodorized_hydrogen_joints_in_public_areas_visually_examined: bool | None = None
    weldments_present: bool | None = None
    weld_visual_acceptance_per_api1104_and_engineering_design: bool | None = None

def _joint_count_evidence(present, all_examined, total, examined, *, applies=True):
    for count in (total, examined):
        if count is not None and (type(count) is not int or count < 0):
            raise ValueError('Joint counts must be nonnegative integers')
    if total is None:
        if examined is not None and examined > 0:
            if present is False:
                raise ValueError('Positive examined count conflicts with declared joint absence')
            present = True
        elif examined == 0 and present is True and (applies is True):
            if all_examined is True:
                raise ValueError('Zero examined count cannot establish all present joints examined')
            all_examined = False
        return (present, all_examined)
    if present is not None and present != (total > 0):
        raise ValueError('Joint count conflicts with joint presence')
    if examined is not None and examined > total:
        raise ValueError('Examined joint count exceeds total')
    if total and examined is not None and (applies is True):
        counted = examined == total
        if all_examined is not None and all_examined != counted:
            raise ValueError(_piping_reference_rc3('rc3:b3112.pl319_quality:138:29'))
        all_examined = counted
    return (total > _piping_reference_rc3('rc3:b3112.pl319_quality:140:19'), all_examined)

def review_quality_verification(evidence: QualityVerificationEvidence, *, mechanical_joint_count: int | None=None, examined_mechanical_joint_count: int | None=None, public_nonodorized_joint_count: int | None=None, visually_examined_public_nonodorized_joint_count: int | None=None, weldment_and_brazement_count: int | None=None, visually_examined_weldment_and_brazement_count: int | None=None, fabrication_longitudinal_weld_count: int | None=None, visually_examined_fabrication_longitudinal_weld_count: int | None=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    _validate({field.name: getattr(evidence, field.name) for field in fields(evidence)}, (field.name for field in fields(evidence)))
    mechanical, all_examined = _joint_count_evidence(evidence.mechanical_joints_present, evidence.all_mechanical_joints_examined, mechanical_joint_count, examined_mechanical_joint_count, applies=evidence.leak_test_planned)
    public_joints, all_public_examined = _joint_count_evidence(evidence.nonodorized_hydrogen_joints_in_public_areas_present, evidence.all_nonodorized_hydrogen_joints_in_public_areas_visually_examined, public_nonodorized_joint_count, visually_examined_public_nonodorized_joint_count)
    welded_or_brazed, all_welded_or_brazed_examined = _joint_count_evidence(True if evidence.weldments_present is True else None, evidence.all_weldments_and_brazements_visually_examined, weldment_and_brazement_count, visually_examined_weldment_and_brazement_count)
    longitudinal, all_longitudinal_examined = _joint_count_evidence(evidence.fabrication_longitudinal_welds_present, evidence.all_fabrication_longitudinal_welds_visually_examined, fabrication_longitudinal_weld_count, visually_examined_fabrication_longitudinal_weld_count)
    evidence = replace(evidence, all_mechanical_joints_examined=all_examined, all_nonodorized_hydrogen_joints_in_public_areas_visually_examined=all_public_examined, all_weldments_and_brazements_visually_examined=all_welded_or_brazed_examined, all_fabrication_longitudinal_welds_visually_examined=all_longitudinal_examined)
    rules = (('visual_method_per_gr1_and_bpvc_v_article_9', '', ()), ('materials_components_and_products_verified', '(a)', ()), ('all_weldments_and_brazements_visually_examined', '(b)', (welded_or_brazed is not False,)), ('all_fabrication_longitudinal_welds_visually_examined', '(c)', (longitudinal,)), ('mechanical_joint_assembly_conforms_to_pl22', '(d)', (mechanical,)), ('all_mechanical_joints_examined', '(d)', (mechanical, evidence.leak_test_planned)), ('erection_alignment_supports_and_applicable_cold_spring_examined', '(e)', ()), ('erected_piping_examined_for_defects_and_design_deviations', '(f)', ()), ('all_nonodorized_hydrogen_joints_in_public_areas_visually_examined', '(g)', (public_joints,)), ('weld_visual_acceptance_per_api1104_and_engineering_design', '(i)', (evidence.weldments_present,)))
    findings = []
    for field, paragraph, conditions in rules:
        clause = 'PL-3.19.3' + paragraph
        if False in conditions:
            findings.append(Finding(field, clause, 'not_applicable', 167))
        else:
            findings.append(_check(field, clause, getattr(evidence, field) if all(conditions) else None, 167))
    return tuple(findings)
