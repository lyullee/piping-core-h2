"""Pressure-containing material prohibitions and metallic cladding rules."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from fractions import Fraction
from .gr52_operations import _both_conditions, _work_control_finding
from .ip106_hydrostatic import _number
from .ip34_design_evidence import Finding
from .material_criteria import temperature_criteria, temperature_value, exact_number

def review_material_scope(*, pressure_containing=None):
    """Classify applicability of GR-2.1.4(a) from the component's function."""
    if pressure_containing is not None and type(pressure_containing) is not bool:
        raise ValueError('pressure_containing must be bool or None')
    status = {True: 'met', False: 'not_applicable', None: 'needs_evidence'}[pressure_containing]
    return (Finding('pressure_containing_scope', 'GR-2.1.4(a)', status, _piping_reference_rc3('rc3:b3112.gr214_fluid_service:19:72')),)
MATERIAL_CONSIDERATIONS = _piping_reference('b3112.gr214_fluid_service:22:26')
FERRITIC_BRITTLENESS_LIMITS = _piping_reference('b3112.gr214_fluid_service:50:30')
SILICON_KILLED_STEEL_LIMITS = _piping_reference('b3112.gr214_fluid_service:51:30')
AUSTENITIC_SENSITIZATION_RANGES = _piping_reference('b3112.gr214_fluid_service:52:34')
TANTALUM_LIMITS = _piping_reference('b3112.gr214_fluid_service:53:18')
GRAPHITIZATION_LIMITS = _piping_reference('b3112.gr214_fluid_service:54:24')
GRAPHITIZATION_GROUPS = (frozenset(_piping_reference('b3112.gr214_fluid_service:56:14')), frozenset({_piping_reference_rc3('rc3:b3112.gr214_fluid_service:34:15'), _piping_reference_rc3('rc3:b3112.gr214_fluid_service:34:42'), _piping_reference_rc3('rc3:b3112.gr214_fluid_service:34:81')}))
TANTALUM_FIELDS = ('tantalum_gas_reactivity_above_threshold', 'tantalum_nascent_hydrogen_embrittlement_below_threshold')
NICKEL_SERVICE_LIMITS = _piping_reference('b3112.gr214_fluid_service:63:24')
NICKEL_FIELDS = tuple((field for field, item, _, _ in MATERIAL_CONSIDERATIONS if item.startswith('(4)')))
COPPER_FIELDS = tuple((field for field, item, _, _ in MATERIAL_CONSIDERATIONS if item.startswith('(6)')))
ALUMINUM_EXFOLIATION_LIMITS = _piping_reference('b3112.gr214_fluid_service:66:30')
ALUMINUM_FIELDS = tuple((field for field, item, _, _ in MATERIAL_CONSIDERATIONS if item.startswith('(5)')))

