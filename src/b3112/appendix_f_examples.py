"""Replay the printed intermediate rounding in Appendix F-2 worked examples."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from fractions import Fraction
from math import ceil
from .pl231_reinforcement import AddedMetal, reinforcement_zone, review_reinforcement_area
from .pl371_pressure import required_nominal_wall

def _printed(value):
    """Round a nonnegative exact quantity to thousandths, with ties upward."""
    return Fraction(int(value * _piping_reference_rc3('rc3:b3112.appendix_f_examples:11:32') + Fraction(_piping_reference_rc3('rc3:b3112.appendix_f_examples:11:48'), _piping_reference_rc3('rc3:b3112.appendix_f_examples:11:51'))), _piping_reference_rc3('rc3:b3112.appendix_f_examples:11:56'))

def replay_branch_example(example, inputs, header, outlet, reinforcement, *, stop_on_wall_deficiency=False):
    """Recalculate a published example from its input dimensions and factors."""
    if example not in {'F-2.1', 'F-2.2'}:
        raise ValueError('Select F-2.1 or F-2.2')
    q = Fraction
    pressure = q(inputs['pressure_psig'])
    basis = dict(design_factor=q(inputs['F']), joint_factor=q(inputs['E']), temperature_factor=q(inputs['T']), material_performance_factor=q(1))
    header_od, outlet_od = (q(header['header_od_in']), q(outlet['outlet_od_in']))
    header_smys, outlet_smys = (q(header['header_smys_psi']), q(outlet['outlet_smys_psi']))
    header_wall, outlet_wall = (q(inputs['header_wall_in']), q(inputs['outlet_wall_in']))
    header_required = _printed(required_nominal_wall(pressure, nominal_od=header_od, smys=header_smys, **basis))
    outlet_required = _printed(required_nominal_wall(pressure, nominal_od=outlet_od, smys=outlet_smys, **basis))
    header_excess, outlet_excess = (header_wall - header_required, outlet_wall - outlet_required)
    opening = outlet_od - 2 * outlet_wall
    if stop_on_wall_deficiency and min(header_excess, outlet_excess) < 0:
        return ({'header_wall': {'required_wall_in': header_required, 'excess_wall_in': header_excess}, 'outlet_wall': {'required_wall_in': outlet_required, 'excess_wall_in': outlet_excess, 'opening_in': opening}}, None)
    zone = reinforcement_zone(finished_opening_length_along_run=opening, branch_inside_diameter=opening, header_wall_thickness=header_wall, branch_wall_thickness=outlet_wall)
    first = example == 'F-2.1'
    thickness = q(reinforcement['plate_thickness_in' if first else 'selected_plate_thickness_in'])
    outlet_limit = zone.outward_extent_from_header_or_reinforcement + thickness
    header_limit = zone.normal_extent_from_header_surface
    limit = min(outlet_limit, header_limit)
    header_area = _printed(header_excess * opening)
    gross_outlet_area = _printed(2 * outlet_excess * limit)
    outlet_area = _printed(gross_outlet_area * outlet_smys / header_smys)
    required_area = _printed(header_required * opening)
    required_added = required_area - header_area - outlet_area
    if first:
        plate_width = q(reinforcement['plate_diameter_in'])
        plate_details = {}
    else:
        minimum_added_length = _printed(required_added / thickness)
        plate_width = ceil(outlet_od + minimum_added_length)
        plate_details = {'approximate_plate_thickness_in': _printed(required_added / (q(reinforcement['approximation_plate_length_in']) - outlet_od)), 'minimum_added_length_in': minimum_added_length, 'selected_plate_length_in': q(plate_width)}
    plate_area = _printed(thickness * (plate_width - outlet_od))
    weld_area = _printed(q(reinforcement['weld_count'], 2) * q(reinforcement['weld_leg_in']) ** 2)
    provided_area = plate_area + weld_area
    review = review_reinforcement_area(zone, required_header_wall_thickness=header_required, header_excess_area=header_area, branch_excess_area=outlet_area, header_allowable_working_stress=header_smys, added_metal=(AddedMetal(provided_area, header_smys),))
    steps = {'header_wall': {'required_wall_in': header_required, 'excess_wall_in': header_excess}, 'outlet_wall': {'required_wall_in': outlet_required, 'excess_wall_in': outlet_excess, 'opening_in': opening}, 'required_area': {'area_in2': required_area}, 'header_area': {'area_in2': header_area}, 'outlet_area': {'outlet_limit_in': outlet_limit, 'header_limit_in': header_limit, 'selected_limit_in': limit, 'gross_area_in2': gross_outlet_area, 'credited_area_in2': outlet_area}, 'added_area': {'required_area_in2': required_added, 'plate_area_in2': plate_area, 'weld_area_in2': weld_area, 'provided_area_in2': provided_area, **plate_details}}
    return (steps, review)
