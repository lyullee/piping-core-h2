"""Index implemented Appendix A advisories by clause or table label."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
from inspect import Parameter, signature
from pathlib import Path
from b3112 import app_a_design_guidance
from .api import Snapshot
LINKS = _piping_reference('extraction.export_appendix_a_api_links:12:8')
WRAPPER_CONTROLLED_INPUTS = {'review_appendix_a_autogenous_weld_dimensions': {'include_effective_limits'}}

def export(folder):
    with (folder / 'appendix_review_index.jsonl').open(encoding='utf-8-sig') as source:
        clauses = {row['clause_id']: row for row in map(json.loads, source) if row['section'] == 'A'}
    rows = [{'clause_id': label, 'pdf_pages': clauses[label]['pdf_pages'], 'wrapper': f'review_appendix_a_{review}', 'wrapper_inputs': inputs} for review, labels, inputs in LINKS for label in labels]
    with (folder / 'appendix_a_materials.jsonl').open(encoding='utf-8-sig') as source:
        pages = sorted({row['pdf_page'] for row in map(json.loads, source) if row['table_label'] == 'A-2-1'})
    if not pages:
        raise ValueError('Missing A-2-1 material table')
    rows.extend(({'table_label': 'A-2-1', 'pdf_pages': pages, 'wrapper': wrapper, 'wrapper_inputs': {}} for wrapper in ('appendix_a_material_compatibility', 'review_appendix_a_material_compatibility')))
    with (folder / 'appendix_a_weld_limits.jsonl').open(encoding='utf-8-sig') as source:
        weld_pages = sorted({row['pdf_page'] for row in map(json.loads, source)})
    if not weld_pages:
        raise ValueError('Missing A-3.5 dimensional criteria')
    rows.append({'clause_id': 'A-3.5', 'pdf_pages': weld_pages, 'wrapper': 'appendix_a_weld_dimension_limits', 'wrapper_inputs': {}})
    for row in rows:
        wrapper = row['wrapper']
        parameters = dict(signature(getattr(Snapshot, wrapper)).parameters)
        if 'clause_id' in row and wrapper.startswith(_piping_reference_rc3('rc3:extraction.export_appendix_a_api_links:44:53')):
            module_function = wrapper.replace('review_appendix_a_', 'review_', 1)
            parameters.update(signature(getattr(app_a_design_guidance, module_function)).parameters)
        excluded = {'self', *row['wrapper_inputs']} | WRAPPER_CONTROLLED_INPUTS.get(wrapper, set())
        caller_parameters = [parameter for name, parameter in parameters.items() if name not in excluded and parameter.kind in (Parameter.POSITIONAL_OR_KEYWORD, Parameter.KEYWORD_ONLY)]
        row['required_wrapper_inputs'] = [p.name for p in caller_parameters if p.default is Parameter.empty]
        row['optional_wrapper_inputs'] = [p.name for p in caller_parameters if p.default is not Parameter.empty]
    with (folder / 'appendix_a_api_links.jsonl').open('w', encoding='utf8', newline='\n') as output:
        for row in rows:
            output.write(json.dumps(row) + '\n')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