def review_material_considerations(*, pressure_containing=None, applicability=None, evidence=None, ferritic_service=None, ferritic_limits=FERRITIC_BRITTLENESS_LIMITS, austenitic_service=None, austenitic_ranges=AUSTENITIC_SENSITIZATION_RANGES, halide_service=None, tantalum_service=None, tantalum_limits=TANTALUM_LIMITS, graphitization_service=None, graphitization_limits=GRAPHITIZATION_LIMITS, silicon_killed_service=None, silicon_killed_limits=SILICON_KILLED_STEEL_LIMITS, sulfidation_service=None, hydrogen_damage_service=None, nickel_alloy_service=None, nickel_limits=NICKEL_SERVICE_LIMITS, copper_alloy_service=None, aluminum_service=None, aluminum_limits=ALUMINUM_EXFOLIATION_LIMITS, reactive_metal_service=None, material_service_history=None):
    """Review GR-2.1.4(b) alloy-specific design and service evidence."""
    ferritic_limits = temperature_criteria('ferritic', ferritic_limits, default=FERRITIC_BRITTLENESS_LIMITS)
    austenitic_ranges = temperature_criteria('austenitic', austenitic_ranges, default=AUSTENITIC_SENSITIZATION_RANGES)
    tantalum_limits = temperature_criteria('tantalum', tantalum_limits, default=TANTALUM_LIMITS)
    graphitization_limits = temperature_criteria('graphitization', graphitization_limits, default=GRAPHITIZATION_LIMITS)
    silicon_killed_limits = temperature_criteria('silicon_killed', silicon_killed_limits, default=SILICON_KILLED_STEEL_LIMITS)
    nickel_limits = temperature_criteria('nickel', nickel_limits, default=NICKEL_SERVICE_LIMITS)
    aluminum_limits = temperature_criteria('aluminum', aluminum_limits, default=ALUMINUM_EXFOLIATION_LIMITS)
    applicability = {} if applicability is None else applicability
    evidence = {} if evidence is None else evidence
    unknown = (applicability.keys() | evidence.keys()) - {field for field, *_ in MATERIAL_CONSIDERATIONS}
    if unknown:
        raise ValueError(f'Unknown material considerations: {sorted(unknown)}')
    ferritic_field = 'ferritic_stainless_brittleness'
    evaluated = {}
    if material_service_history is not None:
        fields = {field for field, item, _, _ in MATERIAL_CONSIDERATIONS if item in {'(11)', '(12)'}}
        if applicability.keys() & fields:
            raise ValueError('Provide either material_service_history or manual service history applicability')
        findings = review_material_service_history(pressure_containing=pressure_containing, evidence={field: evidence.get(field) for field in fields}, **material_service_history)
        evaluated.update(((finding.field, finding) for finding in findings))
    if reactive_metal_service is not None:
        fields = {'titanium_deterioration', 'zirconium_deterioration'}
        if applicability.keys() & fields:
            raise ValueError('Provide either reactive_metal_service or manual titanium and zirconium applicability')
        findings = review_titanium_zirconium_service(pressure_containing=pressure_containing, titanium_deterioration_considered=evidence.get('titanium_deterioration'), zirconium_deterioration_considered=evidence.get('zirconium_deterioration'), **reactive_metal_service)
        evaluated.update(((finding.field, finding) for finding in findings))
    if aluminum_service is not None:
        if applicability.keys() & set(ALUMINUM_FIELDS):
            raise ValueError('Provide either aluminum_service or manual aluminum applicability')
        review = review_aluminum_service(pressure_containing=pressure_containing, limits=aluminum_limits, **aluminum_service)
        evaluated.update(((finding.field, finding) for finding in review['findings']))
    if copper_alloy_service is not None:
        if applicability.keys() & set(COPPER_FIELDS):
            raise ValueError('Provide either copper_alloy_service or manual copper applicability')
        findings = review_copper_alloy_service(pressure_containing=pressure_containing, evidence={field: evidence.get(field) for field in COPPER_FIELDS}, **copper_alloy_service)
        evaluated.update(((finding.field, finding) for finding in findings))
    if nickel_alloy_service is not None:
        if applicability.keys() & set(NICKEL_FIELDS):
            raise ValueError('Provide either nickel_alloy_service or manual nickel applicability')
        review = review_nickel_alloy_service(pressure_containing=pressure_containing, avoidance_evidence={field: evidence.get(field) for field in NICKEL_FIELDS}, limits=nickel_limits, **nickel_alloy_service)
        evaluated.update(((finding.field, finding) for finding in review['findings']))
    hydrogen_field = 'elevated_temperature_hydrogen_damage'
    if hydrogen_damage_service is not None:
        if hydrogen_field in applicability:
            raise ValueError('Provide either hydrogen_damage_service or manual hydrogen damage applicability')
        evaluated[hydrogen_field], = review_elevated_temperature_hydrogen_damage(pressure_containing=pressure_containing, hydrogen_damage_considered=evidence.get(hydrogen_field), **hydrogen_damage_service)
    sulfidation_field = 'elevated_temperature_sulfidation'
    if sulfidation_service is not None:
        if sulfidation_field in applicability:
            raise ValueError('Provide either sulfidation_service or manual sulfidation applicability')
        evaluated[sulfidation_field], = review_elevated_temperature_sulfidation(pressure_containing=pressure_containing, sulfidation_considered=evidence.get(sulfidation_field), **sulfidation_service)
    silicon_field = 'silicon_killed_steel_advantages'
    if silicon_killed_service is not None:
        if silicon_field in applicability:
            raise ValueError('Provide either silicon_killed_service or manual silicon-killed steel applicability')
        evaluated[silicon_field], = review_silicon_killed_steel(pressure_containing=pressure_containing, advantages_considered=evidence.get(silicon_field), limits=silicon_killed_limits, **silicon_killed_service)['findings']
    if graphitization_service is not None:
        fields = tuple((item[0] for item in MATERIAL_CONSIDERATIONS[:2]))
        if applicability.keys() & set(fields):
            raise ValueError('Provide either graphitization_service or manual graphitization applicability')
        review = review_graphitization(pressure_containing=pressure_containing, limits=graphitization_limits, group_evidence=evidence, **graphitization_service)
        evaluated.update(((finding.field, finding) for finding in review['findings']))
    if tantalum_service is not None:
        if applicability.keys() & set(TANTALUM_FIELDS):
            raise ValueError('Provide either tantalum_service or manual tantalum applicability')
        review = review_tantalum_service(pressure_containing=pressure_containing, limits=tantalum_limits, gas_reactivity_considered=evidence.get(TANTALUM_FIELDS[0]), embrittlement_considered=evidence.get(TANTALUM_FIELDS[1]), **tantalum_service)
        evaluated.update(((finding.field, finding) for finding in review['findings']))
    halide_field = 'austenitic_halide_stress_corrosion'
    if halide_service is not None:
        if halide_field in applicability:
            raise ValueError('Provide either halide_service or manual halide exposure applicability')
        evaluated[halide_field], = review_austenitic_halide_exposure(pressure_containing=pressure_containing, corrosion_considered=evidence.get(halide_field), **halide_service)['findings']
    if ferritic_service is not None:
        if ferritic_field in applicability:
            raise ValueError('Provide either ferritic_service or manual ferritic brittleness applicability')
        evaluated[ferritic_field], = review_ferritic_stainless_brittleness(pressure_containing=pressure_containing, brittleness_considered=evidence.get(ferritic_field), limits=ferritic_limits, **ferritic_service)['findings']
    austenitic_field = 'sensitized_austenitic_intergranular_corrosion'
    if austenitic_service is not None:
        if austenitic_field in applicability:
            raise ValueError('Provide either austenitic_service or manual sensitization applicability')
        evaluated[austenitic_field], = review_austenitic_sensitization(pressure_containing=pressure_containing, corrosion_considered=evidence.get(austenitic_field), exposure_ranges=austenitic_ranges, **austenitic_service)['findings']
    return tuple((evaluated[field] if field in evaluated else _work_control_finding(field, 'GR-2.1.4(b)' + item, _both_conditions(pressure_containing, applicability.get(field)), evidence.get(field), advisory=advisory, page=page) for field, item, page, advisory in MATERIAL_CONSIDERATIONS))
