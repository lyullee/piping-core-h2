"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from enum import Enum
from .ip105_leak_review import LeakTestMethod, _either, _finding, review_route
from .ip34_design_evidence import Finding

class WeldCategory(str, Enum):
    COMPLETE_PENETRATION_CIRCUMFERENTIAL_OR_LONGITUDINAL_GROOVE = 'complete_penetration_groove'
    OTHER = 'other'

@owned_record
@dataclass(frozen=True)
class WeldEvidence:
    id: str
    category: WeldCategory
    previously_subject_to_code_hydrostatic_or_pneumatic_test: bool | None = None
    visual_exam_per_ip104: bool | None = None
    required_nde_per_ip104_and_tables: bool | None = None
    liquid_penetrant_exam_per_ip10454: bool | None = None
    magnetic_material: bool | None = None
    magnetic_particle_exam_per_ip10455: bool | None = None

@owned_record
@dataclass(frozen=True)
class WeldReview:
    id: str
    findings: tuple[Finding, ...]

@owned_record
@dataclass(frozen=True)
class AlternativeReview:
    system_findings: tuple[Finding, ...]
    weld_reviews: tuple[WeldReview, ...]

def review_weld(weld: WeldEvidence) -> WeldReview:
    """Review one weld, including welds from component manufacture and attachments."""
    _native_weld(weld)
    if not weld.id or not isinstance(weld.category, WeldCategory):
        raise ValueError('Provide a weld ID and WeldCategory')
    prior = weld.previously_subject_to_code_hydrostatic_or_pneumatic_test
    for field in WeldEvidence.__dataclass_fields__:
        if field in ('id', 'category'):
            continue
        value = getattr(weld, field)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')
    if prior is True:
        return WeldReview(weld.id, (Finding('additional_weld_exam', 'IP-10.10.1', 'not_applicable', _piping_reference_rc3('rc3:b3112.ip1010_alternative:58:100')),))
    if prior is None:
        return WeldReview(weld.id, (_finding('prior_code_leak_test_status_known', 'IP-10.10.1', None, _piping_reference_rc3('rc3:b3112.ip1010_alternative:60:102')),))
    if weld.category is WeldCategory.COMPLETE_PENETRATION_CIRCUMFERENTIAL_OR_LONGITUDINAL_GROOVE:
        clause = 'IP-10.10.1(a)'
        return WeldReview(weld.id, (_finding('visual_exam_per_ip104', clause, weld.visual_exam_per_ip104, _piping_reference_rc3('rc3:b3112.ip1010_alternative:64:82')), _finding('required_nde_per_ip104_and_tables', clause, weld.required_nde_per_ip104_and_tables, _piping_reference_rc3('rc3:b3112.ip1010_alternative:65:106'))))
    magnetic_option = False if weld.magnetic_material is False or weld.magnetic_particle_exam_per_ip10455 is False else None if weld.magnetic_material is None or weld.magnetic_particle_exam_per_ip10455 is None else True
    return WeldReview(weld.id, (_finding('liquid_penetrant_or_eligible_magnetic_particle_exam', 'IP-10.10.1(b)', _either(weld.liquid_penetrant_exam_per_ip10454, magnetic_option), _piping_reference_rc3('rc3:b3112.ip1010_alternative:74:83')),))

