"""Review the nonpressure use notes on a GR-2.1.1 material index row."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass, fields
from decimal import Decimal
from .material_schema import require_dto, material_notes, use_condition
REQUIREMENTS = _piping_reference('b3112.gr21_material_use:8:15')

@owned_record
@dataclass(frozen=True)
class MaterialUseEvidence:
    pressure_application: bool | None = None
    austenitic_grade: bool | None = None
    nickel_additions: Decimal | None = None
    polymer_impregnated_brass_or_bronze_casting: bool | None = None

@owned_record
@dataclass(frozen=True)
class MaterialUseCheck:
    requirement: str
    status: str
    table_label: str
    note_kind: str
    note_label: str
    pdf_page: int

def review_material_use(row: dict, *, evidence: MaterialUseEvidence=MaterialUseEvidence()) -> tuple[MaterialUseCheck, ...]:
    """Evaluate use conditions for a row returned with include_notes=True.

    nickel_additions uses the same scale as the printed threshold of 0.50.
    """
    require_dto(evidence, MaterialUseEvidence, 'material use evidence', skip=('nickel_additions',))
    notes = material_notes(row)
    _validate_material_use_note_roles(row, notes)
    for note in notes:
        if 'use_condition' in note:
            use_condition(note['use_condition'])
    for field in fields(MaterialUseEvidence):
        value = getattr(evidence, field.name)
        if field.name == 'nickel_additions':
            if value is not None and (not isinstance(value, Decimal) or not value.is_finite() or value < 0):
                raise ValueError('nickel_additions must be a nonnegative finite Decimal or None')
        elif value is not None and type(value) is not bool:
            raise ValueError(f'{field.name} must be bool or None')
    part = row.get('part')
    if part not in {'IP', 'PL'} or 'notes' not in row:
        raise ValueError('Supply a material index row with notes')
    note_map = {(note['kind'], note['note_label']): note for note in row['notes'] if note['part'] == part}
    expected = {('numbered', label) for label in row['numbered_note_labels']}
    expected.update((('general', label) for label in ('ab' if part == 'IP' else 'abc')))
    if note_map.keys() != expected:
        raise ValueError('Missing or unexpected material index notes')
    checks = []
    expected_conditions = {('numbered', label) for label in _piping_reference('b3112.gr21_material_use:70:42')} & expected if part == 'IP' else {('general', 'b')}
    if {key for key, note in note_map.items() if 'use_condition' in note} != expected_conditions:
        raise ValueError('Missing or unexpected structured use conditions')
    for (kind, label), note in note_map.items():
        condition = note.get('use_condition')
        if condition is None:
            continue
        field = condition['evidence_field']
        value = getattr(evidence, field)
        target = condition['value']
        met = None
        if value is not None:
            met = value <= Decimal(target) if condition['operator'] == '<=' else value == target
        status = {None: 'evidence_required', True: 'condition_met', False: 'condition_not_met'}[met]
        if met is False and condition['strength'] == 'recommendation':
            status = 'recommendation_not_met'
        checks.append(MaterialUseCheck(REQUIREMENTS[field], status, row['table_label'], kind, label, note['pdf_page']))
    return tuple(checks)

def _validate_material_use_note_roles(row, notes):
    """Validate native table/part/source roles without changing note calculations."""
    from collections.abc import Mapping
    if type(row['part']) is not str or type(row.get('table_label')) is not str or row['table_label'] != {'IP': 'GR-2.1.1-1', 'PL': 'GR-2.1.1-2'}[row['part']]:
        raise ValueError('Material use table identity must match its native part')
    if any((type(label) is not str for label in row['numbered_note_labels'])):
        raise ValueError('Material use note labels require native string roles')
    for note in notes:
        if any((type(note.get(key)) is not str for key in ('part', 'kind', 'note_label'))) or type(note.get('pdf_page')) is not int or note['pdf_page'] < _piping_reference_rc3('rc3:b3112.gr21_material_use:100:77'):
            raise ValueError('Material use note identity or PDF position is invalid')
        if 'use_condition' in note:
            condition = note['use_condition']
            if not isinstance(condition, Mapping) or any((type(condition.get(key)) is not str for key in ('evidence_field', 'operator', 'strength'))) or (isinstance(condition.get('value'), str) and type(condition['value']) is not str):
                raise ValueError('Material use condition requires native field, operator, strength and threshold roles')

def validate_material_use_stored_result(case):
    """Bind the four input evidence fields to their six native stored check fields."""
    from collections.abc import Mapping
    from inspect import signature
    from .material_runtime import MaterialAssessment, MaterialNativeCall, call_frame
    from .provenance import provenance_sha256
    result = case.get('result')
    if not isinstance(result, Mapping) or not isinstance(result.get('material_assessment'), MaterialAssessment):
        raise ValueError('Stored material use requires its native material assessment')
    arguments = call_frame(case['wrapper'], case['args'], case['inputs'])[0]
    row = result.get('material')
    calls = result.get('native_calls')
    if not isinstance(row, Mapping) or not isinstance(calls, tuple) or any((type(call) is not MaterialNativeCall for call in calls)):
        raise ValueError('Stored material use requires its selected row and native calls')
    selected = [call for call in calls if call.name == 'review_material_use']
    if len(selected) != 1:
        raise ValueError('Stored material requires exactly one material use review call')
    evidence = MaterialUseEvidence() if arguments['use_evidence'] is None else arguments['use_evidence']
    bound = signature(review_material_use).bind(row, evidence=evidence)
    bound.apply_defaults()
    call = selected[0]
    if provenance_sha256(call.arguments) != provenance_sha256(bound.arguments):
        raise ValueError('Stored material use native arguments differ from selected row or original evidence')
    expected = review_material_use(**bound.arguments)
    if provenance_sha256(call.result) != provenance_sha256(expected) or provenance_sha256(result.get('use_checks')) != provenance_sha256(expected):
        raise ValueError('Stored material use checks contradict their original evidence')