ALUMINUM_EXFOLIATION_GRADES = frozenset(_piping_reference('b3112.gr214_fluid_service:210:40'))

def review_aluminum_service(*, pressure_containing=None, aluminum_or_aluminum_alloy=None, alloy_grade=None, threaded_joint_with_compound=None, alkaline_material_contact=None, service_temperature=None, unit='F', thread_compound_compatible=None, alkaline_corrosion_considered=None, exfoliation_considered=None, aluminum_casting=None, welded_or_thermally_cut=None, casting_stress_established=None, casting_rating_established=None, limits=ALUMINUM_EXFOLIATION_LIMITS):
    """See the public API and extraction documentation."""
    criteria = temperature_criteria('aluminum', limits, default=ALUMINUM_EXFOLIATION_LIMITS)
    limits = criteria.limits
    from .pl1_scope import _measurement
    if unit not in limits:
        raise ValueError('Select unit C or F')
    if alloy_grade is not None and type(alloy_grade) not in (int, str):
        raise ValueError('alloy_grade must be an aluminum alloy designation or None')
    grade_matches = None if alloy_grade is None else str(alloy_grade).strip() in ALUMINUM_EXFOLIATION_GRADES
    scope = _both_conditions(pressure_containing, aluminum_or_aluminum_alloy)
    casting_scope = _both_conditions(scope, _both_conditions(aluminum_casting, welded_or_thermally_cut))
    casting_finding = _work_control_finding('aluminum_casting_stress_and_rating_established_by_design', _piping_reference_rc3('rc3:b3112.gr214_fluid_service:208:68'), casting_scope, _both_conditions(casting_stress_established, casting_rating_established), page=42)
    applies = _both_conditions(scope, grade_matches)
    temperature = temperature_value(service_temperature, unit, 'aluminum service temperature')
    within_limit = None if applies is not True or temperature is None else temperature <= limits[unit]
    checks = (('aluminum_thread_compound_compatibility', '(-b)', threaded_joint_with_compound, thread_compound_compatible), ('aluminum_alkaline_corrosion', '(-c)', alkaline_material_contact, alkaline_corrosion_considered), ('specified_aluminum_alloy_exfoliation_and_temperature_limit', '(-d)', grade_matches, exfoliation_considered))
    findings = tuple((_work_control_finding(field, 'GR-2.1.4(b)(5)' + item, _both_conditions(scope, condition), evidence, advisory=True, page=42) for field, item, condition, evidence in checks))
    return {'findings': (*findings, casting_finding), 'specified_alloy_limit_applies': applies, 'casting_table_values_excluded_by_clause': casting_scope, 'maximum_temperature': limits[unit], 'unit': unit, 'within_temperature_limit': within_limit, 'criteria': criteria}

