"""Continuing surveillance, class-change study, and deadlines under PL-3.6.1."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from calendar import monthrange
from dataclasses import dataclass, fields
from datetime import date
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension

def _add_months(day: date, months: int) -> date:
    year, month = divmod(day.year * 12 + day.month - 1 + months, 12)
    month += 1
    return date(year, month, min(day.day, monthrange(year, month)[1]))

@owned_record
@dataclass(frozen=True)
class SurveillanceEvidence:
    initial_class_determined_per_table: bool | None = None
    current_count_and_class_determined: bool | None = None
    occupied_building_count_increased: bool | None = None
    operating_changes_evaluated: bool | None = None
    increase_at_or_near_class_upper_limit: bool | None = None
    original_procedures_compared_to_code: bool | None = None
    physical_condition_evaluated: bool | None = None
    operation_and_maintenance_history_reviewed: bool | None = None
    operating_pressure_and_hoop_stress_reviewed: bool | None = None
    affected_area_and_development_barriers_reviewed: bool | None = None
    study_determined_whether_class_change_needed: bool | None = None
    class_change_needed: bool | None = None
    patrol_and_leakage_intervals_adjusted_immediately: bool | None = None
    operating_or_facility_changes_needed: bool | None = None

@owned_record
@dataclass(frozen=True)
class SurveillanceReview:
    next_monitoring_due: date | None
    study_due: date | None
    implementation_due: date | None
    findings: tuple[Finding, ...]

def review_surveillance(evidence: SurveillanceEvidence, *, as_of: date, hydrogen_service_started_on: date, operating_hoop_stress, smys, monitoring_dates: tuple[date, ...]=(), increase_perceived_on: date | None=None, study_completed_on: date | None=None, class_changed_on: date | None=None, changes_implemented_on: date | None=None) -> SurveillanceReview:
    """See the public API and extraction documentation."""
    if type(as_of) is not date or type(hydrogen_service_started_on) is not date:
        raise ValueError('Review and service start dates are required')
    if type(monitoring_dates) not in (tuple, list):
        raise ValueError('Monitoring history must be a tuple or list')
    for day in (hydrogen_service_started_on, *monitoring_dates, increase_perceived_on, study_completed_on, class_changed_on, changes_implemented_on):
        if day is not None and (type(day) is not date or not hydrogen_service_started_on <= day <= as_of):
            raise ValueError('Dates must fall between service initiation and review')
    if any((type(day) is not date for day in monitoring_dates)):
        raise ValueError('Monitoring history must contain dates')
    if increase_perceived_on is not None and study_completed_on is not None and (study_completed_on < increase_perceived_on):
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl361_surveillance:70:25'))
    if class_changed_on is not None and changes_implemented_on is not None:
        if changes_implemented_on < class_changed_on:
            raise ValueError(_piping_reference_rc3('rc3:b3112.pl361_surveillance:73:29'))
    for field in fields(evidence):
        value = getattr(evidence, field.name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field.name} must be bool or None')
    if class_changed_on is not None and evidence.class_change_needed is False:
        raise ValueError('A class-change date conflicts with evidence that no class change was needed')
    findings = []

    def add(field, suffix, value, page=149):
        status = {True: 'met', False: 'not_met', None: 'needs_evidence', 'pending': 'pending', 'not_applicable': 'not_applicable'}[value]
        findings.append(Finding(field, 'PL-3.6.1' + suffix, status, page))

    def timeliness(due, completed):
        if due is None:
            return None
        if completed is not None:
            return completed <= due
        return False if as_of > due else 'pending'
    add('initial_class_determined_per_table', '', evidence.initial_class_determined_per_table)
    hoop = _dimension(operating_hoop_stress, _piping_reference_rc3('rc3:b3112.pl361_surveillance:95:45'), allow_zero=True)
    strength = _dimension(smys, 'SMYS')
    next_due = study_due = implementation_due = None
    if 5 * hoop > strength:
        dates = (hydrogen_service_started_on, *sorted(monitoring_dates))
        next_due = _add_months(dates[-1], 36)
        gaps_met = all((right <= _add_months(left, 36) for left, right in zip(dates, dates[1:])))
        add('monitoring_intervals_at_most_three_years', '(a)', gaps_met and as_of <= next_due)
        add('current_count_and_class_determined', '(a)', evidence.current_count_and_class_determined)
    else:
        add('monitoring_intervals_at_most_three_years', '(a)', 'not_applicable')
        add('current_count_and_class_determined', '(a)', 'not_applicable')
    if evidence.occupied_building_count_increased is not False:
        add('operating_changes_evaluated', '(b)', evidence.operating_changes_evaluated if evidence.occupied_building_count_increased else None)
    else:
        add('operating_changes_evaluated', '(b)', 'not_applicable')
    study_required = evidence.increase_at_or_near_class_upper_limit
    if evidence.occupied_building_count_increased is False:
        if study_required is True:
            raise ValueError(_piping_reference_rc3('rc3:b3112.pl361_surveillance:115:29'))
        study_required = False
    if study_required is None:
        add('study_trigger_established', '(c)', None)
    if study_required is True:
        if increase_perceived_on is not None:
            study_due = _add_months(increase_perceived_on, 6)
    study_status = 'not_applicable' if study_required is False else timeliness(study_due, study_completed_on)
    add('study_completed_within_six_months', '(c)', study_status)
    for index, field in enumerate(_piping_reference('b3112.pl361_surveillance:122:34'), 1):
        value = getattr(evidence, field) if study_required is True else study_status
        add(field, f'(c)({index})', value, 150 if index == 5 else 149)
    field = 'study_determined_whether_class_change_needed'
    add(field, '(d)', getattr(evidence, field) if study_required is True else study_status, 150)
    class_change = True if class_changed_on is not None else evidence.class_change_needed
    patrol_status = 'not_applicable' if class_change is False else None
    if class_change is True:
        patrol_status = evidence.patrol_and_leakage_intervals_adjusted_immediately
    add('patrol_and_leakage_intervals_adjusted_immediately', '(d)', patrol_status, 150)
    changes_needed = evidence.operating_or_facility_changes_needed
    if changes_needed is False and changes_implemented_on is not None:
        raise ValueError('Implementation date conflicts with evidence that no changes were needed')
    if class_changed_on is not None and (changes_needed is True or changes_implemented_on is not None):
        implementation_due = _add_months(class_changed_on, 18)
    implementation_status = 'not_applicable' if False in (class_change, changes_needed) else timeliness(implementation_due, changes_implemented_on)
    add('needed_changes_implemented_within_eighteen_months', '(e)', implementation_status, 150)
    return SurveillanceReview(next_due, study_due, implementation_due, tuple(findings))
