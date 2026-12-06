"""See the public API and extraction documentation."""
from .provenance import owned_record
from .enum_contracts import coerce_enum
from dataclasses import dataclass
from decimal import Context, Decimal, localcontext
from enum import Enum
from fractions import Fraction
from .ip62_supports import SupportCheck

class Material(str, Enum):
    STEEL = 'steel'
    CAST_IRON = 'cast_iron'
    DUCTILE_IRON = 'ductile_iron'
    MALLEABLE_IRON = 'malleable_iron'
    WOOD_OR_OTHER = 'wood_or_other'

@owned_record
@dataclass(frozen=True)
class MaterialEvidence:
    material: Material
    suitable_for_service: bool | None = None
    cold_formed: bool | None = None
    forming_centerline_radius: Decimal | None = None
    formed_thickness: Decimal | None = None
    annealed_or_normalized_after_forming: bool | None = None
    chiefly_compressive: bool | None = None
    listed_ductile_or_malleable_application: bool | None = None
    possible_impact_from_pulsation_or_vibration: bool | None = None
    temperature_strength_durability_addressed: bool | None = None
    attachment_welded_to_piping: bool | None = None
    compatible_with_piping_and_service: bool | None = None

def _check(field, clause, value):
    if value is not None and type(value) is not bool:
        raise ValueError(f'{field} must be bool or None')
    return SupportCheck(field, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], clause, 119)

def review_support_material(evidence: MaterialEvidence) -> tuple[SupportCheck, ...]:
    if type(evidence) is not MaterialEvidence:
        raise ValueError('Expected native MaterialEvidence')
    kind = coerce_enum(Material, evidence.material, field='material')
    for name, value in vars(evidence).items():
        if name not in ('material', 'forming_centerline_radius', 'formed_thickness'):
            if value is not None and type(value) is not bool:
                raise ValueError(f'{name} must be bool or None')
    for name in ('forming_centerline_radius', 'formed_thickness'):
        value = getattr(evidence, name)
        if value is not None and (not isinstance(value, Decimal) or not value.is_finite() or value <= 0):
            raise ValueError(f'{name} must be a positive finite Decimal')
    checks = [_check('suitable_for_service', 'IP-6.2.4(a)', evidence.suitable_for_service)]
    if kind is Material.STEEL:
        if evidence.cold_formed is None:
            checks.append(_check('cold_formed', 'IP-6.2.4(a)', None))
        elif evidence.cold_formed:
            radius, thickness = (evidence.forming_centerline_radius, evidence.formed_thickness)
            for name, value in (('forming_centerline_radius', radius), ('formed_thickness', thickness)):
                if value is None:
                    checks.append(_check(name, 'IP-6.2.4(a)', None))
            with localcontext(Context(prec=34)):
                treatment_required = radius is not None and thickness is not None and (Fraction(radius) < 2 * Fraction(thickness))
            if treatment_required:
                checks.append(_check('annealed_or_normalized_after_forming', 'IP-6.2.4(a)', evidence.annealed_or_normalized_after_forming))
    elif kind in (Material.CAST_IRON, Material.DUCTILE_IRON, Material.MALLEABLE_IRON):
        applications = (evidence.chiefly_compressive,) if kind is Material.CAST_IRON else (evidence.chiefly_compressive, evidence.listed_ductile_or_malleable_application)
        permitted = True if True in applications else None if None in applications else False
        checks.append(_check('permitted_iron_application', 'IP-6.2.4(b)', permitted))
        if kind is Material.CAST_IRON and evidence.possible_impact_from_pulsation_or_vibration is True:
            checks.append(SupportCheck('avoid_cast_iron_under_impact', 'recommendation', 'IP-6.2.4(b)', 119))
    else:
        checks.append(_check('temperature_strength_durability_addressed', 'IP-6.2.4(d)', evidence.temperature_strength_durability_addressed))
    if evidence.attachment_welded_to_piping is None:
        checks.append(_check('attachment_welded_to_piping', 'IP-6.2.4(e)', None))
    elif evidence.attachment_welded_to_piping:
        checks.append(_check('compatible_with_piping_and_service', 'IP-6.2.4(e)', evidence.compatible_with_piping_and_service))
    return tuple(checks)

def validate_stored_case(case):
    """Replay local material declarations without qualifying actual material."""
    if case.get('wrapper') != 'review_ip_support_material':
        return
    from collections.abc import Mapping
    from .codec import native_codec
    inputs, args, payload = (case.get('inputs'), case.get('args', ()), case.get('result'))
    if not isinstance(inputs, Mapping) or not isinstance(args, (tuple, list)) or len(args) > 1 or (args and 'evidence' in inputs) or set(inputs) - {'evidence'} or (not isinstance(payload, Mapping)) or case.get('provider_bindings') or (case.get('clause_id') != 'IP-6.2.4'):
        raise ValueError('Stored material case has invalid source/input/result shape')
    expected = review_support_material(args[0] if args else inputs.get('evidence'))
    if native_codec().dumps(payload.get('findings')) != native_codec().dumps(expected):
        raise ValueError('Stored support material findings contradict declared inputs')
    sources = payload.get('source_lines')
    if not isinstance(sources, Mapping) or not sources.get('IP-6.2.4') or (not payload.get('rule_evidence')):
        raise ValueError('Stored support material case lacks source evidence')

def review_adjustment_threads(*, b11_conforming: bool | None=None, other_threads_required_for_heavy_load: bool | None=None, turnbuckle_or_adjusting_nut: bool | None=None, full_internal_thread_engagement: bool | None=None, threaded_adjustment: bool | None=None, locknut_or_equivalent: bool | None=None) -> tuple[SupportCheck, ...]:
    """Review one threaded support element or adjustment assembly."""
    for name, value in locals().copy().items():
        if value is not None and type(value) is not bool:
            raise ValueError(f'{name} must be bool or None')
    clause = 'IP-6.2.5'
    alternatives = (b11_conforming, other_threads_required_for_heavy_load)
    suitable = True if True in alternatives else None if None in alternatives else False
    checks = [_check('thread_standard_or_heavy_load_exception', clause, suitable)]
    for applies, selector, requirement, result in ((turnbuckle_or_adjusting_nut, 'turnbuckle_or_adjusting_nut', 'full_internal_thread_engagement', full_internal_thread_engagement), (threaded_adjustment, 'threaded_adjustment', 'locknut_or_equivalent', locknut_or_equivalent)):
        if applies is True:
            checks.append(_check(requirement, clause, result))
        elif applies is None:
            checks.append(_check(selector, clause, None))
    return tuple(checks)
