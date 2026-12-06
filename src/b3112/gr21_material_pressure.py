"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from decimal import Decimal
from .material_schema import material_notes, pressure_limit

@owned_record
@dataclass(frozen=True)
class MaterialPressureCheck:
    quantity: str
    operator: str
    limit_psi: int
    status: str
    note_kind: str
    note_label: str
    pdf_page: int

def review_material_pressure(row: dict, *, pressure_psi: Decimal, quantity: str, hydrogen_suitability_demonstrated: bool | None=None) -> tuple[MaterialPressureCheck, ...]:
    """See the public API and extraction documentation."""
    if not isinstance(pressure_psi, Decimal) or not pressure_psi.is_finite() or pressure_psi < 0:
        raise ValueError('pressure_psi must be a finite nonnegative Decimal')
    if hydrogen_suitability_demonstrated is not None and type(hydrogen_suitability_demonstrated) is not bool:
        raise ValueError('hydrogen_suitability_demonstrated must be bool or None')
    _validate_pressure_review_inputs(row, quantity)
    all_notes = material_notes(row)
    expected = {'IP': 'design_pressure', 'PL': 'maximum_operating_pressure'}.get(row.get('part'))
    if expected is None or quantity != expected:
        raise ValueError('Pressure quantity must match the material index part')
    for note in all_notes:
        if 'pressure_limit' in note:
            pressure_limit(note['pressure_limit'], expected)
    notes = [note for note in all_notes if note.get('pressure_limit')]
    specific = [note for note in notes if note['kind'] == 'numbered']
    general = [note for note in notes if note['kind'] == 'general']
    if len(general) != 1:
        raise ValueError('Supply an index row with its general and applicable numbered notes')
    expected_specific = _piping_reference('b3112.gr21_material_pressure:42:24') if row['part'] == 'IP' else {_piping_reference_rc3('rc3:b3112.gr21_material_pressure:44:109')}
    if {note['note_label'] for note in specific} != expected_specific.intersection(row['numbered_note_labels']):
        raise ValueError('Missing or unexpected numbered pressure notes')
    checks = []
    for note in specific or general:
        limit = note['pressure_limit']
        operator, value = (limit['operator'], limit['value_psi'])
        within = pressure_psi < value if operator == '<' else pressure_psi <= value
        qualifier = limit['qualifier']
        if qualifier == 'hydrogen_testing_exception' and (not within):
            status = {None: 'hydrogen_test_evidence_required', False: 'pressure_limit_exceeded', True: 'pressure_exception_review_required'}[hydrogen_suitability_demonstrated]
        elif not within:
            status = 'pressure_limit_exceeded'
        elif qualifier == 'hydrogen_testing_proviso':
            status = {None: 'hydrogen_test_evidence_required', False: 'hydrogen_test_condition_not_met', True: 'pressure_note_conditions_met'}[hydrogen_suitability_demonstrated]
        else:
            status = 'pressure_note_conditions_met'
        checks.append(MaterialPressureCheck(quantity, operator, value, status, note['kind'], note['note_label'], note['pdf_page']))
    return tuple(checks)

def _validate_pressure_review_inputs(row, quantity):
    """Keep declared pressure roles and source positions native before comparison."""
    notes = material_notes(row)
    if type(quantity) is not str or type(row['part']) is not str:
        raise ValueError('Material pressure quantity and part require native string roles')
    if any((type(label) is not str for label in row['numbered_note_labels'])):
        raise ValueError('Material pressure note labels require native string roles')
    for note in notes:
        if any((type(note.get(key)) is not str for key in ('part', 'kind', 'note_label'))) or type(note.get('pdf_page')) is not int or note['pdf_page'] < _piping_reference_rc3('rc3:b3112.gr21_material_pressure:78:77'):
            raise ValueError('Material pressure note identity or PDF position is invalid')
        if 'pressure_limit' in note:
            limit = note['pressure_limit']
            from collections.abc import Mapping
            if not isinstance(limit, Mapping) or any((type(limit.get(key)) is not str for key in ('quantity', 'operator'))) or (limit.get('qualifier') is not None and type(limit['qualifier']) is not str):
                raise ValueError('Material pressure limit requires native quantity, operator and qualifier roles')

def validate_material_pressure_context(wrapper, inputs, args, unit_system, unit_basis):
    """A fixed psi input may not silently acquire a different pressure unit."""
    if wrapper != 'review_listed_material':
        return
    pressure_unit = unit_basis.get('pressure')
    if pressure_unit is not None and (type(pressure_unit) is not str or pressure_unit != 'psi') or (unit_system != 'US' and pressure_unit != 'psi'):
        raise ValueError('Material pressure_psi requires US pressure context or an explicit native psi axis')

def validate_material_pressure_stored_result(case):
    """Recompute all seven pressure fields and bind their native call to the row."""
    from collections.abc import Mapping
    from inspect import signature
    from .material_runtime import MaterialAssessment, MaterialNativeCall, call_frame
    from .provenance import provenance_sha256
    result = case.get('result')
    if not isinstance(result, Mapping) or not isinstance(result.get('material_assessment'), MaterialAssessment):
        raise ValueError('Stored listed material requires its native material assessment')
    if case.get('clause_id') not in ('GR-2.1.1', 'GR-2.1.2'):
        raise ValueError('Stored material pressure clause differs')
    arguments = call_frame(case['wrapper'], case['args'], case['inputs'])[0]
    row = result.get('material')
    calls = result.get('native_calls')
    if not isinstance(row, Mapping) or not isinstance(calls, tuple) or any((type(call) is not MaterialNativeCall for call in calls)):
        raise ValueError('Stored material pressure requires its selected row and native calls')
    selected = [call for call in calls if call.name == 'review_material_pressure']
    if len(selected) != 1:
        raise ValueError('Stored material requires exactly one pressure review call')
    quantity = {'IP': 'design_pressure', 'PL': 'maximum_operating_pressure'}.get(arguments['part'])
    bound = signature(review_material_pressure).bind(row, pressure_psi=arguments['pressure_psi'], quantity=quantity, hydrogen_suitability_demonstrated=arguments['hydrogen_suitability_demonstrated'])
    bound.apply_defaults()
    call = selected[0]
    if provenance_sha256(call.arguments) != provenance_sha256(bound.arguments):
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr21_material_pressure:118:25'))
    expected = review_material_pressure(**bound.arguments)
    if provenance_sha256(call.result) != provenance_sha256(expected) or provenance_sha256(result.get('pressure_checks')) != provenance_sha256(expected):
        raise ValueError('Stored material pressure checks contradict their original inputs')
