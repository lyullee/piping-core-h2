"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from dataclasses import dataclass
from fractions import Fraction
from collections.abc import Mapping
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension

@owned_record
@dataclass(frozen=True)
class HolderReview:
    minimum_fence_clearance_ft: int
    findings: tuple[Finding, ...]
    fence_clearance_paragraph: str = ''
    fence_clearance_margin_ft: Fraction | None = None
    relief_pressure_limit: Fraction | None = None
    relief_pressure_margin: Fraction | None = None

def minimum_container_clearance_in(*, outside_diameter_in, maop_psig, design_factor) -> Fraction:
    """Return the PL-3.12.3(c) minimum spacing for the supplied container basis."""
    diameter = _dimension(outside_diameter_in, _piping_reference_rc3('rc3:b3112.pl312_holders:25:47'))
    pressure = _dimension(maop_psig, 'MAOP')
    factor = _dimension(design_factor, _piping_reference_rc3('rc3:b3112.pl312_holders:27:39'))
    if factor > 1:
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl312_holders:29:25'))
    return 3 * diameter * pressure * factor / 1000

def review_holder(*, kind: str, maximum_operating_pressure_psi, fence_clearance_ft=None, site_entirely_fenced=None, same_location_pressure_pipeline_requirements_met=None, operator_owns_or_exclusively_controls_and_uses_land=None, bpvc_viii_1_design_met=None, bottle_top_depth_in=None, normal_frost_line_depth_in=None, pipe_strength_test_met=None, test_hoop_stress=None, smys=None, test_medium_water=None, harmful_liquid_formation_or_accumulation_prevented=None, relief_valves_installed_per_code=None, design_pressure=None, maximum_pressure_during_relief=None, fence_clearance_rules: tuple[dict, ...] | None=None) -> HolderReview:
    """Review one holder; use consistent stress units and consistent relief pressure units."""
    if type(kind) is not str or kind not in ('pipe', 'bottle'):
        raise ValueError('kind must be pipe or bottle')
    for value in (site_entirely_fenced, same_location_pressure_pipeline_requirements_met, operator_owns_or_exclusively_controls_and_uses_land, bpvc_viii_1_design_met, pipe_strength_test_met, test_medium_water, harmful_liquid_formation_or_accumulation_prevented, relief_valves_installed_per_code):
        if value is not None and type(value) is not bool:
            raise ValueError('Holder evidence must be bool or None')
    mop = _dimension(maximum_operating_pressure_psi, _piping_reference_rc3('rc3:b3112.pl312_holders:52:53'))
    hoop = None if test_hoop_stress is None else _dimension(test_hoop_stress, 'test hoop stress', allow_zero=True)
    strength = None if smys is None else _dimension(smys, 'SMYS')
    depth = None if bottle_top_depth_in is None else _dimension(bottle_top_depth_in, 'bottle top depth', allow_zero=True)
    frost = None if normal_frost_line_depth_in is None else _dimension(normal_frost_line_depth_in, _piping_reference_rc3('rc3:b3112.pl312_holders:56:99'), allow_zero=True)
    paragraph, minimum = ('3(b)(1)', _piping_reference_rc3('rc3:b3112.pl312_holders:57:37')) if mop < 1000 else ('3(b)(2)', _piping_reference_rc3('rc3:b3112.pl312_holders:57:72'))
    if fence_clearance_rules is not None:
        if not isinstance(fence_clearance_rules, (tuple, list)) or len(fence_clearance_rules) != 2 or any((not isinstance(rule, Mapping) or type(rule.get('paragraph')) is not str for rule in fence_clearance_rules)):
            raise ValueError('Expected native PL-3.12.3(b) fence clearance rule records')
        rules = {rule['paragraph']: rule for rule in fence_clearance_rules}
        if len(fence_clearance_rules) != 2 or set(rules) != {'3(b)(1)', '3(b)(2)'}:
            raise ValueError('Expected both PL-3.12.3(b) fence clearance rules')
        for rule in rules.values():
            minimum_value = rule.get('minimum_clearance_ft')
            if type(minimum_value) is not int or minimum_value <= 0:
                raise ValueError('Fence clearance must be a positive integer')
        threshold = _dimension(rules['3(b)(1)'].get('pressure_threshold_psi'), 'pressure threshold')
        if threshold != _dimension(rules['3(b)(2)'].get('pressure_threshold_psi'), 'pressure threshold'):
            raise ValueError('PL-3.12.3(b) pressure thresholds must agree')
        paragraph = '3(b)(1)' if mop < threshold else '3(b)(2)'
        minimum = rules[paragraph]['minimum_clearance_ft']
        if type(minimum) is not int or minimum <= 0:
            raise ValueError('Fence clearance must be a positive integer')
    findings = []

    def add(field, paragraph, value, page=159):
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')
        findings.append(Finding(field, f'PL-3.12.{paragraph}', {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], page))
    add('site_entirely_fenced', '3(a)', site_entirely_fenced)
    margin = None if fence_clearance_ft is None else _dimension(fence_clearance_ft, 'fence clearance', allow_zero=True) - minimum
    add('fence_clearance', paragraph, None if margin is None else margin >= 0)
    if kind == 'pipe':
        add('same_location_pressure_pipeline_requirements_met', '1', same_location_pressure_pipeline_requirements_met)
        add('pipe_strength_test_met', '3(d)', pipe_strength_test_met)
        if test_medium_water is not None and type(test_medium_water) is not bool:
            raise ValueError('test_medium_water must be bool or None')
        if hoop is None or strength is None:
            add('water_used_if_required', '3(d)', True if test_medium_water is True else None)
        elif 5 * hoop >= 4 * strength:
            add('water_used_if_required', '3(d)', test_medium_water)
    else:
        add('operator_owns_or_exclusively_controls_and_uses_land', '2', operator_owns_or_exclusively_controls_and_uses_land)
        add('bpvc_viii_1_design_met', '4', bpvc_viii_1_design_met, 160)
        add('bottle_top_at_least_24_inches_below_surface', '3(d)', None if depth is None else depth >= 24)
        add('bottle_top_below_frost_line', '3(d)', None if depth is None or frost is None else depth > frost)
    add('harmful_liquid_formation_or_accumulation_prevented', '5', harmful_liquid_formation_or_accumulation_prevented, 160)
    add('relief_valves_installed_per_code', '5', relief_valves_installed_per_code, 160)
    pressure = None if design_pressure is None else _dimension(design_pressure, _piping_reference_rc3('rc3:b3112.pl312_holders:107:80'))
    relieved = None if maximum_pressure_during_relief is None else _dimension(maximum_pressure_during_relief, 'maximum relieved pressure')
    relief_limit = None if pressure is None else Fraction(_piping_reference_rc3('rc3:b3112.pl312_holders:109:58'), _piping_reference_rc3('rc3:b3112.pl312_holders:109:62')) * pressure
    relief_margin = None if relief_limit is None or relieved is None else relief_limit - relieved
    add('relief_capacity_limits_pressure_to_110_percent', '5', None if relief_margin is None else relief_margin >= 0, 160)
    return HolderReview(minimum, tuple(findings), paragraph, margin, relief_pressure_limit=relief_limit, relief_pressure_margin=relief_margin)