def review_alternative_test(*, welds: tuple[WeldEvidence, ...], complete_weld_inventory: bool | None=None, ip104_examinations_and_repairs_complete: bool | None=None, before_initial_operation: bool | None=None, hydrostatic_impracticable: bool | None=None, pneumatic_impracticable: bool | None=None, flexibility_analysis_per_b313_31942: bool | None=None, sensitive_test_per_ip109: bool | None=None) -> AlternativeReview:
    """See the public API and extraction documentation."""
    welds = _validated_welds(welds)
    if len({weld.id for weld in welds}) != len(welds):
        raise ValueError('Weld IDs must be unique')
    route = review_route(LeakTestMethod.ALTERNATIVE, ip104_examinations_and_repairs_complete=ip104_examinations_and_repairs_complete, before_initial_operation=before_initial_operation, hydrostatic_impracticable=hydrostatic_impracticable, pneumatic_impracticable=pneumatic_impracticable, sensitive_leak_test_complete=sensitive_test_per_ip109)
    eligible = False if False in (hydrostatic_impracticable, pneumatic_impracticable) else True if hydrostatic_impracticable is True and pneumatic_impracticable is True else None
    system_findings = route.findings + (_finding('alternative_method_permitted_by_ip1051b', 'IP-10.10', eligible, _piping_reference_rc3('rc3:b3112.ip1010_alternative:104:82')), _finding('complete_weld_inventory', 'IP-10.10.1', complete_weld_inventory, _piping_reference_rc3('rc3:b3112.ip1010_alternative:105:83')), _finding('flexibility_analysis_per_b313_31942', 'IP-10.10.2', flexibility_analysis_per_b313_31942, _piping_reference_rc3('rc3:b3112.ip1010_alternative:106:107')), _finding('sensitive_test_per_ip109', 'IP-10.10.3', sensitive_test_per_ip109, _piping_reference_rc3('rc3:b3112.ip1010_alternative:107:85')))
    return AlternativeReview(system_findings, tuple((review_weld(weld) for weld in welds)))

def _native_weld(weld):
    if type(weld) is not WeldEvidence or not isinstance(weld.id, str) or isinstance(weld.id, Enum) or (not weld.id.strip()):
        raise ValueError('Provide a native WeldEvidence with a nonempty string ID')

def _validated_welds(welds):
    if not isinstance(welds, (tuple, list)):
        raise ValueError('Weld inventory requires an ordered sequence of native WeldEvidence')
    welds = tuple(welds)
    for weld in welds:
        _native_weld(weld)
    return welds

def _alternative_call(wrapper, inputs, args):
    from collections.abc import Mapping
    parent_clauses = ('IP-10.10.1', 'IP-10.10.2', 'IP-10.10.3')
    if wrapper in ('review_ip_alternative_leak_test', 'review_ip_positioned_alternative_leak_test'):
        if not isinstance(args, (tuple, list)) or args or (not isinstance(inputs, Mapping)):
            raise ValueError('Alternative-test wrapper requires keyword inputs')
        return ('review_alternative_test', (), dict(inputs), ('IP-10.10',) if wrapper == 'review_ip_alternative_leak_test' else (*parent_clauses, 'IP-10.10'))
    if wrapper == 'evaluate_registered_function' and isinstance(inputs, Mapping):
        entry = inputs.get('entry_point')
        if inputs.get('python_module') != __name__ or entry not in ('review_weld', 'review_alternative_test'):
            return None
        call_args, values = (inputs.get('call_args', ()), inputs.get('call_inputs'))
        if not isinstance(args, (tuple, list)) or args or type(call_args) is not tuple or (values is not None and (not isinstance(values, Mapping))):
            raise ValueError('Alternative-test calculation requires tuple arguments and mapping inputs')
        return (entry, call_args, {} if values is None else dict(values), ('IP-10.10.1',) if entry == 'review_weld' else parent_clauses)
    return None

def _validate_linked_findings(rows, group, expected, codec):
    from collections.abc import Mapping
    if not isinstance(rows, (tuple, list)):
        raise ValueError('Alternative-test linked findings require their native sequence')
    allowed = {codec.dumps(finding) for finding in expected}
    ids = set()
    for row in rows:
        requirement = row.get('requirement') if isinstance(row, Mapping) else None
        key = requirement.get('id') if isinstance(requirement, Mapping) else None
        linked = row.get(group) if isinstance(row, Mapping) else None
        if not isinstance(key, str) or isinstance(key, Enum) or (not key.strip()) or (key in ids) or (not isinstance(linked, (tuple, list))) or (not linked) or any((codec.dumps(finding) not in allowed for finding in linked)):
            raise ValueError('Alternative-test linked findings contradict the native review')
        ids.add(key)

