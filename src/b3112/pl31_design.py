"""See the public API and extraction documentation."""
from .provenance import owned_record
from dataclasses import dataclass, fields
from fractions import Fraction
from .ip34_design_evidence import Finding
from .pl25_thermal import _exact

@owned_record
@dataclass(frozen=True)
class OperatingEnvelope:
    minimum_temperature: Fraction
    maximum_temperature: Fraction
    minimum_pressure: Fraction
    maximum_pressure: Fraction

@owned_record
@dataclass(frozen=True)
class DesignEvidence:
    recorded_data_and_air_ground_extremes_considered: bool | None = None
    additional_stress_conditions_present: bool | None = None
    additional_stresses_addressed: bool | None = None
    hydrogen_gas_quality_considered: bool | None = None
    gas_composition_concern: bool | None = None
    additives_used: bool | None = None
    additive_composition_concern: bool | None = None
    adverse_gas_component_effects_controlled_or_minimized: bool | None = None
    additive_material_degradation_investigated: bool | None = None
    building_density_survey_completed: bool | None = None
    occupied_buildings_in_proposed_pipeline_impact_area: bool | None = None
    full_risk_assessment_per_pl35: bool | None = None

@owned_record
@dataclass(frozen=True)
class DesignReview:
    combined_envelope: OperatingEnvelope
    temperature_difference: Fraction
    pressure_difference: Fraction
    findings: tuple[Finding, ...]

def review_design_conditions(*, operation: OperatingEnvelope, pressure_test: OperatingEnvelope, evidence: DesignEvidence) -> DesignReview:
    """Review one segment. Use the same units and pressure datum for both envelopes."""
    envelopes = []
    for envelope in (operation, pressure_test):
        low_t, high_t, low_p, high_p = (_exact(getattr(envelope, field.name)) for field in fields(OperatingEnvelope))
        if low_t > high_t or low_p > high_p:
            raise ValueError('Envelope minimum must not exceed its maximum')
        envelopes.append(OperatingEnvelope(low_t, high_t, low_p, high_p))
    combined = OperatingEnvelope(min((e.minimum_temperature for e in envelopes)), max((e.maximum_temperature for e in envelopes)), min((e.minimum_pressure for e in envelopes)), max((e.maximum_pressure for e in envelopes)))
    for field in fields(evidence):
        value = getattr(evidence, field.name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field.name} must be bool or None')
    if evidence.additives_used is False and evidence.additive_composition_concern is True:
        raise ValueError('An additive composition concern requires an additive')
    additive_concern = False if evidence.additives_used is False else evidence.additive_composition_concern
    concerns = (evidence.gas_composition_concern, additive_concern)
    gas_controls_apply = True if True in concerns else None if None in concerns else False
    findings = []
    for field, clause, applies, recommendation in (('recorded_data_and_air_ground_extremes_considered', 'PL-3.1.1', True, False), ('additional_stresses_addressed', 'PL-3.1.1', evidence.additional_stress_conditions_present, False), ('hydrogen_gas_quality_considered', 'PL-3.1.2', True, False), ('adverse_gas_component_effects_controlled_or_minimized', 'PL-3.1.2', gas_controls_apply, False), ('additive_material_degradation_investigated', 'PL-3.1.2(b)', evidence.additives_used, True), ('building_density_survey_completed', 'PL-3.1.3(a)', True, False), ('full_risk_assessment_per_pl35', 'PL-3.1.3(b)', evidence.occupied_buildings_in_proposed_pipeline_impact_area, False)):
        if applies is False:
            status = 'not_applicable'
        else:
            value = getattr(evidence, field) if applies else None
            status = {True: 'met', False: 'recommendation_not_met' if recommendation else 'not_met', None: 'needs_evidence'}[value]
        findings.append(Finding(field, clause, status, 147))
    return DesignReview(combined, combined.maximum_temperature - combined.minimum_temperature, combined.maximum_pressure - combined.minimum_pressure, tuple(findings))