def review_copper_alloy_service(*, pressure_containing=None, copper_or_copper_alloy=None, brass=None, ammonia_or_ammonium_exposure=None, acetylene_exposure=None, evidence=None):
    """See the public API and extraction documentation."""
    if brass is True and copper_or_copper_alloy is False:
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr214_fluid_service:233:25'))
    if brass is True:
        copper_or_copper_alloy = True
    scope = _both_conditions(pressure_containing, copper_or_copper_alloy)
    conditions = (brass, ammonia_or_ammonium_exposure, acetylene_exposure)
    evidence = {} if evidence is None else evidence
    if evidence.keys() - set(COPPER_FIELDS):
        raise ValueError('Unknown copper alloy finding in evidence')
    return tuple((_work_control_finding(field, 'GR-2.1.4(b)(6)' + item, _both_conditions(scope, condition), evidence.get(field), advisory=True, page=42) for field, condition, item in zip(COPPER_FIELDS, conditions, ('(-a)', '(-b)', '(-c)'), strict=True)))

def review_nickel_alloy_service(*, pressure_containing=None, nickel_or_nickel_base_alloy=None, chromium_present=None, sulfur_exposure=None, reducing_conditions=None, service_temperature=None, unit='F', avoidance_evidence=None, limits=NICKEL_SERVICE_LIMITS):
    """Review the three nickel avoidance recommendations in GR-2.1.4(b)(4)."""
    criteria = temperature_criteria('nickel', limits, default=NICKEL_SERVICE_LIMITS)
    limits = criteria.limits
    from .pl1_scope import _measurement
    if unit not in limits:
        raise ValueError('Select unit C or F')
    if chromium_present is not None and type(chromium_present) is not bool:
        raise ValueError('chromium_present must be bool or None')
    temperature = temperature_value(service_temperature, unit, 'nickel alloy service temperature')
    low, high = limits[unit]
    chromium_free = None if chromium_present is None else not chromium_present
    sulfur_service = _both_conditions(sulfur_exposure, None if temperature is None else temperature > low)
    reducing_service = _both_conditions(reducing_conditions, None if temperature is None else temperature > high)
    scope = _both_conditions(pressure_containing, nickel_or_nickel_base_alloy)
    conditions = {'(-a)': True, '(-b)(-1)': _both_conditions(chromium_free, sulfur_service), '(-b)(-2)': _both_conditions(chromium_present, reducing_service)}
    evidence = {} if avoidance_evidence is None else avoidance_evidence
    findings = tuple((_work_control_finding(field, 'GR-2.1.4(b)' + item, _both_conditions(scope, conditions[item[3:]]), evidence.get(field), advisory=advisory, page=page) for field, item, page, advisory in MATERIAL_CONSIDERATIONS if item.startswith('(4)')))
    return {'findings': findings, 'thresholds': (low, high), 'unit': unit, 'criteria': criteria}

def review_material_service_history(*, pressure_containing=None, heat_treatment_enhanced_properties=None, long_continued_exposure=None, exposure_temperature=None, tempering_temperature=None, limited_low_temperature_experience=None, minimum_service_temperature=None, ix2_minimum_temperature=None, evidence=None):
    """See the public API and extraction documentation."""
    from .pl1_scope import _measurement
    exposure = _measurement(exposure_temperature, 'exposure temperature')
    tempering = _measurement(tempering_temperature, _piping_reference_rc3('rc3:b3112.gr214_fluid_service:285:52'))
    service_minimum = _measurement(minimum_service_temperature, 'minimum service temperature')
    ix2_minimum = _measurement(ix2_minimum_temperature, 'Table IX-2 minimum temperature')
    above_tempering = None if exposure is None or tempering is None else exposure > tempering
    below_ix2 = None if service_minimum is None or ix2_minimum is None else service_minimum < ix2_minimum
    conditions = {'(11)': _both_conditions(heat_treatment_enhanced_properties, _both_conditions(long_continued_exposure, above_tempering)), '(12)': _both_conditions(limited_low_temperature_experience, below_ix2)}
    evidence = {} if evidence is None else evidence
    return tuple((_work_control_finding(field, 'GR-2.1.4(b)' + item, _both_conditions(pressure_containing, conditions[item]), evidence.get(field), advisory=advisory, page=page) for field, item, page, advisory in MATERIAL_CONSIDERATIONS if item in conditions))

def review_titanium_zirconium_service(*, pressure_containing=None, titanium_or_alloy=None, zirconium_or_alloy=None, titanium_deterioration_considered=None, zirconium_deterioration_considered=None):
    """See the public API and extraction documentation."""
    checks = (('titanium_deterioration', '(8)', titanium_or_alloy, titanium_deterioration_considered), ('zirconium_deterioration', '(9)', zirconium_or_alloy, zirconium_deterioration_considered))
    return tuple((_work_control_finding(field, 'GR-2.1.4(b)' + item, _both_conditions(pressure_containing, material), considered, advisory=True, page=42) for field, item, material, considered in checks))

