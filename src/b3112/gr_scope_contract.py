"""Required 2014 GR scope/design links and owned positioned failure evidence."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .enum_contracts import coerce_enum
from collections.abc import Mapping
from copy import deepcopy
import re
from .source_binding import SourceBinding
from .provenance import provenance_sha256
from .gr_scope_project import ScopeOperation, make_assessment, normalized_inputs, validate_context
PROFILES = _piping_reference('b3112.gr_scope_contract:12:9')

def source_identity(source):
    return dict(edition=source.edition, document_sha256=source.sha256, catalog_sha256=source.verified_catalog_sha256, staging_sha256=source.verified_staging_sha256)

class ScopeSources:

    def __init__(self, source, wrapper, result):
        self.source = source
        self.wrapper = wrapper
        self.result = result
        self.binding = SourceBinding(source, wrapper)
        self.binding.refs.extend(result.get('source_refs', ()))
        self.sync()
        if source.edition != 'B31.12-2014':
            self.fail('SCOPE_EDITION_UNSUPPORTED', 'Expected the B31.12-2014 scope profile', 'scope_sources', source.edition)

    def sync(self):
        self.result['source_refs'] = tuple(self.binding.refs)
        self.binding.calculated(self.result)

    def fail(self, code, detail, dataset, scope):
        self.binding.fail(code, detail, stage='source_validation', dataset=dataset, scope=scope)

    def clause(self, clause):
        row = self.binding.read(lambda: self.source.clause(clause), stage='source_lookup', dataset='clause_spans', scope=clause)
        if not isinstance(row, Mapping) or row.get('clause_id') != clause:
            self.fail('SCOPE_CLAUSE_IDENTITY', 'Required clause identity differs', 'clause_spans', clause)
        lines = self.binding.lines(row.get('lines'), dataset='clause_spans', scope=clause, required_labels=(clause,))
        expected = 17 if clause == 'GR-1.1' else 124 if clause == 'IP-9.4' else 18
        if any((line['pdf_page'] != expected or line['clause_label'] != clause for line in lines)):
            self.fail('SCOPE_CLAUSE_POSITION', 'Clause source page or label differs', 'clause_spans', clause)
        self.sync()
        return lines

    def candidates(self, clause, expected, lines):
        rows = self.binding.requirements(lambda: self.source.requirements(clause_id=clause), dataset='requirements', scope=clause, required_scopes=(clause,))
        if {row['id'] for row in rows} != set(expected):
            self.fail('SCOPE_CANDIDATE_INVENTORY', 'Candidate inventory differs from the source profile', 'requirements', clause)
        allowed = {(line['pdf_page'], ordinal) for line in lines for ordinal in line['word_ordinals']}
        refs = {}
        for row in rows:
            positions = row.get('sources')
            text = row.get('raw_text')
            if row.get('clause_id') != clause or not isinstance(text, str) or (not text.strip()) or (not isinstance(positions, (tuple, list))) or (not positions):
                self.fail('SCOPE_CANDIDATE_SOURCE', 'Candidate requires its scoped positioned source', 'requirements', clause)
            selected = []
            seen = set()
            for position in positions:
                if not isinstance(position, Mapping):
                    self.fail('SCOPE_CANDIDATE_SOURCE', 'Candidate position is invalid', 'requirements', clause)
                words = position.get('word_ordinals')
                page = position.get('pdf_page')
                if not isinstance(words, (tuple, list)) or not words or any((type(word) is not int or (page, word) not in allowed or (page, word) in seen for word in words)):
                    self.fail('SCOPE_CANDIDATE_WORDS', _piping_reference_rc3('rc3:b3112.gr_scope_contract:55:54'), 'requirements', clause)
                if len(set(words)) != len(words):
                    self.fail('SCOPE_CANDIDATE_WORDS', 'Candidate word is repeated', 'requirements', clause)
                seen.update(((page, word) for word in words))
                selected.append({**position, 'clause_label': clause, 'search_text': text})
            self.binding.lines(selected, dataset='requirements', scope=row['id'], required_labels=(clause,))
            refs[row['id']] = self.binding.refs[-1]
            self.sync()
        return ({row['id']: row for row in rows}, refs)

    def links(self, clause, wrapper, handler, expected, *, group='findings'):
        rows = self.binding.read(lambda: list(self.source._records('requirement_rule_links', clause_id=clause)), stage='requirement_binding', dataset='requirement_rule_links', scope=clause)
        if any((not isinstance(row, Mapping) for row in rows)):
            self.fail('INVALID_SCOPE_LINK', 'Requirement link must be a mapping', 'requirement_rule_links', clause)
        selected = [row for row in rows if row.get('entry_point') == handler and row.get('wrapper', wrapper) == wrapper]
        if len(selected) != len(expected) or {row.get('id') for row in selected if isinstance(row.get('id'), str)} != set(expected):
            self.binding.fail('SCOPE_LINK_INVENTORY', 'Required candidate links are missing, duplicated or mistargeted', stage='requirement_binding', dataset='requirement_rule_links', scope=clause)
        for row in selected:
            fields = row.get('result_fields')
            if row.get('clause_id') != clause or row.get('result_group') != group or (not isinstance(fields, (tuple, list))) or (tuple(fields) != expected[row['id']]) or row.get('wrapper_inputs', {}) or (row.get('kind') is not None) or (row.get('check_clause') is not None):
                self.binding.fail('INVALID_SCOPE_LINK', 'Required link target/field/filter schema differs', stage='requirement_binding', dataset='requirement_rule_links', scope=clause)
        return selected

    def bind_gr(self, clause, inputs, context):
        wrapper, handler, expected = PROFILES[clause]
        lines = self.clause(clause)
        self.result['source_lines'] = lines
        self.sync()
        if clause == 'GR-1.4':
            current = clause
            groups = {}
            markers = []
            for line in lines:
                match = re.match('^\\(([a-d])\\) ', line['search_text'])
                if match:
                    current = f'{clause}({match[1]})'
                    markers.append(match[1])
                if type(line.get('is_heading')) is not bool:
                    self.fail('SCOPE_HEADING_SCHEMA', 'Clause heading marker must be boolean', 'clause_spans', clause)
                if not line['is_heading']:
                    groups.setdefault(current, []).append(line)
            if markers != list('abcd') or any((not groups.get(key) for key in (clause, *(f'{clause}({letter})' for letter in 'abcd')))):
                self.fail('SCOPE_EXCLUSION_SOURCE_INVENTORY', 'All four positioned exclusion clauses are required', 'clause_spans', clause)
            self.result['scope_source_lines'] = groups
            self.sync()
        candidates, refs = self.candidates(clause, expected, lines)
        links = self.links(clause, wrapper, handler, expected)
        findings = self.result.get('findings', getattr(self.result.get('review'), 'findings', ()))
        proof = self.binding.rule_evidence(lambda: self.source._linked_rule_evidence(wrapper, handler, {'findings': findings, 'source_lines': {clause: lines}}, inputs), scope=clause)
        if len(proof) != len(expected) or {row.get('requirement', {}).get('id') for row in proof} != set(expected):
            self.binding.fail('SCOPE_PROOF_INVENTORY', 'Computed proof does not cover the required candidate inventory', stage='requirement_binding', dataset='requirement_rule_links', scope=clause)
        for row in proof:
            identifier = row['requirement']['id']
            if provenance_sha256(row['requirement']) != provenance_sha256(candidates[identifier]) or tuple((finding.field for finding in row.get('findings', ()))) != expected[identifier]:
                self.binding.fail('SCOPE_PROOF_MISMATCH', 'Bound candidate/finding differs from acquired evidence', stage='requirement_binding', dataset='requirement_rule_links', scope=clause)
        self.result['rule_evidence'] = proof
        self.result['requirement_bindings'] = {row['id']: dict(published_link=deepcopy(dict(row)), link_sha256=provenance_sha256(row), candidate_sha256=provenance_sha256(candidates[row['id']]), original_candidate_status=candidates[row['id']].get('status'), source_ref=refs[row['id']]) for row in links}
        self.result['requirement_binding_status'] = 'candidate_links_only'
        self.sync()
        self.result['scope_assessment'] = make_assessment(wrapper, context, normalized_inputs(wrapper, inputs), self.result)
        self.sync()
        return self.result

    def bind_ip_referral(self, scope, context):
        clause = 'IP-9.4'
        lines = self.clause(clause)
        identifier = '32ad32613004bd1c805a1092'
        self.result['source_lines'] = {'IP-9.4': lines, 'GR-1.4': self.result['source_lines']}
        self.sync()
        expected = {identifier: ('printed_references', 'targets')}
        candidates, refs = self.candidates(clause, expected, lines)
        links = self.links(clause, 'ip_construction_references', 'construction_references', expected, group='referral')
        from .ip9_construction_scope import construction_references
        targets = construction_references(clause)
        if targets != ('GR-1.4',) or 'GR-1.4' not in ' '.join((row['search_text'] for row in lines)):
            self.fail('SCOPE_REFERRAL_TARGET', 'IP referral source/target differs', 'clause_spans', clause)
        self.result['referral_rule_evidence'] = [dict(requirement=candidates[identifier], published_link=links[_piping_reference_rc3('rc3:b3112.gr_scope_contract:118:108')], targets=targets, source_ref=refs[identifier], target_compliance='not_evaluated')]
        self.result['requirement_bindings'][identifier] = dict(published_link=deepcopy(dict(links[0])), link_sha256=provenance_sha256(links[0]), candidate_sha256=provenance_sha256(candidates[identifier]), original_candidate_status=candidates[identifier].get('status'), source_ref=refs[identifier])
        self.sync()
        self.result['scope_assessment'] = make_assessment(ScopeOperation.IP_PACKAGE, context, normalized_inputs(ScopeOperation.IP_PACKAGE, {'scope': scope}), self.result)
        self.sync()
        return self.result

def validate_stored_case(case, source_release, project_id):
    result = case.get('result')
    from .gr_scope_project import ScopeAssessment
    if case.get('wrapper') in ('review_gr_scope', 'review_packaged_equipment', 'review_ip_construction_packaged_equipment') and (not isinstance(result, Mapping) or not isinstance(result.get('scope_assessment'), ScopeAssessment)):
        raise ValueError('Stored general scope requires its native scope assessment')
    if not isinstance(result, Mapping) or not isinstance(result.get('scope_assessment'), ScopeAssessment):
        return
    operation = coerce_enum(ScopeOperation, case['wrapper'], field='value')
    context = case['inputs'].get('scope_context')
    validate_context(context, source_release=source_release, project_id=project_id)
    inputs = normalized_inputs(operation, case['inputs'], args=case['args'])
    if operation is ScopeOperation.GENERAL:
        from .gr11_scope import validate_general_scope_stored_result
        validate_general_scope_stored_result(case, inputs)
    if operation in (ScopeOperation.PACKAGE, ScopeOperation.IP_PACKAGE):
        from .gr14_packaged_equipment import validate_packaged_equipment_stored_result
        validate_packaged_equipment_stored_result(case, inputs)
    rebuilt = make_assessment(operation, context, inputs, result)
    if rebuilt.provenance_sha256 != result['scope_assessment'].provenance_sha256:
        raise ValueError('Stored scope assessment differs from inputs, findings or source')
    for reference in result['source_refs']:
        if dict(reference.release) != dict(source_release):
            raise ValueError('Stored scope source release differs')
    clause = {ScopeOperation.GENERAL: 'GR-1.1', ScopeOperation.DESIGN: 'GR-1.3', ScopeOperation.PACKAGE: 'GR-1.4', ScopeOperation.IP_PACKAGE: 'GR-1.4'}[operation]
    wrapper, handler, profile = PROFILES[clause]
    expected = dict(profile)
    if operation is ScopeOperation.IP_PACKAGE:
        expected['32ad32613004bd1c805a1092'] = ('printed_references', 'targets')
    bindings = result.get('requirement_bindings')
    if not isinstance(bindings, Mapping) or set(bindings) != set(expected):
        raise ValueError('Stored scope required link inventory differs')
    proofs = result.get('rule_evidence')
    if not isinstance(proofs, (list, tuple)) or len(proofs) != len(profile) or any((not isinstance(row, Mapping) or not isinstance(row.get('requirement'), Mapping) for row in proofs)):
        raise ValueError('Stored scope proof inventory differs')
    byid = {row['requirement']['id']: row for row in proofs}
    if set(byid) != set(profile):
        raise ValueError('Stored scope proof candidate inventory differs')
    if operation is ScopeOperation.IP_PACKAGE:
        referrals = result.get('referral_rule_evidence')
        if not isinstance(referrals, (list, tuple)) or len(referrals) != 1 or referrals[0].get('requirement', {}).get('id') != '32ad32613004bd1c805a1092' or (tuple(referrals[0].get('targets', ())) != ('GR-1.4',)) or (referrals[0].get('target_compliance') != 'not_evaluated'):
            raise ValueError('Stored scope referral differs')
        byid['32ad32613004bd1c805a1092'] = referrals[0]
    findings = {row.field: row for row in result.get('findings', getattr(result.get('review'), 'findings', ()))}
    for identifier, fields in expected.items():
        binding = bindings[identifier]
        link = binding['published_link']
        candidate = byid[identifier]['requirement']
        is_referral = identifier not in profile
        if binding['link_sha256'] != provenance_sha256(link) or binding['candidate_sha256'] != provenance_sha256(candidate) or binding['original_candidate_status'] != candidate.get('status') or (link.get('id') != identifier) or (tuple(link.get('result_fields', ())) != fields) or (link.get('result_group') != ('referral' if is_referral else 'findings')) or (link.get('entry_point') != ('construction_references' if is_referral else handler)) or (link.get('clause_id') != ('IP-9.4' if is_referral else clause)) or (link.get('wrapper', 'ip_construction_references' if is_referral else wrapper) != ('ip_construction_references' if is_referral else wrapper)) or link.get('wrapper_inputs', {}) or (link.get('kind') is not None) or (link.get('check_clause') is not None) or (provenance_sha256(binding['source_ref']) not in {provenance_sha256(ref) for ref in result['source_refs']}):
            raise ValueError('Stored scope requirement/source binding differs')
        if not is_referral and provenance_sha256(tuple(byid[identifier].get('findings', ()))) != provenance_sha256(tuple((findings[field] for field in fields))):
            raise ValueError('Stored scope proof findings differ')
