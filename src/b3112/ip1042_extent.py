"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from .enum_contracts import coerce_enum, reject_foreign_enum
from dataclasses import dataclass
from enum import Enum

class Joint(str, Enum):
    GIRTH_OR_MITER = 'girth_or_miter'
    LONGITUDINAL = 'longitudinal'
    FILLET = 'fillet'
    BRAZED = 'brazed'
    CJP_BRANCH = 'cjp_branch'
    CJP_OTHER = 'cjp_other'

@owned_record
@dataclass(frozen=True)
class Extent:
    methods: tuple[str, ...]
    percent: int
    random: bool = False
    note: int | None = None
DESIGN_COLUMNS = ('through_class150_ventilated', 'through_class150_not_ventilated', 'above_class150')
TABLE_RATES = {Joint.GIRTH_OR_MITER: _piping_reference('b3112.ip1042_extent:29:26'), Joint.LONGITUDINAL: _piping_reference('b3112.ip1042_extent:30:24'), Joint.FILLET: _piping_reference('b3112.ip1042_extent:31:18'), Joint.BRAZED: _piping_reference('b3112.ip1042_extent:32:18')}

def printed_joint(joint: Joint) -> Joint:
    reject_foreign_enum(Joint, joint, field='joint')
    return Joint.GIRTH_OR_MITER if joint in {Joint.CJP_BRANCH, Joint.CJP_OTHER} else joint

def table_requirements(joint: Joint, column: str) -> tuple[Extent, ...] | None:
    """Return the printed cell; None represents a prohibited combination."""
    if type(column) is not str:
        raise ValueError('Examination design column requires a native string role')
    index = DESIGN_COLUMNS.index(column)
    joint = printed_joint(coerce_enum(Joint, joint, field='joint'))
    if joint is Joint.BRAZED and column == 'above_class150':
        return None
    sampling, hardness = TABLE_RATES[joint]
    requirements = [Extent(('VT',), _piping_reference_rc3('rc3:b3112.ip1042_extent:52:36'))]
    if sampling[index]:
        methods = ('PT', 'MT') if joint is Joint.FILLET else ('RT', 'UT')
        requirements.append(Extent(methods, sampling[index], True))
    if hardness[index]:
        requirements.append(Extent(('hardness',), hardness[index], True, 2))
    return tuple(requirements)

@owned_record
@dataclass(frozen=True)
class ExaminationPlan:
    status: str
    column: str | None = None
    requirements: tuple[Extent, ...] = ()
    pending: tuple[str, ...] = ()
    table: str = 'IP-10.4.2-1'
    pdf_page: int = _piping_reference_rc3('rc3:b3112.ip1042_extent:69:20')
    greater_design_extent_also_applies: bool = True

def plan_examination(joint: Joint, *, above_class150: bool, ventilated: bool | None=None, hardness_criteria_apply: bool | None=None, branch_rt_ut_accessible: bool | None=None) -> ExaminationPlan:
    """Return table minimums. Ventilation is evaluated under IP-10.4.2."""
    joint = coerce_enum(Joint, joint, field='joint')
    if type(above_class150) is not bool or any((value is not None and type(value) is not bool for value in (ventilated, hardness_criteria_apply, branch_rt_ut_accessible))):
        raise ValueError('Applicability values must be boolean or unknown')
    if above_class150:
        column = 'above_class150'
    elif ventilated is None:
        return ExaminationPlan('needs_evidence', pending=('ventilated',))
    else:
        column = 'through_class150_ventilated' if ventilated else 'through_class150_not_ventilated'
    cell = table_requirements(joint, column)
    if cell is None:
        return ExaminationPlan('not_permitted', column)
    requirements = [cell[_piping_reference_rc3('rc3:b3112.ip1042_extent:94:25')]]
    pending = []
    if joint is Joint.BRAZED:
        return ExaminationPlan('planned', column, tuple(requirements))
    if joint is Joint.CJP_BRANCH and branch_rt_ut_accessible is False:
        requirements.append(Extent(('MT', 'PT'), 100, note=1))
    elif joint is Joint.CJP_BRANCH and branch_rt_ut_accessible is None:
        pending.append('branch_rt_ut_accessible')
    else:
        requirements.extend((item for item in cell[1:] if item.note != 2))
    if hardness_criteria_apply is True:
        requirements.extend((item for item in cell if item.note == 2))
    elif hardness_criteria_apply is None:
        pending.append('hardness_criteria_apply')
    return ExaminationPlan('needs_evidence' if pending else 'planned', column, tuple(requirements), tuple(pending))

def validate_design_extents(values):
    """Validate supplied design requirements while preserving original DTO layouts."""
    from collections.abc import Mapping
    if values is None:
        return ()
    if isinstance(values, (str, bytes, Mapping)):
        raise ValueError('Design extent requires an iterable of native Extent records')
    try:
        values = tuple(values)
    except TypeError as exc:
        raise ValueError('Design extent requires an iterable of native Extent records') from exc
    for value in values:
        if type(value) is not Extent or not isinstance(value.methods, (tuple, list)) or (not value.methods) or any((not isinstance(m, str) or isinstance(m, Enum) or (not m.strip()) for m in value.methods)) or (type(value.percent) is not int) or (not 1 <= value.percent <= 100) or (type(value.random) is not bool) or (value.note is not None and (type(value.note) is not int or value.note < 1)):
            raise ValueError('Design extent requires native method, percentage, sampling and note roles')
    return values

