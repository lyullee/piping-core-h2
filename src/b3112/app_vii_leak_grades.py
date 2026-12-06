"""Appendix VII-5 leak grade examples and follow-up scheduling."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from datetime import date
from .gr52_operations import _both_conditions, _work_control_finding
from .pl1_scope import _measurement
from .pl361_surveillance import _add_months

@dataclass(frozen=True)
class LeakGradeBasis:
    evaluation_scope: str
    source_table_labels: tuple[str, ...]
    example_grades: tuple[int, ...] = ()
    assigned_grade: int | None = None
    pending: tuple[str, ...] = ()
    example_matching_assigns_grade: bool = False
    no_match_proves_clearance: bool = False
    engineering_approval: str = 'not_evaluated'

    def __post_init__(self):
        if type(self.evaluation_scope) is not str or self.evaluation_scope not in ('all_grade_examples', 'assignment_evidence', 'reevaluation_criteria', 'assigned_grade_actions'):
            raise ValueError('Unknown leak grade evaluation scope')
        tables = tuple(self.source_table_labels)
        grades = tuple(self.example_grades)
        pending = tuple(self.pending)
        if len(set(tables)) != len(tables) or any((type(label) is not str or label not in ('VII-5.3-1', 'VII-5.3-2', 'VII-5.3-3') for label in tables)):
            raise ValueError('Invalid leak grade table inventory')
        if len(set(grades)) != len(grades) or any((type(grade) is not int or grade not in _piping_reference('b3112.app_vii_leak_grades:28:87') for grade in grades)):
            raise ValueError('Invalid leak example grade inventory')
        if self.assigned_grade is not None and (type(self.assigned_grade) is not int or self.assigned_grade not in _piping_reference('b3112.app_vii_leak_grades:29:115')):
            raise ValueError('Invalid caller-assigned grade')
        if self.example_matching_assigns_grade is not False or self.no_match_proves_clearance is not False or type(self.engineering_approval) is not str or (self.engineering_approval != 'not_evaluated'):
            raise ValueError('Example/source matching cannot certify a field grade, clearance or engineering approval')
        if any((type(value) is not str or not value.strip() for value in pending)):
            raise ValueError('Leak grade pending reasons require native nonblank text')
        object.__setattr__(self, 'source_table_labels', tables)
        object.__setattr__(self, 'example_grades', grades)
        object.__setattr__(self, 'pending', tuple(dict.fromkeys(pending)))

def review_leak_control_scope(*, hydrogen_service=None, pipeline=None, underground_process_unit_piping=None):
    """See the public API and extraction documentation."""
    conditions = (pipeline, underground_process_unit_piping)
    if any((value is not None and type(value) is not bool for value in conditions)):
        raise ValueError('Piping scope conditions must be bool or None')
    piping_in_scope = True if True in conditions else None if None in conditions else False
    applies = _both_conditions(hydrogen_service, piping_in_scope)
    return _work_control_finding('hydrogen_leak_control_scope', 'VII-1', applies, True, page=188)

def _review_leak_reevaluation(*, reevaluation_required=None, original_criteria_reused=None):
    """See the public API and extraction documentation."""
    return _work_control_finding('original_criteria_reused', 'VII-5.4', reevaluation_required, original_criteria_reused, page=190)

def review_leak_reevaluation(*, reevaluation_required=None, original_criteria_reused=None):
    """See the public API and extraction documentation."""
    return _review_leak_reevaluation(**locals())

def _review_initial_leak_classification(*, perimeter_determined=None, perimeter_reaches_building_wall=None, investigation_continued_into_building=None, assigned_grade=None, location_or_magnitude_evaluated=None, onsite_personnel_judgment_primary=None):
    """Review the evidence supporting the operator's initial grade assignment."""
    if assigned_grade is not None and (type(assigned_grade) is not int or assigned_grade not in _piping_reference('b3112.app_vii_leak_grades:66:96')):
        raise ValueError('assigned_grade must be 1, 2, or 3')
    if perimeter_determined is False and perimeter_reaches_building_wall is not None:
        raise ValueError('Building-wall applicability requires a determined leak perimeter')
    checks = (('perimeter_determined', 'VII-5.1', True, perimeter_determined), ('investigation_continued_into_building', 'VII-5.1', perimeter_reaches_building_wall, investigation_continued_into_building), ('location_or_magnitude_evaluated', 'VII-5.2', True, location_or_magnitude_evaluated), ('grade_assigned', 'VII-5.2', True, True if assigned_grade is not None else None), ('onsite_personnel_judgment_primary', 'VII-5.3', True, onsite_personnel_judgment_primary))
    return tuple((_work_control_finding(field, clause, applies, value, page=190) for field, clause, applies, value in checks))

