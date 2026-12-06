"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from calendar import monthrange
from dataclasses import dataclass, field
from datetime import date
from fractions import Fraction
from collections.abc import Mapping
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension
from .pl361_location_changes import LocationChangeLimit
from .maop_basis import MaopContext, MaopPressure, record_references, require_context
from .provenance import SourceSnapshot

@owned_record
@dataclass(frozen=True)
class PressureTestEvidence:
    completed_on: date
    pressure: Fraction
    hours: Fraction
    in_place: bool
    applicable_code_provisions_met: bool | None = None
    test_id: str | None = None
    context: MaopContext | None = None
    record_refs: tuple[Mapping, ...] = ()

    def __post_init__(self):
        if type(self.completed_on) is not date:
            raise ValueError('Pressure test completion must be a date')
        object.__setattr__(self, 'pressure', _dimension(self.pressure, _piping_reference_rc3('rc3:b3112.pl362_maop:31:68')))
        object.__setattr__(self, 'hours', _dimension(self.hours, _piping_reference_rc3('rc3:b3112.pl362_maop:32:62'), allow_zero=True))
        if type(self.in_place) is not bool or (self.applicable_code_provisions_met is not None and type(self.applicable_code_provisions_met) is not bool):
            raise ValueError('Pressure test evidence requires explicit booleans')
        if self.test_id is not None and (type(self.test_id) is not str or not self.test_id.strip()):
            raise ValueError('Pressure test ID must be nonempty native text')
        if self.context is not None and (not isinstance(self.context, MaopContext) or not self.test_id):
            raise ValueError('Scoped pressure test requires a MAOP context and test ID')
        object.__setattr__(self, 'record_refs', record_references(self.record_refs))

@owned_record
@dataclass(frozen=True)
class MaopReview:
    deadline: date
    deadline_maop_limit: Fraction | None
    current_maop_limit: Fraction | None
    findings: tuple[Finding, ...]
    retest_completed_within_deadline: bool | None = None
    qualified_retest_table_limit: Fraction | None = None
    context: MaopContext | None = None
    inputs: Mapping = field(default_factory=dict)
    unused_input_fields: tuple[str, ...] = ()
    binding_status: str = 'unbound_common_unit_assumption'
    calculation_status: str = 'legacy_not_declared'
    review_limitations: tuple[str, ...] = ()
    engineering_approval: str = 'not_evaluated'

    def __post_init__(self):
        if self.context is not None and (not isinstance(self.context, MaopContext)):
            raise ValueError('Expected MAOP review context')
        if type(self.engineering_approval) is not str or self.engineering_approval != 'not_evaluated':
            raise ValueError('MAOP calculations do not approve operation')
        object.__setattr__(self, 'inputs', SourceSnapshot(self.inputs))
        for name in ('unused_input_fields', 'review_limitations'):
            object.__setattr__(self, name, tuple(getattr(self, name)))

