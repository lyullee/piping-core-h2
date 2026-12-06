"""Review segment protection against external hazards under PL-3.7.2."""

from .provenance import owned_record
from dataclasses import dataclass, fields

from .ip34_design_evidence import Finding


@owned_record
@dataclass(frozen=True)
class HazardProtectionEvidence:
    natural_hazard_exposure: bool | None = None
    movement_and_abnormal_load_protection_adequate: bool | None = None
    crosses_submerged_or_flood_prone_area: bool | None = None
    weighting_or_anchorage_prevents_flotation: bool | None = None
    underwater_crossing: bool | None = None
    waterway_changes_addressed_in_design: bool | None = None
    crossing_located_at_more_stable_bank_and_bed: bool | None = None
    depth_bank_bends_wall_and_weighting_based_on_waterway: bool | None = None
    exposed_pipeline_or_main: bool | None = None
    separation_or_barricades_protect_from_accidental_damage: bool | None = None


def review_hazard_protection(evidence: HazardProtectionEvidence) -> tuple[Finding, ...]:
    """Assess one segment. An underwater crossing also triggers flotation review."""
    for field in fields(evidence):
        value = getattr(evidence, field.name)
        if value is not None and type(value) is not bool:
            raise ValueError(f"{field.name} must be bool or None")
    underwater = evidence.underwater_crossing
    flood = evidence.crosses_submerged_or_flood_prone_area
    if underwater is True:
        if flood is False:
            raise ValueError("An underwater crossing is a submerged crossing")
        flood = True
    checks = (
        ("(a)", evidence.natural_hazard_exposure, "movement_and_abnormal_load_protection_adequate"),
        ("(b)", flood, "weighting_or_anchorage_prevents_flotation"),
        ("(c)", underwater, "waterway_changes_addressed_in_design"),
        ("(c)", underwater, "crossing_located_at_more_stable_bank_and_bed"),
        ("(c)", underwater, "depth_bank_bends_wall_and_weighting_based_on_waterway"),
        ("(d)", evidence.exposed_pipeline_or_main, "separation_or_barricades_protect_from_accidental_damage"),
    )
    statuses = {True: "met", False: "not_met", None: "needs_evidence"}
    return tuple(
        Finding(field, f"PL-3.7.2{paragraph}",
                "not_applicable" if applies is False else statuses[getattr(evidence, field) if applies else None],
                155)
        for paragraph, applies, field in checks
    )
