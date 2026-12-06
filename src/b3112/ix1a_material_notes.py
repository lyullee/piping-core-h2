"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from fractions import Fraction
import re
from .gr52_operations import _work_control_finding
from .pl1_scope import _measurement

def review_note6_final_heat_treatment(*, final_heat_treatment_conforms=None):
    """See the public API and extraction documentation."""
    return _work_control_finding('final_heat_treatment_conforms_to_applicable_requirements', _piping_reference_rc3('rc3:b3112.ix1a_material_notes:15:68'), True, final_heat_treatment_conforms, page=216)

def note22_carbide_precipitation(*, material_carbon_percent=None):
    """Report whether carbon exceeds the level discussed in Note (22)."""
    carbon = _measurement(material_carbon_percent, 'material carbon percent', 0, 100)
    threshold = Fraction(_piping_reference_rc3('rc3:b3112.ix1a_material_notes:23:25'), _piping_reference_rc3('rc3:b3112.ix1a_material_notes:23:28'))
    return {'carbon_threshold_percent': threshold, 'increased_carbide_precipitation_tendency': None if carbon is None else carbon > threshold}

def review_note14_thickness(*, printed_size, thickness_in=None):
    """Evaluate the size entry in the selected IX-1A row."""
    thickness = _measurement(thickness_in, 'material thickness in inches', minimum=0)
    if thickness == 0:
        raise ValueError('Material thickness must be positive')
    bounds = (None, None)
    if printed_size == 'All':
        met = True
    else:
        match = re.fullmatch('(?:≤([0-9.]+)|([0-9.]+)–([0-9.]+))(?:thk\\.)?', printed_size or '')
        met = None
        if match:
            lower = Fraction(match[_piping_reference_rc3('rc3:b3112.ix1a_material_notes:40:35')]) if match[2] else None
            upper = Fraction(match[_piping_reference_rc3('rc3:b3112.ix1a_material_notes:41:35')] or match[_piping_reference_rc3('rc3:b3112.ix1a_material_notes:41:47')])
            bounds = (lower, upper)
            if thickness is not None:
                met = (lower is None or thickness >= lower) and thickness <= upper
    finding = _work_control_finding('thickness_matches_tabulated_properties', _piping_reference_rc3('rc3:b3112.ix1a_material_notes:46:50'), True, met, page=216)
    return {'finding': finding, 'thickness_bounds_in': bounds, 'printed_size': printed_size}

def ix1a_note16_pipe_tensile_basis(*, nominal_size=None, size_system='NPS', schedule=None):
    """See the public API and extraction documentation."""
    from .gr52_operations import _both_conditions
    size_limits = _piping_reference('b3112.ix1a_material_notes:53:18')
    if size_system not in size_limits:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ix1a_material_notes:57:25'))
    size = _measurement(nominal_size, _piping_reference_rc3('rc3:b3112.ix1a_material_notes:58:38'), minimum=0)
    schedule = _measurement(schedule, _piping_reference_rc3('rc3:b3112.ix1a_material_notes:59:38'), minimum=0)
    if size == 0 or schedule == 0:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ix1a_material_notes:61:25'))
    size_limit = size_limits[size_system]
    applies = _both_conditions(None if size is None else size >= size_limit, None if schedule is None else schedule >= 140)
    return {'applies': applies, 'nominal_size_threshold': size_limit, 'size_system': size_system, 'schedule_threshold': _piping_reference_rc3('rc3:b3112.ix1a_material_notes:66:34'), 'specified_minimum_tensile_mpa': _piping_reference_rc3('rc3:b3112.ix1a_material_notes:66:72') if applies else None, 'specified_minimum_tensile_ksi': _piping_reference_rc3('rc3:b3112.ix1a_material_notes:67:45') if applies else None}

def ix1a_thick_material_tensile_basis(*, note_label, thickness=None, unit='in'):
    """Resolve the Note (17) or (18) tensile basis above the printed thickness."""
    limits = _piping_reference('b3112.ix1a_material_notes:70:13')
    strengths = _piping_reference('b3112.ix1a_material_notes:71:16')
    if unit not in limits or note_label not in strengths:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ix1a_material_notes:75:25'))
    thickness = _measurement(thickness, _piping_reference_rc3('rc3:b3112.ix1a_material_notes:76:40'), minimum=0)
    if thickness == 0:
        raise ValueError('Material thickness must be positive')
    limit = limits[unit]
    applies = None if thickness is None else thickness > limit
    mpa, ksi = strengths[note_label] if applies else (None, None)
    return {'applies': applies, 'thickness_threshold': limit, 'thickness_unit': unit, 'specified_minimum_tensile_mpa': mpa, 'specified_minimum_tensile_ksi': ksi}

