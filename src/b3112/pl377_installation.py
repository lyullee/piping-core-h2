"""Steel pipeline installation evidence checks under PL-3.7.7."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from dataclasses import dataclass, fields
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension

@owned_record
@dataclass(frozen=True)
class InstallationEvidence:
    handling_equipment_and_operations_protect_pipe: bool | None = None
    pipe_fits_ditch_without_external_holding_force: bool | None = None
    long_welded_sections_lowered: bool | None = None
    lowering_avoids_jerks_kinks_and_permanent_bends: bool | None = None
    backfill_provides_firm_support: bool | None = None
    large_rocks_in_backfill: bool | None = None
    coating_protected_from_rocks_and_debris: bool | None = None
    trench_flooded_for_consolidation: bool | None = None
    pipe_retained_firm_bearing_during_flooding: bool | None = None
    equipment_selection_protects_pipe: bool | None = None
    handling_protects_pipe: bool | None = None
    hauling_protects_pipe: bool | None = None
    unloading_protects_pipe: bool | None = None
    placing_protects_pipe: bool | None = None

def operating_hoop_stress_percent_of_smys(*, operating_hoop_stress, smys):
    """See the public API and extraction documentation."""
    hoop = _dimension(operating_hoop_stress, _piping_reference_rc3('rc3:b3112.pl377_installation:31:45'), allow_zero=True)
    strength = _dimension(smys, 'SMYS')
    return 100 * hoop / strength

def review_installation(evidence: InstallationEvidence, *, operating_hoop_stress, smys) -> tuple[Finding, ...]:
    """Review handling, lowering and backfill for one installed section."""
    stress_percent = operating_hoop_stress_percent_of_smys(operating_hoop_stress=operating_hoop_stress, smys=smys)
    for field in fields(evidence):
        value = getattr(evidence, field.name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field.name} must be bool or None')
    ditch_applies = stress_percent >= 20
    checks = (('handling_equipment_and_operations_protect_pipe', '(a)', True), ('pipe_fits_ditch_without_external_holding_force', '(b)', ditch_applies), ('lowering_avoids_jerks_kinks_and_permanent_bends', '(b)', evidence.long_welded_sections_lowered if ditch_applies else False), ('backfill_provides_firm_support', '(c)(1)', True), ('coating_protected_from_rocks_and_debris', '(c)(2)', evidence.large_rocks_in_backfill), ('pipe_retained_firm_bearing_during_flooding', '(c)(3)', evidence.trench_flooded_for_consolidation))
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    findings = tuple((Finding(field, 'PL-3.7.7' + suffix, 'not_applicable' if applies is False else statuses[getattr(evidence, field) if applies else None], 157) for field, suffix, applies in checks))
    detailed_evidence = {'equipment_selection_protects_pipe': evidence.equipment_selection_protects_pipe, 'handling_protects_pipe': evidence.handling_protects_pipe, 'hauling_protects_pipe': evidence.hauling_protects_pipe, 'unloading_protects_pipe': evidence.unloading_protects_pipe, 'placing_protects_pipe': evidence.placing_protects_pipe}
    values = set(detailed_evidence.values())
    if values == {None}:
        return findings
    if evidence.handling_equipment_and_operations_protect_pipe is not None:
        raise ValueError('Supply either aggregate or individual pipe handling evidence')
    clause = 'PL-3.7.7(a)'
    overall = False if False in values else None if None in values else True
    return (Finding(findings[_piping_reference_rc3('rc3:b3112.pl377_installation:80:25')].field, clause, statuses[overall], _piping_reference_rc3('rc3:b3112.pl377_installation:80:62')), *findings[_piping_reference_rc3('rc3:b3112.pl377_installation:81:18'):], *(Finding(field, clause, statuses[value], _piping_reference_rc3('rc3:b3112.pl377_installation:82:50')) for field, value in detailed_evidence.items()))
