"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from fractions import Fraction
from enum import Enum
from typing import Protocol
from .pl231_reinforcement import _dimension

def _validate_supplied_dimensions(*, zero_allowed=(), **values):
    for name, value in values.items():
        if value is None:
            continue
        if isinstance(value, Enum):
            raise ValueError(name + ' requires a native exact number')
        _dimension(value, name, allow_zero=name in zero_allowed)

class WeldReinforcementSource(Protocol):

    def weld_reinforcement_limits(self) -> list[dict]:
        ...

def weld_reinforcement_limit(source: WeldReinforcementSource, *, thinner_wall, unit_system):
    """See the public API and extraction documentation."""
    if type(unit_system) is not str or unit_system not in ('SI', 'US'):
        raise ValueError('unit_system must be SI or US')
    _validate_supplied_dimensions(thinner_wall=thinner_wall)
    wall = _dimension(thinner_wall, _piping_reference_rc3('rc3:b3112.gr362_thickness:30:36'))
    unit = 'mm' if unit_system == 'SI' else 'in'
    matches = []
    for row in source.weld_reinforcement_limits():
        lower, upper = (row[f'wall_gt_{unit}'], row[f'wall_le_{unit}'])
        if (lower is None or wall > Fraction(lower)) and (upper is None or wall <= Fraction(upper)):
            matches.append(row)
    if len(matches) != 1:
        raise ValueError('Expected one GR-3.4.6-1 row for the supplied wall thickness')
    row = matches[0]
    return (Fraction(row[f'maximum_height_{unit}']), row)

@owned_record
@dataclass(frozen=True)
class WeldThickness:
    thickness: Fraction
    paragraph: str
    pdf_page: int = _piping_reference_rc3('rc3:b3112.gr362_thickness:48:20')

@owned_record
@dataclass(frozen=True)
class BranchPwhtTrigger:
    thickness_through_weld: Fraction
    twice_minimum_material_thickness: Fraction
    triggered: bool
    sketch: int

@owned_record
@dataclass(frozen=True)
class AttachmentPwhtReview:
    status: str
    exception: str | None = None
    pending: tuple[str, ...] = ()

def attachment_pwht_trigger(*, joint_type, unit_system, material_group, weld_throat, through_weld_thickness, minimum_material_thickness, nps=None, tensile_strength=None, recommended_preheat_applied=None, ferritic=None, filler_does_not_air_harden=None) -> AttachmentPwhtReview:
    """Evaluate the additional trigger and exceptions in GR-3.6.2(f)."""
    if type(unit_system) is not str or unit_system not in ('SI', 'US'):
        raise ValueError('unit_system must be SI or US')
    if type(joint_type) is not str:
        raise ValueError('joint_type requires native text')
    if type(material_group) is not str or not material_group.strip():
        raise ValueError('material_group requires native nonempty text')
    flags = {'recommended_preheat_applied': recommended_preheat_applied, 'ferritic': ferritic, 'filler_does_not_air_harden': filler_does_not_air_harden}
    for name, value in flags.items():
        if value is not None and type(value) is not bool:
            raise ValueError(f'{name} must be bool or None')
    _validate_supplied_dimensions(weld_throat=weld_throat, through_weld_thickness=through_weld_thickness, minimum_material_thickness=minimum_material_thickness, nps=nps, tensile_strength=tensile_strength)
    if joint_type in ('slip_on_fillet', 'threaded_seal'):
        if _dimension(nps, 'NPS') > 2:
            return AttachmentPwhtReview('outside_paragraph_scope')
    elif joint_type != 'external_nonpressure_attachment':
        raise ValueError(f'Unknown GR-3.6.2(f) joint type: {joint_type!r}')
    throat = _dimension(weld_throat, _piping_reference_rc3('rc3:b3112.gr362_thickness:91:37'))
    through = _dimension(through_weld_thickness, 'thickness through weld')
    minimum = _dimension(minimum_material_thickness, _piping_reference_rc3('rc3:b3112.gr362_thickness:93:53'))
    if through <= 2 * minimum:
        return AttachmentPwhtReview('threshold_not_exceeded')
    group = material_group.strip().upper()
    si = unit_system == 'SI'
    if group == '1' and throat <= (16 if si else Fraction(_piping_reference_rc3('rc3:b3112.gr362_thickness:98:58'), _piping_reference_rc3('rc3:b3112.gr362_thickness:98:61'))):
        return AttachmentPwhtReview('exception_applies', '(f)(1)')
    pending = []
    if group in _piping_reference('b3112.gr362_thickness:99:16') and throat <= (13 if si else Fraction(_piping_reference_rc3('rc3:b3112.gr362_thickness:101:103'), _piping_reference_rc3('rc3:b3112.gr362_thickness:101:106'))):
        strength_ok = None if tensile_strength is None else _dimension(tensile_strength, _piping_reference_rc3('rc3:b3112.gr362_thickness:103:41')) < (490 if si else 71)
        if strength_ok is True and recommended_preheat_applied is True:
            return AttachmentPwhtReview('exception_applies', '(f)(2)')
        if strength_ok is not False and recommended_preheat_applied is not False:
            if strength_ok is None:
                pending.append('tensile_strength')
            if recommended_preheat_applied is None:
                pending.append('recommended_preheat_applied')
    if ferritic is True and filler_does_not_air_harden is True:
        return AttachmentPwhtReview('exception_applies', '(f)(3)')
    if ferritic is not False and filler_does_not_air_harden is not False:
        pending.extend((name for name in ('ferritic', 'filler_does_not_air_harden') if flags[name] is None))
    if pending:
        return AttachmentPwhtReview('needs_evidence', pending=tuple(pending))
    return AttachmentPwhtReview('additional_pwht_required')

