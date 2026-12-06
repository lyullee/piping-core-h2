"""Publish the transcribed criteria from Table GR-2.1.3-3."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
from pathlib import Path
from b3112.gr213_impact import ENERGY_LIMITS

def export(folder):
    metric, customary = (ENERGY_LIMITS[units] for units in ('metric', 'customary'))
    with (folder / 'gr213_acceptance.jsonl').open('w', encoding='utf-8', newline='\n') as output:
        source = {'table_label': 'GR-2.1.3-3', 'clause_id': 'GR-2.1.3', 'pdf_page': _piping_reference_rc3('rc3:extraction.export_gr213_acceptance:14:84')}
        for band in range(_piping_reference_rc3('rc3:extraction.export_gr213_acceptance:15:26')):
            for deoxidized in (True, False):
                column = 1 if deoxidized else _piping_reference_rc3('rc3:extraction.export_gr213_acceptance:17:46')
                joules, foot_pounds = (metric[column][band], customary[column][band])
                row = {**source, 'material_group': 'carbon_and_low_alloy_steel', 'criterion': 'absorbed_energy', 'fully_deoxidized': deoxidized, 'strength_lower_mpa_exclusive': metric[_piping_reference_rc3('rc3:extraction.export_gr213_acceptance:22:59')][band - _piping_reference_rc3('rc3:extraction.export_gr213_acceptance:22:69')] if band else None, 'strength_lower_ksi_exclusive': customary[_piping_reference_rc3('rc3:extraction.export_gr213_acceptance:23:62')][band - _piping_reference_rc3('rc3:extraction.export_gr213_acceptance:23:72')] if band else None, 'strength_upper_mpa': metric[_piping_reference_rc3('rc3:extraction.export_gr213_acceptance:24:49')][band], 'strength_upper_ksi': customary[_piping_reference_rc3('rc3:extraction.export_gr213_acceptance:24:91')][band], 'strength_upper_inclusive': band < _piping_reference_rc3('rc3:extraction.export_gr213_acceptance:25:55'), 'specimens': _piping_reference_rc3('rc3:extraction.export_gr213_acceptance:25:71'), 'average_j': joules[_piping_reference_rc3('rc3:extraction.export_gr213_acceptance:26:40')] if joules else None, 'single_minimum_j': joules[_piping_reference_rc3('rc3:extraction.export_gr213_acceptance:26:91')] if joules else None, 'average_ft_lbf': foot_pounds[_piping_reference_rc3('rc3:extraction.export_gr213_acceptance:27:50')] if foot_pounds else None, 'single_minimum_ft_lbf': foot_pounds[_piping_reference_rc3('rc3:extraction.export_gr213_acceptance:28:57')] if foot_pounds else None, 'printed_blank': joules is None, 'subsize_width_scaling_note': _piping_reference_rc3('rc3:extraction.export_gr213_acceptance:29:83')}
                output.write(json.dumps(row) + '\n')
        for group, mpa, ksi in _piping_reference('extraction.export_gr213_acceptance:30:31'):
            row = {**source, 'material_group': group, 'criterion': 'lateral_expansion', 'specimens': _piping_reference_rc3('rc3:extraction.export_gr213_acceptance:33:101'), 'strength_lower_mpa_inclusive': mpa, 'strength_lower_ksi_inclusive': ksi, 'single_minimum_mm': _piping_reference_rc3('rc3:extraction.export_gr213_acceptance:35:40'), 'single_minimum_in': _piping_reference_rc3('rc3:extraction.export_gr213_acceptance:35:69'), 'bolting_exception_note': _piping_reference_rc3('rc3:extraction.export_gr213_acceptance:36:45') if mpa is not None else None}
            output.write(json.dumps(row) + '\n')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
