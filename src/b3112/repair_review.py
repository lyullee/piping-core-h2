"""Combine repair method checks with post-repair evidence for GR-5.6."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from dataclasses import dataclass
from .repair_evidence import EvidenceCheck, RepairEvidence, RepairKind, review_repair_evidence
from .repair_method import Method, MethodReview

@owned_record
@dataclass(frozen=True)
class SleeveConfiguration:
    """Record the feature and the sleeve construction used to address it."""
    plain_dent_with_corrosion: bool | None = None
    dent_with_scc: bool | None = None
    dent_affecting_ductile_weld: bool | None = None
    external_mechanical_damage: bool | None = None
    dent_affecting_brittle_weld: bool | None = None
    full_encirclement: bool | None = None
    ends_welded_to_pipe: bool | None = None
    open_ends: bool | None = None
    steel: bool | None = None

def review_sleeve(configuration: SleeveConfiguration) -> tuple[EvidenceCheck, ...]:
    """Check the configurations explicitly listed in GR-5.6.1(c)(1)–(2)."""
    if not isinstance(configuration, SleeveConfiguration):
        raise ValueError('configuration must be SleeveConfiguration')
    fields = vars(configuration)
    if any((value is not None and type(value) is not bool for value in fields.values())):
        raise ValueError('Sleeve configuration values must be bool or None')
    if configuration.ends_welded_to_pipe and configuration.open_ends:
        raise ValueError(_piping_reference_rc3('rc3:b3112.repair_review:34:25'))

    def check(field, clause, value):
        return EvidenceCheck(field, clause, 76, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value])
    strict = (configuration.external_mechanical_damage, configuration.dent_affecting_brittle_weld)
    other = (configuration.plain_dent_with_corrosion, configuration.dent_with_scc, configuration.dent_affecting_ductile_weld)
    if True in strict:
        clause = 'GR-5.6.1(c)(2)'
        return tuple((check(field, clause, fields[field]) for field in ('full_encirclement', 'ends_welded_to_pipe', 'steel')))
    if None in strict or (True not in other and None in other):
        return (check('feature_classification', 'GR-5.6.1(c)(1)–(2)', None),)
    if True not in other:
        return (check('listed_sleeve_application', 'GR-5.6.1(c)(1)–(2)', False),)
    clause = 'GR-5.6.1(c)(1)'
    ends = (configuration.open_ends, configuration.ends_welded_to_pipe)
    return (check('full_encirclement', clause, configuration.full_encirclement), check('listed_end_configuration', clause, True if True in ends else None if None in ends else False))

def review_repair(*, method: MethodReview | None=None, sleeve: SleeveConfiguration | None=None, evidence: RepairEvidence | None=None) -> tuple[EvidenceCheck, ...]:
    """Return clause-level checks for one route and its examination evidence."""
    if method is not None and (not isinstance(method, MethodReview)):
        raise ValueError('method must be MethodReview')
    if sleeve is not None and (not isinstance(sleeve, SleeveConfiguration)):
        raise ValueError('sleeve must be SleeveConfiguration')
    if evidence is not None and (not isinstance(evidence, RepairEvidence)):
        raise ValueError('evidence must be RepairEvidence')
    if method is not None and sleeve is not None:
        raise ValueError(_piping_reference_rc3('rc3:b3112.repair_review:68:25'))
    if method is not None and method.temporary_measure:
        if evidence is not None:
            raise ValueError('Provide repair evidence with a permanent repair route')
        return method.checks
    if sleeve is not None:
        kind = RepairKind.SLEEVE
        checks = review_sleeve(sleeve)
    elif method is not None:
        kind = RepairKind.REPLACEMENT if method.method is Method.CYLINDER_REPLACEMENT else RepairKind.OTHER
        checks = method.checks
    elif evidence is not None and evidence.kind is RepairKind.COMPOSITE_WRAP:
        kind = RepairKind.COMPOSITE_WRAP
        checks = ()
    else:
        raise ValueError('A supported repair route is required')
    if evidence is None:
        evidence = RepairEvidence(kind)
    elif evidence.kind is not kind:
        raise ValueError('Evidence kind does not match the selected route')
    return checks + review_repair_evidence(evidence)