def review_initial_leak_classification(*, perimeter_determined=None, perimeter_reaches_building_wall=None, investigation_continued_into_building=None, assigned_grade=None, location_or_magnitude_evaluated=None, onsite_personnel_judgment_primary=None):
    """Review the evidence supporting the operator's initial grade assignment."""
    return _review_initial_leak_classification(**locals())

def _enclosed_space_grade_example(percent_lel):
    """See the public API and extraction documentation."""
    reading = _measurement(percent_lel, 'percent LEL', 0)
    if reading is None:
        raise ValueError(_piping_reference_rc3('rc3:b3112.app_vii_leak_grades:97:25'))
    return 1 if reading >= 80 else 2 if reading >= 20 else 3

def enclosed_space_grade_example(percent_lel):
    """See the public API and extraction documentation."""
    return _enclosed_space_grade_example(**locals())

@owned_record
@dataclass(frozen=True)
class LeakGradeExample:
    grade: int
    example: str
    table: str
    action_window: str | None = None

@owned_record
@dataclass(frozen=True)
class LeakGradeExampleReview:
    example: LeakGradeExample
    status: str

def _match_leak_grade_examples(*, immediate_hazard=None, escaping_gas_ignited=None, gas_in_or_under_building_or_in_tunnel=None, reading_at_wall_or_likely_migration_to_wall=None, perceptible_leak_endangers_public_or_property=None, enclosed_space_percent_lel=None, small_substructure_percent_lel=None, small_substructure_likely_migration_to_wall=None, small_substructure_probable_future_hazard=None, likely_migration_to_building_under_adverse_conditions=None, wall_to_wall_paved_sidewalk_percent_lel=None, wall_to_wall_paved_street_percent_lel=None, significant_street_gas_migration=None, pipeline_reading_confirmed=None, location_class=None, hoop_stress_percent_smys=None, personnel_judgment_scheduled_repair=None, outdoor_reading_unlikely_to_migrate_to_building=None, include_unmatched=False) -> tuple[LeakGradeExample, ...] | tuple[LeakGradeExampleReview, ...]:
    """Match observed table examples. The caller's field assessment assigns the grade."""
    if type(include_unmatched) is not bool:
        raise ValueError('include_unmatched must be bool')
    flags = (immediate_hazard, escaping_gas_ignited, gas_in_or_under_building_or_in_tunnel, reading_at_wall_or_likely_migration_to_wall, perceptible_leak_endangers_public_or_property, small_substructure_likely_migration_to_wall, small_substructure_probable_future_hazard, likely_migration_to_building_under_adverse_conditions, significant_street_gas_migration, pipeline_reading_confirmed, personnel_judgment_scheduled_repair, outdoor_reading_unlikely_to_migrate_to_building)
    if any((value is not None and type(value) is not bool for value in flags)):
        raise ValueError('Observation flags must be bool or None')
    if location_class is not None and (type(location_class) is not int or location_class not in _piping_reference('b3112.app_vii_leak_grades:142:96')):
        raise ValueError('location_class must be 1 through 4')
    small = _measurement(small_substructure_percent_lel, 'small substructure percent LEL', 0)
    sidewalk = _measurement(wall_to_wall_paved_sidewalk_percent_lel, 'sidewalk percent LEL', 0)
    street = _measurement(wall_to_wall_paved_street_percent_lel, 'street percent LEL', 0)
    hoop = _measurement(hoop_stress_percent_smys, 'hoop stress percent SMYS', 0)
    enclosed = None if enclosed_space_percent_lel is None else _enclosed_space_grade_example(enclosed_space_percent_lel)
    grade_one = (('(1)', immediate_hazard), ('(2)', escaping_gas_ignited), ('(3)', gas_in_or_under_building_or_in_tunnel), ('(4)', reading_at_wall_or_likely_migration_to_wall), ('(5)', None if enclosed is None else enclosed == _piping_reference_rc3('rc3:b3112.app_vii_leak_grades:154:58')), ('(6)', _both_conditions(None if small is None else small >= _piping_reference_rc3('rc3:b3112.app_vii_leak_grades:155:69'), small_substructure_likely_migration_to_wall)), ('(7)', perceptible_leak_endangers_public_or_property))
    matches = [LeakGradeExample(1, item, 'VII-5.3-1', 'immediate') for item, applies in grade_one if applies]
    grade_two = (('(1)', likely_migration_to_building_under_adverse_conditions, 'before_adverse_conditions'), ('(2)(a)', None if sidewalk is None else sidewalk >= _piping_reference_rc3('rc3:b3112.app_vii_leak_grades:161:61'), 'within_six_months'), ('(2)(b)', _both_conditions(None if street is None else street >= _piping_reference_rc3('rc3:b3112.app_vii_leak_grades:162:74'), significant_street_gas_migration), 'within_six_months'), ('(2)(c)', _both_conditions(None if small is None else small < _piping_reference_rc3('rc3:b3112.app_vii_leak_grades:164:71'), small_substructure_probable_future_hazard), 'within_six_months'), ('(2)(d)', None if enclosed is None else enclosed == _piping_reference_rc3('rc3:b3112.app_vii_leak_grades:166:61'), 'within_six_months'), ('(2)(e)', _both_conditions(_both_conditions(pipeline_reading_confirmed, None if location_class is None else location_class in _piping_reference('b3112.app_vii_leak_grades:166:111')), None if hoop is None else hoop >= _piping_reference_rc3('rc3:b3112.app_vii_leak_grades:169:46')), 'within_six_months'), ('(2)(f)', personnel_judgment_scheduled_repair, 'within_six_months'))
    if include_unmatched:
        statuses = {True: 'matched', False: 'not_matched', None: 'needs_evidence'}
        grade_one_matched = bool(matches)
        rows = [(LeakGradeExample(_piping_reference_rc3('rc3:b3112.app_vii_leak_grades:177:30'), item, 'VII-5.3-1', 'immediate'), applies) for item, applies in grade_one]
        rows.extend(((LeakGradeExample(_piping_reference_rc3('rc3:b3112.app_vii_leak_grades:181:30'), item, 'VII-5.3-2', window), False if grade_one_matched and item in ('(2)(a)', '(2)(b)', '(2)(e)') else applies) for item, applies, window in grade_two))
        rows.extend(((LeakGradeExample(_piping_reference_rc3('rc3:b3112.app_vii_leak_grades:186:30'), '(1)', 'VII-5.3-3'), None if enclosed is None else enclosed == _piping_reference_rc3('rc3:b3112.app_vii_leak_grades:186:96')), (LeakGradeExample(_piping_reference_rc3('rc3:b3112.app_vii_leak_grades:187:30'), '(2)', 'VII-5.3-3'), outdoor_reading_unlikely_to_migrate_to_building)))
        return tuple((LeakGradeExampleReview(example, statuses[applies]) for example, applies in rows))
    matches.extend((LeakGradeExample(2, item, 'VII-5.3-2', window) for item, applies, window in grade_two if applies and (not matches or matches[0].grade != 1 or item not in ('(2)(a)', '(2)(b)', '(2)(e)'))))
    if enclosed == 3:
        matches.append(LeakGradeExample(3, '(1)', 'VII-5.3-3'))
    if outdoor_reading_unlikely_to_migrate_to_building:
        matches.append(LeakGradeExample(3, '(2)', 'VII-5.3-3'))
    return tuple(matches)

