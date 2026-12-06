"""Construction combustion-prevention evidence under PL-3.9."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from dataclasses import dataclass, fields
from .ip34_design_evidence import Finding

@owned_record
@dataclass(frozen=True)
class CombustionPreventionEvidence:
    welding_or_torch_cutting: bool | None = None
    hydrogen_leakage_into_work_area_eliminated: bool | None = None
    placing_pipeline_in_service: bool | None = None
    air_displaced: bool | None = None
    inert_gas_separated_air_and_hydrogen: bool | None = None
    hydrogen_flow_uninterrupted_until_air_and_inert_gas_removed: bool | None = None
    vented_gas_monitored: bool | None = None
    vent_closed_before_substantial_hydrogen_release: bool | None = None
    dead_legs_cannot_be_swept: bool | None = None
    unswept_dead_legs_pressure_purged: bool | None = None
    open_air_ignition_could_cause_injury_or_damage: bool | None = None
    accidental_ignition_precautions_taken: bool | None = None

def review_combustion_prevention(evidence: CombustionPreventionEvidence) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    for field in fields(evidence):
        value = getattr(evidence, field.name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field.name} must be bool or None')
    commissioning = evidence.placing_pipeline_in_service
    checks = (('hydrogen_leakage_into_work_area_eliminated', _piping_reference_rc3('rc3:b3112.pl39_combustion_prevention:34:55'), (evidence.welding_or_torch_cutting,)), ('air_displaced', _piping_reference_rc3('rc3:b3112.pl39_combustion_prevention:35:26'), (commissioning,)), ('inert_gas_separated_air_and_hydrogen', _piping_reference_rc3('rc3:b3112.pl39_combustion_prevention:36:49'), (commissioning,)), ('hydrogen_flow_uninterrupted_until_air_and_inert_gas_removed', _piping_reference_rc3('rc3:b3112.pl39_combustion_prevention:37:72'), (commissioning,)), ('vented_gas_monitored', _piping_reference_rc3('rc3:b3112.pl39_combustion_prevention:38:33'), (commissioning,)), ('vent_closed_before_substantial_hydrogen_release', _piping_reference_rc3('rc3:b3112.pl39_combustion_prevention:39:60'), (commissioning,)), ('unswept_dead_legs_pressure_purged', _piping_reference_rc3('rc3:b3112.pl39_combustion_prevention:40:46'), (commissioning, evidence.dead_legs_cannot_be_swept)), ('accidental_ignition_precautions_taken', _piping_reference_rc3('rc3:b3112.pl39_combustion_prevention:41:50'), (evidence.open_air_ignition_could_cause_injury_or_damage,)))
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    return tuple((Finding(field, f'PL-3.9.{paragraph}', 'not_applicable' if False in conditions else statuses[getattr(evidence, field) if all(conditions) else None], 158) for field, paragraph, conditions in checks))
