"""Operating stress limits and equivalent cycles under Appendix B."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from decimal import Decimal, localcontext
from fractions import Fraction
from itertools import combinations
from .gr52_operations import _both_conditions, _work_control_finding
from .ip61_joint_quality import review_joint_examination
from .pl1_scope import _measurement

def select_axial_stress_intensification_factor(*, component_kind, applicable_axial_sif=None, b313_out_of_plane_sif=None):
    """Select B-3's axial factor using component data or the printed fallback."""
    if component_kind not in ('elbow', 'other'):
        raise ValueError('component_kind must be elbow or other')
    direct = _measurement(applicable_axial_sif, 'applicable axial SIF', 0)
    external = _measurement(b313_out_of_plane_sif, _piping_reference_rc3('rc3:b3112.app_b_operating_stress:16:51'), 0)
    if direct == 0 or external == 0:
        raise ValueError(_piping_reference_rc3('rc3:b3112.app_b_operating_stress:18:25'))
    if direct is not None:
        factor, basis = (direct, 'applicable_component_data')
    elif component_kind == 'elbow':
        factor, basis = (Fraction(_piping_reference_rc3('rc3:b3112.app_b_operating_stress:22:33')), 'appendix_b_elbow_default')
    else:
        factor, basis = (external, 'b31_3_appendix_d')
    return {'axial_sif': factor, 'basis': basis, 'status': 'resolved' if factor is not None else 'needs_evidence'}

def review_weld_quality(evidence, *, maximum_operating_stress_range=None, allowable_operating_stress=None, equivalent_cycles=None):
    """Apply the IP examination rules with the B-4 allowable stress substitution."""
    stress_range = _measurement(maximum_operating_stress_range, _piping_reference_rc3('rc3:b3112.app_b_operating_stress:32:64'), 0)
    allowable = _measurement(allowable_operating_stress, _piping_reference_rc3('rc3:b3112.app_b_operating_stress:33:57'), 0)
    cycles = _measurement(equivalent_cycles, 'equivalent cycles', 0)
    trigger = _both_conditions(None if None in (stress_range, allowable) else 5 * stress_range > 4 * allowable, None if cycles is None else cycles > 7000)
    return review_joint_examination(trigger, evidence)

def calculate_cold_spring_cases(design_displacement):
    """Scale a signed design displacement vector for the two B-5 analyses."""
    components = tuple((_measurement(value, 'cold spring displacement') for value in design_displacement))
    if not components or any((value is None for value in components)):
        raise ValueError(_piping_reference_rc3('rc3:b3112.app_b_operating_stress:46:25'))
    return {'two_thirds': tuple((value * Fraction(_piping_reference_rc3('rc3:b3112.app_b_operating_stress:48:45'), _piping_reference_rc3('rc3:b3112.app_b_operating_stress:48:48')) for value in components)), 'four_thirds': tuple((value * Fraction(_piping_reference_rc3('rc3:b3112.app_b_operating_stress:49:46'), _piping_reference_rc3('rc3:b3112.app_b_operating_stress:49:49')) for value in components))}

def summarize_cold_spring_reactions(reactions):
    """Return component extremes from both solved cases at one location."""
    cases = ('two_thirds', 'four_thirds')
    if set(reactions) != set(cases):
        raise ValueError('Supply solved two_thirds and four_thirds reaction cases')
    components = ('Fx', 'Fy', 'Fz', 'Mx', 'My', 'Mz')
    for case in cases:
        if set(reactions[case]) != set(components):
            raise ValueError(f'{case} must contain Fx, Fy, Fz, Mx, My and Mz')
    summary = {}
    for component in components:
        values = {case: _measurement(reactions[case][component], component) for case in cases}
        if None in values.values():
            raise ValueError(f'{component} requires a value for both cases')
        maximum = max(map(abs, values.values()))
        summary[component] = {'minimum': min(values.values()), 'maximum': max(values.values()), 'governing_absolute_value': maximum, 'governing_cases': tuple((case for case in cases if abs(values[case]) == maximum))}
    return summary

