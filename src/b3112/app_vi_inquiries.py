"""Technical inquiry draft checks for the 2014 edition's Appendix VI."""
from b3112._reference_data import reference_literal as _piping_reference
from .ip34_design_evidence import Finding
_ROUTES = _piping_reference('b3112.app_vi_inquiries:5:10')

def review_technical_inquiry(*, kind, evidence=None, sketches_supplied=None, affected_or_referencing_rules_exist=None, interpretation_revision_needed=None, committee_meeting_attended=None, supporting_visuals_appropriate=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    if kind not in _ROUTES:
        raise ValueError('Unknown Appendix VI inquiry type')
    checks = [('request_within_committee_inquiry_scope', 'VI-1.3', True, False), _piping_reference('b3112.app_vi_inquiries:23:8'), ('inquiry_type_stated', 'VI-2.1', True, False), ('concise_background_and_applicable_code_references', 'VI-2.2', True, False), ('statement_technically_correct', 'VI-2.2', True, False), ('statement_editorially_correct', 'VI-2.2', True, True), ('sketches_limited_to_inquiry_scope', 'VI-2.2', sketches_supplied, False), ('attendance_expenses_borne_by_inquirer', 'VI-2.3', committee_meeting_attended, False), ('written_in_english', 'VI-2.4', True, False), ('required_contact_details_included', 'VI-2.4', True, False), ('typed_or_legibly_handwritten', 'VI-2.4', True, False), ('mailed_to_committee_secretary_per_2014_edition', 'VI-2.4', True, False)]
    checks.extend(((field, clause, True, False) for field, clause in _ROUTES[kind]))
    if kind in ('revision', 'addition', 'case'):
        need_clause, background_clause = ('VI-4', 'VI-4') if kind == 'case' else ('VI-3.2', 'VI-3.3')
        checks.extend((('need_explained', need_clause, True, False), ('supporting_data_and_technical_background_included', background_clause, True, False), ('affected_and_referencing_rules_identified', background_clause, affected_or_referencing_rules_exist, False), ('appropriate_supporting_visuals_supplied', background_clause, supporting_visuals_appropriate, True)))
    if kind == 'case':
        checks.extend((('proposed_case_identifies_code_location', 'VI-4', True, True), ('proposed_case_in_question_and_reply_format', 'VI-4', True, True)))
    if kind == 'interpretation':
        checks.extend((('proposal_clarifies_existing_rules', 'VI-1.1.3', True, False), ('revision_wording_and_justification_provided', 'VI-5.2', interpretation_revision_needed, False)))
    evidence = {} if evidence is None else evidence
    unknown = evidence.keys() - {field for field, _, _, _ in checks}
    if unknown:
        raise ValueError(f'Unknown or inapplicable inquiry evidence: {sorted(unknown)}')
    findings = []
    for field, clause, applies, advisory in checks:
        value = evidence.get(field)
        if any((item is not None and type(item) is not bool for item in (applies, value))):
            raise ValueError(f'{field}: evidence and applicability must be bool or None')
        if applies is False:
            status = 'not_applicable'
        elif applies is None or value is None:
            status = 'needs_evidence'
        elif value:
            status = 'met'
        else:
            status = 'recommended_action' if advisory else 'not_met'
        page = 186 if clause in ('VI-1.1.3', 'VI-1.3', 'VI-2.1', 'VI-2.2', 'VI-2.3') else 187
        findings.append(Finding(field, clause, status, page))
    return tuple(findings)