def review_maop_revision(*, class_changed_on: date, as_of: date, maop_incommensurate: bool | None=None, satisfactory_physical_condition: bool | None=None, prior_test: PressureTestEvidence | None=None, retest: PressureTestEvidence | None=None, prior_limit: LocationChangeLimit | None=None, retest_limit: LocationChangeLimit | None=None, fallback_design_pressure=None, code_maop_limit=None, deadline_maop=None, current_maop=None, existing_maop_must_be_maintained: bool | None=None, compliance_possible_under_a_to_c: bool | None=None, replacement_meets_chapter_pl3: bool | None=None, context: MaopContext | None=None) -> MaopReview:
    """See the public API and extraction documentation."""
    if type(class_changed_on) is not date or type(as_of) is not date or as_of < class_changed_on:
        raise ValueError('Provide ordered class change and review dates')
    if context is not None and (not isinstance(context, MaopContext)):
        raise ValueError('context must be MaopContext')
    pressure_inputs = dict(fallback_design_pressure=fallback_design_pressure, code_maop_limit=code_maop_limit, deadline_maop=deadline_maop, current_maop=current_maop)
    captured = dict(class_changed_on=class_changed_on, as_of=as_of, maop_incommensurate=maop_incommensurate, satisfactory_physical_condition=satisfactory_physical_condition, prior_test=prior_test, retest=retest, prior_limit=prior_limit, retest_limit=retest_limit, **pressure_inputs, existing_maop_must_be_maintained=existing_maop_must_be_maintained, compliance_possible_under_a_to_c=compliance_possible_under_a_to_c, replacement_meets_chapter_pl3=replacement_meets_chapter_pl3)
    numbers = {}
    for name, value in pressure_inputs.items():
        if isinstance(value, MaopPressure):
            if context is None:
                raise ValueError('Scoped pressure requires an explicit MAOP context')
            require_context(value.context, context, name)
            if value.role != name:
                raise ValueError('MAOP pressure role conflicts with its argument')
            numbers[name] = value.value
        elif value is not None:
            if context is not None:
                raise ValueError('Scoped MAOP pressures require MaopPressure with the matching role/context')
            numbers[name] = _dimension(value, name)
        else:
            numbers[name] = None
    fallback_design_pressure = numbers['fallback_design_pressure']
    code_maop_limit = numbers['code_maop_limit']
    deadline_maop = numbers['deadline_maop']
    current_maop = numbers['current_maop']
    releases = []
    for name, test, limit, new in (('prior', prior_test, prior_limit, False), ('retest', retest, retest_limit, True)):
        if test is not None:
            if not isinstance(test, PressureTestEvidence):
                raise ValueError(f"{name}{_piping_reference_rc3('rc3:b3112.pl362_maop:108:82:f1')}")
            if test.completed_on > as_of or (new and test.completed_on < class_changed_on):
                raise ValueError('Test date is outside the review period')
        if limit is not None:
            if not isinstance(limit, LocationChangeLimit):
                raise ValueError(f'{name} limit must be LocationChangeLimit')
            if test is None:
                raise ValueError('Table limit has no associated pressure test')
            releases.append(dict(limit.source_release))
            if limit.associated_test_id is not None and limit.associated_test_id != test.test_id:
                raise ValueError('Table limit belongs to another pressure test')
            if limit.test_multiplier is not None and limit.pressure_basis_limit is not None and (limit.pressure_basis_limit != limit.test_multiplier * test.pressure):
                raise ValueError(_piping_reference_rc3('rc3:b3112.pl362_maop:116:33'))
        for item in (test, limit):
            if item is None:
                continue
            if context is not None:
                require_context(item.context, context, name)
            elif item.context is not None:
                raise ValueError('Scoped test/limit requires an explicit MAOP context')
        if context is not None and test is not None and (limit is not None) and (limit.associated_test_id != test.test_id):
            raise ValueError('Table limit belongs to another pressure test')
    if releases and any((release != releases[0] for release in releases[1:])):
        raise ValueError('MAOP table limits mix different or unidentified source releases')
    if prior_test is not None and retest is not None and (retest.completed_on < prior_test.completed_on):
        raise ValueError('Retest cannot precede its previous pressure test')
    year, month = divmod(class_changed_on.year * 12 + class_changed_on.month - 1 + 18, 12)
    month += 1
    if not 1 <= year <= 9999:
        raise ValueError('18-month MAOP deadline exceeds the supported date range')
    deadline = date(year, month, min(class_changed_on.day, monthrange(year, month)[1]))
    findings = []
    unused = []
    limitations = ['actual_records_units_and_physical_condition_not_independently_verified']
    binding = 'scoped_declarations' if context is not None else 'unbound_common_unit_assumption'

    def check(field, paragraph, value):
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')
        findings.append(Finding(field, 'PL-3.6.2' + paragraph, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], 150))
    for value in (maop_incommensurate, satisfactory_physical_condition, existing_maop_must_be_maintained, compliance_possible_under_a_to_c, replacement_meets_chapter_pl3):
        if value is not None and type(value) is not bool:
            raise ValueError('Review evidence must be bool or None')
    if maop_incommensurate is not True or satisfactory_physical_condition is not True:
        status = 'not_applicable' if maop_incommensurate is False else 'needs_evidence'
        if maop_incommensurate is True and satisfactory_physical_condition is False:
            status = 'not_met'
        finding = Finding('maop_revision_eligibility', 'PL-3.6.2', status, 150)
        unused = tuple((name for name, value in captured.items() if value is not None and name not in ('class_changed_on', 'as_of', 'maop_incommensurate', 'satisfactory_physical_condition')))
        return MaopReview(deadline, None, None, (finding,), context=context, inputs=captured, unused_input_fields=unused, binding_status=binding, calculation_status='not_evaluated_ineligible', review_limitations=tuple(limitations))

    def test_limit(test, limit, *, new):
        duration_field = 'retest_held_at_least_two_hours' if new else 'previous_test_held_at_least_two_hours'
        paragraph = '(b)' if new else '(a)'
        if test is None:
            check(duration_field, paragraph, None)
            if new:
                check('retest_pressure_higher_than_previous', '(b)', None)
            return (None, None)
        if type(test.completed_on) is not date or test.completed_on > as_of or (new and test.completed_on < class_changed_on):
            raise ValueError('Test date is outside the review period')
        if type(test.in_place) is not bool:
            raise ValueError('Test location evidence must be bool')
        if test.applicable_code_provisions_met is not None and type(test.applicable_code_provisions_met) is not bool:
            raise ValueError('Code test evidence must be bool or None')
        pressure = _dimension(test.pressure, _piping_reference_rc3('rc3:b3112.pl362_maop:167:45'))
        duration_ok = _dimension(test.hours, _piping_reference_rc3('rc3:b3112.pl362_maop:168:45'), allow_zero=True) >= 2
        check(duration_field, paragraph, duration_ok)
        valid = test.in_place and duration_ok
        if new:
            higher = None if prior_test is None else pressure > _dimension(prior_test.pressure, _piping_reference_rc3('rc3:b3112.pl362_maop:172:96'))
            check('retest_pressure_higher_than_previous', '(b)', higher)
            conditions = (valid, higher, test.applicable_code_provisions_met)
            valid = False if False in conditions else None if None in conditions else True
        check('retest_qualified' if new else 'previous_test_qualified', '(b)' if new else '(a)', valid)
        if limit is None or valid is not True:
            return (valid, None)
        if limit.test_multiplier is not None and limit.pressure_basis_limit != limit.test_multiplier * pressure:
            raise ValueError(_piping_reference_rc3('rc3:b3112.pl362_maop:180:29'))
        return (valid, limit.table_maop_limit)
    _, prior_ceiling = test_limit(prior_test, prior_limit, new=False)
    if prior_test is not None and prior_test.applicable_code_provisions_met is not None:
        unused.append('prior_test.applicable_code_provisions_met')
        limitations.append('prior_test_code_flag_not_used_by_existing_paragraph_a_contract')
    retest_qualified, retest_ceiling = test_limit(retest, retest_limit, new=True)
    retest_completed_within_deadline = retest.completed_on <= deadline if retest_qualified is True else None
    if prior_ceiling is not None and retest_ceiling is None:
        check('prior_test_maop_within_table_limit', '(a)', None if current_maop is None else _dimension(current_maop, 'current MAOP') <= prior_ceiling)
    fallback = None if fallback_design_pressure is None else _dimension(fallback_design_pressure, 'fallback design pressure')
    code = None if code_maop_limit is None else _dimension(code_maop_limit, 'Code MAOP limit')
    timely_ceiling = retest_ceiling if retest_completed_within_deadline else None
    unretested_limits = tuple((value for value in (fallback, prior_ceiling) if value is not None))
    if fallback is not None and prior_ceiling is not None:
        limitations.append('fallback_precedence_with_qualified_prior_test_remains_unresolved_T08_G040')
    deadline_ceiling = timely_ceiling if timely_ceiling is not None else min(unretested_limits, default=None)
    current_ceiling = retest_ceiling if retest_ceiling is not None else deadline_ceiling
    deadline_ceiling = None if code is None or deadline_ceiling is None else min(code, deadline_ceiling)
    current_ceiling = None if code is None or current_ceiling is None else min(code, current_ceiling)
    if as_of < deadline:
        if deadline_maop is not None:
            unused.append('deadline_maop')
        findings.append(Finding('maop_confirmed_or_revised_by_deadline', 'PL-3.6.2', 'pending', 150))
    else:
        check('maop_confirmed_or_revised_by_deadline', '', None if deadline_maop is None or deadline_ceiling is None else _dimension(deadline_maop, 'deadline MAOP') <= deadline_ceiling)
    check('current_maop_within_applicable_limit', '(c)', None if current_maop is None or current_ceiling is None else _dimension(current_maop, 'current MAOP') <= current_ceiling)
    if existing_maop_must_be_maintained is False or compliance_possible_under_a_to_c is True:
        if replacement_meets_chapter_pl3 is not None:
            unused.append('replacement_meets_chapter_pl3')
        findings.append(Finding('replacement_meets_chapter_pl3', 'PL-3.6.2(d)', 'not_applicable', 150))
    else:
        if replacement_meets_chapter_pl3 is not None and (not (existing_maop_must_be_maintained is True and compliance_possible_under_a_to_c is False)):
            unused.append('replacement_meets_chapter_pl3')
        check('replacement_meets_chapter_pl3', '(d)', replacement_meets_chapter_pl3 if existing_maop_must_be_maintained is True and compliance_possible_under_a_to_c is False else None)
    return MaopReview(deadline, deadline_ceiling, current_ceiling, tuple(findings), retest_completed_within_deadline=retest_completed_within_deadline, qualified_retest_table_limit=retest_ceiling, context=context, inputs=captured, unused_input_fields=tuple(unused), binding_status=binding, calculation_status='evaluated_caller_declarations', review_limitations=tuple(limitations))
