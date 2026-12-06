"""IP-8 component dimension, rating and reference-document review."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from dataclasses import dataclass, fields
from typing import Protocol
from collections.abc import Mapping
from enum import Enum
from .ip34_design_evidence import Finding
from .provenance import SourceSnapshot, ProvenanceIdentity

class ComponentCatalog(Protocol):

    def component_standards(self, designation: str) -> list[dict]:
        ...

@owned_record
@dataclass(frozen=True)
class ComponentEvidence:
    designation: str
    within_listed_standard_scope: bool | None = None
    appendix_ix_dimensional_spec_applies: bool | None = None
    applicable_dimensions_met: bool | None = None
    comparable_dimensions_used_insofar_practicable: bool | None = None
    equivalent_strength_performance_or_ip3_exception: bool | None = None
    connection_threads_present: bool | None = None
    threads_covered_by_governing_standard: bool | None = None
    applicable_thread_dimensions_met: bool | None = None
    rating_meets_ip3: bool | None = None
    thermowell: bool | None = None
    ptc193tw_guidance_included: bool | None = None
    indirect_unlisted_reference_used: bool | None = None
    reference_used_only_in_listed_context: bool | None = None
    manufactured_in_accordance_with_listed_document: bool | None = None
    specific_requirements_stated_in_code_or_listed_document: bool | None = None
    specific_requirements_met: bool | None = None
    general_manufacturing_requirements_met: bool | None = None

@owned_record
@dataclass(frozen=True)
class ComponentReview(ProvenanceIdentity):
    catalog_rows: tuple[dict, ...]
    listed_component: bool | None
    findings: tuple[Finding, ...]

    def __post_init__(self):
        object.__setattr__(self, 'catalog_rows', tuple((SourceSnapshot(row) for row in self.catalog_rows)))
        object.__setattr__(self, 'findings', tuple(self.findings))

def review_component(evidence: ComponentEvidence, catalog: ComponentCatalog) -> ComponentReview:
    """Use a source catalog and component-specific conformity evidence."""
    if type(evidence) is not ComponentEvidence:
        raise ValueError('Expected native ComponentEvidence')
    if not isinstance(evidence.designation, str) or isinstance(evidence.designation, Enum) or (not evidence.designation.strip()):
        raise ValueError('Provide the governing designation')
    for field in fields(evidence):
        value = getattr(evidence, field.name)
        if field.name != 'designation' and value is not None and (type(value) is not bool):
            raise ValueError(f'{field.name} must be bool or None')
    lookup = getattr(catalog, 'component_standards', None)
    if not callable(lookup):
        raise ValueError('ComponentCatalog requires a component_standards reader')
    rows = _catalog_rows(lookup(evidence.designation), evidence.designation)
    listed = evidence.within_listed_standard_scope if rows else False
    findings = []

    def add(name, clause, value):
        findings.append(Finding(name, clause, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], 122))
    if listed is True or evidence.appendix_ix_dimensional_spec_applies is True:
        add('applicable_dimensions_met', 'IP-8.1.1', evidence.applicable_dimensions_met)
    elif listed is False and evidence.appendix_ix_dimensional_spec_applies is False:
        add('comparable_dimensions_used_insofar_practicable', 'IP-8.1.2', evidence.comparable_dimensions_used_insofar_practicable)
        add('equivalent_strength_performance_or_ip3_exception', 'IP-8.1.2', evidence.equivalent_strength_performance_or_ip3_exception)
    else:
        add('dimensional_standard_applicability', 'IP-8.1', None)
    if evidence.connection_threads_present is None:
        add('connection_threads_present', 'IP-8.1.3', None)
    elif evidence.connection_threads_present:
        covered = evidence.threads_covered_by_governing_standard
        if covered is None:
            add('threads_covered_by_governing_standard', 'IP-8.1.3', None)
        elif not covered:
            add('applicable_thread_dimensions_met', 'IP-8.1.3', evidence.applicable_thread_dimensions_met)
    if listed is None:
        add('listed_component_scope', 'IP-8.2', None)
    else:
        add('rating_meets_ip3', 'IP-8.2.1' if listed else 'IP-8.2.2', evidence.rating_meets_ip3)
    if listed is not True:
        if evidence.thermowell is True:
            add('ptc193tw_guidance_included', 'IP-8.2.2', evidence.ptc193tw_guidance_included)
        elif evidence.thermowell is None:
            add('thermowell', 'IP-8.2.2', None)
    if evidence.indirect_unlisted_reference_used is True:
        add('reference_used_only_in_listed_context', 'IP-8.3', evidence.reference_used_only_in_listed_context)
    elif evidence.indirect_unlisted_reference_used is None:
        add('indirect_unlisted_reference_used', 'IP-8.3', None)
    if listed is True:
        manufactured = evidence.manufactured_in_accordance_with_listed_document
        if manufactured is None:
            add('manufactured_in_accordance_with_listed_document', 'IP-8.3', None)
        elif manufactured:
            specific = evidence.specific_requirements_stated_in_code_or_listed_document
            if specific is None:
                add('specific_requirements_stated_in_code_or_listed_document', 'IP-8.3', None)
            elif specific:
                add('specific_requirements_met', 'IP-8.3', evidence.specific_requirements_met)
            else:
                findings.append(Finding('general_manufacturing_requirements', 'IP-8.3', 'not_applicable', 122))
        else:
            add('general_manufacturing_requirements', 'IP-8.3', evidence.general_manufacturing_requirements_met)
    elif listed is False:
        add('general_manufacturing_requirements', 'IP-8.3', evidence.general_manufacturing_requirements_met)
    else:
        add('listed_component_scope', 'IP-8.3', None)
    return ComponentReview(rows, listed, tuple(findings))

def _catalog_rows(values, designation):
    """See the public API and extraction documentation."""
    if isinstance(values, (str, bytes, Mapping)):
        raise ValueError('Component query must return row records')
    try:
        values = tuple(values)
    except TypeError as exc:
        raise ValueError('Component query must return an iterable of rows, not an unavailable result') from exc
    wanted = ' '.join(designation.upper().split())
    rows = []
    for row in values:
        if not isinstance(row, Mapping):
            raise ValueError('Component catalog row must be a mapping')
        name = row.get('designation')
        if not isinstance(name, str) or isinstance(name, Enum) or (not name.strip()) or (' '.join(name.upper().split()) != wanted):
            raise ValueError('Component catalog row does not match the requested designation')
        if 'table_label' in row and (type(row['table_label']) is not str or row['table_label'] != 'IP-8.1.1-1'):
            raise ValueError('Component catalog row belongs to another source table')
        if 'pdf_page' in row and (type(row['pdf_page']) is not int or row['pdf_page'] < _piping_reference_rc3('rc3:b3112.ip8_component_review:142:86')):
            raise ValueError('Component catalog page requires a positive native integer')
        if 'note_numbers' in row and (not isinstance(row['note_numbers'], (list, tuple)) or any((type(n) is not int or n < 1 for n in row['note_numbers']))):
            raise ValueError('Component catalog notes require positive native integers')
        rows.append(SourceSnapshot(row))
    return tuple(rows)

def validate_stored_case(case, *, catalog=None, expected_release=None):
    """Replay declarations; optionally reconcile against an identified source Snapshot."""
    if case.get('wrapper') != 'review_ip_component':
        return
    if catalog is None and expected_release is not None:
        raise ValueError('An expected release requires a source Snapshot for catalog reconciliation')
    from types import SimpleNamespace
    from .codec import native_codec
    inputs, args, payload = (case.get('inputs'), case.get('args', ()), case.get('result'))
    if not isinstance(inputs, Mapping) or not isinstance(args, (tuple, list)) or len(args) > 1 or (args and 'evidence' in inputs) or set(inputs) - {'evidence'} or (not isinstance(payload, Mapping)) or case.get('provider_bindings') or (case.get('clause_id') not in {'IP-8.1', 'IP-8.1.1', 'IP-8.1.2', 'IP-8.1.3', 'IP-8.2', 'IP-8.2.1', 'IP-8.2.2', 'IP-8.3'}):
        raise ValueError('Stored IP8 case has invalid source/input/result shape')
    actual = payload.get('review')
    if type(actual) is not ComponentReview or type(actual.catalog_rows) is not tuple or type(actual.findings) is not tuple or (actual.listed_component is not None and type(actual.listed_component) is not bool):
        raise ValueError('Stored component review requires native roles')
    evidence = args[0] if args else inputs.get('evidence')
    if catalog is not None:
        from .snapshot import Snapshot
        from .api import release_identity
        from .report_store import validate_release
        if type(catalog) is not Snapshot or expected_release is None:
            raise ValueError('Catalog reconciliation requires a verified Snapshot and independent expected release')
        catalog.validate_integrity()
        identity = validate_release(expected_release)
        identity.setdefault('staging_sha256', None)
        if release_identity(catalog) != identity:
            raise ValueError('Catalog reconciliation source differs from the expected release')
    source = catalog if catalog is not None else SimpleNamespace(component_standards=lambda designation: actual.catalog_rows)
    expected = review_component(evidence, source)
    codec = native_codec()
    if codec.dumps(actual) != codec.dumps(expected) or codec.dumps(payload.get('findings')) != codec.dumps(expected.findings):
        raise ValueError('Stored component status/rows/findings contradict captured query and declared inputs')
    needed = {f.clause.split('(')[0] for f in expected.findings}
    sources = payload.get('source_lines')
    if not isinstance(sources, Mapping) or any((not sources.get(k) for k in needed)) or (not isinstance(payload.get('rule_evidence'), (tuple, list))):
        raise ValueError('Stored component case lacks applicable source evidence')
