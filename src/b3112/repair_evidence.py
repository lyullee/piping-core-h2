"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from dataclasses import dataclass, fields
from enum import Enum

class RepairKind(Enum):
    SLEEVE = 'sleeve'
    COMPOSITE_WRAP = 'composite_wrap'
    REPLACEMENT = 'replacement'
    OTHER = 'other'

@owned_record
@dataclass(frozen=True)
class RepairEvidence:
    kind: RepairKind
    applicable_examinations_and_tests_passed: bool | None = None
    sleeve_rated_for_maop: bool | None = None
    filler_installed: bool | None = None
    composite_tests_and_analysis_support_repair: bool | None = None
    repair_by_welding: bool | None = None
    weld_examination_passed: bool | None = None
    sleeve_has_welds: bool | None = None
    sleeve_welds_radiographed: bool | None = None
    scheduled_cylindrical_replacement: bool | None = None
    replacement_pressure_test_passed_at_new_facility_pressure: bool | None = None
    replacement_pressure_test_before_installation: bool | None = None
    field_girth_butt_weld_nde_passed: bool | None = None

@owned_record
@dataclass(frozen=True)
class EvidenceCheck:
    field: str
    clause: str
    pdf_page: int
    status: str

def review_repair_testing(*, scheduled_cylindrical_replacement=None, pressure_test_at_new_facility_requirement=None, pressure_test_before_installation=None, field_girth_butt_welds_present=None, all_field_girth_butt_welds_examined_after_installation=None, applicable_part_field_weld_nde_met=None, replacement_joined_with_split_sleeves=None, controlled_fire_conditions_verified=None, full_encirclement_welded_split_sleeves_verified=None, repair_by_welding=None, applicable_part_repair_weld_examination_met=None, sleeve_welds_present=None, all_sleeve_welds_radiographed=None) -> tuple[EvidenceCheck, ...]:
    """See the public API and extraction documentation."""
    replacement = (scheduled_cylindrical_replacement,)
    pretested_welds = (*replacement, pressure_test_before_installation, field_girth_butt_welds_present)
    sleeve_joints = (*replacement, replacement_joined_with_split_sleeves)
    checks = (('pressure_test_at_new_facility_requirement', _piping_reference_rc3('rc3:b3112.repair_evidence:56:54'), replacement, pressure_test_at_new_facility_requirement), ('field_girth_butt_welds_present', _piping_reference_rc3('rc3:b3112.repair_evidence:57:43'), (*replacement, pressure_test_before_installation), True if field_girth_butt_welds_present is not None else None), ('all_field_girth_butt_welds_examined_after_installation', _piping_reference_rc3('rc3:b3112.repair_evidence:59:67'), pretested_welds, all_field_girth_butt_welds_examined_after_installation), ('applicable_part_field_weld_nde_met', _piping_reference_rc3('rc3:b3112.repair_evidence:61:47'), pretested_welds, applicable_part_field_weld_nde_met), ('controlled_fire_conditions_verified', _piping_reference_rc3('rc3:b3112.repair_evidence:62:48'), sleeve_joints, controlled_fire_conditions_verified), ('full_encirclement_welded_split_sleeves_verified', _piping_reference_rc3('rc3:b3112.repair_evidence:63:60'), sleeve_joints, full_encirclement_welded_split_sleeves_verified), ('applicable_part_repair_weld_examination_met', _piping_reference_rc3('rc3:b3112.repair_evidence:65:56'), (repair_by_welding,), applicable_part_repair_weld_examination_met), ('all_sleeve_welds_radiographed', _piping_reference_rc3('rc3:b3112.repair_evidence:67:42'), (sleeve_welds_present,), all_sleeve_welds_radiographed))
    results = []
    for field, suffix, conditions, value in checks:
        if any((item is not None and type(item) is not bool for item in (*conditions, value))):
            raise ValueError(f'{field}: evidence and conditions must be bool or None')
        if False in conditions:
            status = 'not_applicable'
        elif None in conditions or value is None:
            status = 'needs_evidence'
        else:
            status = 'met' if value else 'not_met'
        results.append(EvidenceCheck(field, 'GR-5.10' + suffix, 77, status))
    return tuple(results)

def review_repair_evidence(evidence: RepairEvidence) -> tuple[EvidenceCheck, ...]:
    """Return individual check results for the supplied repair records."""
    if not isinstance(evidence, RepairEvidence):
        raise ValueError('evidence must be RepairEvidence')
    if not isinstance(evidence.kind, RepairKind):
        raise ValueError('kind must be a RepairKind')
    for field in fields(evidence):
        if field.name == 'kind':
            continue
        value = getattr(evidence, field.name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field.name} must be bool or None')
    results = []

    def check(field, clause, page, advisory=False):
        value = getattr(evidence, field)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')
        if advisory:
            status = 'met' if value is True else 'recommendation'
        else:
            status = {True: 'met', False: 'not_met', None: 'needs_evidence'}[value]
        results.append(EvidenceCheck(field, clause, page, status))

    def selector(field, clause, page):
        value = getattr(evidence, field)
        if value is None:
            results.append(EvidenceCheck(field, clause, page, 'needs_evidence'))
        elif type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')
        return value
    check('applicable_examinations_and_tests_passed', 'GR-5.6.2(c)', 76)
    if evidence.kind is RepairKind.SLEEVE:
        rated = selector('sleeve_rated_for_maop', 'GR-5.6.2(a)', 76)
        if rated is not None:
            check('filler_installed', 'GR-5.6.2(a)', 76, advisory=rated)
    if evidence.kind is RepairKind.COMPOSITE_WRAP:
        check('composite_tests_and_analysis_support_repair', 'GR-5.6.2(b)', 76)
    welded = selector('repair_by_welding', 'GR-5.10.2', 77)
    if welded:
        check('weld_examination_passed', 'GR-5.10.2', 77)
    if evidence.kind in (RepairKind.SLEEVE, RepairKind.REPLACEMENT):
        if selector('sleeve_has_welds', 'GR-5.10.2', 77):
            check('sleeve_welds_radiographed', 'GR-5.10.2', 77)
    if evidence.kind is RepairKind.REPLACEMENT:
        if selector('scheduled_cylindrical_replacement', 'GR-5.10.1', 77):
            check('replacement_pressure_test_passed_at_new_facility_pressure', 'GR-5.10.1', 77)
            if selector('replacement_pressure_test_before_installation', 'GR-5.10.1', 77):
                check('field_girth_butt_weld_nde_passed', 'GR-5.10.1', 77)
    return tuple(results)
