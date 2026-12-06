"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from dataclasses import dataclass
from enum import Enum
from .ip105_leak_review import _finding
from .ip34_design_evidence import Finding

class MaterialTest(str, Enum):
    TENSILE = 'tensile'
    CHARPY_IMPACT = 'charpy_impact'
    BEND = 'bend'
    CHEMISTRY = 'chemistry'
    FERRITE = 'ferrite'

@owned_record
@dataclass(frozen=True)
class TestApplicability:
    engineering_design_requires: bool | None = None
    material_specification_requires: bool | None = None
    welding_qualification_requires: bool | None = None
    brazing_qualification_requires: bool | None = None

@owned_record
@dataclass(frozen=True)
class MaterialTestReview:
    test: MaterialTest
    subject_id: str
    required: bool | None
    findings: tuple[Finding, ...]

def review_material_test(test: MaterialTest, *, subject_id: str, applicability: TestApplicability, performed: bool | None=None, material_specification_met: bool | None=None, engineering_design_met: bool | None=None, applicable_b3112_provisions_met: bool | None=None, applicable_asme_or_astm_test_standard_met: bool | None=None, applicable_ferrite_criteria_met: bool | None=None) -> MaterialTestReview:
    """Review one test for one material, component or qualification sample.

    Set an applicability input to False when its source was reviewed and
    imposes no requirement for the subject. Compliance evidence covers only
    applicable requirements. Ferrite criteria are supplied from the governing
    project requirements because IP-10.11(c) names the test without a method
    or acceptance limit.
    """
    _validate_material_inputs(subject_id, applicability)
    if not isinstance(test, MaterialTest) or not isinstance(subject_id, str) or (not subject_id.strip()):
        raise ValueError('Provide a MaterialTest and a nonempty subject ID')
    sources = (applicability.engineering_design_requires, applicability.material_specification_requires, applicability.welding_qualification_requires, applicability.brazing_qualification_requires)
    checks = {'test_performed': performed, 'material_specification_met': material_specification_met, 'engineering_design_met': engineering_design_met, 'applicable_b3112_provisions_met': applicable_b3112_provisions_met, 'applicable_asme_or_astm_test_standard_met': applicable_asme_or_astm_test_standard_met, 'applicable_ferrite_criteria_met': applicable_ferrite_criteria_met}
    if any((value is not None and type(value) is not bool for value in (*sources, *checks.values()))):
        raise ValueError('Applicability and evidence must be bool or None')
    clause = {MaterialTest.TENSILE: 'IP-10.11(a)', MaterialTest.CHARPY_IMPACT: 'IP-10.11(a)', MaterialTest.BEND: 'IP-10.11(a)', MaterialTest.CHEMISTRY: 'IP-10.11(b)', MaterialTest.FERRITE: 'IP-10.11(c)'}[test]
    if True not in sources:
        if None in sources:
            return MaterialTestReview(test, subject_id, None, (_finding('test_applicability_established', 'IP-10.11', None, _piping_reference_rc3('rc3:b3112.ip1011_material_testing:83:77')),))
        return MaterialTestReview(test, subject_id, False, (Finding('supplemental_test_required', clause, 'not_applicable', _piping_reference_rc3('rc3:b3112.ip1011_material_testing:86:76')),))
    if test is MaterialTest.FERRITE:
        checks = {'test_performed': performed, 'applicable_ferrite_criteria_met': applicable_ferrite_criteria_met}
    else:
        del checks['applicable_ferrite_criteria_met']
    findings = tuple((_finding(name, clause, value, 136) for name, value in checks.items()))
    return MaterialTestReview(test, subject_id, True, findings)

def _validate_material_inputs(subject_id, applicability):
    if type(applicability) is not TestApplicability or isinstance(subject_id, Enum):
        raise ValueError('Provide native TestApplicability and a subject string outside Enum domains')

def _material_call(wrapper, inputs, args):
    from collections.abc import Mapping
    from .enum_contracts import coerce_enum
    if wrapper != 'review_ip_material_test':
        return None
    if not isinstance(inputs, Mapping) or not isinstance(args, (tuple, list)) or len(args) > 1:
        raise ValueError('Material-test wrapper requires one test selector and keyword inputs')
    values = dict(inputs)
    if args:
        if 'test' in values:
            raise ValueError('Material-test selector was supplied twice')
        test = args[0]
    else:
        if 'test' not in values:
            raise ValueError('Material-test selector is required')
        test = values.pop('test')
    return (coerce_enum(MaterialTest, test, field='test'), values)

def _validate_material_links(rows, expected, codec):
    from collections.abc import Mapping
    if not isinstance(rows, (tuple, list)) or not rows:
        raise ValueError('Stored material test lacks its linked rule evidence')
    allowed = {codec.dumps(finding) for finding in expected.findings}
    fields = set(MaterialTestReview.__dataclass_fields__)
    ids = set()
    for row in rows:
        requirement = row.get('requirement') if isinstance(row, Mapping) else None
        key = requirement.get('id') if isinstance(requirement, Mapping) else None
        if not isinstance(key, str) or isinstance(key, Enum) or (not key.strip()) or (key in ids):
            raise ValueError('Stored material-test linked requirement has an invalid identity')
        ids.add(key)
        if not any((group in row for group in ('findings', 'calculated_values'))):
            raise ValueError('Stored material-test link omits its result values')
        if 'findings' in row:
            linked = row['findings']
            if not isinstance(linked, (tuple, list)) or not linked or any((codec.dumps(f) not in allowed for f in linked)):
                raise ValueError('Stored material-test linked findings contradict the native review')
        if 'calculated_values' in row:
            values = row['calculated_values']
            if not isinstance(values, Mapping) or not values or any((name not in fields | {'review'} or codec.dumps(value) != codec.dumps(expected if name == 'review' else getattr(expected, name)) for name, value in values.items())):
                raise ValueError('Stored material-test linked values contradict the native review')

def validate_stored_case(case):
    """Replay the existing material-test wrapper with its exact selector contract."""
    from collections.abc import Mapping
    from inspect import signature
    from .codec import native_codec
    payload = case.get('result')
    resolved = _material_call(case.get('wrapper'), case.get('inputs'), case.get('args', ()))
    if resolved is None:
        if isinstance(payload, Mapping) and isinstance(payload.get('review'), MaterialTestReview):
            raise ValueError('Material-test result is paired with the wrong stored operation')
        return
    if case.get('clause_id') != 'IP-10.11' or case.get('provider_bindings') or (not isinstance(payload, Mapping)):
        raise ValueError('Stored material test has the wrong clause/result/provider roles')
    test, values = resolved
    try:
        signature(review_material_test).bind(test, **values)
    except TypeError as exc:
        raise ValueError('Stored material-test inputs do not match the callable') from exc
    expected = review_material_test(test, **values)
    codec = native_codec()
    if codec.dumps(payload.get('review')) != codec.dumps(expected) or codec.dumps(payload.get('findings')) != codec.dumps(expected.findings):
        raise ValueError('Stored material-test native result/findings contradict declared inputs')
    _validate_material_links(payload.get('rule_evidence'), expected, codec)
    sources = payload.get('source_lines')
    if not isinstance(sources, (tuple, list)) or not any((isinstance(line, Mapping) and type(line.get('pdf_page')) is int and (line['pdf_page'] == _piping_reference_rc3('rc3:b3112.ip1011_material_testing:173:96')) for line in sources)):
        raise ValueError('Stored material test lacks its applicable source page')
