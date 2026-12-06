"""GR-2.1.2 general piping cautions; significant nonambient is a design declaration."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from collections.abc import Mapping

def review_temperature_cautions(*, service_part, significant_nonambient_temperature=None, piping_temperature_cautions_reviewed=None):
    """Check the conditional pipeline referral; IP temperature duties stay separate."""
    if type(service_part) is not str or service_part not in ('IP', 'PL'):
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr21_temperature_basis:9:25'))
    for value in (significant_nonambient_temperature, piping_temperature_cautions_reviewed):
        if value is not None and type(value) is not bool:
            raise ValueError('Temperature scope and caution review require native bool or None')
    applies = False if service_part == 'IP' else significant_nonambient_temperature
    status = 'not_applicable' if applies is False else 'needs_evidence' if applies is None or piping_temperature_cautions_reviewed is None else 'met' if piping_temperature_cautions_reviewed else 'not_met'
    return dict(schema='b3112.material-temperature-cautions/1', clause_id='GR-2.1.2', pdf_page=29, service_part=service_part, significant_nonambient_temperature=significant_nonambient_temperature, applies=applies, piping_temperature_cautions_reviewed=piping_temperature_cautions_reviewed, status=status, scope_authority='designer_declaration_not_authenticated', record_authority='not_authenticated', engineering_approval='not_evaluated')

def evaluate_temperature_basis(evidence):
    if not isinstance(evidence, Mapping):
        raise ValueError('temperature_basis requires an explicit mapping')
    return review_temperature_cautions(**dict(evidence))