def match_leak_grade_examples(*, immediate_hazard=None, escaping_gas_ignited=None, gas_in_or_under_building_or_in_tunnel=None, reading_at_wall_or_likely_migration_to_wall=None, perceptible_leak_endangers_public_or_property=None, enclosed_space_percent_lel=None, small_substructure_percent_lel=None, small_substructure_likely_migration_to_wall=None, small_substructure_probable_future_hazard=None, likely_migration_to_building_under_adverse_conditions=None, wall_to_wall_paved_sidewalk_percent_lel=None, wall_to_wall_paved_street_percent_lel=None, significant_street_gas_migration=None, pipeline_reading_confirmed=None, location_class=None, hoop_stress_percent_smys=None, personnel_judgment_scheduled_repair=None, outdoor_reading_unlikely_to_migrate_to_building=None, include_unmatched=False) -> tuple[LeakGradeExample, ...] | tuple[LeakGradeExampleReview, ...]:
    """Match observed table examples. The caller's field assessment assigns the grade."""
    return _match_leak_grade_examples(**locals())

@owned_record
@dataclass(frozen=True)
class LeakActionSchedule:
    immediate_action_required: bool
    repair_or_clearance_due: date | None
    reevaluation_due: date | None
    repair_deadline_needs_evidence: bool
    survey_schedule_needs_evidence: bool