def review_elevated_temperature_hydrogen_damage(*, pressure_containing=None, carbon_or_low_intermediate_alloy_steel=None, elevated_temperature=None, hydrogen_exposure=None, hydrogen_damage_considered=None):
    """Review the concurrent service conditions of GR-2.1.4(b)(2)(-d)."""
    scope = _both_conditions(pressure_containing, carbon_or_low_intermediate_alloy_steel)
    exposure = _both_conditions(elevated_temperature, hydrogen_exposure)
    return (_work_control_finding('elevated_temperature_hydrogen_damage', 'GR-2.1.4(b)(2)(-d)', _both_conditions(scope, exposure), hydrogen_damage_considered, advisory=True, page=_piping_reference_rc3('rc3:b3112.gr214_fluid_service:326:56')),)

def review_elevated_temperature_sulfidation(*, pressure_containing=None, carbon_or_low_intermediate_alloy_steel=None, elevated_temperature=None, hydrogen_sulfide_present=None, sulfidation_considered=None):
    """See the public API and extraction documentation."""
    scope = _both_conditions(pressure_containing, carbon_or_low_intermediate_alloy_steel)
    exposure = _both_conditions(elevated_temperature, hydrogen_sulfide_present)
    return (_work_control_finding('elevated_temperature_sulfidation', _piping_reference_rc3('rc3:b3112.gr214_fluid_service:337:44'), _both_conditions(scope, exposure), sulfidation_considered, advisory=True, page=_piping_reference_rc3('rc3:b3112.gr214_fluid_service:338:52')),)

def review_silicon_killed_steel(*, pressure_containing=None, carbon_steel=None, silicon_killed=None, service_temperature=None, silicon_percent=None, unit='F', advantages_considered=None, limits=SILICON_KILLED_STEEL_LIMITS):
    """Evaluate the advisory for elevated-temperature carbon steel service."""
    criteria = temperature_criteria('silicon_killed', limits, default=SILICON_KILLED_STEEL_LIMITS)
    limits = criteria.limits
    from .pl1_scope import _measurement
    if unit not in ('C', 'F'):
        raise ValueError('Select unit C or F')
    minimum_silicon = exact_number(limits['minimum_silicon_percent'], 'minimum silicon percent')
    silicon = _measurement(silicon_percent, 'silicon percent', 0, 100)
    temperature = temperature_value(service_temperature, unit, _piping_reference_rc3('rc3:b3112.gr214_fluid_service:353:61'))
    hot_service = None if temperature is None else temperature > limits[unit]
    meets_silicon = None if silicon is None else silicon >= minimum_silicon
    qualifies = _both_conditions(silicon_killed, meets_silicon)
    scope = _both_conditions(pressure_containing, carbon_steel)
    finding = _work_control_finding('silicon_killed_steel_advantages', _piping_reference_rc3('rc3:b3112.gr214_fluid_service:359:43'), _both_conditions(scope, hot_service), advantages_considered, advisory=True, page=42)
    return {'findings': (finding,), 'threshold': limits[unit], 'unit': unit, 'minimum_silicon_percent': limits['minimum_silicon_percent'], 'meets_silicon_minimum': meets_silicon, 'qualifies_as_described': _both_conditions(carbon_steel, qualifies), 'criteria': criteria}

def review_graphitization(*, pressure_containing=None, material=None, exposure_temperature=None, long_time_exposure=None, unit='F', graphitization_considered=None, limits=GRAPHITIZATION_LIMITS, group_evidence=None):
    """See the public API and extraction documentation."""
    criteria = temperature_criteria('graphitization', limits, default=GRAPHITIZATION_LIMITS)
    limits = criteria.limits
    from .pl1_scope import _measurement
    if unit not in limits:
        raise ValueError('Select unit C or F')
    if material is not None and (not isinstance(material, str)):
        raise ValueError('Material must be a steel name or None')
    steel = None if material is None else ' '.join(material.lower().replace('–', '-').split())
    temperature = temperature_value(exposure_temperature, unit, 'graphitization exposure temperature')
    findings = []
    for index, (group, limit) in enumerate(zip(GRAPHITIZATION_GROUPS, limits[unit], strict=True)):
        material_applies = None if steel is None else steel in group
        exceeds_limit = None if temperature is None else temperature > limit
        scope = _both_conditions(pressure_containing, material_applies)
        exposure = _both_conditions(long_time_exposure, exceeds_limit)
        field, item, page, advisory = MATERIAL_CONSIDERATIONS[index]
        considered = graphitization_considered if group_evidence is None else group_evidence.get(field)
        findings.append(_work_control_finding(field, 'GR-2.1.4(b)' + item, _both_conditions(scope, exposure), considered, advisory=advisory, page=page))
    return {'findings': tuple(findings), 'thresholds': limits[unit], 'unit': unit, 'criteria': criteria}

