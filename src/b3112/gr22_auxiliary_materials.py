"""See the public API and extraction documentation."""
from .gr52_operations import _work_control_finding

def review_auxiliary_material_selection(*, intended_service_suitability_considered=None, effects_on_fluid_considered=None, nonhydrogen_constituents_present=None, nonhydrogen_constituents_considered=None):
    """See the public API and extraction documentation."""
    checks = (('intended_service_suitability_considered', True, intended_service_suitability_considered, False), ('effects_on_fluid_considered', True, effects_on_fluid_considered, True), ('nonhydrogen_constituents_considered', nonhydrogen_constituents_present, nonhydrogen_constituents_considered, False))
    return tuple((_work_control_finding(field, 'GR-2.2', applies, value, advisory=advisory, page=43) for field, applies, value, advisory in checks))