def validate_table_cell(cell, joint, column):
    """See the public API and extraction documentation."""
    from collections.abc import Mapping
    from .codec import native_codec
    if column is None:
        if cell is not None:
            raise ValueError('Unknown design column cannot select a table cell')
        return
    printed = printed_joint(coerce_enum(Joint, joint, field='joint'))
    expected = table_requirements(printed, column)
    if not isinstance(cell, Mapping) or type(cell.get('table_label')) is not str or cell['table_label'] != 'IP-10.4.2-1' or (type(cell.get('pdf_page')) is not int) or (cell['pdf_page'] != _piping_reference_rc3('rc3:b3112.ip1042_extent:140:74')) or (type(cell.get('joint')) is not str) or (cell['joint'] != printed.value) or (type(cell.get('column')) is not str) or (cell['column'] != column) or (type(cell.get('allowed')) is not bool) or (cell['allowed'] != (expected is not None)):
        raise ValueError('Examination table cell does not match its native joint/column/source roles')
    note = cell.get('joint_note')
    wanted_note = 1 if printed is Joint.GIRTH_OR_MITER else None
    if note != wanted_note or (note is not None and type(note) is not int):
        raise ValueError('Examination table joint note is inconsistent')
    values = cell.get('requirements')
    if not isinstance(values, (tuple, list)) or any((not isinstance(v, Mapping) for v in values)):
        raise ValueError('Examination table requirements require source records')
    actual = []
    for value in values:
        methods = value.get('methods')
        if not isinstance(methods, (tuple, list)):
            raise ValueError('Examination methods require a sequence')
        extent = Extent(tuple(methods), value.get('percent'), value.get('random', False), value.get('note'))
        validate_design_extents((extent,))
        actual.append(extent)
        if extent.note == 2 and value.get('condition') != 'hardness_criteria_apply':
            raise ValueError('Hardness table sampling requires its material applicability condition')
    if native_codec().dumps(tuple(actual)) != native_codec().dumps(expected or ()):
        raise ValueError('Examination table requirements contradict the published minimum cell')
    notes = cell.get('notes')
    if not isinstance(notes, (tuple, list)) or any((not isinstance(n, Mapping) or type(n.get('number')) is not int for n in notes)):
        raise ValueError('Examination table notes require native numbered records')
    numbers = [n['number'] for n in notes]
    wanted = {e.note for e in expected or () if e.note is not None}
    if wanted_note is not None:
        wanted.add(wanted_note)
    if len(numbers) != len(set(numbers)) or set(numbers) != wanted:
        raise ValueError('Examination table required note identities are inconsistent')

def validate_stored_case(case):
    """Recompute table/design plans; qualified source and actual NDE remain separate."""
    wrapper = case.get('wrapper')
    if wrapper not in ('plan_examination_extent', 'plan_ip_examination_with_design_extent'):
        return
    from collections.abc import Mapping
    from dataclasses import asdict
    from .codec import native_codec
    inputs, args, payload = (case.get('inputs'), case.get('args', ()), case.get('result'))
    parent = wrapper == 'plan_ip_examination_with_design_extent'
    controls = {'above_class150', 'ventilated', 'hardness_criteria_apply', 'branch_rt_ut_accessible'}
    allowed = controls | {'joint'} | ({'design_extent'} if parent else set())
    if not isinstance(inputs, Mapping) or not isinstance(args, (tuple, list)) or len(args) > 1 or (args and 'joint' in inputs) or set(inputs) - allowed or ('above_class150' not in inputs) or case.get('provider_bindings') or (case.get('clause_id') != 'IP-10.4.2') or (not isinstance(payload, Mapping)):
        raise ValueError('Stored examination plan has invalid source/input/result shape')
    joint = coerce_enum(Joint, args[0] if args else inputs.get('joint'), field='joint')
    plan = plan_examination(joint, **{k: inputs[k] for k in controls if k in inputs})
    actual = payload.get('plan') if parent else payload
    if not isinstance(actual, Mapping):
        raise ValueError('Stored examination plan requires native plan fields')
    expected = {**asdict(plan), 'joint': joint.value}
    if parent:
        values = validate_design_extents(inputs.get('design_extent'))
        expected['design_extent'] = tuple((asdict(v) for v in values))
        if inputs.get('design_extent') is None:
            expected['pending'] += ('design_extent',)
            if expected['status'] == 'planned':
                expected['status'] = 'needs_evidence'
    cell = actual.get('table_evidence')
    validate_table_cell(cell, joint, plan.column)
    expected['table_evidence'] = cell
    codec = native_codec()
    if set(actual) != set(expected) or any((codec.dumps(actual[k]) != codec.dumps(v) for k, v in expected.items())):
        raise ValueError('Stored examination plan contradicts table/design inputs')
    if parent:
        sources = payload.get('source_by_clause')
        lines = payload.get('source_lines')
        if not isinstance(sources, Mapping) or not isinstance(lines, (tuple, list)) or native_codec().dumps(lines) != native_codec().dumps(sources.get('IP-10.4.2')) or (not any((isinstance(line, Mapping) and type(line.get('pdf_page')) is int and (line['pdf_page'] == _piping_reference_rc3('rc3:b3112.ip1042_extent:205:112')) for line in lines))):
            raise ValueError('Stored examination design plan lacks its body source evidence')
