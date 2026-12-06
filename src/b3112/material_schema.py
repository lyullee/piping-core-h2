"""Native material schema guards; declared evidence never establishes authority."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from dataclasses import fields
from decimal import Decimal
import math

def require_dto(value, expected, name, *, optional=False, skip=()):
    if optional and value is None:
        return
    if type(value) is not expected:
        raise ValueError(f'{name} requires {expected.__name__}')
    for member in fields(expected):
        if member.name in skip:
            continue
        item = getattr(value, member.name)
        if item is not None and type(item) is not bool:
            raise ValueError(f'{name}.{member.name} must be bool or None')

def material_notes(row):
    if not isinstance(row, Mapping) or row.get('part') not in ('IP', 'PL'):
        raise ValueError(_piping_reference_rc3('rc3:b3112.material_schema:20:90'))
    labels = row.get('numbered_note_labels')
    notes = row.get('notes')
    if not isinstance(labels, (list, tuple)) or any((not isinstance(label, str) or not label for label in labels)) or len(set(labels)) != len(labels) or (not isinstance(notes, (list, tuple))):
        raise ValueError('Material row requires explicit note/label inventories')
    keys = []
    for note in notes:
        if not isinstance(note, Mapping) or note.get('part') != row['part'] or note.get('kind') not in ('general', 'numbered') or (not isinstance(note.get('note_label'), str)):
            raise ValueError('Material note identity differs or is invalid')
        keys.append((note['kind'], note['note_label']))
    if len(set(keys)) != len(keys):
        raise ValueError('Duplicate material index note')
    return notes

def pressure_limit(value, quantity):
    if not isinstance(value, Mapping) or value.get('quantity') != quantity or value.get('operator') not in ('<', '<='):
        raise ValueError('Pressure note requires its declared quantity and comparison operator')
    limit = value.get('value_psi')
    if type(limit) is not int or limit <= 0:
        raise ValueError('Pressure note limit must be a positive integer psi')
    if value.get('qualifier') not in (None, 'hydrogen_testing_exception', 'hydrogen_testing_proviso'):
        raise ValueError('Unknown material pressure qualifier')

def use_condition(value):
    if not isinstance(value, Mapping):
        raise ValueError('Material use condition requires a mapping')
    name = value.get('evidence_field')
    operator = value.get('operator')
    target = value.get('value')
    if value.get('strength') not in ('requirement', 'recommendation'):
        raise ValueError('Unknown material use condition strength')
    if name == 'nickel_additions':
        if operator != '<=' or not isinstance(target, (str, Decimal)):
            raise ValueError('Nickel addition condition requires a decimal threshold and <=')
        try:
            limit = Decimal(target)
        except Exception as error:
            raise ValueError('Invalid nickel addition threshold') from error
        if not limit.is_finite() or limit < 0:
            raise ValueError('Nickel addition threshold must be finite and nonnegative')
    elif name in ('pressure_application', 'austenitic_grade', 'polymer_impregnated_brass_or_bronze_casting'):
        if operator != '==' or type(target) is not bool:
            raise ValueError('Material use condition requires a Boolean == comparison')
    else:
        raise ValueError('Unknown material use condition evidence field')

def curve_schema(curve):
    """Validate the finite monotone vector/axis format consumed by this reader."""
    if not isinstance(curve, Mapping) or curve.get('figure_id') != 'GR-2.1.2-2' or type(curve.get('pdf_page')) is not int or (curve['pdf_page'] != _piping_reference_rc3('rc3:b3112.material_schema:56:141')):
        raise ValueError('Expected positioned Fig. GR-2.1.2-2 curve data')
    axes = curve.get('axes')
    path = curve.get('path')
    if not isinstance(axes, Mapping):
        raise ValueError('Curve requires calibrated axes')

    def finite(value):
        return type(value) in (int, float) and math.isfinite(value)
    for name in ('temperature_reduction_c', 'temperature_reduction_f', 'stress_ratio'):
        axis = axes.get(name)
        if axis is None and name == 'temperature_reduction_f':
            continue
        if not isinstance(axis, (list, tuple)) or len(axis) < 2:
            raise ValueError(_piping_reference_rc3('rc3:b3112.material_schema:64:77'))
        values = []
        positions = []
        for mark in axis:
            if not isinstance(mark, Mapping):
                raise ValueError('Invalid curve calibration mark')
            position = mark.get('top' if name == 'stress_ratio' else 'x')
            value = mark.get('value')
            if not finite(position):
                raise ValueError('Curve calibration position must be finite')
            if name == 'stress_ratio':
                if not isinstance(value, (str, int, float, Decimal)) or type(value) is bool:
                    raise ValueError('Invalid ratio calibration value')
                try:
                    value = Decimal(str(value))
                except Exception as error:
                    raise ValueError('Invalid ratio calibration value') from error
                if not value.is_finite():
                    raise ValueError('Ratio calibration must be finite')
            elif not finite(value):
                raise ValueError('Temperature calibration must be finite numeric values')
            values.append(value)
            positions.append(position)
        if any((a >= b for a, b in zip(positions, positions[1:]))):
            raise ValueError('Curve calibration positions must be strictly increasing')
        if name == 'stress_ratio':
            if any((a <= b for a, b in zip(values, values[1:]))) or Decimal(_piping_reference_rc3('rc3:b3112.material_schema:79:70')) not in values or Decimal(_piping_reference_rc3('rc3:b3112.material_schema:79:100')) not in values:
                raise ValueError('Ratio calibration must decrease and include the printed endpoints')
        elif any((a >= b for a, b in zip(values, values[1:]))):
            raise ValueError('Temperature calibration must be strictly increasing')
    if not isinstance(path, (tuple, list)) or len(path) < 2:
        raise ValueError('Curve requires a nonempty supported vector path')
    start = None
    first = None
    for index, segment in enumerate(path):
        if not isinstance(segment, (list, tuple)) or not segment:
            raise ValueError('Invalid curve vector segment')
        operator = segment[0]
        counts = _piping_reference('b3112.material_schema:83:35')
        if operator not in counts or len(segment) != counts[operator] or (operator == 'm') is not (index == 0):
            raise ValueError('Unsupported curve vector operator or arity')
        points = segment[1:]
        if any((not isinstance(point, (list, tuple)) or len(point) != 2 or any((not finite(value) for value in point)) for point in points)):
            raise ValueError('Curve coordinates must be finite pairs')
        if index:
            ys = [start[_piping_reference_rc3('rc3:b3112.material_schema:90:22')], *(point[_piping_reference_rc3('rc3:b3112.material_schema:90:33')] for point in points)]
            if any((a > b for a, b in zip(ys, ys[1:]))) or ys[-1] <= ys[0]:
                raise ValueError('Curve reader requires monotone increasing vertical controls')
        else:
            first = points[0]
        start = points[-1]
    if start[0] <= first[0]:
        raise ValueError('Curve endpoint span must be positive')