def branch_pwht_trigger(*, sketch: int, branch_wall, weld_throat, minimum_material_thickness, run_wall=None) -> BranchPwhtTrigger:
    """Evaluate the additional branch condition in GR-3.6.2(e), in one length unit."""
    if type(sketch) is not int or sketch not in _piping_reference('b3112.gr362_thickness:122:48'):
        raise ValueError('Select sketch 1 or 2')
    _validate_supplied_dimensions(branch_wall=branch_wall, run_wall=run_wall, weld_throat=weld_throat, minimum_material_thickness=minimum_material_thickness, zero_allowed=('weld_throat',))
    wall = _dimension(branch_wall, _piping_reference_rc3('rc3:b3112.gr362_thickness:128:35'))
    if sketch == 2:
        wall = max(wall, _dimension(run_wall, 'run wall thickness'))
    thickness = wall + _dimension(weld_throat, 'cover weld throat', allow_zero=True)
    threshold = 2 * _dimension(minimum_material_thickness, _piping_reference_rc3('rc3:b3112.gr362_thickness:132:59'))
    return BranchPwhtTrigger(thickness, threshold, thickness > threshold, sketch)

def governing_weld_thickness(weld_type, *, groove_thickness=None, reinforcement=None, maximum_reinforcement=None, throat=None, groove_depth=None, repair_depth=None) -> WeldThickness:
    """Calculate GR-3.6.2(a)–(d) using dimensions expressed in a single length unit."""
    if type(weld_type) is not str:
        raise ValueError('weld_type requires native text')
    _validate_supplied_dimensions(groove_thickness=groove_thickness, reinforcement=reinforcement, maximum_reinforcement=maximum_reinforcement, throat=throat, groove_depth=groove_depth, repair_depth=repair_depth, zero_allowed=('reinforcement', 'maximum_reinforcement', 'throat'))
    if weld_type == 'groove':
        base = _dimension(groove_thickness, 'groove thickness excluding reinforcement')
        actual = _dimension(reinforcement, _piping_reference_rc3('rc3:b3112.gr362_thickness:147:43'), allow_zero=True)
        maximum = _dimension(maximum_reinforcement, _piping_reference_rc3('rc3:b3112.gr362_thickness:148:52'), allow_zero=True)
        return WeldThickness(base + min(actual, maximum), '(a)')
    if weld_type == 'fillet':
        return WeldThickness(_dimension(throat, _piping_reference_rc3('rc3:b3112.gr362_thickness:151:48')), '(b)')
    if weld_type == 'partial_penetration':
        depth = _dimension(groove_depth, _piping_reference_rc3('rc3:b3112.gr362_thickness:153:41'))
        cover = _dimension(throat, 'cover weld throat', allow_zero=True)
        return WeldThickness(depth + cover, '(c)')
    if weld_type == 'repair':
        depth = _dimension(repair_depth, 'repair cavity depth')
        extra = _dimension(reinforcement, _piping_reference_rc3('rc3:b3112.gr362_thickness:158:42'), allow_zero=True)
        return WeldThickness(depth + extra, '(d)')
    raise ValueError(f'Unknown GR-3.6.2 weld type: {weld_type!r}')
