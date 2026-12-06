"""Pipeline fittings and welded fabricated components under PL-2.2.4."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from .enum_contracts import coerce_enum
from dataclasses import dataclass, fields
from enum import Enum
from .ip34_design_evidence import Finding

class FittingKind(str, Enum):
    BUTT_WELD = 'butt_weld'
    SOCKET_WELD = 'socket_weld'
    SPECIAL_DIMENSIONS = 'special_dimensions'
    FABRICATED_STEEL_BRANCH = 'fabricated_steel_branch'
    MECHANICAL_HOT_TAP = 'mechanical_hot_tap'
    MSS_SP97_BRANCH = 'mss_sp97_branch'

def _finding(field, paragraph, value):
    if value is not None and type(value) is not bool:
        raise ValueError(f'{field} must be bool or None')
    return Finding(field, 'PL-2.2.4' + paragraph, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], 139)

@owned_record
@dataclass(frozen=True)
class FittingEvidence:
    standard: str | None = None
    conforms_to_standard: bool | None = None
    ratings_based_on_same_or_equivalent_pipe_stress: bool | None = None
    burst_strength_at_least_computed_pipe_strength: bool | None = None
    special_fitting_requirements_per_pl226: bool | None = None
    branch_design_per_pl23_and_pl24: bool | None = None
    designed_for_operating_pressure_and_temperature: bool | None = None

def review_fitting(kind: FittingKind | str, evidence: FittingEvidence) -> tuple[Finding, ...]:
    """Use the fitting category and documented design or test evidence."""
    kind = coerce_enum(FittingKind, kind, field='kind')
    for field in fields(evidence):
        value = getattr(evidence, field.name)
        if field.name != 'standard' and value is not None and (type(value) is not bool):
            raise ValueError(f'{field.name} must be bool or None')
    if evidence.standard is not None and (type(evidence.standard) is not str or not evidence.standard.strip()):
        raise ValueError('standard must be a nonempty designation')
    standard_rules = {FittingKind.BUTT_WELD: ('(a)(1)', ('ASME B16.9', 'MSS SP-75')), FittingKind.SOCKET_WELD: ('(a)(2)', ('ASME B16.11',)), FittingKind.MSS_SP97_BRANCH: ('(c)(3)', ('MSS SP-97',))}
    if kind in standard_rules:
        paragraph, allowed = standard_rules[kind]
        standard_ok = None if evidence.standard is None else evidence.standard in allowed
        findings = [_finding('standard_permitted', paragraph, standard_ok), _finding('conforms_to_standard', paragraph, evidence.conforms_to_standard)]
        if kind is FittingKind.BUTT_WELD:
            findings.extend((_finding('ratings_based_on_same_or_equivalent_pipe_stress', paragraph, evidence.ratings_based_on_same_or_equivalent_pipe_stress), _finding('burst_strength_at_least_computed_pipe_strength', paragraph, evidence.burst_strength_at_least_computed_pipe_strength)))
        return tuple(findings)
    field, paragraph = {FittingKind.SPECIAL_DIMENSIONS: ('special_fitting_requirements_per_pl226', '(b)'), FittingKind.FABRICATED_STEEL_BRANCH: ('branch_design_per_pl23_and_pl24', '(c)(1)'), FittingKind.MECHANICAL_HOT_TAP: ('designed_for_operating_pressure_and_temperature', '(c)(2)')}[kind]
    return (_finding(field, paragraph, getattr(evidence, field)),)

@owned_record
@dataclass(frozen=True)
class WeldedComponentEvidence:
    assembly_of_pipe_and_fittings_joined_by_girth_welds: bool
    welding_procedures_and_operators_qualified_per_gr324: bool | None = None
    branch_connections_present: bool | None = None
    branch_design_per_pl23_and_pl24: bool | None = None
    bpvc_viii_1_prefabricated_unit_requirements_apply: bool | None = None
    bpvc_viii_1_design_construction_and_test_met: bool | None = None
    prefabricated_unit: bool | None = None
    pressure_test_at_system_test_pressure_passed: bool | None = None
    pressure_test_before_installation_or_during_system_test: bool | None = None
    installed_in_existing_system: bool | None = None
    pressure_test_before_installation: bool | None = None
    complete_system_test_after_installation: bool | None = None

def review_welded_component(evidence: WeldedComponentEvidence) -> tuple[Finding, ...]:
    """Review a special welded component and, when applicable, its test timing."""
    for field in fields(evidence):
        value = getattr(evidence, field.name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field.name} must be bool or None')
    girth_assembly = evidence.assembly_of_pipe_and_fittings_joined_by_girth_welds
    if type(girth_assembly) is not bool:
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl224_fittings:101:25'))
    findings = []
    if girth_assembly:
        findings.append(Finding('special_welded_component_requirements', 'PL-2.2.4(d)(1)', 'not_applicable', 139))
    for applies, field, paragraph in ((True, 'welding_procedures_and_operators_qualified_per_gr324', '(d)(2)'), (evidence.branch_connections_present, 'branch_design_per_pl23_and_pl24', '(d)(3)'), (evidence.bpvc_viii_1_prefabricated_unit_requirements_apply, 'bpvc_viii_1_design_construction_and_test_met', '(d)(4)'), (evidence.prefabricated_unit, 'pressure_test_at_system_test_pressure_passed', '(d)(5)'), (evidence.prefabricated_unit, 'pressure_test_before_installation_or_during_system_test', '(d)(5)')):
        if girth_assembly or applies is False:
            findings.append(Finding(field, 'PL-2.2.4' + paragraph, 'not_applicable', 139))
        else:
            findings.append(_finding(field, paragraph, getattr(evidence, field) if applies else None))
    applicability = (evidence.prefabricated_unit, evidence.installed_in_existing_system)
    if girth_assembly or False in applicability:
        findings.append(Finding('existing_system_installation_test_timing', 'PL-2.2.4(d)(5)', 'not_applicable', 139))
    else:
        timing = (evidence.pressure_test_before_installation, evidence.complete_system_test_after_installation)
        acceptable = True if True in timing else None if None in timing else False
        findings.append(_finding('existing_system_installation_test_timing', '(d)(5)', acceptable if all(applicability) else None))
    return tuple(findings)
