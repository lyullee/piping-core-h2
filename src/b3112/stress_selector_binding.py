"""Complete fixed-source candidate inventories for native stress selectors."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from collections.abc import Mapping
import json
from .codec import native_codec
from .stress_source_binding import validate_source_row
from .stress_selector_source_data import SELECTOR_ROWS_JSON

def row_key(row):
    return (row['table_label'], row['pdf_pages'][_piping_reference_rc3('rc3:b3112.stress_selector_binding:9:60')], row['row_in_block'])

class SelectorSource:

    def __init__(self):
        self.rows = json.loads(SELECTOR_ROWS_JSON)

    def _records(self, dataset, **filters):
        if dataset != 'ix_stress_cells':
            raise ValueError('Unexpected stress selector source dataset')
        return iter([row for row in self.rows if all((row.get(key) == value for key, value in filters.items()))])

    def stress_rows(self, *args, **kwargs):
        from .snapshot import Snapshot
        return Snapshot.stress_rows(self, *args, **kwargs)

def expected_selector_inventory(kind, declared):
    from .snapshot import Snapshot
    source = SelectorSource()
    if kind == 'ix1a_material_lookup':
        if not isinstance(declared.get('printed_grade'), str) or not declared['printed_grade'].strip():
            raise ValueError('Native material selection requires a nonempty printed grade')
        return source.stress_rows('IX-1A', spec=declared['spec'].strip().upper(), **{key: declared.get(key) for key in ('printed_grade', 'product_group', 'printed_temper', 'material_family')})
    if kind == 'ix4_diameter_lookup':
        return Snapshot.select_ix4_bolting_rows(source, **{key: declared[key] for key in ('spec', 'printed_grade', 'diameter_in')}, **{key: declared[key] for key in ('hex_stock', 'hex_size_in', 'printed_temper', 'material_family') if key in declared})
    raise ValueError('Unknown candidate-based stress selector')

def validate_selector_inventory(lookup, declared, kind):
    if kind not in ('ix1a_material_lookup', 'ix4_diameter_lookup'):
        return
    expected = expected_selector_inventory(kind, declared)
    codec = native_codec()

    def rows_match(actual, wanted):
        if not isinstance(actual, (tuple, list)) or any((not isinstance(row, Mapping) for row in actual)):
            raise ValueError('Stress selector lacks its complete native candidate inventory')
        keys = [validate_source_row(row) for row in actual]
        if keys != [row_key(row) for row in wanted]:
            raise ValueError('Stress material/size selection candidate inventory is truncated, duplicated, reordered or unrelated')
    verified = declared.get('verified_row')
    if verified is not None:
        if not isinstance(verified, (tuple, list)) or len(verified) != 2 or any((type(value) is not int or value < 1 for value in verified)) or (declared.get('row_verified') is not True):
            raise ValueError('Stress selector requires a native verified row and explicit row verification')
    if kind == 'ix1a_material_lookup':
        rows_match(lookup.get('candidates'), expected)
        matches = expected
        ambiguous = len(matches) > 1
    else:
        selection = lookup.get('selection')
        if not isinstance(selection, Mapping):
            raise ValueError('Diameter lookup lacks its native selection')
        keys = set(expected) | ({'verified_row'} if verified is not None else set())
        if set(selection) != keys:
            raise ValueError(_piping_reference_rc3('rc3:b3112.stress_selector_binding:62:49'))
        rows_match(selection.get('matches'), expected['matches'])
        rows_match(selection.get('rows_requiring_review'), expected['rows_requiring_review'])
        for key in ('diameter_in', 'review_reasons'):
            if codec.dumps(selection[key]) != codec.dumps(expected[key]):
                raise ValueError('Diameter source selection metadata differs: ' + key)
        if verified is not None and codec.dumps(selection['verified_row']) != codec.dumps(tuple(verified)):
            raise ValueError('Diameter selection verified-row record differs')
        matches = expected['matches']
        ambiguous = bool(expected['rows_requiring_review']) or len(matches) > 1
        if verified is not None:
            matches = [*matches, *expected['rows_requiring_review']]
    if verified is not None:
        matches = [row for row in matches if (row['pdf_pages'][_piping_reference_rc3('rc3:b3112.stress_selector_binding:72:61')], row['row_in_block']) == tuple(verified)]
        if len(matches) != 1:
            raise ValueError('Verified stress row is not one original source candidate')
    elif ambiguous or not matches:
        status = 'row_selection_requires_review' if ambiguous else 'no_match'
        field = 'allowable_stress_psi' if kind == 'ix1a_material_lookup' else 'design_stress_psi'
        if lookup.get('status') != status or lookup.get(field) is not None or lookup.get('source_row') is not None:
            raise ValueError('Ambiguous/missing stress candidates cannot produce a selected result')
        if kind == 'ix4_diameter_lookup' and ambiguous and (lookup.get('multiple_diameter_matches') != (len(expected['matches']) > 1)):
            raise ValueError('Diameter ambiguity descriptor differs from native selection')
        keys = {'status', field, 'candidates' if kind == 'ix1a_material_lookup' else 'selection'}
        if kind == 'ix4_diameter_lookup' and ambiguous:
            keys.add('multiple_diameter_matches')
        if set(lookup) != keys:
            raise ValueError('Unselected stress lookup contains unrelated selected-row evidence')
    if (verified is not None or (not ambiguous and matches)) and lookup.get('source_row') is None:
        raise ValueError('Stress material/size selection erased an existing selected source row')
