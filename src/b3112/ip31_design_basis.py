"""See the public API and extraction documentation."""
from .gr52_operations import _work_control_finding

def review_pressure_design_basis(*, listed_standard_conforming=None, applicable_rating_satisfied=None, ip32_pressure_design_verified=None, special_or_more_rigorous_design=None, ip223_requires_pressure_design=None, mechanical_strength_under_applicable_loads_verified=None):
    """Review one component's rating or calculation route and its load evidence."""
    flags = (listed_standard_conforming, special_or_more_rigorous_design, ip223_requires_pressure_design)
    if any((value is not None and type(value) is not bool for value in flags)):
        raise ValueError('Pressure-design applicability flags must be bool or None')
    calculation = True if listed_standard_conforming is False or True in flags[1:] else False if flags == (True, False, False) else None
    checks = (('applicable_rating_satisfied', '(a)', listed_standard_conforming, applicable_rating_satisfied), ('ip32_pressure_design_verified', '(a)', calculation, ip32_pressure_design_verified), ('mechanical_strength_under_applicable_loads_verified', '(b)', True, mechanical_strength_under_applicable_loads_verified))
    return tuple((_work_control_finding(field, 'IP-3.1' + item, applies, value, page=97) for field, item, applies, value in checks))