def validate_stored_case(case):
    """Replay native standalone and parent results on every existing stored route."""
    from collections.abc import Mapping
    from inspect import signature
    from .codec import native_codec
    wrapper, inputs, args, payload = (case.get('wrapper'), case.get('inputs'), case.get('args', ()), case.get('result'))
    resolved = _alternative_call(wrapper, inputs, args)
    if resolved is None:
        marker = payload.get('review') if isinstance(payload, Mapping) else payload
        if isinstance(marker, (WeldReview, AlternativeReview)):
            raise ValueError('Alternative-test result is paired with the wrong stored operation')
        return
    entry, call_args, values, clauses = resolved
    if case.get('clause_id') not in clauses or case.get('provider_bindings'):
        raise ValueError('Stored alternative-test result has the wrong clause/provider roles')
    codec = native_codec()
    if wrapper == 'evaluate_registered_function':
        allowed = {'clause_id', 'python_module', 'entry_point', 'call_args', 'call_inputs'}
        owned = payload.get('call_inputs') if isinstance(payload, Mapping) else None
        if not isinstance(payload, Mapping) or set(inputs) - allowed or inputs.get('clause_id') != case['clause_id'] or (payload.get('requested_clause_id') != case['clause_id']) or (payload.get('python_module') != __name__) or (payload.get('entry_point') != entry) or (payload.get('engineering_qualification') != 'not_evaluated') or (not isinstance(owned, Mapping)) or (set(owned) != set(values)) or any((codec.dumps(owned[k]) != codec.dumps(v) for k, v in values.items())) or (codec.dumps(payload.get('call_args')) != codec.dumps(call_args)):
            raise ValueError('Stored alternative test contradicts its owned call identity or inputs')
    handler = review_weld if entry == 'review_weld' else review_alternative_test
    try:
        signature(handler).bind(*call_args, **values)
    except TypeError as exc:
        raise ValueError('Stored alternative-test inputs do not match the callable') from exc
    expected = handler(*call_args, **values)
    bare = wrapper == 'review_ip_alternative_leak_test'
    actual = payload if bare else payload.get('review') if isinstance(payload, Mapping) else None
    if codec.dumps(actual) != codec.dumps(expected):
        raise ValueError('Stored alternative-test parent/child result contradicts declared inputs')
    if bare:
        return
    if wrapper == 'review_ip_positioned_alternative_leak_test':
        if codec.dumps(payload.get('system_findings')) != codec.dumps(expected.system_findings):
            raise ValueError('Stored alternative-test top-level system findings contradict the review')
        root, children = (payload.get('rule_evidence'), payload.get('weld_rule_evidence'))
        if not root or not isinstance(children, Mapping) or set(children) != {weld.id for weld in expected.weld_reviews}:
            raise ValueError('Stored alternative-test linked evidence omits its parent or children')
        _validate_linked_findings(root, 'system_findings', expected.system_findings, codec)
        for weld in expected.weld_reviews:
            _validate_linked_findings(children[weld.id], 'findings', weld.findings, codec)
    required = {'IP-10.10.1': _piping_reference_rc3('rc3:b3112.ip1010_alternative:211:30')}
    if entry == 'review_alternative_test':
        required.update(_piping_reference('b3112.ip1010_alternative:211:24'))
    sources = payload.get('source_lines')
    if not isinstance(sources, Mapping) or any((not isinstance(sources.get(clause), (tuple, list)) or not any((isinstance(line, Mapping) and type(line.get('pdf_page')) is int and (line['pdf_page'] == page) for line in sources[clause])) for clause, page in required.items())):
        raise ValueError('Stored alternative-test result lacks an applicable source clause/page')