def review_reaction_basis(*, maximum_operating_load_used=None, sustained_loads_included=None, thermal_displacement_included=None, occasional_loads_applicable=None, occasional_loads_included=None, modulus_basis=None, reference_modulus_conservative=None, cold_spring_used=None, two_thirds_case_calculated=None, four_thirds_case_calculated=None, ambient_reactions_required=None, ambient_loads_considered=None, design_cold_spring_considered_at_ambient=None, self_springing_considered_at_ambient=None):
    """Review the B-5 reaction analysis basis for one piping system."""
    if modulus_basis not in (None, 'condition_temperature', 'reference'):
        raise ValueError('modulus_basis must be condition_temperature or reference')
    modulus_met = True if modulus_basis == 'condition_temperature' else reference_modulus_conservative
    if modulus_basis is None:
        modulus_met = None
    checks = (('maximum_operating_load_used', True, maximum_operating_load_used, _piping_reference_rc3('rc3:b3112.app_b_operating_stress:91:75')), ('sustained_loads_included', True, sustained_loads_included, _piping_reference_rc3('rc3:b3112.app_b_operating_stress:92:69')), ('thermal_displacement_included', True, thermal_displacement_included, _piping_reference_rc3('rc3:b3112.app_b_operating_stress:93:79')), ('occasional_loads_included', occasional_loads_applicable, occasional_loads_included, _piping_reference_rc3('rc3:b3112.app_b_operating_stress:94:94')), ('modulus_basis_supported', True, modulus_met, _piping_reference_rc3('rc3:b3112.app_b_operating_stress:95:55')), ('two_thirds_case_calculated', cold_spring_used, two_thirds_case_calculated, _piping_reference_rc3('rc3:b3112.app_b_operating_stress:96:85')), ('four_thirds_case_calculated', cold_spring_used, four_thirds_case_calculated, _piping_reference_rc3('rc3:b3112.app_b_operating_stress:97:87')), ('ambient_loads_considered', ambient_reactions_required, ambient_loads_considered, _piping_reference_rc3('rc3:b3112.app_b_operating_stress:98:91')), ('design_cold_spring_considered_at_ambient', ambient_reactions_required, design_cold_spring_considered_at_ambient, _piping_reference_rc3('rc3:b3112.app_b_operating_stress:100:51')), ('self_springing_considered_at_ambient', ambient_reactions_required, self_springing_considered_at_ambient, _piping_reference_rc3('rc3:b3112.app_b_operating_stress:101:115')))
    return tuple((_work_control_finding(field, 'B-5', applies, value, page=page) for field, applies, value, page in checks))

def calculate_operating_stress_components(*, axial_force, pipe_area, axial_sif, bending_stress, torsional_stress):
    """See the public API and extraction documentation."""
    force = _measurement(axial_force, _piping_reference_rc3('rc3:b3112.app_b_operating_stress:115:38'))
    area = _measurement(pipe_area, _piping_reference_rc3('rc3:b3112.app_b_operating_stress:116:35'), 0)
    sif = _measurement(axial_sif, _piping_reference_rc3('rc3:b3112.app_b_operating_stress:117:34'), 0)
    bending = _measurement(bending_stress, 'bending stress magnitude', 0)
    torsion = _measurement(torsional_stress, _piping_reference_rc3('rc3:b3112.app_b_operating_stress:119:45'))
    if None in (force, area, sif, bending, torsion) or area == 0 or sif == 0:
        raise ValueError(_piping_reference_rc3('rc3:b3112.app_b_operating_stress:121:25'))
    axial = sif * force / area
    squared = (abs(axial) + bending) ** 2 + 4 * torsion ** 2
    with localcontext() as context:
        context.prec = 34
        combined = (Decimal(squared.numerator) / Decimal(squared.denominator)).sqrt()
    return {'axial_stress': axial, 'combined_stress': combined, 'combined_stress_squared': squared}

def calculate_equivalent_operating_cycles(spectrum, *, reference_range=None):
    """Evaluate B1d from (nonnegative stress range, integer cycle count) bins."""
    bins = []
    for stress_range, cycles in spectrum:
        stress = _measurement(stress_range, _piping_reference_rc3('rc3:b3112.app_b_operating_stress:134:44'), 0)
        if stress is None or type(cycles) is not int or cycles < 0:
            raise ValueError(_piping_reference_rc3('rc3:b3112.app_b_operating_stress:136:29'))
        if cycles:
            bins.append((stress, cycles))
    observed_maximum = max((stress for stress, _ in bins), default=Fraction(_piping_reference_rc3('rc3:b3112.app_b_operating_stress:139:76')))
    maximum = _measurement(reference_range, 'reference stress range', 0)
    if maximum is None:
        maximum = observed_maximum
    elif maximum < observed_maximum:
        raise ValueError('Reference stress range cannot be below a counted range')
    maximum_cycles = sum((cycles for stress, cycles in bins if stress == maximum))
    lower_range_equivalent_cycles = sum((cycles * (stress / maximum) ** 5 for stress, cycles in bins if stress < maximum), Fraction(_piping_reference_rc3('rc3:b3112.app_b_operating_stress:148:17')))
    return {'maximum_operating_stress_range': maximum, 'cycles_at_maximum_range': maximum_cycles, 'equivalent_operating_cycles': maximum_cycles + lower_range_equivalent_cycles}

