"""Review test evidence routed by GR-3.10."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .ip34_design_evidence import Finding
from collections.abc import Mapping
TEST_REQUIREMENTS = _piping_reference('b3112.gr310_testing:6:20')
RELATED_TEST_APIS = _piping_reference('b3112.gr310_testing:18:20')

def review_fabrication_test(test_kind, *, evidence=None, route=None) -> tuple[Finding, ...]:
    """Review one applicable test. Supply conformance evidence for each referenced requirement."""
    if not isinstance(test_kind, str) or test_kind not in TEST_REQUIREMENTS:
        raise ValueError(f'Unknown GR-3.10 test kind: {test_kind!r}')
    paragraph, fields = TEST_REQUIREMENTS[test_kind]
    clause, page = (f'GR-3.10({paragraph})', _piping_reference_rc3('rc3:b3112.gr310_testing:18:44'))
    if route is not None:
        if not isinstance(route, Mapping):
            raise ValueError('Fabrication route must be a mapping')
        if route.get('test_kind') != test_kind or route.get('clause_id') != clause:
            raise ValueError(f'Route does not correspond to {test_kind}')
        declared = route.get('evidence_fields')
        if not isinstance(declared, (tuple, list)) or tuple(declared) != fields:
            raise ValueError(f'Route must retain the required evidence inventory for {test_kind}')
        if type(route.get('pdf_page')) is not int or route['pdf_page'] != page:
            raise ValueError('Fabrication route must retain the printed 2014 source page')
    evidence = {} if evidence is None else evidence
    if not isinstance(evidence, Mapping) or any((not isinstance(key, str) for key in evidence)):
        raise ValueError('Fabrication evidence requires a mapping with text keys')
    unknown = set(evidence).difference(fields)
    if unknown:
        raise ValueError(f"{_piping_reference_rc3('rc3:b3112.gr310_testing:32:27:f0')}{test_kind}: {sorted(unknown)}")
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    findings = []
    for field in fields:
        value = evidence.get(field)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')
        findings.append(Finding(field, clause, statuses[value], page))
    return tuple(findings)
