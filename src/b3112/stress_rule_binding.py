"""Replay the native root stress proof against the fixed software source."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
import json
from .codec import native_codec
from .stress_rule_source_data import ROOT_RULE_SOURCE_JSON

class _RuleSource:

    def __init__(self):
        self.data = json.loads(ROOT_RULE_SOURCE_JSON)

    def requirements(self, *, clause_id=None, candidate_id=None):
        return [row for row in self.data['requirements'] if (clause_id is None or row['clause_id'] == clause_id) and (candidate_id is None or row['id'] == candidate_id)]

    def _records(self, dataset, **filters):
        if dataset != 'requirement_rule_links':
            raise ValueError('Unexpected root stress proof dataset')
        return iter((row for row in self.data['links'] if all((row.get(k) == v for k, v in filters.items()))))

def validate_root_rule_source(payload, limits, quality_basis):
    source = _RuleSource()
    codec = native_codec()
    lines = source.data['clause']['lines']
    if codec.dumps(payload['source_lines']) != codec.dumps(lines):
        raise ValueError(_piping_reference_rc3('rc3:b3112.stress_rule_binding:23:25'))
    if limits is None:
        return
    from .snapshot import Snapshot
    proof = Snapshot._linked_rule_evidence(source, 'calculate_ip_allowable_stress_limits', 'calculate_allowable_stress_limits', dict(review=limits, findings=limits.findings, source_lines={'IP-2.2.6': lines}), dict(uses_casting=quality_basis in ('casting', 'castings_joined_by_longitudinal_welds'), uses_longitudinal_weld=quality_basis in ('longitudinal_weld', 'castings_joined_by_longitudinal_welds')), include_review_values=True)
    if codec.dumps(payload.get('rule_evidence')) != codec.dumps(proof):
        raise ValueError('Stored allowable limits proof differs from complete native requirement/source links')