def note19_small_pipe_stress_factor(*, outside_diameter=None, wall_thickness=None, unit='in', welding_waiver_verified=None, weld_qualification_minimum_tensile=None, tensile_unit='ksi', waiver_test_strengths=None, waiver_procedure_consistency_verified=None):
    """Resolve the Note (19) factor for stress and weld qualification tensile strength."""
    limits = _piping_reference('b3112.ix1a_material_notes:89:13')
    if unit not in limits:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ix1a_material_notes:93:25'))
    if tensile_unit not in {'ksi', 'MPa'}:
        raise ValueError('Note (19) tensile strength requires ksi or MPa')
    if welding_waiver_verified is not None and type(welding_waiver_verified) is not bool:
        raise ValueError('welding_waiver_verified must be bool or None')
    if waiver_test_strengths is not None or waiver_procedure_consistency_verified is not None:
        if welding_waiver_verified is not None:
            raise ValueError('Provide waiver test evidence or a verified waiver summary')
        from .gr52_operations import _both_conditions
        strengths = tuple((_measurement(value, 'waiver test tensile strength', minimum=0) for value in (() if waiver_test_strengths is None else waiver_test_strengths)))
        if any((value is None or value == 0 for value in strengths)):
            raise ValueError('Waiver test strengths must be positive numeric values')
        threshold = _piping_reference('b3112.ix1a_material_notes:105:20')[tensile_unit]
        tests_met = min(strengths) >= threshold if strengths else None
        welding_waiver_verified = _both_conditions(tests_met, waiver_procedure_consistency_verified)
        waiver_review = {'test_strengths': strengths, 'tests_meet_threshold': tests_met, 'procedure_consistency_verified': waiver_procedure_consistency_verified, 'waiver_verified': welding_waiver_verified}
    else:
        waiver_review = None
    diameter = _measurement(outside_diameter, _piping_reference_rc3('rc3:b3112.ix1a_material_notes:115:46'), minimum=0)
    thickness = _measurement(wall_thickness, _piping_reference_rc3('rc3:b3112.ix1a_material_notes:116:45'), minimum=0)
    tensile = _measurement(weld_qualification_minimum_tensile, _piping_reference_rc3('rc3:b3112.ix1a_material_notes:117:63'), minimum=0)
    if diameter == 0 or thickness == 0 or tensile == 0:
        raise ValueError('Note (19) dimensions and tensile strength must be positive')
    ratio = None if diameter is None or thickness is None else diameter / thickness
    if welding_waiver_verified is True or (diameter is not None and diameter >= limits[unit]):
        factor = Fraction(_piping_reference_rc3('rc3:b3112.ix1a_material_notes:122:26'))
    elif ratio is None:
        factor = None
    else:
        factor = Fraction(_piping_reference_rc3('rc3:b3112.ix1a_material_notes:126:26'), _piping_reference_rc3('rc3:b3112.ix1a_material_notes:126:29')) if ratio < 15 else Fraction(_piping_reference_rc3('rc3:b3112.ix1a_material_notes:126:61'))
    return {'factor': factor, 'diameter_to_thickness_ratio': ratio, 'waiver_review': waiver_review, 'unadjusted_weld_qualification_minimum_tensile': tensile, 'tensile_unit': tensile_unit, 'adjusted_weld_qualification_minimum_tensile': None if tensile is None or factor is None else tensile * factor, 'waiver_tensile_strength_ksi': _piping_reference_rc3('rc3:b3112.ix1a_material_notes:132:43'), 'waiver_tensile_strength_mpa': _piping_reference_rc3('rc3:b3112.ix1a_material_notes:132:78')}

def review_note41_temper(*, material_temper, printed_temper):
    """See the public API and extraction documentation."""
    listed = note41_listed_temper(material_temper)
    compatible = None
    if printed_temper is not None and re.fullmatch(_piping_reference_rc3('rc3:b3112.ix1a_material_notes:139:51'), printed_temper):
        compatible = listed in printed_temper.removesuffix('wld.').split(',')
    finding = _work_control_finding('listed_temper_matches_selected_row', _piping_reference_rc3('rc3:b3112.ix1a_material_notes:142:46'), True, compatible, page=217)
    return {'finding': finding, 'listed_temper': listed}

