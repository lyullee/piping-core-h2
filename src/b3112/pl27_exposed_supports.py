"""Exposed pipeline support, joint and anchorage review under PL-2.7."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass, fields
from fractions import Fraction
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension

def _check(field, clause, value, *, page=146, recommendation=False):
    if value is not None and type(value) is not bool:
        raise ValueError(f'{field} must be bool or None')
    status = {True: 'met', False: 'recommendation_not_met' if recommendation else 'not_met', None: 'needs_evidence'}[value]
    return Finding(field, clause, status, page)

@owned_record
@dataclass(frozen=True)
class SupportEvidence:
    support_reduces_or_prevents_excessive_vibration: bool | None = None
    anchorage_prevents_undue_equipment_strains: bool | None = None
    expansion_and_contraction_unobstructed: bool | None = None
    permanent_support_materials_durable_and_incombustible: bool | None = None
    design_and_installation_suitable_for_service: bool | None = None
    pipe_movement_cannot_disengage_support: bool | None = None

def review_exposed_supports(evidence: SupportEvidence) -> tuple[Finding, ...]:
    return tuple((_check(name, clause, getattr(evidence, name), page=page, recommendation=recommendation) for name, clause, page, recommendation in _piping_reference('b3112.pl27_exposed_supports:32:59')))

def internal_pressure_end_force(design_pressure, internal_area) -> Fraction:
    """See the public API and extraction documentation."""
    return _dimension(design_pressure, _piping_reference_rc3('rc3:b3112.pl27_exposed_supports:39:39'), allow_zero=True) * _dimension(internal_area, _piping_reference_rc3('rc3:b3112.pl27_exposed_supports:39:103'))

def review_exposed_joint(*, can_sustain_end_force_and_applicable_additional_forces: bool | None=None, compression_or_sleeve_coupling: bool | None=None, coupling_has_integral_longitudinal_restraint: bool | None=None, bracing_or_strapping_suitable: bool | None=None, normal_performance_and_maintenance_unobstructed: bool | None=None, attachments_meet_pl275: bool | None=None) -> tuple[Finding, ...]:
    for value in (can_sustain_end_force_and_applicable_additional_forces, compression_or_sleeve_coupling, coupling_has_integral_longitudinal_restraint, bracing_or_strapping_suitable, normal_performance_and_maintenance_unobstructed, attachments_meet_pl275):
        if value is not None and type(value) is not bool:
            raise ValueError('Joint evidence must be bool or None')
    findings = [_check('can_sustain_end_force_and_applicable_additional_forces', 'PL-2.7.4(a)', can_sustain_end_force_and_applicable_additional_forces)]
    if compression_or_sleeve_coupling is None:
        findings.append(_check('coupling_type_established', 'PL-2.7.4(b)', None))
    elif compression_or_sleeve_coupling:
        integral = coupling_has_integral_longitudinal_restraint
        if integral is None:
            findings.append(_check('coupling_restraint_basis_established', 'PL-2.7.4(b)', None))
        elif not integral:
            findings.extend((_check('bracing_or_strapping_suitable', 'PL-2.7.4(b)', bracing_or_strapping_suitable), _check('normal_performance_and_maintenance_unobstructed', 'PL-2.7.4(b)', normal_performance_and_maintenance_unobstructed), _check('attachments_meet_pl275', 'PL-2.7.4(b)', attachments_meet_pl275)))
    return tuple(findings)

@owned_record
@dataclass(frozen=True)
class AttachmentEvidence:
    support_attached_to_pipe_directly: bool | None = None
    member_completely_encircles_pipe: bool | None = None
    pipe_welded_to_encircling_member: bool | None = None
    positive_attachment_necessary: bool | None = None
    welds_continuous: bool | None = None
    vent_hole_at_side: bool | None = None
    vent_plugged_in_service: bool | None = None
    plug_cannot_sustain_pressure: bool | None = None

def review_attachment(design_hoop_stress, smys, evidence: AttachmentEvidence) -> tuple[Finding, ...]:
    """Apply the 20% SMYS boundary for exposed pipe support attachment."""
    for field in fields(evidence):
        value = getattr(evidence, field.name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field.name} must be bool or None')
    hoop = _dimension(design_hoop_stress, _piping_reference_rc3('rc3:b3112.pl27_exposed_supports:93:42'), allow_zero=True)
    strength = _dimension(smys, 'SMYS')
    below_threshold = 5 * hoop < strength
    clause = 'PL-2.7.5(b)'
    direct = evidence.support_attached_to_pipe_directly
    findings = [Finding('direct_welding_permitted_by_hoop_stress', 'PL-2.7.5(a)', 'met' if below_threshold else 'not_applicable', _piping_reference_rc3('rc3:b3112.pl27_exposed_supports:100:64')), _check('member_completely_encircles_pipe', clause, evidence.member_completely_encircles_pipe), _check('support_attached_to_encircling_member', clause, False if direct is True else None if direct is None else evidence.member_completely_encircles_pipe)]
    if evidence.pipe_welded_to_encircling_member is None:
        findings.append(_check('pipe_to_member_weld_status_established', clause, None))
    welded = evidence.pipe_welded_to_encircling_member
    for field, conditions in (('positive_attachment_necessary', (welded,)), ('welds_continuous', (welded,)), ('vent_hole_at_side', (welded,)), ('plug_cannot_sustain_pressure', (welded, evidence.vent_plugged_in_service))):
        findings.append(Finding(field, clause, 'not_applicable', 146) if False in conditions else _check(field, clause, getattr(evidence, field) if all(conditions) else None))
    if below_threshold:
        findings[1:] = [Finding(f.field, f.clause, 'not_applicable', f.pdf_page) for f in findings[1:]]
    return tuple(findings)
