"""Commissioning, startup readiness and permanent records under PL-3.11."""
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from .ip34_design_evidence import Finding

@owned_record
@dataclass(frozen=True)
class CommissioningEvidence:
    written_commissioning_procedures: bool | None = None
    isolation_and_operational_handover_considered: bool | None = None
    procedures_devices_and_fluids_compatible: bool | None = None
    additional_cleaning_and_drying_need_considered: bool | None = None
    all_monitoring_control_and_safety_systems_function_tested: bool | None = None
    final_valve_test_before_hydrogen_considered: bool | None = None

@owned_record
@dataclass(frozen=True)
class StartupEvidence:
    written_procedures_prepared_before_hydrogen_introduction: bool | None = None
    procedures_require_all_prestart_conditions: bool | None = None
    mechanically_complete_and_operational: bool | None = None
    functional_tests_performed_and_accepted: bool | None = None
    necessary_safety_systems_operational: bool | None = None
    operating_procedures_available: bool | None = None
    communications_system_established: bool | None = None
    system_transferred_to_operating_personnel: bool | None = None

@owned_record
@dataclass(frozen=True)
class PermanentRecordEvidence:
    cleaning_and_drying_procedures: bool | None = None
    cleaning_and_drying_results: bool | None = None
    pipeline_monitoring_function_test_records: bool | None = None
    control_equipment_system_records: bool | None = None
    completed_prestart_checklist: bool | None = None

def _review(evidence, rules):
    findings = []
    for field, paragraph in rules:
        value = getattr(evidence, field)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')
        negative = 'recommendation_not_met' if field == 'final_valve_test_before_hydrogen_considered' else 'not_met'
        findings.append(Finding(field, f'PL-3.11.{paragraph}', {True: 'met', False: negative, None: 'needs_evidence'}[value], 159))
    return tuple(findings)

def review_commissioning(evidence: CommissioningEvidence) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    return _review(evidence, _piping_reference('b3112.pl311_commissioning:57:29'))

def review_startup(evidence: StartupEvidence) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    return _review(evidence, _piping_reference('b3112.pl311_commissioning:69:29'))

def review_permanent_records(evidence: PermanentRecordEvidence) -> tuple[Finding, ...]:
    """Each input attests the identified record is maintained as a permanent record."""
    return _review(evidence, _piping_reference('b3112.pl311_commissioning:83:29'))
