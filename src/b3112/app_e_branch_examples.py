"""Reproduce Appendix E welded branch examples using the IP area balance."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from decimal import Context, Decimal, localcontext
from .ip32_coefficient import SteelFamily, TemperatureUnit
from .ip32_straight_pipe import StraightPipeInput, calculate_straight_pipe
from .ip34_branch_route import BranchInput, ConnectionKind, review_branch_route
from .ip34_welded_branch import AddedMetal, ReinforcementInput, calculate_reinforcement

def calculate_example_5_run_wall(*, allowable_stress_psi, quality_factor, material_factor, minimum_wall_in):
    """Check the E-6 header using caller-verified factors and minimum wall."""
    return calculate_straight_pipe(StraightPipeInput(internal_gauge_pressure=Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:13:40')), outside_diameter=Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:13:71')), allowable_stress=allowable_stress_psi, quality_factor=quality_factor, material_factor=material_factor, mechanical_allowance=Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:15:37')), corrosion_allowance=Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:15:69')), erosion_allowance=Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:15:104')), steel_family=SteelFamily.FERRITIC, temperature=Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:16:63')), temperature_unit=TemperatureUnit.FAHRENHEIT, selected_minimum_wall=minimum_wall_in))

def replay_example_5(*, coupling_minimum_wall_in_zone=None, unthreaded_branch_wall=None, run_pressure_design_verified=None):
    """Evaluate the E-6 coupling route with the unreported evidence supplied separately."""
    if run_pressure_design_verified is not None and type(run_pressure_design_verified) is not bool:
        raise ValueError('run_pressure_design_verified must be bool or None')
    route = review_branch_route(BranchInput(ConnectionKind.COUPLING, Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:27:41')), Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:27:59')), Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:27:77')), Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:27:95')), True, branch_dn=Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:28:32')), welded_to_run=True, meets_gr349=True, threaded_or_socket_coupling=True, run_dn=Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:29:57')), coupling_rating_class=3000, coupling_minimum_wall_in_zone=coupling_minimum_wall_in_zone, unthreaded_branch_wall=unthreaded_branch_wall))
    if route.status == 'inherent_strength':
        status = {True: 'met', False: 'not_met', None: 'needs_evidence'}[run_pressure_design_verified]
    elif None in (coupling_minimum_wall_in_zone, unthreaded_branch_wall):
        status = 'needs_evidence'
    else:
        status = 'reinforcement_review'
    return {'published_additional_reinforcement_required': False, 'coupling_route': route, 'run_pressure_design_verified': run_pressure_design_verified, 'status': status}

def replay_example_1():
    """Reproduce E-2 at the precision used for its printed intermediate inputs."""
    with localcontext(Context(prec=34)):
        run_wall = Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:49:27'))
        branch_wall = Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:50:30'))
        pressure = Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:51:27'))
        allowable = Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:52:28'))
        denominator = 2 * (allowable + Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:53:47')) * pressure)
        run_od = Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:54:25'))
        branch_od = Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:55:28'))
        precision = Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:56:28'))
        return calculate_reinforcement(ReinforcementInput(branch=BranchInput(ConnectionKind.DIRECT_WELD, run_od, run_wall, branch_od, Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:58:96')), True, welded_to_run=True, meets_gr349=True), branch_wall=branch_wall, run_pressure_wall=(pressure * run_od / denominator).quantize(precision), branch_pressure_wall=(pressure * branch_od / denominator).quantize(precision), allowance=Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:63:30')), run_allowable_stress=allowable, branch_allowable_stress=allowable, added_metal=(AddedMetal(Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:66:44')) ** _piping_reference_rc3('rc3:b3112.app_e_branch_examples:66:56'), allowable),)))

def replay_example_2():
    """Solve E-3 using its printed area coefficients and pressure relation."""
    with localcontext(Context(prec=34)):
        reinforcement_constant = Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:73:41'))
        required_coefficient = Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:74:39'))
        reinforcement_coefficient = Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:75:44'))
        q = reinforcement_constant / (required_coefficient + reinforcement_coefficient)
        pressure = Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:77:27')) * q / (1 - Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:77:53')) * q)
        published_pressure = Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:78:37'))
        published_q = published_pressure / (Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:79:52')) + Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:79:69')) * published_pressure)
        printed_slope = Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:80:32'))
        printed_constant = Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:81:35'))
        corrected_coefficient = 1 - printed_slope
        printed_coefficient = Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:83:38'))
        return {'balanced_q': q, 'balanced_design_pressure_psig': pressure, 'balanced_required_area_in2': required_coefficient * q, 'published_design_pressure_psig': published_pressure, 'reinforcement_margin_at_published_pressure_in2': reinforcement_constant - (reinforcement_coefficient + required_coefficient) * published_q, 'geometry_balance': _example_2_geometry_balance(), 'opening_rounding_audit': {'minimum_wall_before_rounding_in': Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:94:59')) * Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:94:78')), 'minimum_wall_as_printed_in': Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:95:54')), 'opening_using_printed_wall_in': Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:96:57')) - _piping_reference_rc3('rc3:b3112.app_e_branch_examples:96:68') * Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:96:80'))}, 'printed_algebra_audit': {'printed_q': Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:99:37')), 'printed_rhs_constant': printed_constant, 'printed_rhs_pressure_coefficient': printed_slope, 'printed_rearranged_pressure_coefficient': printed_coefficient, 'rearranged_pressure_coefficient_from_printed_rhs': corrected_coefficient, 'pressure_from_printed_rhs_psig': printed_constant / corrected_coefficient, 'pressure_from_printed_rearrangement_psig': printed_constant / printed_coefficient}}

def _example_2_geometry_balance():
    """Rebuild the balance from nominal dimensions before intermediate rounding."""
    run_od, branch_od = (Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:112:32')), Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:112:50')))
    minimum_wall_factor = Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:113:34'))
    run_wall = ring_wall = Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:114:35')) * minimum_wall_factor
    branch_wall = Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:115:26')) * minimum_wall_factor
    allowable, ring_allowable = (Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:116:40')), Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:116:55')))
    weld_conversion = Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:117:30'))
    weld_area = (Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:118:25')) / weld_conversion) ** 2 + (Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:119:16')) * Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:119:33')) / weld_conversion) ** 2
    ring_area = ring_wall * (Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:121:37')) - branch_od)
    added = (AddedMetal(ring_area, ring_allowable), AddedMetal(weld_area, allowable))
    branch = BranchInput(ConnectionKind.DIRECT_WELD, run_od, run_wall, branch_od, Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:123:90')), True, welded_to_run=True, meets_gr349=True)

    def area_balance(q):
        return calculate_reinforcement(ReinforcementInput(branch=branch, branch_wall=branch_wall, run_pressure_wall=run_od * q, branch_pressure_wall=branch_od * q, allowance=Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:129:66')), run_allowable_stress=allowable, branch_allowable_stress=allowable, added_metal=added, ring_thickness=ring_wall))
    zero = area_balance(Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:135:32'))).margin
    trial_q = Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:136:22'))
    q = zero * trial_q / (zero - area_balance(trial_q).margin)
    pressure = 2 * allowable * q / (1 - Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:138:48')) * q)
    return {'balanced_design_pressure_psig': pressure, 'balanced_q': q, 'ring_area_before_stress_adjustment_in2': ring_area, 'weld_area_in2': weld_area, 'review': area_balance(q)}

def replay_example_3():
    """See the public API and extraction documentation."""
    with localcontext(Context(prec=34)):
        pressure = Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:151:27'))
        allowable = Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:152:28'))
        run_od, branch_od = (Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:153:36')), Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:153:49')))
        run_wall, branch_wall = (Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:154:40')), Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:154:58')))
        allowance, ring_wall = (Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:155:39')), Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:155:57')))
        sine = Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:156:23'))
        denominator = 2 * (allowable + Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:157:47')) * pressure)
        precision = Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:158:28'))
        ring_area = ring_wall * (12 - branch_od / sine)
        weld_area = 2 * Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:160:32')) ** 2
        return calculate_reinforcement(ReinforcementInput(branch=BranchInput(ConnectionKind.DIRECT_WELD, run_od, run_wall, branch_od, Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:162:96')), True, welded_to_run=True, meets_gr349=True), branch_wall=branch_wall, run_pressure_wall=(pressure * run_od / denominator).quantize(precision), branch_pressure_wall=(pressure * branch_od / denominator).quantize(precision), allowance=allowance, run_allowable_stress=allowable, branch_allowable_stress=allowable, added_metal=(AddedMetal(ring_area, allowable), AddedMetal(weld_area, allowable)), ring_thickness=ring_wall, effective_opening=((branch_od - 2 * (branch_wall - allowance)) / sine).quantize(precision)))

def replay_example_4():
    """See the public API and extraction documentation."""
    with localcontext(Context(prec=34)):
        pressure, allowable = (Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:179:38')), Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:179:52')))
        run_od, branch_od = (Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:180:36')), Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:180:54')))
        denominator = 2 * (allowable + Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:181:47')) * pressure)
        precision = Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:182:28'))
        run_wall = (pressure * run_od / denominator).quantize(precision)
        branch_wall = (pressure * branch_od / denominator).quantize(precision)
        ring_wall = (Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:185:29')) * Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:185:48'))).quantize(Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:185:75')))
        ring_height = min(Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:186:34')) * run_wall, Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:187:34')) * branch_wall + ring_wall).quantize(Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:187:85')))
        ring_area = ring_height * (Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:188:43')) - branch_od)
        weld_leg = (Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:189:28')) * Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:189:45')) / Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:189:64'))).quantize(Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:189:91')))
        return calculate_reinforcement(ReinforcementInput(branch=BranchInput(ConnectionKind.DIRECT_WELD, run_od, run_wall, branch_od, Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:191:96')), True, welded_to_run=True, meets_gr349=True), branch_wall=branch_wall, run_pressure_wall=run_wall, branch_pressure_wall=branch_wall, allowance=Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:196:30')), run_allowable_stress=allowable, branch_allowable_stress=allowable, added_metal=(AddedMetal(ring_area.quantize(Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:199:63'))), allowable), AddedMetal((weld_leg ** _piping_reference_rc3('rc3:b3112.app_e_branch_examples:200:49')).quantize(Decimal(_piping_reference_rc3('rc3:b3112.app_e_branch_examples:200:69'))), allowable)), ring_thickness=ring_wall))
