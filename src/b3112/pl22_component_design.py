"""Design and qualification evidence for pipeline system components."""
from .gr52_operations import _work_control_finding


def review_component_design(
    *, section_requirements_met=None, recognized_engineering_practice_used=None,
    operating_pressure_and_specified_loads_withstood=None,
    specified_field_test_pressure_withstood=None, no_failure_at_field_test_pressure=None,
    serviceability_preserved_at_field_test_pressure=None, no_detectable_leakage_at_field_test_pressure=None,
):
    """Review the design basis for any PL-2.2 pipeline component."""
    checks = (
        ("section_requirements_met", section_requirements_met),
        ("recognized_engineering_practice_used", recognized_engineering_practice_used),
        ("operating_pressure_and_specified_loads_withstood", operating_pressure_and_specified_loads_withstood),
        ("specified_field_test_pressure_withstood", specified_field_test_pressure_withstood),
        ("no_failure_at_field_test_pressure", no_failure_at_field_test_pressure),
        ("serviceability_preserved_at_field_test_pressure", serviceability_preserved_at_field_test_pressure),
        ("no_detectable_leakage_at_field_test_pressure", no_detectable_leakage_at_field_test_pressure),
    )
    return tuple(_work_control_finding(field, "PL-2.2", True, value, page=138)
                 for field, value in checks)


def review_unlisted_component(
    *, absent_from_appendix_ii=None, conforms_to_published_specification_or_standard=None,
    composition_comparable=None, mechanical_properties_comparable=None,
    manufacturing_method_comparable=None, quality_control_comparable=None,
    pressure_design_verified_per_pl371=None,
):
    """Review qualification evidence for the PL-2.2.1 unlisted-component route."""
    checks = (
        ("conforms_to_published_specification_or_standard", "", conforms_to_published_specification_or_standard),
        ("composition_comparable", "(a)", composition_comparable),
        ("mechanical_properties_comparable", "(a)", mechanical_properties_comparable),
        ("manufacturing_method_comparable", "(a)", manufacturing_method_comparable),
        ("quality_control_comparable", "(a)", quality_control_comparable),
        ("pressure_design_verified_per_pl371", "(b)", pressure_design_verified_per_pl371),
    )
    return tuple(_work_control_finding(field, "PL-2.2.1" + item, absent_from_appendix_ii, value, page=138)
                 for field, item, value in checks)