def note41_listed_temper(material_temper):
    """See the public API and extraction documentation."""
    if not isinstance(material_temper, str) or not material_temper.strip():
        raise ValueError('Provide the material temper designation')
    temper = material_temper.strip().upper()
    return {'T451': 'T4', 'T4510': 'T4', 'T4511': 'T4', 'T651': 'T6', 'T6510': 'T6', 'T6511': 'T6'}.get(temper, temper)

def review_note45_clad_plate_thickness(*, thickness=None, unit='in'):
    """Check the strict thickness limit for the Note (45) table values."""
    limits = {'in': Fraction(_piping_reference_rc3('rc3:b3112.ix1a_material_notes:160:29'), _piping_reference_rc3('rc3:b3112.ix1a_material_notes:160:32')), 'mm': Fraction(_piping_reference_rc3('rc3:b3112.ix1a_material_notes:160:51'), _piping_reference_rc3('rc3:b3112.ix1a_material_notes:160:56'))}
    if unit not in limits:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ix1a_material_notes:162:25'))
    thickness = _measurement(thickness, 'clad plate thickness', minimum=0)
    if thickness == 0:
        raise ValueError('Clad plate thickness must be positive')
    limit = limits[unit]
    finding = _work_control_finding('clad_plate_thickness_within_tabulated_range', _piping_reference_rc3('rc3:b3112.ix1a_material_notes:168:55'), True, None if thickness is None else thickness < limit, page=217)
    return {'finding': finding, 'exclusive_upper_limit': limit, 'unit': unit}

def note42_impact_test_temperature(*, thickness=None, unit='in'):
    """See the public API and extraction documentation."""
    if unit not in {'in', 'mm'}:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ix1a_material_notes:177:25'))
    thickness = _measurement(thickness, _piping_reference_rc3('rc3:b3112.ix1a_material_notes:178:40'), minimum=0)
    if thickness == 0:
        raise ValueError('Plate thickness must be positive')
    if thickness is None:
        return {'status': 'needs_thickness'}
    lower, upper = _piping_reference('b3112.ix1a_material_notes:181:19') if unit == 'in' else _piping_reference('b3112.ix1a_material_notes:181:47')
    if thickness > upper:
        return {'status': 'outside_lighter_wall_ranges'}
    item, celsius, fahrenheit = _piping_reference('b3112.ix1a_material_notes:184:32') if thickness <= lower else _piping_reference('b3112.ix1a_material_notes:184:77')
    return {'status': 'resolved', 'item': item, 'impact_test_temperature_c': celsius, 'impact_test_temperature_f': fahrenheit}

def review_note40_killed_steel(*, temperature_f, killed_steel_advantages_considered=None):
    """Check whether the Note (40) recommendation was addressed."""
    temperature = _measurement(temperature_f, _piping_reference_rc3('rc3:b3112.ix1a_material_notes:193:46'))
    return _work_control_finding('killed_steel_advantages_considered', _piping_reference_rc3('rc3:b3112.ix1a_material_notes:195:46'), None if temperature is None else temperature > 900, killed_steel_advantages_considered, advisory=True, page=217)

def review_note37_thermal_instability(*, temperature_f):
    """Report the recommendation against service above 800 °F."""
    temperature = _measurement(temperature_f, _piping_reference_rc3('rc3:b3112.ix1a_material_notes:203:46'))
    return _work_control_finding('service_within_recommended_temperature', _piping_reference_rc3('rc3:b3112.ix1a_material_notes:205:50'), True, None if temperature is None else temperature <= 800, advisory=True, page=217)

def review_note36_pipe_condition(*, expansion=None, supply_condition=None):
    """See the public API and extraction documentation."""
    clause = _piping_reference_rc3('rc3:b3112.ix1a_material_notes:212:13')
    return (_work_control_finding('pipe_expansion_condition_permitted', clause, True, None if expansion is None else expansion in ('non_expanded', 'cold_expanded'), page=_piping_reference_rc3('rc3:b3112.ix1a_material_notes:216:96')), _work_control_finding('pipe_supply_condition_permitted', clause, True, None if supply_condition is None else supply_condition in ('as_rolled', 'normalized', 'normalized_and_tempered'), page=_piping_reference_rc3('rc3:b3112.ix1a_material_notes:222:20')))

