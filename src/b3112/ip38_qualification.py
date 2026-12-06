"""Source-linked qualification evidence checks for IP-3.8.1–3.8.3."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from .enum_contracts import coerce_enum
from dataclasses import dataclass, fields
from enum import Enum
from .ip34_design_evidence import Finding

class Method(str, Enum):
    SERVICE_HISTORY = 'service_history'
    EXPERIMENTAL_STRESS = 'experimental_stress'
    PROOF_TEST = 'proof_test'
    DETAILED_STRESS = 'detailed_stress'

class ProofStandard(str, Enum):
    B16_9 = 'ASME B16.9'
    SP_97 = 'MSS SP-97'
    HGV_4_10 = 'CSA HGV 4.10'
    UG_101 = 'ASME BPVC VIII-1 UG-101'

@owned_record
@dataclass(frozen=True)
class Substantiation:
    method: Method
    evidence_id: str
    method_conditions_met: bool | None = None
    proof_standard: ProofStandard | None = None
    ix1a_substitution_satisfied: bool | None = None
    creep_considerations_addressed: bool | None = None

@owned_record
@dataclass(frozen=True)
class Qualification:
    code_consistent_calculations: bool | None = None
    applicable_load_effects_and_thermal_shock_addressed: bool | None = None
    owner_review_documentation_available: bool | None = None
    methods: tuple[Substantiation, ...] = ()
    interpolation_or_material_analogy_used: bool | None = None
    design_engineer_basis_documented: bool | None = None

@owned_record
@dataclass(frozen=True)
class QualificationReview:
    status: str
    findings: tuple[Finding, ...]
    clause: str
    accepted_evidence_ids: tuple[str, ...] = ()

def _validate_qualification(evidence, *, listed_per_ip31, mixed_pressure_parts):
    if type(listed_per_ip31) is not bool or type(mixed_pressure_parts) is not bool:
        raise ValueError('Scope flags must be boolean')
    if evidence is None and listed_per_ip31:
        return
    if type(evidence) is not Qualification:
        raise ValueError('evidence must be native Qualification')
    for field in fields(Qualification):
        if field.name == 'methods':
            continue
        value = getattr(evidence, field.name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field.name} must be bool or None')
    if not isinstance(evidence.methods, (tuple, list)):
        raise ValueError('methods must be a sequence of native Substantiation')
    ids = set()
    for item in evidence.methods:
        if type(item) is not Substantiation:
            raise ValueError('methods must contain native Substantiation')
        coerce_enum(Method, item.method, field='method')
        if type(item.evidence_id) is not str or not item.evidence_id.strip() or item.evidence_id in ids:
            raise ValueError('Substantiation IDs must be nonempty native strings and unique')
        ids.add(item.evidence_id)
        if item.proof_standard is not None:
            coerce_enum(ProofStandard, item.proof_standard, field='proof_standard')
        for name in ('method_conditions_met', 'ix1a_substitution_satisfied', 'creep_considerations_addressed'):
            value = getattr(item, name)
            if value is not None and type(value) is not bool:
                raise ValueError(f'{name} must be bool or None')

def review_qualification(evidence: Qualification, *, listed_per_ip31: bool=False, mixed_pressure_parts: bool=False) -> QualificationReview:
    _validate_qualification(evidence, listed_per_ip31=listed_per_ip31, mixed_pressure_parts=mixed_pressure_parts)
    if listed_per_ip31:
        return QualificationReview('ip31_listed_route', (), 'IP-3.8.1')
    clause = 'IP-3.8.3' if mixed_pressure_parts else 'IP-3.8.2'
    checks = []

    def add(field, source, value):
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')
        checks.append(Finding(field, source, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], 106))
    for field in ('code_consistent_calculations', 'applicable_load_effects_and_thermal_shock_addressed', 'owner_review_documentation_available'):
        add(field, 'IP-3.8.2', getattr(evidence, field))
    used = evidence.interpolation_or_material_analogy_used
    if used is not None and type(used) is not bool:
        raise ValueError('interpolation_or_material_analogy_used must be bool or None')
    if used is True:
        add('design_engineer_basis_documented', 'IP-3.8.2(e)', evidence.design_engineer_basis_documented)
    elif used is None:
        add('interpolation_or_material_analogy_used', 'IP-3.8.2(e)', None)
    mandatory_count = len(checks)
    method_outcomes = []
    accepted = []
    ids = set()
    sources = dict(zip(Method, ('a', 'b', 'c', 'd'), strict=True))
    for item in evidence.methods:
        method = coerce_enum(Method, item.method, field='method')
        if not item.evidence_id.strip() or item.evidence_id in ids:
            raise ValueError('Substantiation IDs must be nonempty and unique')
        ids.add(item.evidence_id)
        source = f'IP-3.8.2({sources[method]})'
        start = len(checks)
        add(item.evidence_id, source, item.method_conditions_met)
        if method is Method.PROOF_TEST:
            if item.proof_standard is not None:
                coerce_enum(ProofStandard, item.proof_standard, field='proof_standard')
            add(item.evidence_id + ':proof_standard', source, True if item.proof_standard else None)
        if method is Method.DETAILED_STRESS:
            add(item.evidence_id + ':ix1a_where_applicable', source, item.ix1a_substitution_satisfied)
            add(item.evidence_id + ':creep_where_applicable', source, item.creep_considerations_addressed)
        states = {finding.status for finding in checks[start:]}
        outcome = 'not_met' if 'not_met' in states else 'needs_evidence' if 'needs_evidence' in states else 'met'
        method_outcomes.append(outcome)
        if outcome == 'met':
            accepted.append(item.evidence_id)
    method_ok = True if accepted else None if not method_outcomes or 'needs_evidence' in method_outcomes else False
    add('at_least_one_substantiation', _piping_reference_rc3('rc3:b3112.ip38_qualification:141:39'), method_ok)
    governing = {finding.status for finding in (*checks[:mandatory_count], checks[-_piping_reference_rc3('rc3:b3112.ip38_qualification:142:83')])}
    status = 'not_met' if 'not_met' in governing else 'needs_evidence' if 'needs_evidence' in governing else 'ready_for_owner_review'
    return QualificationReview(status, tuple(checks), clause, tuple(accepted))

def validate_stored_case(case):
    """See the public API and extraction documentation."""
    if case.get('wrapper') != 'review_ip_component_qualification':
        return
    from collections.abc import Mapping
    from .codec import native_codec
    inputs, payload = (case.get('inputs'), case.get('result'))
    if not isinstance(inputs, Mapping) or not isinstance(payload, Mapping) or case.get('args') or case.get('provider_bindings') or ('evidence' not in inputs) or set(inputs) - {'evidence', 'listed_per_ip31', 'mixed_pressure_parts'}:
        raise ValueError('Stored component qualification has invalid input/result shape')
    expected = review_qualification(**inputs)
    clauses = {'IP-3.8.2', 'IP-3.8.3'} if expected.clause == 'IP-3.8.3' else {expected.clause}
    if case.get('clause_id') not in clauses or not isinstance(payload.get('source_lines'), Mapping) or set(payload['source_lines']) != clauses or (native_codec().dumps(payload.get('review')) != native_codec().dumps(expected)):
        raise ValueError('Stored component qualification contradicts its facts, methods or source scope')
