"""Review construction and repair evidence for brazements under GR-3.8."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from fractions import Fraction
from .ip34_design_evidence import Finding
from .pl25_thermal import _exact
from .pl231_reinforcement import _dimension

def brazed_lap_length(*, lap_diameter, weakest_member_wall, weakest_member_tensile_strength, filler_shear_strength, joint_integrity_factor=Fraction(_piping_reference_rc3('rc3:b3112.gr38_brazing:12:76'), _piping_reference_rc3('rc3:b3112.gr38_brazing:12:79'))) -> Fraction:
    """Calculate L using consistent units and the Fig. GR-3.8-1 factor by default."""
    diameter = _dimension(lap_diameter, 'lap diameter')
    wall = _dimension(weakest_member_wall, _piping_reference_rc3('rc3:b3112.gr38_brazing:15:43'))
    tensile = _dimension(weakest_member_tensile_strength, _piping_reference_rc3('rc3:b3112.gr38_brazing:16:58'))
    shear = _dimension(filler_shear_strength, _piping_reference_rc3('rc3:b3112.gr38_brazing:17:46'))
    factor = _dimension(joint_integrity_factor, _piping_reference_rc3('rc3:b3112.gr38_brazing:18:48'))
    if factor > 1:
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr38_brazing:20:25'))
    if wall >= diameter:
        raise ValueError('Wall thickness must be smaller than lap diameter')
    return wall * (diameter - wall) * tensile / (factor * shear * diameter)

def review_brazement_construction(*, unit_system, service_temperature_within_design_limits=None, qualified_brazer_id_assigned=None, pressure_containing=None, design_waives_standard_identification=None, marked_or_records_filed=None, minimum_surface_temperature=None, wind_and_moisture_protection=None, valve_end_connection=None, seat_tightness_preservation_considered=None, heating_method_and_gases_qualified=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    if unit_system not in ('SI', 'US'):
        raise ValueError('unit_system must be SI or US')
    checks = (('service_temperature_within_design_limits', '(a)', service_temperature_within_design_limits, True), ('qualified_brazer_id_assigned', '(e)', qualified_brazer_id_assigned, True), ('marked_or_records_filed', '(e)', marked_or_records_filed, _identification_applies(pressure_containing, design_waives_standard_identification)), ('minimum_surface_temperature', '(f)', None if minimum_surface_temperature is None else _exact(minimum_surface_temperature) >= (_piping_reference_rc3('rc3:b3112.gr38_brazing:43:49') if unit_system == 'SI' else _piping_reference_rc3('rc3:b3112.gr38_brazing:43:80')), True), ('wind_and_moisture_protection', '(f)', wind_and_moisture_protection, True), ('seat_tightness_preservation_considered', '(g)', seat_tightness_preservation_considered, valve_end_connection), ('heating_method_and_gases_qualified', '(h)', heating_method_and_gases_qualified, True))
    return tuple((_finding(name, 'GR-3.8' + suffix, value, applies, 63) for name, suffix, value, applies in checks))

def _identification_applies(pressure_containing, waived):
    _validate_flag(pressure_containing, 'pressure_containing')
    _validate_flag(waived, 'design_waives_standard_identification')
    if pressure_containing is False or waived is True:
        return False
    return True if pressure_containing is True and waived is False else None

def _validate_flag(value, name):
    if value is not None and type(value) is not bool:
        raise ValueError(f'{name} must be bool or None')

def _finding(name, clause, value, applies, page):
    _validate_flag(value, name)
    _validate_flag(applies, 'applicability')
    status = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    return Finding(name, clause, 'not_applicable' if applies is False else status[value if applies else None], page)

def review_rebrazement(*, feasible=None, thoroughly_cleaned=None, same_original_procedure=None):
    """Review feasibility, preparation and procedure for a proposed rebrazement."""
    return tuple((_finding(name, 'GR-3.8.3', value, True, 64) for name, value in (('rebrazement_feasible', feasible), ('thoroughly_cleaned', thoroughly_cleaned), ('same_original_procedure', same_original_procedure))))

def review_brazing_flux(*, unit_system, manual_torch=None, filler_solidus=None, filler_liquidus=None, flux_active_minimum=None, flux_active_maximum=None, compatible_with_base_material=None, compatible_with_filler_material=None, covers_joint_faces_and_adjacent_surfaces=None, active_throughout_cycle=None, avoided_prolonged_heating_and_flux_temperature_excess=None, flux_applied=None, nonoxide_contaminants_removed_before_brazing=None) -> tuple[Finding, ...]:
    """Review flux evidence and the manual-torch activity window under GR-3.8.6."""
    if unit_system not in ('SI', 'US'):
        raise ValueError('unit_system must be SI or US')
    _validate_flag(manual_torch, 'manual_torch')
    low_ok = high_ok = None
    if manual_torch is True:
        solidus, liquidus, active_min, active_max = (None if value is None else _exact(value) for value in (filler_solidus, filler_liquidus, flux_active_minimum, flux_active_maximum))
        for low, high in ((solidus, liquidus), (active_min, active_max)):
            if low is not None and high is not None and (low > high):
                raise ValueError('Temperature range minimum exceeds its maximum')
        below, above = _piping_reference('b3112.gr38_brazing:99:23') if unit_system == 'SI' else _piping_reference('b3112.gr38_brazing:99:61')
        if active_min is not None and solidus is not None:
            low_ok = active_min <= solidus - below
        if active_max is not None and liquidus is not None:
            high_ok = active_max >= liquidus + above
    return tuple((_finding(name, clause, value, applies, 65) for name, clause, value, applies in (('flux_applied', 'GR-3.8.6', flux_applied, True), ('nonoxide_contaminants_removed_before_brazing', 'GR-3.8.6', nonoxide_contaminants_removed_before_brazing, True), ('compatible_with_base_material', 'GR-3.8.6(a)(1)', compatible_with_base_material, True), ('compatible_with_filler_material', 'GR-3.8.6(a)(2)', compatible_with_filler_material, True), ('flux_activity_below_solidus', 'GR-3.8.6(a)(3)', low_ok, manual_torch), ('flux_activity_above_liquidus', 'GR-3.8.6(a)(3)', high_ok, manual_torch), ('avoided_prolonged_heating_and_flux_temperature_excess', 'GR-3.8.6(a)(3)', avoided_prolonged_heating_and_flux_temperature_excess, True), ('covers_joint_faces_and_adjacent_surfaces', 'GR-3.8.6(b)(1)', covers_joint_faces_and_adjacent_surfaces, True), ('active_throughout_cycle', 'GR-3.8.6(b)', active_throughout_cycle, True))))

def review_torch_brazing_cycle(*, controlled_fuel_gas_flame=None, oxidizer=None, equipment_suitable=None, equipment_capable_of_neutral_or_reducing_flame=None, equipment_provides_uniform_heating=None, neutral_flame_used=None, components_uniformly_heated_to_brazing_temperature=None, flux_displacement_by_flame_avoided=None, adequate_liquidus_hold=None, capillary_flow_achieved=None, excessive_filler_dilution_avoided=None) -> tuple[Finding, ...]:
    """Review the torch equipment and recorded brazing cycle under GR-3.8.7."""
    if oxidizer is not None and (not isinstance(oxidizer, str) or not oxidizer.strip()):
        raise ValueError('oxidizer must be a nonempty string or None')
    allowed_oxidizer = None if oxidizer is None else oxidizer in ('air', 'compressed_air', 'oxygen')
    return tuple((_finding(name, 'GR-3.8.7' + paragraph, value, True, 65) for name, paragraph, value in (('controlled_fuel_gas_flame', '(a)', controlled_fuel_gas_flame), ('permitted_oxidizer', '(a)', allowed_oxidizer), ('equipment_suitable', '(b)', equipment_suitable), ('equipment_capable_of_neutral_or_reducing_flame', '(b)', equipment_capable_of_neutral_or_reducing_flame), ('equipment_provides_uniform_heating', '(b)', equipment_provides_uniform_heating), ('neutral_flame_used', '(c)(1)', neutral_flame_used), ('components_uniformly_heated_to_brazing_temperature', '(c)(2)', components_uniformly_heated_to_brazing_temperature), ('flux_displacement_by_flame_avoided', '(c)(3)', flux_displacement_by_flame_avoided), ('adequate_liquidus_hold', '(c)(4)', adequate_liquidus_hold), ('capillary_flow_achieved', '(c)(5)(-a)', capillary_flow_achieved), ('excessive_filler_dilution_avoided', '(c)(5)(-b)', excessive_filler_dilution_avoided))))

def review_brazing_cleaning(*, internal_and_external_surfaces_clean=None, chemical_cleaning_completed=None, surfaces_free_of_detrimental_contaminants=None, mechanical_preparation_required=None, mechanical_preparation_completed=None, power_wire_wheel_used=None, burnishing_precautions_taken=None, preparation_suitable_for_material=None, preparation_non_detrimental=None, cleaning_materials_specified=None, stopoff_used=None, stopoff_design_approved=None, post_braze_residue_removed=None, post_braze_cleaning_suitable_for_materials=None, post_braze_cleaning_non_detrimental=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    checks = (('internal_and_external_surfaces_clean', 'GR-3.8.4', internal_and_external_surfaces_clean, True, _piping_reference_rc3('rc3:b3112.gr38_brazing:161:105')), ('chemical_cleaning_completed', 'GR-3.8.4(a)', chemical_cleaning_completed, True, _piping_reference_rc3('rc3:b3112.gr38_brazing:162:90')), ('surfaces_free_of_detrimental_contaminants', 'GR-3.8.4(a)', surfaces_free_of_detrimental_contaminants, True, _piping_reference_rc3('rc3:b3112.gr38_brazing:164:58')), ('mechanical_preparation_completed', 'GR-3.8.4(b)(1)', mechanical_preparation_completed, mechanical_preparation_required, _piping_reference_rc3('rc3:b3112.gr38_brazing:166:76')), ('burnishing_precautions_taken', 'GR-3.8.4(b)(3)', burnishing_precautions_taken, power_wire_wheel_used, _piping_reference_rc3('rc3:b3112.gr38_brazing:168:62')), ('preparation_suitable_for_material', 'GR-3.8.4(c)', preparation_suitable_for_material, True, _piping_reference_rc3('rc3:b3112.gr38_brazing:169:102')), ('preparation_non_detrimental', 'GR-3.8.4(c)', preparation_non_detrimental, True, _piping_reference_rc3('rc3:b3112.gr38_brazing:170:90')), ('cleaning_materials_specified', 'GR-3.8.4(c)', cleaning_materials_specified, True, _piping_reference_rc3('rc3:b3112.gr38_brazing:171:92')), ('stopoff_design_approved', 'GR-3.8.4(d)', stopoff_design_approved, stopoff_used, _piping_reference_rc3('rc3:b3112.gr38_brazing:172:90')), ('post_braze_residue_removed', 'GR-3.8.8(a)', post_braze_residue_removed, True, _piping_reference_rc3('rc3:b3112.gr38_brazing:173:88')), ('post_braze_cleaning_suitable_for_materials', 'GR-3.8.8(b)', post_braze_cleaning_suitable_for_materials, True, _piping_reference_rc3('rc3:b3112.gr38_brazing:175:59')), ('post_braze_cleaning_non_detrimental', 'GR-3.8.8(b)', post_braze_cleaning_non_detrimental, True, _piping_reference_rc3('rc3:b3112.gr38_brazing:177:52')))
    findings = []
    for check in checks:
        finding = _finding(*check)
        if finding.field == 'burnishing_precautions_taken' and finding.status == 'not_met':
            finding = Finding(finding.field, finding.clause, 'recommendation_not_met', finding.pdf_page)
        findings.append(finding)
    return tuple(findings)

def review_brazed_joint_geometry(*, joint_type=None, suitable_for_critical_hydrogen_service=None, preformed_fittings_used=None, machined_socket_preparation=None, coupling_used=None, manufactured_with_internal_stops=None, stops_control_internal_gap=None, pressure_fitting_conforms_to_b1650=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    permitted = None if joint_type is None else joint_type in ('lap', 'buttlap')
    lap = None if joint_type is None else joint_type == 'lap'
    buttlap = None if joint_type is None else joint_type == 'buttlap'
    return tuple((_finding(name, clause, value, applies, page) for name, clause, value, applies, page in (('tubular_lap_or_buttlap', 'GR-3.8.5(d)(1)', permitted, True, _piping_reference_rc3('rc3:b3112.gr38_brazing:199:70')), ('suitable_for_critical_hydrogen_service', 'GR-3.8.1', suitable_for_critical_hydrogen_service, True, _piping_reference_rc3('rc3:b3112.gr38_brazing:200:109')), ('preformed_fittings_used', 'GR-3.8.1(a)', preformed_fittings_used, lap, _piping_reference_rc3('rc3:b3112.gr38_brazing:201:81')), ('machined_socket_preparation', 'GR-3.8.1(b)', machined_socket_preparation, buttlap, _piping_reference_rc3('rc3:b3112.gr38_brazing:202:93')), ('manufactured_with_internal_stops', 'GR-3.8.2', manufactured_with_internal_stops, coupling_used, _piping_reference_rc3('rc3:b3112.gr38_brazing:203:106')), ('stops_control_internal_gap', 'GR-3.8.2', stops_control_internal_gap, coupling_used, _piping_reference_rc3('rc3:b3112.gr38_brazing:204:94')), ('pressure_fitting_conforms_to_b1650', 'GR-3.8.2', pressure_fitting_conforms_to_b1650, coupling_used, _piping_reference_rc3('rc3:b3112.gr38_brazing:205:110')))))

def review_brazed_joint_preparation(*, unit_system, end_work_suitable_for_material=None, ends_conform_to_figure=None, minimum_cleaned_distance=None, clearance_within_bps_pqr=None, specified_lap_fully_inserted=None, stricter_code_or_design_requirements_met=None, fittings_conform_to_b1650=None, filler_application_conforms=None, visual_penetration_and_filler_on_both_sides=None, purge_required=None, joint_allows_internal_purge=None, specified_flux_applied=None, complete_penetration=None, specified_lap_length=None, measured_insertion_length=None, bps_minimum_clearance=None, bps_maximum_clearance=None, measured_minimum_clearance=None, measured_maximum_clearance=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    if unit_system not in ('SI', 'US'):
        raise ValueError('unit_system must be SI or US')
    cleaned = None if minimum_cleaned_distance is None else _dimension(minimum_cleaned_distance, 'minimum cleaned distance', allow_zero=True) >= (25 if unit_system == 'SI' else 1)
    _validate_flag(specified_lap_fully_inserted, 'specified_lap_fully_inserted')
    specified = None if specified_lap_length is None else _dimension(specified_lap_length, 'specified lap length')
    measured = None if measured_insertion_length is None else _dimension(measured_insertion_length, 'measured insertion length', allow_zero=True)
    if specified is not None and measured is not None:
        measured_full_insertion = measured >= specified
        if specified_lap_fully_inserted is not None and specified_lap_fully_inserted != measured_full_insertion:
            raise ValueError('Reported lap insertion conflicts with the supplied lengths')
        specified_lap_fully_inserted = measured_full_insertion
    _validate_flag(clearance_within_bps_pqr, 'clearance_within_bps_pqr')
    lower, upper, observed_low, observed_high = (None if value is None else _dimension(value, name, allow_zero=True) for name, value in (('BPS minimum clearance', bps_minimum_clearance), ('BPS maximum clearance', bps_maximum_clearance), ('measured minimum clearance', measured_minimum_clearance), ('measured maximum clearance', measured_maximum_clearance)))
    for minimum, maximum in ((lower, upper), (observed_low, observed_high)):
        if minimum is not None and maximum is not None and (minimum > maximum):
            raise ValueError('Minimum clearance exceeds maximum clearance')
    observed = [value for value in (observed_low, observed_high) if value is not None]
    outside = any((lower is not None and value < lower or (upper is not None and value > upper) for value in observed))
    measured_result = False if outside else True if None not in (lower, upper, observed_low, observed_high) else None
    if measured_result is not None:
        if clearance_within_bps_pqr is not None and clearance_within_bps_pqr != measured_result:
            raise ValueError('Reported clearance conformance conflicts with measured clearance')
        clearance_within_bps_pqr = measured_result
    return tuple((_finding(name, 'GR-3.8.5' + paragraph, value, applies, page) for name, paragraph, value, applies, page in (('end_work_suitable_for_material', '(a)', end_work_suitable_for_material, True, _piping_reference_rc3('rc3:b3112.gr38_brazing:259:88')), ('ends_conform_to_figure', '(b)(1)', ends_conform_to_figure, True, _piping_reference_rc3('rc3:b3112.gr38_brazing:260:75')), ('minimum_cleaned_distance', '(b)(2)', cleaned, True, _piping_reference_rc3('rc3:b3112.gr38_brazing:261:62')), ('clearance_within_bps_pqr', '(c)(2)', clearance_within_bps_pqr, True, _piping_reference_rc3('rc3:b3112.gr38_brazing:262:79')), ('specified_lap_fully_inserted', '(c)(3)', specified_lap_fully_inserted, True, _piping_reference_rc3('rc3:b3112.gr38_brazing:263:87')), ('stricter_code_or_design_requirements_met', '(d)(1)', stricter_code_or_design_requirements_met, True, _piping_reference_rc3('rc3:b3112.gr38_brazing:264:111')), ('fittings_conform_to_b1650', '(d)(2)', fittings_conform_to_b1650, True, _piping_reference_rc3('rc3:b3112.gr38_brazing:265:81')), ('filler_application_conforms', '(d)(3)', filler_application_conforms, True, _piping_reference_rc3('rc3:b3112.gr38_brazing:266:85')), (_piping_reference('b3112.gr38_brazing:265:9'), '(d)(3)', visual_penetration_and_filler_on_both_sides, True, _piping_reference_rc3('rc3:b3112.gr38_brazing:268:60')), ('joint_allows_internal_purge', '(d)(4)', joint_allows_internal_purge, purge_required, _piping_reference_rc3('rc3:b3112.gr38_brazing:269:95')), ('specified_flux_applied', '(d)(5)', specified_flux_applied, True, _piping_reference_rc3('rc3:b3112.gr38_brazing:270:75')), ('complete_penetration', '(d)(6)', complete_penetration, True, _piping_reference_rc3('rc3:b3112.gr38_brazing:271:71')))))