def review_note35_operating_temperature(*, maximum_operating_temperature_f=None):
    """See the public API and extraction documentation."""
    temperature = _measurement(maximum_operating_temperature_f, _piping_reference_rc3('rc3:b3112.ix1a_material_notes:229:64'))
    return _work_control_finding('maximum_operating_temperature_within_limit', _piping_reference_rc3('rc3:b3112.ix1a_material_notes:231:54'), True, None if temperature is None else temperature <= 500, page=217)

def review_note54_austenitic_grade(*, austenitic_grade=None):
    """Check the grade restriction for IX-1A rows citing Note (54)."""
    return _work_control_finding('austenitic_grade_verified', _piping_reference_rc3('rc3:b3112.ix1a_material_notes:238:62'), True, austenitic_grade, page=217)

def review_note15_tensile_verification(*, tensile_and_yield_verified=None, material_spec_requires_test=None, purchase_order_requires_test=None):
    """Review the tensile test and conditional purchase-order requirements."""
    if material_spec_requires_test is not None and type(material_spec_requires_test) is not bool:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ix1a_material_notes:246:25'))
    purchase_order_applies = None if material_spec_requires_test is None else not material_spec_requires_test
    if purchase_order_requires_test is True:
        purchase_order_applies = material_spec_requires_test is not True
    clause = _piping_reference_rc3('rc3:b3112.ix1a_material_notes:250:13')
    return (_work_control_finding('minimum_tensile_and_yield_verified_by_test', clause, True, tensile_and_yield_verified, page=_piping_reference_rc3('rc3:b3112.ix1a_material_notes:253:63')), _work_control_finding('tensile_test_specified_in_purchase_order', clause, purchase_order_applies, purchase_order_requires_test, page=_piping_reference_rc3('rc3:b3112.ix1a_material_notes:255:65')))

def review_note33_die_forging(*, die_forged=None):
    """See the public API and extraction documentation."""
    return _work_control_finding('die_forging_verified', _piping_reference_rc3('rc3:b3112.ix1a_material_notes:261:57'), True, die_forged, page=217)

def review_note30_solution_heat_treatment(*, temperature_f, solution_heat_treated=None, gr213_impact_test_met=None):
    """See the public API and extraction documentation."""
    temperature = _measurement(temperature_f, _piping_reference_rc3('rc3:b3112.ix1a_material_notes:267:46'))
    for value in (solution_heat_treated, gr213_impact_test_met):
        if value is not None and type(value) is not bool:
            raise ValueError('Note (30) evidence must be bool or None')
    below_minimum = None if temperature is None else temperature < -20
    alternatives = (solution_heat_treated, gr213_impact_test_met)
    evidence = True if True in alternatives else None if None in alternatives else False
    return _work_control_finding('solution_treatment_or_gr213_impact_test', _piping_reference_rc3('rc3:b3112.ix1a_material_notes:275:76'), below_minimum, evidence, page=217)

def review_note31_seamless_fitting(*, base_specification=None, comparable_a240_grade=None, permitted_grade_verified=None, impact_requirements_met=None):
    """See the public API and extraction documentation."""
    from .gr52_operations import _both_conditions
    spec = None if base_specification is None else ''.join(base_specification.upper().split()).removeprefix('ASTM')
    if spec not in (None, 'A312', 'A240', 'A182', 'A276'):
        raise ValueError(_piping_reference_rc3('rc3:b3112.ix1a_material_notes:286:25'))
    if comparable_a240_grade is not None and (spec != 'A276' or not comparable_a240_grade.strip()):
        raise ValueError(_piping_reference_rc3('rc3:b3112.ix1a_material_notes:288:25'))
    basis = 'A240' if spec == 'A276' else spec
    basis_verified = permitted_grade_verified
    if basis is None or (spec == 'A276' and comparable_a240_grade is None):
        basis_verified = _both_conditions(basis_verified, None)
    findings = (_work_control_finding('seamless_fitting_grade_basis_verified', _piping_reference_rc3('rc3:b3112.ix1a_material_notes:294:71'), True, basis_verified, page=_piping_reference_rc3('rc3:b3112.ix1a_material_notes:295:51')), _work_control_finding('seamless_fitting_impact_requirements_met', _piping_reference_rc3('rc3:b3112.ix1a_material_notes:296:74'), True, _both_conditions(basis_verified, impact_requirements_met), page=_piping_reference_rc3('rc3:b3112.ix1a_material_notes:297:94')))
    return {'findings': findings, 'basis_specification': basis, 'comparable_a240_grade': comparable_a240_grade, 'use_basis_minimum_temperature_and_stress': spec == 'A276'}

