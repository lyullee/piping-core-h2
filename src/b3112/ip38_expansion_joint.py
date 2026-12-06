"""B31.12-2014 IP-3.8.4 expansion joint checks."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from dataclasses import dataclass, fields
from decimal import Decimal
from enum import Enum
from .ip34_design_evidence import Finding

class JointType(str, Enum):
    METALLIC_BELLOWS = 'metallic_bellows'
    OTHER_BELLOWS = 'other_bellows'
    OTHER = 'other'

class FluidPhase(str, Enum):
    GAS = 'gas'
    LIQUID = 'liquid'

@owned_record
@dataclass(frozen=True)
class JointInput:
    kind: JointType
    phase: FluidPhase
    diameter_in: Decimal
    velocity_ft_per_sec: Decimal
    design_route_met: bool | None = None
    flow_direction_marked: bool | None = None
    accessible_for_inspection: bool | None = None
    liner_installed: bool | None = None
    specified_liner_requirement: bool | None = None
    permitted_bellows_shape: bool | None = None
    lap_welded_tubing: bool | None = None
    fatigue_life_cycles: int | None = None
    required_full_thermal_motion_cycles: int | None = None
    guide_friction_resisted: bool | None = None
    all_circumferential_welds_radiographed: bool | None = None

@owned_record
@dataclass(frozen=True)
class JointReview:
    findings: tuple[Finding, ...]
    design_reference: str
    default_liner_threshold_ft_per_sec: Decimal
    liner_required: bool
    required_fatigue_cycles: int | None

def review_expansion_joint(design: JointInput) -> JointReview:
    """Accept native domains or their exact literals; reject foreign Enums."""
    if type(design) is not JointInput:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip38_expansion_joint:55:25'))
    if isinstance(design.kind, Enum) and (not isinstance(design.kind, JointType)):
        raise TypeError('kind must be JointType or an exact JointType literal')
    kind = JointType(design.kind)
    if isinstance(design.phase, Enum) and (not isinstance(design.phase, FluidPhase)):
        raise TypeError('phase must be FluidPhase or an exact FluidPhase literal')
    phase = FluidPhase(design.phase)
    for name in ('diameter_in', 'velocity_ft_per_sec'):
        value = getattr(design, name)
        if not isinstance(value, Decimal) or not value.is_finite() or value < 0:
            raise ValueError(f'{name} must be a finite nonnegative Decimal')
    if design.diameter_in == 0:
        raise ValueError('diameter_in must be positive')
    for field in fields(design)[4:]:
        value = getattr(design, field.name)
        if value is None:
            continue
        if field.name.endswith('_cycles'):
            if type(value) is not int or value < 0:
                raise ValueError(f'{field.name} must be a nonnegative integer')
        elif type(value) is not bool:
            raise ValueError(f'{field.name} must be bool or None')
    small = design.diameter_in <= 6
    threshold = Decimal((_piping_reference_rc3('rc3:b3112.ip38_expansion_joint:78:25') if small else _piping_reference_rc3('rc3:b3112.ip38_expansion_joint:78:41')) if phase is FluidPhase.GAS else _piping_reference_rc3('rc3:b3112.ip38_expansion_joint:78:78') if small else _piping_reference_rc3('rc3:b3112.ip38_expansion_joint:78:94'))
    required = design.velocity_ft_per_sec > threshold if design.specified_liner_requirement is None else design.specified_liner_requirement
    reference = _piping_reference_rc3('rc3:b3112.ip38_expansion_joint:81:16') if kind is JointType.METALLIC_BELLOWS else 'IP-3.8.2'
    checks = []

    def add(name, item, value):
        checks.append(Finding(name, f'IP-3.8.4({item})', {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], 107))
    add('design_route_met', 'a' if kind is JointType.METALLIC_BELLOWS else 'b', design.design_route_met)
    add('flow_direction_marked', 'e', design.flow_direction_marked)
    add('accessible_for_inspection', 'g', design.accessible_for_inspection)
    if required:
        add('liner_installed', 'e', design.liner_installed)
    if design.all_circumferential_welds_radiographed is not True:
        checks.append(Finding('all_circumferential_welds_radiographed', 'IP-3.8.4(g)', 'recommendation', 107))
    else:
        add('all_circumferential_welds_radiographed', 'g', True)
    fatigue_target = None
    if kind is not JointType.OTHER:
        add('permitted_bellows_shape', 'c', design.permitted_bellows_shape)
        lap = design.lap_welded_tubing
        add('lap_welded_tubing_excluded', 'c', None if lap is None else not lap)
        life = design.fatigue_life_cycles
        cycles = design.required_full_thermal_motion_cycles
        if cycles is not None:
            fatigue_target = max(1000, cycles)
        add('minimum_fatigue_life', 'd', None if life is None else life >= 1000)
        add('design_motion_cycles_covered', 'd', None if life is None or cycles is None else life >= cycles)
        add('guide_friction_resisted', 'f', design.guide_friction_resisted)
    return JointReview(tuple(checks), reference, threshold, required, fatigue_target)

def validate_stored_case(case):
    """Recheck all local findings and metadata without qualifying an actual joint."""
    if case.get('wrapper') != 'review_ip_expansion_joint':
        return
    from collections.abc import Mapping
    from .codec import native_codec
    inputs, args, payload = (case.get('inputs'), case.get('args', ()), case.get('result'))
    if not isinstance(inputs, Mapping) or not isinstance(payload, Mapping) or (not isinstance(args, (tuple, list))) or (len(args) > 1) or (args and 'design' in inputs) or set(inputs) - {'design'} or case.get('provider_bindings') or (case.get('clause_id') != 'IP-3.8.4'):
        raise ValueError('Stored expansion-joint case has invalid input/result shape or source scope')
    design = args[0] if args else inputs.get('design')
    expected = review_expansion_joint(design)
    if native_codec().dumps(payload.get('review')) != native_codec().dumps(expected):
        raise ValueError('Stored expansion-joint findings/limits contradict the declared design')
