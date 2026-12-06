"""GR-2.1.3(d) permission/reference contract, not an API5L AnnexG test evaluator."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from collections.abc import Mapping
from copy import deepcopy
from .provenance import provenance_sha256 as sha
RESULT_KEY = 'api5l_annex_g_assessment'
LINE_HASHES = (_piping_reference_rc3('rc3:b3112.gr213_pipeline_alternative:8:4'), '502b7aa4a37cb837e21d26d51db758d2b72502f0990abdfb3a331c434ded2b6f', 'e2a64867c11d079ac59f16ddca0c891bda0983a63ac2767629e9988f2f08c5c8')

def review_permission(evidence):
    if not isinstance(evidence, Mapping) or any((type(k) is not str for k in evidence)) or set(evidence) - {'pipeline_material', 'procedure_edition', 'procedure_year', 'procedure_annex', 'requested_use'}:
        raise ValueError('API5L alternative requires explicit scope/reference declarations')
    pipeline = evidence.get('pipeline_material')
    requested = evidence.get('requested_use', True)
    for value in (pipeline, requested):
        if value is not None and type(value) is not bool:
            raise ValueError('API5L scope/selection requires native bool or None')
    edition, year, annex = (evidence.get(k) for k in ('procedure_edition', 'procedure_year', 'procedure_annex'))
    if any((v is not None and (type(v) is not int or v <= 0) for v in (edition, year))):
        raise ValueError('API5L edition/year require positive native integers or None')
    if annex is not None and (type(annex) is not str or not annex.strip()):
        raise ValueError('API5L annex requires native text or None')
    if requested is False:
        status = 'not_selected'
    elif requested is None:
        status = 'needs_selection'
    elif pipeline is False:
        status = 'outside_pipeline_scope'
    elif pipeline is None:
        status = 'needs_scope_evidence'
    elif any((v is not None and v != target for v, target in ((edition, _piping_reference_rc3('rc3:b3112.gr213_pipeline_alternative:36:71')), (year, _piping_reference_rc3('rc3:b3112.gr213_pipeline_alternative:36:83')), (annex, 'G')))):
        status = 'reference_not_matched'
    elif any((v is None for v in (edition, year, annex))):
        status = 'needs_reference_evidence'
    else:
        status = 'permitted_alternative_pending_external_verification'
    return dict(schema='b3112.pipeline-impact-alternative/1', clause_id='GR-2.1.3(d)', pdf_page=40, standard=_piping_reference_rc3('rc3:b3112.gr213_pipeline_alternative:43:17'), required_edition=44, required_year=2007, required_annex='G', pipeline_material=pipeline, requested_use=requested, declared_edition=edition, declared_year=year, declared_annex=annex, status=status, ordinary_profile_findings_waived=False, alternative_test_compliance='not_evaluated', record_authority='not_authenticated', engineering_approval='not_evaluated')

def assess(evidence, source_lines):
    result = review_permission(evidence)
    selected = [r for r in source_lines if r.get('pdf_page') == 40 and any((token in r.get('search_text', '') for token in (_piping_reference_rc3('rc3:b3112.gr213_pipeline_alternative:53:56'), 'Annex G', '44th edition')))]
    if tuple((sha(r) for r in selected)) != LINE_HASHES:
        raise ValueError('API5L permission scope/reference source differs from reviewed PDF40')
    result['source_lines'] = deepcopy(selected)
    return result

def validate_stored_case(case):
    if case.get('wrapper') != 'review_gr_charpy':
        return
    inputs = case.get('inputs', {})
    payload = case.get('result', {})
    present = 'api5l_annex_g' in inputs
    if not present:
        if isinstance(payload, Mapping) and RESULT_KEY in payload:
            raise ValueError('Unexpected API5L alternative assessment without original selection')
        return
    if case.get('args') != ('procedure',) or not isinstance(payload, Mapping):
        raise ValueError('API5L permission assessment requires its original procedure invocation')
    expected = assess(inputs['api5l_annex_g'], payload.get('source_lines', ()))
    if sha(payload.get(RESULT_KEY)) != sha(expected):
        raise ValueError('Stored API5L alternative contradicts original scope/reference/source')