def review_note53_casting_constituents(*, lowest_melting_temperature=None, flame_temperature=None, absolute_unit='K', note_applies=True, multiplier=Fraction(_piping_reference_rc3('rc3:b3112.ix1a_material_notes:304:97'), _piping_reference_rc3('rc3:b3112.ix1a_material_notes:304:100'))):
    """Compare same-scale absolute temperatures for the Note (53) advisory."""
    if absolute_unit not in {'K', 'R'}:
        raise ValueError('Use the same absolute temperature scale, K or R')
    melting = _measurement(lowest_melting_temperature, 'lowest constituent melting temperature', minimum=0)
    flame = _measurement(flame_temperature, _piping_reference_rc3('rc3:b3112.ix1a_material_notes:309:44'), minimum=0)
    if melting == 0 or flame == 0:
        raise ValueError('Absolute temperatures must be positive')
    threshold = None if flame is None else flame * multiplier
    finding = _work_control_finding('constituent_melting_temperature_meets_advisory', _piping_reference_rc3('rc3:b3112.ix1a_material_notes:314:58'), note_applies, None if melting is None or threshold is None else melting >= threshold, advisory=True, page=217)
    return {'finding': finding, 'threshold': threshold, 'absolute_unit': absolute_unit}

def review_note52_casting_impregnation(*, polymer_impregnated=None, note_applies=True):
    """See the public API and extraction documentation."""
    if polymer_impregnated is not None and type(polymer_impregnated) is not bool:
        raise ValueError('polymer_impregnated must be bool or None')
    return _work_control_finding('polymer_impregnated_casting_avoided', _piping_reference_rc3('rc3:b3112.ix1a_material_notes:324:72'), note_applies, None if polymer_impregnated is None else not polymer_impregnated, advisory=True, page=217)

def review_note29_joined_material(*, joining_method=None, annealed_stress_basis_verified=None):
    """Check the required stress basis for joined material under Note (29)."""
    methods = {'welded', 'brazed', 'soldered', 'none', 'other'}
    if joining_method is not None and joining_method not in methods:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ix1a_material_notes:333:25'))
    applies = None if joining_method is None else joining_method in {'welded', 'brazed', 'soldered'}
    return _work_control_finding('annealed_stress_basis_verified', _piping_reference_rc3('rc3:b3112.ix1a_material_notes:335:67'), applies, annealed_stress_basis_verified, page=216)

def review_high_temperature_heat_treatment(*, note_label, temperature_f, trigger_f, minimum_treatment_f, treatment_temperature_f=None, water_quenched_or_rapidly_cooled=None):
    """See the public API and extraction documentation."""
    temperature = _measurement(temperature_f, _piping_reference_rc3('rc3:b3112.ix1a_material_notes:342:46'))
    treatment = _measurement(treatment_temperature_f, _piping_reference_rc3('rc3:b3112.ix1a_material_notes:343:54'))
    applies = None if temperature is None else temperature > trigger_f
    clause = f"{_piping_reference_rc3('rc3:b3112.ix1a_material_notes:345:15:f0')}{note_label})"
    findings = [_work_control_finding('minimum_heat_treatment_temperature_met', clause, applies, None if treatment is None else treatment >= minimum_treatment_f, page=_piping_reference_rc3('rc3:b3112.ix1a_material_notes:347:108'))]
    if note_label == '26':
        findings.append(_work_control_finding('water_quenched_or_rapidly_cooled', clause, applies, water_quenched_or_rapidly_cooled, page=216))
    return tuple(findings)

def review_graphitization_note(*, note_label, temperature_f, threshold_f, prolonged_exposure=None, graphitization_considered=None):
    """See the public API and extraction documentation."""
    from .gr52_operations import _both_conditions
    temperature = _measurement(temperature_f, _piping_reference_rc3('rc3:b3112.ix1a_material_notes:359:46'))
    applies = _both_conditions(prolonged_exposure, None if temperature is None else temperature > threshold_f)
    return _work_control_finding('graphitization_considered', f"{_piping_reference_rc3('rc3:b3112.ix1a_material_notes:361:64:f0')}{note_label})", applies, graphitization_considered, advisory=True, page=217)

def review_ix1b_note2_furnace_butt_weld(*, furnace_butt_welded=None):
    """See the public API and extraction documentation."""
    if furnace_butt_welded is not None and type(furnace_butt_welded) is not bool:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ix1a_material_notes:368:25'))
    return _work_control_finding('furnace_butt_weld_excluded', _piping_reference_rc3('rc3:b3112.ix1a_material_notes:370:38'), True, None if furnace_butt_welded is None else not furnace_butt_welded, page=218)

