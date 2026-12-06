"""Evidence reviews for IP-10 examination responsibilities and methods."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .ip34_design_evidence import Finding
_PROCEDURE = _piping_reference('b3112.ip104_examination_methods:5:13')
_RESPONSIBILITIES = _piping_reference('b3112.ip104_examination_methods:12:20')
_PREOPERATION = _piping_reference('b3112.ip104_examination_methods:22:16')
_METHODS = _piping_reference('b3112.ip104_examination_methods:36:11')
_VT_GENERAL = _piping_reference('b3112.ip104_examination_methods:43:14')
_VT_WELD = _piping_reference('b3112.ip104_examination_methods:50:11')
_VT_BRAZE = _piping_reference('b3112.ip104_examination_methods:61:12')
_RT_REFERENCES = {'steel_fusion_weld': 'astm_e390_referenced', 'aluminum_fusion_weld': 'astm_e1648_referenced'}

def _review(checks, evidence):
    evidence = {} if evidence is None else evidence
    unknown = evidence.keys() - {field for field, _, _ in checks}
    if unknown:
        raise ValueError(f'Unknown or inapplicable examination evidence: {sorted(unknown)}')
    findings = []
    for field, clause, page in checks:
        value = evidence.get(field)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')
        status = {True: 'met', False: 'not_met', None: 'needs_evidence'}[value]
        findings.append(Finding(field, clause, status, page))
    return tuple(findings)

def review_examination_procedure(*, evidence=None) -> tuple[Finding, ...]:
    """Review the written procedure and employer's qualification records."""
    return _review(_PROCEDURE, evidence)

def review_inspection_responsibilities(*, evidence=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    return _review([(field, clause, _piping_reference_rc3('rc3:b3112.ip104_examination_methods:44:36')) for field, clause in _RESPONSIBILITIES], evidence)

def review_preoperation_examination(*, post_heat_treatment_nde_applies=None, welded_branch_pad_or_saddle_added=None, evidence=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    checks = [(field, clause, _piping_reference_rc3('rc3:b3112.ip104_examination_methods:52:30')) for field, clause in _PREOPERATION]
    conditional = ((post_heat_treatment_nde_applies, 'post_heat_treatment_nde_applicability', 'final_nde_after_all_heat_treatment', 'IP-10.4(a)'), (welded_branch_pad_or_saddle_added, 'welded_branch_reinforcement_applicability', 'pressure_weld_examination_and_needed_repairs_before_reinforcement', 'IP-10.4(b)'))
    findings = []
    for applies, applicability_field, evidence_field, clause in conditional:
        if applies is not None and type(applies) is not bool:
            raise ValueError(f'{applicability_field} must be bool or None')
        if applies is True:
            checks.append((evidence_field, clause, _piping_reference_rc3('rc3:b3112.ip104_examination_methods:64:51')))
        elif applies is False:
            findings.append(Finding(evidence_field, clause, 'not_applicable', 128))
        else:
            findings.append(Finding(applicability_field, clause, 'needs_evidence', 128))
    return _review(checks, evidence) + tuple(findings)

def review_examination_method(method, *, subject=None, evidence=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    if method == 'special':
        if subject is not None:
            raise ValueError('subject applies to VT and RT only')
        checks = _piping_reference('b3112.ip104_examination_methods:135:17')
        return _review(checks, evidence)
    if method not in _METHODS:
        raise ValueError('Use VT, RT, PT, MT, or special')
    field, clause = _METHODS[method]
    checks = [(field, clause, _piping_reference_rc3('rc3:b3112.ip104_examination_methods:87:30'))]
    if method == 'VT':
        routes = {'installation': (), 'weldment': _VT_WELD, 'brazement': _VT_BRAZE}
        if subject not in routes:
            raise ValueError(_piping_reference_rc3('rc3:b3112.ip104_examination_methods:91:29'))
        checks.extend(((field, clause + item, _piping_reference_rc3('rc3:b3112.ip104_examination_methods:92:45')) for field, item in _VT_GENERAL + routes[subject]))
    elif method == 'RT':
        if subject in _RT_REFERENCES:
            checks.append((_RT_REFERENCES[subject], clause, _piping_reference_rc3('rc3:b3112.ip104_examination_methods:95:60')))
        elif subject != 'other':
            raise ValueError('RT subject must be steel_fusion_weld, aluminum_fusion_weld, or other')
    elif subject is not None:
        raise ValueError('subject applies to VT and RT only')
    return _review(checks, evidence)

def review_weld_acceptance_geometry(*, evidence=None, single_groove_root_concavity_thicknesses=None) -> tuple[Finding, ...]:
    """Review geometry evidence and optional single-groove root concavity measurements.

    Supply the remaining weld thickness followed by both member thicknesses
    in consistent units.
    """
    if single_groove_root_concavity_thicknesses is not None:
        from .pl1_scope import _measurement
        remaining, first, second = single_groove_root_concavity_thicknesses
        remaining = _measurement(remaining, 'remaining weld thickness', 0)
        first = _measurement(first, 'first member thickness', 0)
        second = _measurement(second, 'second member thickness', 0)
        if remaining is None or first in (None, _piping_reference_rc3('rc3:b3112.ip104_examination_methods:118:48')) or second in (None, _piping_reference_rc3('rc3:b3112.ip104_examination_methods:118:71')):
            raise ValueError('Supply remaining weld thickness and two positive member thicknesses')
        field = 'root_concavity_preserves_thinner_member_thickness'
        evidence = dict(evidence or {})
        meets = remaining >= min(first, second)
        if evidence.get(field) is not None and evidence[field] is not meets:
            raise ValueError('Root concavity thickness evidence conflicts with the measurements')
        evidence[field] = meets
    return _review(_piping_reference('b3112.ip104_examination_methods:183:19'), evidence)

def butt_groove_reinforcement_height(adjacent_surface_heights):
    """Calculate IP-10.4.4 note (5) height from one surface pair in consistent units."""
    from .pl1_scope import _measurement
    first, second = adjacent_surface_heights
    heights = tuple((_measurement(value, 'adjacent surface height', 0) for value in (first, second)))
    if None in heights:
        raise ValueError('Both adjacent surface heights are required')
    return min(heights)
