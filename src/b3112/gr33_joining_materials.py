"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from dataclasses import dataclass
from fractions import Fraction
from enum import Enum
from .gr32_qualification import QualificationCheck, _boolean_evidence
from .pl25_thermal import _exact

def _checks(clause, evidence):
    if any((value is not None and type(value) is not bool for value in evidence.values())):
        raise ValueError('Material evidence must be bool or None')
    return tuple((QualificationCheck(field, clause, value) for field, value in evidence.items()))

def review_filler_material(*, brazing=False, listed=None, section_ii_part_c_met=None, owner_approved=None, procedure_qualification_passed=None):
    """Review the listed or owner-approved unlisted material path."""
    _boolean_evidence(listed=listed, section_ii_part_c_met=section_ii_part_c_met, owner_approved=owner_approved, procedure_qualification_passed=procedure_qualification_passed)
    if type(brazing) is not bool or (listed is not None and type(listed) is not bool):
        raise ValueError('Invalid filler material applicability')
    clause = 'GR-3.3.4' if brazing else 'GR-3.3.1'
    if listed is None:
        return _checks(clause, {'listing_status_established': None})
    if listed:
        return _checks(clause, {'section_ii_part_c_met': section_ii_part_c_met})
    return _checks(clause, {'owner_approved': owner_approved, 'procedure_qualification_passed': procedure_qualification_passed})

@owned_record
@dataclass(frozen=True)
class BackingRingSulfurReview:
    sulfur_percent: Fraction | None
    maximum_sulfur_percent: Fraction = Fraction(_piping_reference_rc3('rc3:b3112.gr33_joining_materials:38:48'), _piping_reference_rc3('rc3:b3112.gr33_joining_materials:38:51'))

def review_backing_ring_sulfur(sulfur_percent=None):
    """Return the measured sulfur percentage and GR-3.3.2(a) limit."""
    if isinstance(sulfur_percent, Enum):
        raise ValueError('Sulfur percentage requires a native exact number')
    sulfur = None if sulfur_percent is None else _exact(sulfur_percent)
    if sulfur is not None and (not 0 <= sulfur <= 100):
        raise ValueError('Sulfur percentage must be between zero and 100')
    return BackingRingSulfurReview(sulfur)

def review_backing_ring(*, material, weldable=None, sulfur_percent=None, ferritic_austenitic_combination=None, qualified=None, engineering_design_approved=None, form=None):
    """See the public API and extraction documentation."""
    _boolean_evidence(weldable=weldable, ferritic_austenitic_combination=ferritic_austenitic_combination, qualified=qualified, engineering_design_approved=engineering_design_approved)
    if form is not None and (type(form) is not str or not form.strip()):
        raise ValueError('Backing form must be nonempty text or None')
    sulfur_review = review_backing_ring_sulfur(sulfur_percent) if sulfur_percent is not None else None
    if material is not None and (type(material) is not str or material not in {'ferrous', 'nonferrous', 'nonmetallic'}):
        raise ValueError('Unknown backing material')
    clause = 'GR-3.3.2'
    if material is None:
        return _checks(clause, {'material_established': None})
    if material == 'nonmetallic':
        return _checks(clause + '(c)', {'backing_material_permitted': False})
    checks = _checks(clause + '(d)', {'backing_form_permitted': None if form is None else form in {'solid', 'formed', 'machined'}})
    if material == 'ferrous':
        sulfur_review = review_backing_ring_sulfur() if sulfur_review is None else sulfur_review
        sulfur = sulfur_review.sulfur_percent
        checks += _checks(clause + '(a)', {'weldable': weldable, 'sulfur_within_limit': None if sulfur is None else sulfur <= sulfur_review.maximum_sulfur_percent})
    else:
        checks += _checks(clause + '(c)', {'engineering_design_approved': engineering_design_approved, 'procedure_qualified': qualified})
    if ferritic_austenitic_combination is True:
        checks += _checks(clause + '(b)', {'mixed_material_procedure_qualified': qualified})
    elif ferritic_austenitic_combination is None:
        checks += _checks(clause + '(b)', {'mixed_material_configuration_established': None})
    elif ferritic_austenitic_combination is not False:
        raise ValueError('Invalid mixed material applicability')
    return checks

def review_consumable_insert(*, same_nominal_composition=None, no_detrimental_alloying=None, procedure_qualified=None, root_pass=None, butt_welded_pipe=None, complete_penetration_required=None, process=None):
    """Review the composition, qualification and permitted use of an insert."""
    if process is not None and (type(process) is not str or not process.strip()):
        raise ValueError('Insert process must be nonempty text or None')
    return _checks('GR-3.3.3', {'same_nominal_composition': same_nominal_composition, 'no_detrimental_alloying': no_detrimental_alloying, 'procedure_qualified': procedure_qualified, 'root_pass': root_pass, 'butt_welded_pipe': butt_welded_pipe, 'complete_penetration_required': complete_penetration_required, 'process_permitted': None if process is None else process in {'GTAW', 'PAW'}})