def review_ix1b_note3_spiral_weld(*, spiral_welded=None):
    """Check the Note(3) prohibition only for the source rows that cite it."""
    if spiral_welded is not None and type(spiral_welded) is not bool:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ix1a_material_notes:378:25'))
    return _work_control_finding('spiral_weld_excluded', _piping_reference_rc3('rc3:b3112.ix1a_material_notes:379:56'), True, None if spiral_welded is None else not spiral_welded, page=218)

def review_note55_furnace_butt_weld(*, furnace_butt_welded=None):
    """Check the weld process prohibition on a row citing Note (55)."""
    if furnace_butt_welded is not None and type(furnace_butt_welded) is not bool:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ix1a_material_notes:386:25'))
    permitted = None if furnace_butt_welded is None else not furnace_butt_welded
    return _work_control_finding('furnace_butt_weld_excluded', _piping_reference_rc3('rc3:b3112.ix1a_material_notes:388:63'), True, permitted, page=217)

def review_note49_annealed_stress(*, temperature_f, heat_treatment=None, temperature_threshold_f=950, printed_temperature_f=1000, printed_annealed_stress_psi=8000):
    """Resolve the specific annealed stress value printed in Note (49)."""
    if heat_treatment not in (None, 'unknown', 'normalized_and_tempered', 'annealed'):
        raise ValueError(_piping_reference_rc3('rc3:b3112.ix1a_material_notes:395:25'))
    temperature = _measurement(temperature_f, _piping_reference_rc3('rc3:b3112.ix1a_material_notes:396:46'))
    applies = heat_treatment == 'annealed' and temperature > temperature_threshold_f
    status = 'not_applicable'
    if applies:
        status = 'printed_match' if temperature == printed_temperature_f else 'temperature_requires_separate_review'
    return {'applies': applies, 'status': status, 'temperature_threshold_f': temperature_threshold_f, 'printed_temperature_f': printed_temperature_f, 'printed_annealed_stress_psi': printed_annealed_stress_psi}

def review_note44_pipe_heat_treatment(*, gr36_heat_treatment_requirements_met=None):
    """See the public API and extraction documentation."""
    return _work_control_finding('gr36_heat_treatment_requirements_met', _piping_reference_rc3('rc3:b3112.ix1a_material_notes:407:73'), True, gr36_heat_treatment_requirements_met, page=217)

def review_note13_radiography(*, radiography_after_heat_treatment=None):
    """Check the documented examination sequence for a row citing Note (13)."""
    return _work_control_finding('radiography_after_heat_treatment', _piping_reference_rc3('rc3:b3112.ix1a_material_notes:414:44'), True, radiography_after_heat_treatment, page=216)

def review_note48_weld_carbon(*, temperature_f, weld_carbon_percent=None, trigger_f=850, minimum_carbon_percent=Fraction(_piping_reference_rc3('rc3:b3112.ix1a_material_notes:420:77'), _piping_reference_rc3('rc3:b3112.ix1a_material_notes:420:80'))):
    """See the public API and extraction documentation."""
    temperature = _measurement(temperature_f, _piping_reference_rc3('rc3:b3112.ix1a_material_notes:422:46'))
    carbon = _measurement(weld_carbon_percent, 'weld carbon percent', 0, 100)
    return _work_control_finding('weld_carbon_above_minimum', _piping_reference_rc3('rc3:b3112.ix1a_material_notes:425:37'), None if temperature is None else temperature > trigger_f, None if carbon is None else carbon > minimum_carbon_percent, page=217)

def review_high_temperature_carbon(*, note_label, temperature_f, material_carbon_percent=None):
    """See the public API and extraction documentation."""
    trigger_f = _piping_reference('b3112.ix1a_material_notes:431:16')[note_label]
    temperature = _measurement(temperature_f, _piping_reference_rc3('rc3:b3112.ix1a_material_notes:434:46'))
    carbon = _measurement(material_carbon_percent, 'material carbon percent', 0, 100)
    return _work_control_finding('material_carbon_at_least_minimum', f"{_piping_reference_rc3('rc3:b3112.ix1a_material_notes:437:46:f0')}{note_label})", None if temperature is None else temperature > trigger_f, None if carbon is None else carbon >= Fraction(_piping_reference_rc3('rc3:b3112.ix1a_material_notes:439:55'), _piping_reference_rc3('rc3:b3112.ix1a_material_notes:439:58')), page=216)