def calculate_operating_load_cases(cases, *, ambient_case, pipe_area, section_modulus, axial_sif, in_plane_sif, out_of_plane_sif, bending_section_modulus=None, cycle_counts=None):
    """See the public API and extraction documentation."""
    area, section, axial, in_plane, out_of_plane, bending_section = (_measurement(value, name, 0) for name, value in (('pipe_area', pipe_area), ('section_modulus', section_modulus), ('axial_sif', axial_sif), ('in_plane_sif', in_plane_sif), ('out_of_plane_sif', out_of_plane_sif), ('bending_section_modulus', section_modulus if bending_section_modulus is None else bending_section_modulus)))
    if any((value is None or value == 0 for value in (area, section, axial, in_plane, out_of_plane, bending_section))):
        raise ValueError(_piping_reference_rc3('rc3:b3112.app_b_operating_stress:176:25'))
    if ambient_case not in cases or len(cases) < 2:
        raise ValueError(_piping_reference_rc3('rc3:b3112.app_b_operating_stress:178:25'))
    loads = {}
    for label, components in cases.items():
        values = tuple((_measurement(value, f'{label} load') for value in components))
        if len(values) != 4 or None in values:
            raise ValueError(f'{label} must contain four signed load components')
        loads[label] = values

    def stress(components):
        force, moment_in, moment_out, torsion = components
        axial_magnitude = abs(axial * force / area)
        bending_squared = ((in_plane * moment_in) ** 2 + (out_of_plane * moment_out) ** 2) / bending_section ** 2
        torsional = torsion / (2 * section)
        with localcontext() as context:
            context.prec = 34

            def decimal(value):
                return Decimal(value.numerator) / Decimal(value.denominator)
            return ((decimal(axial_magnitude) + decimal(bending_squared).sqrt()) ** 2 + 4 * decimal(torsional ** 2)).sqrt()
    operating = {label: stress(values) for label, values in loads.items() if label != ambient_case}
    ranges = {(first, second): stress(tuple((a - b for a, b in zip(loads[first], loads[second])))) for first, second in combinations(loads, 2)}
    result = {'operating_stresses': operating, 'operating_stress_ranges': ranges, 'maximum_operating_stress': max(operating.values()), 'maximum_operating_stress_range': max(ranges.values())}
    if cycle_counts is not None:
        ranges_by_pair = {frozenset(pair): value for pair, value in ranges.items()}
        spectrum = []
        seen = set()
        for (first, second), count in cycle_counts.items():
            pair = frozenset((first, second))
            if pair not in ranges_by_pair or pair in seen:
                raise ValueError('Cycle counts require distinct, known condition pairs without duplicates')
            seen.add(pair)
            spectrum.append((ranges_by_pair[pair], count))
        result['cycle_review'] = calculate_equivalent_operating_cycles(spectrum, reference_range=result['maximum_operating_stress_range'])
    return result

def review_operating_stress_limit(*, cold_basic_allowable=None, hot_basic_allowable=None, stress_range_factor=None, maximum_operating_stress=None, maximum_operating_stress_range=None):
    """Evaluate B1a and compare both operating stress maxima in one stress unit."""
    cold = _measurement(cold_basic_allowable, 'cold basic allowable', 0)
    hot = _measurement(hot_basic_allowable, 'hot basic allowable', 0)
    factor = _measurement(stress_range_factor, _piping_reference_rc3('rc3:b3112.app_b_operating_stress:231:47'), 0)
    operating = _measurement(maximum_operating_stress, _piping_reference_rc3('rc3:b3112.app_b_operating_stress:232:55'), 0)
    stress_range = _measurement(maximum_operating_stress_range, _piping_reference_rc3('rc3:b3112.app_b_operating_stress:233:64'), 0)
    allowable = None if None in (cold, hot, factor) else 5 * factor * (cold + hot) / 4
    governing = None if None in (operating, stress_range) else max(operating, stress_range)
    known = [value for value in (operating, stress_range) if value is not None]
    meets_limit = None
    if allowable is not None:
        if any((value > allowable for value in known)):
            meets_limit = False
        elif governing is not None:
            meets_limit = True
    return {'allowable_operating_stress': allowable, 'governing_operating_stress': governing, 'findings': (_work_control_finding('operating_stress_within_limit', 'B-2(d)', True, meets_limit, page=_piping_reference_rc3('rc3:b3112.app_b_operating_stress:247:61')),)}
