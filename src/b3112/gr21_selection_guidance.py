"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference
from .gr52_operations import _both_conditions, _work_control_finding
from collections.abc import Mapping
SELECTION_CONSIDERATIONS = _piping_reference('b3112.gr21_selection_guidance:6:27')

def review_material_selection_guidance(*, hydrogen_service=None, applicability=None, evidence=None):
    """See the public API and extraction documentation."""
    if hydrogen_service is not None and type(hydrogen_service) is not bool:
        raise ValueError('hydrogen_service must be bool or None')
    applicability = {} if applicability is None else applicability
    evidence = {} if evidence is None else evidence
    if not isinstance(applicability, Mapping) or not isinstance(evidence, Mapping):
        raise ValueError('Consideration applicability/evidence require mappings')
    if any((not isinstance(key, str) or not key for key in (*applicability, *evidence))):
        raise ValueError('Material consideration keys must be nonempty text')
    known = {field for fields in SELECTION_CONSIDERATIONS.values() for field in fields}
    unknown = (applicability.keys() | evidence.keys()) - known
    if unknown:
        raise ValueError(f'Unknown material considerations: {sorted(unknown)}')
    return tuple((_work_control_finding(field, f'GR-2.1({paragraph})({index})', _both_conditions(hydrogen_service, applicability.get(field)), evidence.get(field), advisory=True, page=29) for paragraph, fields in SELECTION_CONSIDERATIONS.items() for index, field in enumerate(fields, 1)))
