"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from fractions import Fraction
from .gr52_operations import _work_control_finding
from .pl1_scope import _measurement

def review_thread_root_hardness(*, note_applies=None, hardness_hrc=None, flat_width=None, width_unit='mm', measured_under_thread_roots=None, flat_prepared_by_removing_threads=None, only_necessary_material_removed=None, tensile_test_frequency_matched=None, maximum_hardness_hrc=35, minimum_flat_widths=None):
    """Evaluate the measurement, preparation and sampling requirements."""
    widths = {'mm': _piping_reference_rc3('rc3:b3112.ix4_thread_hardness:14:20'), 'in': Fraction(_piping_reference_rc3('rc3:b3112.ix4_thread_hardness:14:38'), _piping_reference_rc3('rc3:b3112.ix4_thread_hardness:14:41'))} if minimum_flat_widths is None else minimum_flat_widths
    if width_unit not in widths:
        raise ValueError('Select mm or in')
    hardness = _measurement(hardness_hrc, 'Rockwell C hardness')
    width = _measurement(flat_width, 'prepared flat width', minimum=0)
    checks = {'thread_root_hardness_within_c35': None if hardness is None else hardness <= maximum_hardness_hrc, 'thread_root_flat_width_met': None if width is None else width >= widths[width_unit], 'measured_under_thread_roots': measured_under_thread_roots, 'flat_prepared_by_removing_threads': flat_prepared_by_removing_threads, 'only_necessary_material_removed': only_necessary_material_removed, 'tensile_test_frequency_matched': tensile_test_frequency_matched}
    return tuple((_work_control_finding(field, 'Table IX-4 Note (13)', note_applies, met, page=230) for field, met in checks.items()))