def _review_leak_action_evidence(*, grade, prompt_protective_action_taken=None, continuous_action_until_safe=None, gas_quantity_and_migration_considered=None, proximity_to_structures_considered=None, pavement_extent_considered=None, soil_type_and_conditions_considered=None, reevaluation_frequency_based_on_location_and_magnitude=None, expedited_grade_2_repair_identified=None, scheduler_notified_on_discovery_workday=None):
    """Review nondated action and repair-priority evidence under the grade tables."""
    if type(grade) is not int or grade not in _piping_reference('b3112.app_vii_leak_grades:230:46'):
        raise ValueError('grade must be 1, 2, or 3')
    if grade == 3:
        return ()
    if grade == 1:
        checks = (('prompt_protective_action_taken', True, prompt_protective_action_taken), ('continuous_action_until_safe', True, continuous_action_until_safe))
    else:
        checks = (('gas_quantity_and_migration_considered', True, gas_quantity_and_migration_considered), ('proximity_to_structures_considered', True, proximity_to_structures_considered), ('pavement_extent_considered', True, pavement_extent_considered), ('soil_type_and_conditions_considered', True, soil_type_and_conditions_considered), ('reevaluation_frequency_based_on_location_and_magnitude', True, reevaluation_frequency_based_on_location_and_magnitude), ('scheduler_notified_on_discovery_workday', expedited_grade_2_repair_identified, scheduler_notified_on_discovery_workday))
    return tuple((_work_control_finding(field, f'VII-5.3-{grade}', applies, value, page=190 + grade) for field, applies, value in checks))

def review_leak_action_evidence(*, grade, prompt_protective_action_taken=None, continuous_action_until_safe=None, gas_quantity_and_migration_considered=None, proximity_to_structures_considered=None, pavement_extent_considered=None, soil_type_and_conditions_considered=None, reevaluation_frequency_based_on_location_and_magnitude=None, expedited_grade_2_repair_identified=None, scheduler_notified_on_discovery_workday=None):
    """Review nondated action and repair-priority evidence under the grade tables."""
    return _review_leak_action_evidence(**locals())

def _schedule_leak_actions(*, grade, reported_on, last_reevaluated_on=None, next_survey_on=None, calendar_year_repair_due=None, cleared_on=None) -> LeakActionSchedule:
    """See the public API and extraction documentation."""
    if type(grade) is not int or grade not in _piping_reference('b3112.app_vii_leak_grades:274:46'):
        raise ValueError('grade must be 1, 2, or 3')
    if type(reported_on) is not date:
        raise ValueError('reported_on must be a date')
    for field, value in (('last_reevaluated_on', last_reevaluated_on), ('next_survey_on', next_survey_on), ('calendar_year_repair_due', calendar_year_repair_due), ('cleared_on', cleared_on)):
        if value is not None and (type(value) is not date or value < reported_on):
            raise ValueError(f'{field} must be a date on or after reporting')
    if grade == 1 or cleared_on is not None:
        return LeakActionSchedule(grade == 1 and cleared_on is None, None, None, False, False)
    if grade == 2:
        cap = _add_months(reported_on, 15)
        deadline = min(cap, calendar_year_repair_due) if calendar_year_repair_due is not None else cap
        reevaluation = _add_months(last_reevaluated_on or reported_on, 6)
        return LeakActionSchedule(False, deadline, reevaluation, calendar_year_repair_due is None, False)
    cap = _add_months(reported_on, 15)
    reevaluation = min(cap, next_survey_on) if next_survey_on is not None else cap
    return LeakActionSchedule(False, None, reevaluation, False, next_survey_on is None)