def review_tantalum_service(*, pressure_containing=None, tantalum=None, service_temperature=None, unit='F', non_inert_gas_exposure=None, nascent_hydrogen_exposure=None, gas_reactivity_considered=None, embrittlement_considered=None, limits=TANTALUM_LIMITS):
    """Evaluate the two temperature-dependent considerations in GR-2.1.4(b)(10)."""
    criteria = temperature_criteria('tantalum', limits, default=TANTALUM_LIMITS)
    limits = criteria.limits
    from .pl1_scope import _measurement
    if unit not in limits:
        raise ValueError('Select unit C or F')
    threshold = limits[unit]
    temperature = temperature_value(service_temperature, unit, 'tantalum service temperature')
    scope = _both_conditions(pressure_containing, tantalum)
    checks = ((None if temperature is None else temperature > threshold, non_inert_gas_exposure, gas_reactivity_considered), (None if temperature is None else temperature < threshold, nascent_hydrogen_exposure, embrittlement_considered))
    findings = tuple((_work_control_finding(field, 'GR-2.1.4(b)(10)', _both_conditions(scope, _both_conditions(applies, exposed)), considered, advisory=True, page=42) for field, (applies, exposed, considered) in zip(TANTALUM_FIELDS, checks, strict=True)))
    return {'findings': findings, 'threshold': threshold, 'unit': unit, 'criteria': criteria}

def review_austenitic_halide_exposure(*, pressure_containing=None, austenitic_stainless=None, internal_halide_exposure=None, external_halide_exposure=None, corrosion_considered=None):
    """See the public API and extraction documentation."""
    routes = (internal_halide_exposure, external_halide_exposure)
    if any((value is not None and type(value) is not bool for value in routes)):
        raise ValueError('Halide exposure evidence must be bool or None')
    exposed = True if True in routes else None if None in routes else False
    scope = _both_conditions(pressure_containing, austenitic_stainless)
    finding = _work_control_finding('austenitic_halide_stress_corrosion', _piping_reference_rc3('rc3:b3112.gr214_fluid_service:427:46'), _both_conditions(scope, exposed), corrosion_considered, advisory=True, page=42)
    return {'findings': (finding,), 'halide_exposure': exposed}

def review_austenitic_sensitization(*, pressure_containing=None, austenitic_stainless=None, exposure_temperature=None, unit='F', corrosion_considered=None, exposure_ranges=AUSTENITIC_SENSITIZATION_RANGES, exposure_temperature_interval=None):
    """Screen a recorded point or bounded interval for potential sensitizing exposure."""
    criteria = temperature_criteria('austenitic', exposure_ranges, default=AUSTENITIC_SENSITIZATION_RANGES)
    exposure_ranges = criteria.limits
    from .pl1_scope import _measurement
    if unit not in exposure_ranges:
        raise ValueError('Select unit C or F')
    lower, upper = exposure_ranges[unit]
    temperature = temperature_value(exposure_temperature, unit, 'exposure temperature')
    in_range = None if temperature is None else lower <= temperature <= upper
    if exposure_temperature_interval is not None:
        if temperature is not None:
            raise ValueError('Provide either exposure_temperature or exposure_temperature_interval')
        if not isinstance(exposure_temperature_interval, (tuple, list)) or len(exposure_temperature_interval) != 2:
            raise ValueError('Exposure temperature interval requires two endpoints')
        start, end = (temperature_value(value, unit, 'exposure temperature interval endpoint') for value in exposure_temperature_interval)
        if start is None or end is None or start > end:
            raise ValueError('Exposure temperature interval requires two ordered numeric endpoints')
        in_range = start <= upper and end >= lower
    scope = _both_conditions(pressure_containing, austenitic_stainless)
    finding = _work_control_finding('sensitized_austenitic_intergranular_corrosion', _piping_reference_rc3('rc3:b3112.gr214_fluid_service:458:57'), _both_conditions(scope, in_range), corrosion_considered, advisory=True, page=42)
    return {'findings': (finding,), 'exposure_in_range': in_range, 'exposure_range': (lower, upper), 'unit': unit, 'criteria': criteria}

