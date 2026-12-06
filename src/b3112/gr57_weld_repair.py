"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from fractions import Fraction
from .ip34_design_evidence import Finding
from .ip106_hydrostatic import _number

def review_weld_repair(*, route, unit_system=None, facility_out_of_service=None, gr341_repair_met=None, weld_leaking=None, hoop_stress=None, smys=None, remaining_wall=None, nominal_wall=None, paragraph_a_repair_infeasible=None, replacement_infeasible=None, qualifying_manufacturing_seam_defect=None, low_frequency_erw_manufacturing_defect=None, manufacturing_defect_in_seam=None, seam_factor=None, hydrogen_stress_cracking_in_weld_zone=None, full_encirclement_welded_split_sleeve_installed=None, circumferential_fillets_used=None, sleeve_rated_for_maop=None, gr510_tests_and_examinations_passed=None) -> tuple[Finding, ...]:
    """Review a documented repair route and the inputs that qualify it."""
    bool_fields = {'facility_out_of_service': facility_out_of_service, 'gr341_repair_met': gr341_repair_met, 'weld_leaking': weld_leaking, 'paragraph_a_repair_infeasible': paragraph_a_repair_infeasible, 'replacement_infeasible': replacement_infeasible, 'qualifying_manufacturing_seam_defect': qualifying_manufacturing_seam_defect, 'low_frequency_erw_manufacturing_defect': low_frequency_erw_manufacturing_defect, 'manufacturing_defect_in_seam': manufacturing_defect_in_seam, 'hydrogen_stress_cracking_in_weld_zone': hydrogen_stress_cracking_in_weld_zone, 'full_encirclement_welded_split_sleeve_installed': full_encirclement_welded_split_sleeve_installed, 'circumferential_fillets_used': circumferential_fillets_used, 'sleeve_rated_for_maop': sleeve_rated_for_maop, 'gr510_tests_and_examinations_passed': gr510_tests_and_examinations_passed}
    for field, value in bool_fields.items():
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')
    minimum_wall = {'SI': Fraction(_piping_reference_rc3('rc3:b3112.gr57_weld_repair:34:35')), 'US': Fraction(_piping_reference_rc3('rc3:b3112.gr57_weld_repair:34:54'), _piping_reference_rc3('rc3:b3112.gr57_weld_repair:34:57'))}
    if unit_system is not None and unit_system not in minimum_wall:
        raise ValueError('unit_system must be SI or US')
    sleeve = ('full_encirclement_welded_split_sleeve_installed', full_encirclement_welded_split_sleeve_installed)
    if route == 'out_of_service':
        paragraph = '(a)'
        checks = (('facility_out_of_service', facility_out_of_service), ('gr341_repair_met', gr341_repair_met))
    elif route == 'in_service':
        paragraph = '(a)'
        stress = None if hoop_stress is None else _number(hoop_stress, _piping_reference_rc3('rc3:b3112.gr57_weld_repair:43:71'))
        strength = None if smys is None else _number(smys, 'SMYS', positive=True)
        wall = None if remaining_wall is None else _number(remaining_wall, _piping_reference_rc3('rc3:b3112.gr57_weld_repair:45:75'))
        nominal = None if nominal_wall is None else _number(nominal_wall, _piping_reference_rc3('rc3:b3112.gr57_weld_repair:46:74'), positive=True)
        if any((value is not None and value < 0 for value in (stress, wall))):
            raise ValueError('Hoop stress and remaining wall cannot be negative')
        if (wall is not None or nominal is not None) and unit_system is None:
            raise ValueError('Wall dimensions require unit_system (mm for SI, in. for US)')
        checks = (('weld_not_leaking', None if weld_leaking is None else not weld_leaking), ('hoop_stress_below_twenty_percent_smys', None if None in (stress, strength) else stress * _piping_reference_rc3('rc3:b3112.gr57_weld_repair:53:103') < strength), ('remaining_wall_at_least_required', None if None in (wall, nominal) else wall >= max(nominal / _piping_reference_rc3('rc3:b3112.gr57_weld_repair:55:72'), minimum_wall[unit_system])))
    elif route == 'fallback_sleeve':
        paragraph = '(b)'
        checks = (('paragraph_a_repair_infeasible', paragraph_a_repair_infeasible), ('replacement_infeasible', replacement_infeasible), sleeve, ('circumferential_fillets_used', circumferential_fillets_used))
    elif route == 'dsaw_or_hf_erw_sleeve':
        paragraph = '(c)'
        checks = (('qualifying_manufacturing_seam_defect', qualifying_manufacturing_seam_defect), sleeve)
    elif route == 'maop_rated_sleeve':
        paragraph = '(d)'
        factor = None if seam_factor is None else _number(seam_factor, 'seam factor', positive=True)
        low_factor = None if factor is None else factor < 1
        low_factor_defect = False if False in (manufacturing_defect_in_seam, low_factor) else None if None in (manufacturing_defect_in_seam, low_factor) else True
        triggers = (low_frequency_erw_manufacturing_defect, low_factor_defect, hydrogen_stress_cracking_in_weld_zone)
        eligible = True if True in triggers else None if None in triggers else False
        checks = (('qualifying_defect_or_hydrogen_stress_cracking', eligible), sleeve, ('sleeve_rated_for_maop', sleeve_rated_for_maop))
    else:
        raise ValueError('Unknown GR-5.7 repair route')
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    findings = tuple((Finding(field, 'GR-5.7' + paragraph, statuses[value], 77) for field, value in checks))
    return findings + (Finding('gr510_tests_and_examinations_passed', 'GR-5.7(e)', statuses[gr510_tests_and_examinations_passed], _piping_reference_rc3('rc3:b3112.gr57_weld_repair:81:78')),)
