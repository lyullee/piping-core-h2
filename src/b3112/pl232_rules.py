"""Classify fabricated branch reinforcement under Table PL-2.3.2-1."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass, fields
from enum import Enum
from fractions import Fraction
from typing import Protocol
from .pl231_reinforcement import _dimension
from .ip34_design_evidence import Finding

class ReinforcementRuleSource(Protocol):

    def pl232_reinforcement_rules(self) -> list[dict]:
        ...

@owned_record
@dataclass(frozen=True)
class BranchRuleSelection:
    hoop_stress_ratio: Fraction
    branch_diameter_ratio: Fraction
    applicable_clauses: tuple[str, ...]
    exempt_from_area_calculation_under_paragraph_d: bool | None
    table_label: str
    pdf_page: int
    hoop_band: int | None = None
    diameter_band: int | None = None

def _validate_selection(selection):
    """Validate the declared selection; source-cell binding is a separate duty."""
    if not isinstance(selection, BranchRuleSelection):
        raise ValueError('selection must be a BranchRuleSelection')
    _dimension(selection.hoop_stress_ratio, 'hoop stress ratio', allow_zero=True)
    _dimension(selection.branch_diameter_ratio, 'branch diameter ratio')
    clauses = selection.applicable_clauses
    allowed = {f'PL-2.3.2({letter})' for letter in 'abcdefghi'}
    if not isinstance(clauses, (tuple, list)) or not clauses or any((type(clause) is not str or clause not in allowed for clause in clauses)) or (len(set(clauses)) != len(clauses)):
        raise ValueError('selection requires unique recognized PL-2.3.2 clauses')
    exempt = selection.exempt_from_area_calculation_under_paragraph_d
    if exempt is not None and type(exempt) is not bool:
        raise ValueError('paragraph d exemption must be bool or None')
    if type(selection.table_label) is not str or not selection.table_label.strip():
        raise ValueError('selection table label must be a native nonempty string')
    if type(selection.pdf_page) is not int or selection.pdf_page <= _piping_reference_rc3('rc3:b3112.pl232_rules:49:68'):
        raise ValueError('selection page must be a positive native integer')
    for band in (selection.hoop_band, selection.diameter_band):
        if band is not None and (type(band) is not int or band not in _piping_reference('b3112.pl232_rules:50:70')):
            raise ValueError('selection bands must be native indices 0, 1, 2 or None')
    return selection

def _matches_range(ratio, bounds):
    lower = bounds['lower_exclusive_percent']
    upper = bounds['upper_inclusive_percent']
    percent = ratio * 100
    return (lower is None or percent > lower) and (upper is None or percent <= upper)

def _matching_cells(rows, hoop, diameter):
    if any(('hoop_range' in row or 'diameter_range' in row for row in rows)):
        if any(('hoop_range' not in row or 'diameter_range' not in row for row in rows)):
            raise ValueError('PL-2.3.2-1 range data must be present on every cell')
        return [row for row in rows if _matches_range(hoop, row['hoop_range']) and _matches_range(diameter, row['diameter_range'])]
    hoop_band = 0 if hoop <= Fraction(_piping_reference_rc3('rc3:b3112.pl232_rules:72:38'), _piping_reference_rc3('rc3:b3112.pl232_rules:72:41')) else 1 if hoop <= Fraction(_piping_reference_rc3('rc3:b3112.pl232_rules:72:71'), _piping_reference_rc3('rc3:b3112.pl232_rules:72:74')) else 2
    diameter_band = 0 if diameter <= Fraction(_piping_reference_rc3('rc3:b3112.pl232_rules:73:46'), _piping_reference_rc3('rc3:b3112.pl232_rules:73:49')) else 1 if diameter <= Fraction(_piping_reference_rc3('rc3:b3112.pl232_rules:73:83'), _piping_reference_rc3('rc3:b3112.pl232_rules:73:86')) else 2
    return [row for row in rows if (row['hoop_band'], row['diameter_band']) == (hoop_band, diameter_band)]

def select_branch_rules(source: ReinforcementRuleSource, *, design_hoop_stress, header_smys, nominal_branch_diameter, nominal_header_diameter, opening_diameter=None, opening_diameter_unit: str='mm', integrally_reinforced_forged_outlet_conforms_to_mss_sp97: bool | None=None) -> BranchRuleSelection:
    """Choose the exact table cell and evaluate its paragraph (d) exemption."""
    stress = _dimension(design_hoop_stress, _piping_reference_rc3('rc3:b3112.pl232_rules:84:44'), allow_zero=True)
    hoop = stress / _dimension(header_smys, 'header SMYS')
    diameter = _dimension(nominal_branch_diameter, _piping_reference_rc3('rc3:b3112.pl232_rules:86:52')) / _dimension(nominal_header_diameter, 'nominal header diameter')
    matches = _matching_cells(source.pl232_reinforcement_rules(), hoop, diameter)
    if len(matches) != 1:
        raise ValueError('The rule source must contain exactly one matching PL-2.3.2-1 cell')
    if type(opening_diameter_unit) is not str or opening_diameter_unit not in ('mm', 'in'):
        raise ValueError('opening_diameter_unit must be mm or in')
    forged = integrally_reinforced_forged_outlet_conforms_to_mss_sp97
    if forged is not None and type(forged) is not bool:
        raise ValueError('Forged outlet evidence must be bool or None')
    small = None if opening_diameter is None else _dimension(opening_diameter, 'opening diameter') <= (50 if opening_diameter_unit == 'mm' else 2)
    row = matches[0]
    paragraphs = row['paragraphs']
    exempt = False
    if 'd' in paragraphs:
        exempt = True if small is True or forged is True else None if small is None or forged is None else False
    return _validate_selection(BranchRuleSelection(hoop, diameter, tuple((f'PL-2.3.2({paragraph})' for paragraph in paragraphs)), exempt, row['table_label'], row['pdf_page'], row['hoop_band'], row['diameter_band']))

class ReinforcementForm(str, Enum):
    PROVEN_CONTOURED_WROUGHT_STEEL_TEE = 'proven_contoured_wrought_steel_tee'
    PROVEN_CONTOURED_TEE = 'proven_contoured_tee'
    COMPLETE_ENCIRCLEMENT = 'complete_encirclement'
    PAD = 'pad'
    SADDLE = 'saddle'
    WELDING_OUTLET = 'welding_outlet'
    OTHER = 'other'
    NONE = 'none'

@owned_record
@dataclass(frozen=True)
class BranchDetailEvidence:
    form: ReinforcementForm | None = None
    reinforcement_member_required: bool | None = None
    local_member_exceeds_half_header_circumference: bool | None = None
    reinforcement_edges_tapered_to_header: bool | None = None
    fillet_legs_no_greater_than_header_wall: bool | None = None
    small_opening_external_load_protection_considered: bool | None = None
    joining_welds_meet_gr349: bool | None = None
    opening_edge_rounding_possible: bool | None = None
    opening_edges_rounded_as_specified: bool | None = None
    encircling_member_thicker_than_header_and_welded_to_it: bool | None = None
    encircling_member_tapered_and_continuously_fillet_welded: bool | None = None
    special_case_reinforcement_evaluated: bool | None = None
    reinforcement_meets_pl231: bool | None = None

def review_branch_details(selection: BranchRuleSelection, evidence: BranchDetailEvidence) -> tuple[Finding, ...]:
    """Review the selected paragraphs. Evidence for PL-2.3.1 is supplied separately."""
    _validate_selection(selection)
    form = evidence.form
    if form is not None and (not isinstance(form, ReinforcementForm)):
        raise ValueError('form must be a ReinforcementForm')
    for field in fields(evidence):
        value = getattr(evidence, field.name)
        if field.name != 'form' and value is not None and (type(value) is not bool):
            raise ValueError(f'{field.name} must be bool or None')
    encircling = ReinforcementForm.COMPLETE_ENCIRCLEMENT
    steel_tee = ReinforcementForm.PROVEN_CONTOURED_WROUGHT_STEEL_TEE
    allowed_local = (ReinforcementForm.PAD, ReinforcementForm.SADDLE, ReinforcementForm.WELDING_OUTLET)
    findings = []

    def add(field, value, *, applies=True, recommended=False):
        statuses = {True: 'met', False: 'recommendation_not_met' if recommended else 'not_met', None: 'needs_evidence'}
        status = 'not_applicable' if applies is False else statuses[value if applies else None]
        findings.append(Finding(field, clause, status, 141))
    for clause in selection.applicable_clauses:
        paragraph = clause[-2]
        if paragraph == 'a':
            add('proven_wrought_steel_tee_or_complete_encirclement', None if form is None else form in (steel_tee, encircling))
        elif paragraph == 'b':
            preferred_tees = (steel_tee, ReinforcementForm.PROVEN_CONTOURED_TEE)
            add('permitted_reinforcement_form', None if form is None else form in (*preferred_tees, encircling, *allowed_local))
            add('preferred_tee_or_complete_encirclement', None if form is None else form in (*preferred_tees, encircling), recommended=True)
        elif paragraph == 'c':
            member = None if form is None else form is not ReinforcementForm.NONE
            add('permitted_reinforcement_form', None if form is None else form in (encircling, *allowed_local), applies=True if evidence.reinforcement_member_required is True else member)
            add('reinforcement_edges_tapered_to_header', evidence.reinforcement_edges_tapered_to_header, applies=member, recommended=True)
            add('fillet_legs_no_greater_than_header_wall', evidence.fillet_legs_no_greater_than_header_wall, applies=member, recommended=True)
        elif paragraph == 'd':
            add('small_opening_external_load_protection_considered', evidence.small_opening_external_load_protection_considered, applies=selection.exempt_from_area_calculation_under_paragraph_d, recommended=True)
        elif paragraph == 'e':
            add('joining_welds_meet_gr349', evidence.joining_welds_meet_gr349)
        elif paragraph == 'f':
            add('opening_edges_rounded_as_specified', evidence.opening_edges_rounded_as_specified, applies=evidence.opening_edge_rounding_possible)
            add('encircling_member_tapered_and_continuously_fillet_welded', evidence.encircling_member_tapered_and_continuously_fillet_welded, applies=evidence.encircling_member_thicker_than_header_and_welded_to_it)
        elif paragraph == 'g':
            add('special_case_reinforcement_evaluated', evidence.special_case_reinforcement_evaluated, recommended=True)
        elif paragraph == 'h':
            conditions = (evidence.reinforcement_member_required, evidence.local_member_exceeds_half_header_circumference)
            applies = False if False in conditions else None if None in conditions else True
            add('complete_encirclement_or_proven_wrought_steel_tee', None if form is None else form in (encircling, steel_tee), applies=applies)
        elif paragraph == 'i':
            add('reinforcement_meets_pl231', evidence.reinforcement_meets_pl231)
        else:
            raise ValueError(f'Unrecognized branch detail clause {clause}')
    return tuple(findings)