def review_ferritic_stainless_brittleness(*, pressure_containing=None, ferritic_stainless=None, room_temperature_service=None, prior_service_maximum=None, unit='F', brittleness_considered=None, limits=FERRITIC_BRITTLENESS_LIMITS):
    """See the public API and extraction documentation."""
    criteria = temperature_criteria('ferritic', limits, default=FERRITIC_BRITTLENESS_LIMITS)
    limits = criteria.limits
    from .pl1_scope import _measurement
    if unit not in limits:
        raise ValueError('Select unit C or F')
    maximum = temperature_value(prior_service_maximum, unit, 'prior maximum service temperature')
    exceeded = None if maximum is None else maximum > limits[unit]
    scope = _both_conditions(pressure_containing, ferritic_stainless)
    exposure = _both_conditions(room_temperature_service, exceeded)
    finding = _work_control_finding('ferritic_stainless_brittleness', _piping_reference_rc3('rc3:b3112.gr214_fluid_service:479:42'), _both_conditions(scope, exposure), brittleness_considered, advisory=True, page=42)
    return {'findings': (finding,), 'threshold': limits[unit], 'unit': unit, 'criteria': criteria, 'prior_service_above_threshold': exceeded}

def review_material_prohibitions(*, pressure_containing=None, is_prohibited_iron=None, is_lead_tin_or_lead_tin_alloy=None):
    """See the public API and extraction documentation."""
    checks = (('prohibited_iron_excluded', '(b)(1)', is_prohibited_iron, _piping_reference_rc3('rc3:b3112.gr214_fluid_service:490:67')), (_piping_reference('b3112.gr214_fluid_service:515:9'), '(b)(7)', is_lead_tin_or_lead_tin_alloy, _piping_reference_rc3('rc3:b3112.gr214_fluid_service:491:104')))
    findings = []
    for field, item, prohibited, page in checks:
        if prohibited is not None and type(prohibited) is not bool:
            raise ValueError(f'{field}: material classification must be bool or None')
        findings.append(_work_control_finding(field, 'GR-2.1.4' + item, pressure_containing, None if prohibited is None else not prohibited, page=page))
    return tuple(findings)

@owned_record
@dataclass(frozen=True)
class MetallicCladdingReview:
    findings: tuple[Finding, ...]
    base_allowable_stress: Fraction | None
    cladding_allowable_stress_used: Fraction | None
    cladding_allowable_stress_margin: Fraction | None
    base_allowable_stress_at_design_temperature: Fraction | None = None
    credited_cladding_or_lining_thickness: Fraction | None = None
    maximum_net_pressure_design_thickness: Fraction | None = None
    net_pressure_design_thickness_used: Fraction | None = None
    combined_base_and_cladding_thickness: Fraction | None = None
    corrosion_allowance: Fraction | None = None

def review_metallic_cladding(**evidence):
    """Return the metallic cladding findings."""
    return evaluate_metallic_cladding(**evidence).findings

