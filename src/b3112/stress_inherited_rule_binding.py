"""Native rule proofs for stress-adopted exposure and PWHT results."""
from collections.abc import Mapping
import json
from .codec import native_codec
from .stress_rule_binding import _RuleSource
from .stress_inherited_rule_source_data import INHERITED_RULE_SOURCE_JSON


class _InheritedRuleSource(_RuleSource):
    def __init__(self):self.data=json.loads(INHERITED_RULE_SOURCE_JSON)

    def clause(self,clause_id):return self.data['clauses'][clause_id]


def validate_inherited_rule_proof(recorded,findings,*,clause,wrapper,handler,inputs):
    if not isinstance(recorded,Mapping) or 'rule_evidence' not in recorded:
        raise ValueError('Adopted GR review lacks its native rule proof: '+clause)
    from .snapshot import Snapshot
    source=_InheritedRuleSource()
    expected=Snapshot._linked_rule_evidence(source,wrapper,handler,
        {'findings':findings,'source_lines':{clause:source.data['clauses'][clause]['lines']}},inputs)
    codec=native_codec()
    if codec.dumps(recorded['rule_evidence'])!=codec.dumps(expected):
        raise ValueError('Adopted GR proof differs from native source/findings/links: '+clause)