def schedule_leak_actions(*, grade, reported_on, last_reevaluated_on=None, next_survey_on=None, calendar_year_repair_due=None, cleared_on=None) -> LeakActionSchedule:
    """See the public API and extraction documentation."""
    return _schedule_leak_actions(**locals())

def _review_leak_action_dates(*, grade, reported_on, assessed_on, reevaluation_dates=None, calendar_year_repair_due=None, repaired_or_cleared_on=None, first_scheduled_survey_on=None):
    """Audit Grade 2 history or the initial Grade 3 reevaluation cycle."""
    if type(grade) is not int or grade not in _piping_reference('b3112.app_vii_leak_grades:313:46'):
        raise ValueError('Dated action review requires Grade 2 or 3')
    schedule = _schedule_leak_actions(grade=grade, reported_on=reported_on, next_survey_on=first_scheduled_survey_on, calendar_year_repair_due=calendar_year_repair_due)
    if type(assessed_on) is not date or assessed_on < reported_on:
        raise ValueError('assessed_on must be a date on or after reporting')
    if repaired_or_cleared_on is not None and (type(repaired_or_cleared_on) is not date or not reported_on <= repaired_or_cleared_on <= assessed_on):
        raise ValueError(_piping_reference_rc3('rc3:b3112.app_vii_leak_grades:326:25'))
    if reevaluation_dates is not None:
        reevaluation_dates = tuple(reevaluation_dates)
        if any((type(day) is not date or not reported_on <= day <= assessed_on for day in reevaluation_dates)):
            raise ValueError(_piping_reference_rc3('rc3:b3112.app_vii_leak_grades:330:29'))
        reevaluation_dates = sorted(set(reevaluation_dates))
    clause = f'VII-5.3-{grade}'
    if grade == 3:
        timely = None
        if reevaluation_dates is not None:
            first = next(iter(reevaluation_dates), None)
            if first is not None and first > schedule.reevaluation_due:
                timely = False
            elif first is None and assessed_on > schedule.reevaluation_due:
                timely = False
            elif first is not None and (not schedule.survey_schedule_needs_evidence):
                timely = True
        return (_work_control_finding('initial_reevaluation_timely', clause, True, timely, page=_piping_reference_rc3('rc3:b3112.app_vii_leak_grades:343:96')),)
    horizon = repaired_or_cleared_on or assessed_on
    repair_timely = None
    if horizon > schedule.repair_or_clearance_due:
        repair_timely = False
    elif repaired_or_cleared_on is not None and (not schedule.repair_deadline_needs_evidence):
        repair_timely = True
    intervals_timely = None
    if reevaluation_dates is not None:
        checkpoints = [reported_on, *(day for day in reevaluation_dates if day <= horizon), horizon]
        intervals_timely = all((end <= _add_months(start, 6) for start, end in zip(checkpoints, checkpoints[1:])))
    return (_work_control_finding('repair_or_clearance_timely', clause, True, repair_timely, page=_piping_reference_rc3('rc3:b3112.app_vii_leak_grades:356:94')), _work_control_finding('reevaluation_intervals_timely_through_assessment', clause, True, intervals_timely, page=_piping_reference_rc3('rc3:b3112.app_vii_leak_grades:358:53')))

def review_leak_action_dates(*, grade, reported_on, assessed_on, reevaluation_dates=None, calendar_year_repair_due=None, repaired_or_cleared_on=None, first_scheduled_survey_on=None):
    """Audit Grade 2 history or the initial Grade 3 reevaluation cycle."""
    return _review_leak_action_dates(**locals())
