"""Method-specific nondestructive examination review under PL-3.19.4–7."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass, fields
from .ip34_design_evidence import Finding
from .pl319_inspection import _check

@owned_record
@dataclass(frozen=True)
class NdeEvidence:
    performed: bool | None = None
    procedure_standard_met: bool | None = None
    api1104_acceptance_met: bool | None = None
    applicable_engineering_acceptance_met: bool | None = None
    engineering_extent_and_criteria_specified_and_met: bool | None = None
    radiography_required: bool | None = None
    complete_joint_penetration_weld: bool | None = None
    full_length_or_circumference_examined: bool | None = None
    weld_connects_hydrogen_piping_component: bool | None = None
    weld_radiographed: bool | None = None
    ferrous_material: bool | None = None
    ut_specified_by_engineering: bool | None = None
    ut_substitutes_for_required_rt: bool | None = None
    other_engineering_examinations_met: bool | None = None

def review_nde_method(*, method: str, subject: str, evidence: NdeEvidence) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    sections = _piping_reference('b3112.pl319_nde_methods:38:15')
    if type(method) is not str or type(subject) is not str or method not in sections or (subject not in ('weldment', 'brazement')):
        raise ValueError('Unknown NDE method or subject')
    if method == 'ut' and subject != 'weldment':
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl319_nde_methods:44:25'))
    for field in fields(evidence):
        value = getattr(evidence, field.name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field.name} must be bool or None')
    clause = 'PL-3.19.' + sections[method]
    findings = []

    def add(field, paragraph, value):
        findings.append(_check(field, clause + paragraph, value, 168))
    if method == 'mt':
        add('ferrous_material', '', evidence.ferrous_material)
        if evidence.ferrous_material is False:
            return tuple(findings)
    if subject == 'brazement':
        add('engineering_extent_and_criteria_specified_and_met', '(b)', evidence.engineering_extent_and_criteria_specified_and_met)
        return tuple(findings)
    if method == 'ut':
        substitutes = evidence.ut_substitutes_for_required_rt
        add('ut_specified_by_engineering', '', evidence.ut_specified_by_engineering)
        add('ut_does_not_replace_required_rt', '', None if substitutes is None else not substitutes)
        add('ut_performed', '', evidence.performed)
        add('api1104_or_bpvc_v_article_5_procedure_met', '(a)', evidence.procedure_standard_met)
        add('api1104_acceptance_met', '(b)', evidence.api1104_acceptance_met)
        return tuple(findings)
    add('procedure_standard_met', '(a)(1)', evidence.procedure_standard_met)
    if method == 'rt':
        if evidence.radiography_required is not False:
            add('required_radiography_performed', '(a)', evidence.performed if evidence.radiography_required else None)
        triggers = (evidence.radiography_required, evidence.complete_joint_penetration_weld)
        if False not in triggers:
            add('full_length_or_circumference_examined', '(a)(2)', evidence.full_length_or_circumference_examined if all(triggers) else None)
    else:
        triggers = (evidence.weld_connects_hydrogen_piping_component, None if evidence.weld_radiographed is None else not evidence.weld_radiographed)
        if False not in triggers:
            add('required_surface_exam_performed', '(a)(2)', evidence.performed if all(triggers) else None)
        add('other_engineering_examinations_met', '(a)(3)', evidence.other_engineering_examinations_met)
    acceptance = '(a)(3)' if method == 'rt' else '(a)(4)'
    add('api1104_acceptance_met', acceptance, evidence.api1104_acceptance_met)
    add('applicable_engineering_acceptance_met', acceptance, evidence.applicable_engineering_acceptance_met)
    return tuple(findings)