def evaluate_metallic_cladding(*, credit_cladding_in_pressure_design, base_metal_acceptable=None, clad_plate_conforms_to_a263_a264_or_a265=None, cladding_metal_acceptable=None, applicable_shear_test_requirements_met=None, corrosion_allowance_deducted=None, combined_base_and_cladding_thickness=None, corrosion_allowance=None, net_pressure_design_thickness_used=None, allowable_stresses_established_per_code=None, base_allowable_stress=None, cladding_allowable_stress_used=None, base_stress_at_design_temperature_used=None, base_allowable_stress_at_design_temperature=None, cladding_or_lining_thickness_excluded=None, credited_cladding_or_lining_thickness=None, cladding_suitable_for_service_manufacture_and_assembly=None, outer_material_fluid_service_requirements_applied=None, inner_outer_and_bond_temperature_limits_considered=None, welded_fabrication=None, most_stringent_applicable_fabrication_inspection_and_testing_provisions_met=None):
    """See the public API and extraction documentation."""
    if type(credit_cladding_in_pressure_design) is not bool:
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr214_fluid_service:546:25'))
    if welded_fabrication is not None and type(welded_fabrication) is not bool:
        raise ValueError('welded_fabrication must be bool or None')
    base = None if base_allowable_stress is None else _number(base_allowable_stress, 'base stress', positive=True)
    clad = None if cladding_allowable_stress_used is None else _number(cladding_allowable_stress_used, 'cladding stress', positive=True)
    credit = credit_cladding_in_pressure_design
    if corrosion_allowance_deducted is not None and type(corrosion_allowance_deducted) is not bool:
        raise ValueError('corrosion_allowance_deducted must be bool or None')
    combined = None if combined_base_and_cladding_thickness is None else _number(combined_base_and_cladding_thickness, _piping_reference_rc3('rc3:b3112.gr214_fluid_service:557:46'), positive=True)
    allowance = None if corrosion_allowance is None else _number(corrosion_allowance, _piping_reference_rc3('rc3:b3112.gr214_fluid_service:559:86'))
    if allowance is not None and allowance < 0:
        raise ValueError('corrosion allowance must be nonnegative')
    net_used = None if net_pressure_design_thickness_used is None else _number(net_pressure_design_thickness_used, _piping_reference_rc3('rc3:b3112.gr214_fluid_service:563:44'), positive=True)
    maximum_net = None
    if credit and combined is not None and (allowance is not None):
        maximum_net = combined - allowance
        if maximum_net <= 0 or net_used is not None:
            within_net_limit = maximum_net > 0 and net_used <= maximum_net
            if corrosion_allowance_deducted is not None and corrosion_allowance_deducted != within_net_limit:
                raise ValueError('Reported corrosion deduction conflicts with the supplied thicknesses')
            corrosion_allowance_deducted = within_net_limit
    margin = base - clad if credit and base is not None and (clad is not None) else None
    stress_matches = base_stress_at_design_temperature_used
    if stress_matches is not None and type(stress_matches) is not bool:
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr214_fluid_service:576:25'))
    design_stress = None
    if base_allowable_stress_at_design_temperature is not None:
        design_stress = _number(base_allowable_stress_at_design_temperature, 'design-temperature base stress', positive=True)
        if not credit and base is not None:
            calculated_match = base == design_stress
            if stress_matches is not None and stress_matches != calculated_match:
                raise ValueError('Reported base stress evidence conflicts with the supplied stresses')
            stress_matches = calculated_match
    excluded = cladding_or_lining_thickness_excluded
    if excluded is not None and type(excluded) is not bool:
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr214_fluid_service:588:25'))
    thickness = None
    if credited_cladding_or_lining_thickness is not None:
        thickness = _number(credited_cladding_or_lining_thickness, _piping_reference_rc3('rc3:b3112.gr214_fluid_service:591:67'))
        if thickness < 0:
            raise ValueError(_piping_reference_rc3('rc3:b3112.gr214_fluid_service:593:29'))
        if not credit:
            calculated_exclusion = thickness == 0
            if excluded is not None and excluded != calculated_exclusion:
                raise ValueError(_piping_reference_rc3('rc3:b3112.gr214_fluid_service:597:33'))
            excluded = calculated_exclusion
    checks = (('base_metal_acceptable', '(c)(1)' if credit else '(c)(2)', True, base_metal_acceptable), ('clad_plate_conforms_to_a263_a264_or_a265', '(c)(1)', credit, clad_plate_conforms_to_a263_a264_or_a265), ('cladding_metal_acceptable', '(c)(1)', credit, cladding_metal_acceptable), ('applicable_shear_test_requirements_met', '(c)(1)', credit, applicable_shear_test_requirements_met), ('corrosion_allowance_deducted', '(c)(1)', credit, corrosion_allowance_deducted), ('allowable_stresses_established_per_code', '(c)(1)', credit, allowable_stresses_established_per_code), ('cladding_allowable_stress_used_at_most_base', '(c)(1)', credit, None if margin is None else margin >= _piping_reference_rc3('rc3:b3112.gr214_fluid_service:607:47')), ('base_stress_at_design_temperature_used', '(c)(2)', not credit, stress_matches), ('cladding_or_lining_thickness_excluded', '(c)(2)', not credit, excluded), ('cladding_suitable_for_service_manufacture_and_assembly', '(c)(2)', not credit, cladding_suitable_for_service_manufacture_and_assembly), ('outer_material_fluid_service_requirements_applied', '(c)(3)', not credit, outer_material_fluid_service_requirements_applied), ('inner_outer_and_bond_temperature_limits_considered', '(c)(3)', not credit, inner_outer_and_bond_temperature_limits_considered), ('most_stringent_applicable_fabrication_inspection_and_testing_provisions_met', '(c)(4)', True, most_stringent_applicable_fabrication_inspection_and_testing_provisions_met))
    findings = tuple((_work_control_finding(field, 'GR-2.1.4' + item, applies, value, page=42 if item == '(c)(1)' else 43) for field, item, applies, value in checks))
    return MetallicCladdingReview(findings, base, clad, margin, base_allowable_stress_at_design_temperature=design_stress, credited_cladding_or_lining_thickness=thickness, maximum_net_pressure_design_thickness=maximum_net, net_pressure_design_thickness_used=net_used, combined_base_and_cladding_thickness=combined, corrosion_allowance=allowance)
