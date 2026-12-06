"""Support fixture, attachment and structural connection checks under IP-6.2."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from .enum_contracts import coerce_enum
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from collections.abc import Mapping
from .ip62_supports import SupportCheck

class Fixture(str, Enum):
    ANCHOR = 'anchor'
    GUIDE = 'guide'
    HANGER = 'hanger'
    SLIDING = 'sliding'
    SOLID_OTHER = 'solid_other'
    SPRING = 'spring'
    CONSTANT_SPRING = 'constant_spring'
    COUNTERWEIGHT = 'counterweight'
    HYDRAULIC = 'hydraulic'
FIXTURE_RULES = {Fixture.ANCHOR: (('essentially_fixed', '(a)(1)', _piping_reference_rc3('rc3:b3112.ip62_fixtures:28:53')),), Fixture.GUIDE: (), Fixture.SOLID_OTHER: (), Fixture.HANGER: (('sized_for_required_loads', '(b)(2)', _piping_reference_rc3('rc3:b3112.ip62_fixtures:31:60')),), Fixture.SLIDING: _piping_reference('b3112.ip62_fixtures:30:21'), Fixture.SPRING: (), Fixture.CONSTANT_SPRING: (), Fixture.COUNTERWEIGHT: _piping_reference('b3112.ip62_fixtures:34:27'), Fixture.HYDRAULIC: (('failure_safety_devices_and_stops_support_load', '(e)', _piping_reference_rc3('rc3:b3112.ip62_fixtures:36:81')),)}

def _check(field, clause, page, value, *, advisory=False):
    if value is not None and type(value) is not bool:
        raise ValueError(f'{field} must be bool or None')
    status = {True: 'met', False: 'not_met', None: 'needs_evidence'}[value]
    if advisory and value is not True:
        status = 'recommendation'
    return SupportCheck(field, status, clause, page)

def review_fixture(kind: Fixture, evidence: dict[str, bool | None], *, expansion_joint: bool=False, hanger_threaded_parts: bool=False) -> tuple[SupportCheck, ...]:
    """See the public API and extraction documentation."""
    kind = coerce_enum(Fixture, kind, field='kind')
    if type(expansion_joint) is not bool or type(hanger_threaded_parts) is not bool:
        raise ValueError('Applicability flags must be boolean')
    rules = list(FIXTURE_RULES[kind])
    if kind in (Fixture.ANCHOR, Fixture.GUIDE):
        rules.extend(_piping_reference('b3112.ip62_fixtures:60:21'))
        if expansion_joint:
            rules.append(('expansion_joint_movement_direction_controlled', '(a)(2)', _piping_reference_rc3('rc3:b3112.ip62_fixtures:61:85')))
    if expansion_joint:
        rules.append(('layout_and_support_meet_b313_x3012', '(a)(3)', _piping_reference_rc3('rc3:b3112.ip62_fixtures:63:70')))
    if kind in (Fixture.HANGER, Fixture.SLIDING, Fixture.SOLID_OTHER):
        rules.append(('free_thermal_movement_permitted', '(b)(1)', _piping_reference_rc3('rc3:b3112.ip62_fixtures:65:67')))
    if kind is Fixture.HANGER and hanger_threaded_parts:
        rules.append(('thread_root_area_used_for_safe_load', '(b)(2)', _piping_reference_rc3('rc3:b3112.ip62_fixtures:67:71')))
    spring = kind in (Fixture.SPRING, Fixture.CONSTANT_SPRING)
    if spring:
        rules.extend(_piping_reference('b3112.ip62_fixtures:72:21'))
    base = 'IP-6.2.6'
    results = [_check(field, base + item, page, evidence.get(field)) for field, item, page in rules]
    if spring:
        results.append(_check('position_indicator_provided', base + '(c)(3)', 119, evidence.get('position_indicator_provided'), advisory=True))
    if kind is Fixture.CONSTANT_SPRING:
        results.append(_check('travel_exceeds_expected_movement', base + '(c)(2)', 119, evidence.get('travel_exceeds_expected_movement'), advisory=True))
    return tuple(results)

@owned_record
@dataclass(frozen=True)
class AttachmentReview:
    findings: tuple[SupportCheck, ...]
    weld_allowable_used: Decimal | None = None

def review_attachment(evidence: dict[str, bool | None], *, welded_integral: bool=False, vertical_pipe_supported_by_clamp: bool=False, weld_shear: Decimal | None=None, pipe_allowable_shear: Decimal | None=None, attachment_allowable_shear: Decimal | None=None) -> AttachmentReview:
    """Use one stress unit for weld shear and both IP-2.2.6(b) allowable values."""
    if type(welded_integral) is not bool or type(vertical_pipe_supported_by_clamp) is not bool:
        raise ValueError('Applicability flags must be boolean')
    if not isinstance(evidence, Mapping):
        raise ValueError('Attachment evidence must be a mapping')
    for name, value in evidence.items():
        if not isinstance(name, str) or isinstance(name, Enum) or (value is not None and type(value) is not bool):
            raise ValueError('Attachment evidence requires string roles and bool/None values')
    for name, value in (('weld_shear', weld_shear), ('pipe_allowable_shear', pipe_allowable_shear), ('attachment_allowable_shear', attachment_allowable_shear)):
        if value is not None and (not isinstance(value, Decimal) or not value.is_finite() or value < 0 or (name != 'weld_shear' and value == 0)):
            raise ValueError(f'Invalid {name}')
    base = 'IP-6.2.7'
    checks = [_check(field, base, 120, evidence.get(field)) for field in ('undue_flattening_prevented', 'excessive_local_bending_prevented', 'harmful_thermal_gradients_prevented')]
    checks.append(_check('stress_concentration_minimized', base, 120, evidence.get('stress_concentration_minimized'), advisory=True))
    if vertical_pipe_supported_by_clamp:
        checks.append(_check('clamp_located_below_slip_stop', base + '(a)', 120, evidence.get('clamp_located_below_slip_stop'), advisory=True))
    if not welded_integral:
        return AttachmentReview(tuple(checks))
    for field in ('weldable_compatible_material', 'gr3_fabrication_met', 'local_stress_and_differential_thermal_strain_considered'):
        checks.append(_check(field, base + '(b)', 120, evidence.get(field)))
    allowable = None if None in (pipe_allowable_shear, attachment_allowable_shear) else min(pipe_allowable_shear, attachment_allowable_shear)
    sufficient = None if weld_shear is None or allowable is None else weld_shear <= allowable
    checks.append(_check('weld_shear_within_lower_allowable', base + '(b)', 120, sufficient))
    return AttachmentReview(tuple(checks), allowable)

def validate_stored_case(case):
    """Replay integral/nonintegral attachment results on child/parent routes."""
    wrapper = case.get('wrapper')
    if wrapper not in ('review_ip_support_attachment', 'evaluate_ip_construction_support'):
        return
    from .codec import native_codec
    inputs, args, payload = (case.get('inputs'), case.get('args', ()), case.get('result'))
    if not isinstance(inputs, Mapping) or not isinstance(args, (tuple, list)):
        raise ValueError('Stored attachment case has invalid input shape')
    parent = wrapper == 'evaluate_ip_construction_support'
    if parent:
        links = case.get('catalog_links')
        if not args or type(args[0]) is not str:
            raise ValueError('Stored attachment requires its construction operation')
        if args[0] != 'attachment_design':
            if isinstance(payload, Mapping) and type(payload.get('review')) is AttachmentReview:
                raise ValueError('Stored attachment review does not match the construction operation')
            return
        if not isinstance(links, (tuple, list)) or not links or any((not isinstance(r, Mapping) or r.get('operation') not in (None, 'attachment_design') for r in links)):
            raise ValueError('Stored attachment operation contradicts catalog provenance')
        args = args[1:]
    names = _piping_reference('b3112.ip62_fixtures:152:10')
    if len(args) > 1 or (args and 'evidence' in inputs) or set(inputs) - names or (not isinstance(payload, Mapping)) or case.get('provider_bindings') or (case.get('clause_id') != ('IP-9.17' if parent else 'IP-6.2.7')):
        raise ValueError('Stored attachment case has invalid source/input/result shape')
    bound = {**({'evidence': args[_piping_reference_rc3('rc3:b3112.ip62_fixtures:152:31')]} if args else {}), **inputs}
    if 'evidence' not in bound:
        raise ValueError('Stored attachment lacks evidence')
    expected = review_attachment(**bound)
    actual = payload.get('review')
    codec = native_codec()
    if type(actual) is not AttachmentReview or type(actual.findings) is not tuple or (actual.weld_allowable_used is not None and (not isinstance(actual.weld_allowable_used, Decimal) or not actual.weld_allowable_used.is_finite())):
        raise ValueError('Stored attachment review requires native field roles')
    if actual != expected or codec.dumps(actual.findings) != codec.dumps(expected.findings) or codec.dumps(payload.get('findings')) != codec.dumps(expected.findings):
        raise ValueError('Stored attachment allowable/findings contradict declared inputs')
    sources = payload.get('source_lines')
    needed = {f.clause.split('(')[0] for f in expected.findings}
    if parent:
        needed.add('IP-9.17')
    if not isinstance(sources, Mapping) or any((not sources.get(k) for k in needed)) or (not payload.get('rule_evidence')):
        raise ValueError('Stored attachment result lacks applicable source evidence')

def review_attachment_reinforcement(*, purpose, reinforcement_kind=None, alloy_piping=None, alloy_and_design_suitable=None):
    """See the public API and extraction documentation."""
    allowed = {'integral', 'complete_encirclement', 'intermediate_pad'}
    if reinforcement_kind is not None and reinforcement_kind not in allowed | {'other'}:
        raise ValueError('Unknown reinforcement kind')
    if any((value is not None and type(value) is not bool for value in (alloy_piping, alloy_and_design_suitable))):
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip62_fixtures:174:25'))
    if purpose == 'reduce_contamination_or_heat_effects':
        clause = 'IP-6.2.7(b)(1)'
        conditions = (None if reinforcement_kind is None else reinforcement_kind in allowed, alloy_piping, alloy_and_design_suitable)
    elif purpose == 'distribute_stresses':
        clause = 'IP-6.2.7(b)(2)'
        conditions = (True if reinforcement_kind is not None else None,)
    else:
        raise ValueError('Unknown reinforcement purpose')
    status = 'not_covered' if False in conditions else 'needs_evidence' if None in conditions else 'permitted'
    return (SupportCheck('reinforcement_use', status, clause, _piping_reference_rc3('rc3:b3112.ip62_fixtures:185:62')),)

def review_structural_connection(*, safe_load_transfer: bool | None=None, wear_or_wall_loss_expected: bool | None=None, pads_or_alternative_considered: bool | None=None) -> tuple[SupportCheck, ...]:
    clause = 'IP-6.2.8'
    checks = [_check('safe_load_transfer', clause, _piping_reference_rc3('rc3:b3112.ip62_fixtures:193:51'), safe_load_transfer)]
    if wear_or_wall_loss_expected is True:
        checks.append(_check('pads_or_alternative_considered', clause, 120, pads_or_alternative_considered, advisory=True))
    elif wear_or_wall_loss_expected is not False:
        checks.append(_check('wear_or_wall_loss_expected', clause, 120, wear_or_wall_loss_expected))
    return tuple(checks)
