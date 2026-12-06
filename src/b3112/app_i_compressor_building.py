"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension

def _check(field, suffix, value, *, recommended=False):
    if value is not None and type(value) is not bool:
        raise ValueError(f'{field} must be bool or None')
    return Finding(field, 'I-1.1.' + suffix, {True: 'met', False: 'recommendation_not_met' if recommended else 'not_met', None: 'needs_evidence'}[value], 171)

def review_compressor_building(*, separation_minimizes_fire_exposure=None, firefighting_access_space_adequate=None, houses_hydrogen_piping_or_equipment: bool, noncombustible_or_limited_combustible=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    if type(houses_hydrogen_piping_or_equipment) is not bool:
        raise ValueError(_piping_reference_rc3('rc3:b3112.app_i_compressor_building:21:25'))
    checks = [_check('separation_minimizes_fire_exposure', _piping_reference_rc3('rc3:b3112.app_i_compressor_building:23:53'), separation_minimizes_fire_exposure), _check('firefighting_access_space_adequate', _piping_reference_rc3('rc3:b3112.app_i_compressor_building:24:53'), firefighting_access_space_adequate, recommended=True)]
    if houses_hydrogen_piping_or_equipment:
        checks.append(_check('noncombustible_or_limited_combustible', '2', noncombustible_or_limited_combustible))
    return tuple(checks)

def review_exit_area(*, area: str, exit_count: int | None=None, height_ft=None, maximum_travel_distance_ft=None, unobstructed_route_to_safety=None, latches_open_from_inside_without_key=None, exterior_swinging_doors_open_outward=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    if area not in ('operating_floor', 'basement', 'elevated_walkway_or_platform', 'engine_catwalk'):
        raise ValueError('Unknown exit area')
    if exit_count is not None and (type(exit_count) is not int or exit_count < 0):
        raise ValueError('exit_count must be a nonnegative integer')
    two_required = area in ('operating_floor', 'basement')
    if area == 'elevated_walkway_or_platform':
        two_required = None if height_ft is None else _dimension(height_ft, 'height', allow_zero=True) >= 10
    checks = []
    if two_required is not False:
        checks.append(_check('minimum_two_exits', '3', None if two_required is None or exit_count is None else exit_count >= 2))
    if area == 'operating_floor':
        checks.append(_check('travel_distance_at_most_75_ft', '3', None if maximum_travel_distance_ft is None else _dimension(maximum_travel_distance_ft, 'travel distance', allow_zero=True) <= 75))
    checks.extend((_check(field, '3', value) for field, value in (('unobstructed_route_to_safety', unobstructed_route_to_safety), ('latches_open_from_inside_without_key', latches_open_from_inside_without_key), ('exterior_swinging_doors_open_outward', exterior_swinging_doors_open_outward))))
    return tuple(checks)

def review_fenced_area(*, fence_could_hamper_escape: bool | None=None, gate_count: int | None=None, gates_provide_convenient_escape=None, gates_within_200_ft_requirements_met=None, equally_convenient_alternative_exit: bool | None=None) -> tuple[Finding, ...]:
    """The nearby-gate evidence covers outward swing and keyless exit while occupied."""
    for value in (fence_could_hamper_escape, equally_convenient_alternative_exit):
        if value is not None and type(value) is not bool:
            raise ValueError('Fence and alternative evidence must be bool or None')
    if gate_count is not None and (type(gate_count) is not int or gate_count < 0):
        raise ValueError('gate_count must be a nonnegative integer')
    if fence_could_hamper_escape is False:
        return (Finding('fenced_escape_requirements', 'I-1.1.4', 'not_applicable', _piping_reference_rc3('rc3:b3112.app_i_compressor_building:76:83')),)
    if fence_could_hamper_escape is None:
        return (_check('escape_obstruction_established', _piping_reference_rc3('rc3:b3112.app_i_compressor_building:78:57'), None),)
    if equally_convenient_alternative_exit is True:
        return (_check('equally_convenient_alternative_exit', _piping_reference_rc3('rc3:b3112.app_i_compressor_building:80:62'), True),)
    checks = tuple((_check(field, '4', value) for field, value in (('minimum_two_gates', None if gate_count is None else gate_count >= _piping_reference_rc3('rc3:b3112.app_i_compressor_building:82:76')), ('gates_provide_convenient_escape', gates_provide_convenient_escape), ('gates_within_200_ft_requirements_met', gates_within_200_ft_requirements_met))))
    if equally_convenient_alternative_exit is None and any((f.status != 'met' for f in checks)):
        return (_check('gate_or_alternative_escape_route_established', _piping_reference_rc3('rc3:b3112.app_i_compressor_building:87:71'), None),)
    return checks
