"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from dataclasses import dataclass, field
from collections.abc import Mapping
from .provenance import SourceSnapshot, provenance_sha256
from decimal import Decimal
STATUSES = frozenset(('met', 'not_met', 'needs_evidence', 'not_applicable', 'error'))

def _identifier(value, name):
    if type(value) is not str or not value.strip():
        raise ValueError(f'{name} must be a nonempty string')
    return value

def boolean_status(value):
    if value is not None and type(value) is not bool:
        raise ValueError('A finding requires bool or None, not truthiness conversion')
    return 'needs_evidence' if value is None else 'met' if value else 'not_met'

def owned_area_tuple(value, size, name):
    """Own a complete display-area tuple; None remains explicitly unavailable."""
    if value is None:
        return None
    if not isinstance(value, (tuple, list)) or len(value) != size:
        raise ValueError(f'{name} requires exactly {size} areas or None')
    if any((not isinstance(item, Decimal) or not item.is_finite() for item in value)):
        raise ValueError(f'{name} requires finite Decimal areas')
    return tuple(value)

@dataclass(frozen=True)
class CheckResult:
    target_id: str
    check_id: str
    status: str
    detail: str = ''
    evidence: Mapping = field(default_factory=dict)

    def __post_init__(self):
        _identifier(self.target_id, 'target_id')
        _identifier(self.check_id, 'check_id')
        if type(self.status) is not str or self.status not in STATUSES:
            raise ValueError('Unknown check status')
        if type(self.detail) is not str:
            raise ValueError('Check detail must be text')
        if self.status in ('not_applicable', 'needs_evidence', 'error') and (not self.detail.strip()):
            raise ValueError('Missing, inapplicable and error findings require a reason')
        object.__setattr__(self, 'evidence', SourceSnapshot(self.evidence))

@dataclass(frozen=True)
class Evaluation:
    scope: str
    target_ids: tuple[str, ...]
    checks: tuple[CheckResult, ...]
    not_applicable_reason: str | None = None

    def __post_init__(self):
        _identifier(self.scope, 'scope')
        if isinstance(self.target_ids, str):
            raise ValueError('target_ids must be an inventory, not text')
        targets = tuple(self.target_ids)
        checks = tuple(self.checks)
        for target in targets:
            _identifier(target, 'target_id')
        if len(set(targets)) != len(targets):
            raise ValueError('Duplicate target ID')
        seen = set()
        for check in checks:
            if not isinstance(check, CheckResult):
                raise ValueError('checks must contain CheckResult DTOs')
            if check.target_id not in targets:
                raise ValueError('Check target is outside the declared scope')
            key = (check.target_id, check.check_id)
            if key in seen:
                raise ValueError(_piping_reference_rc3('rc3:b3112.evaluation:72:44'))
            seen.add(key)
        if self.not_applicable_reason is not None:
            _identifier(self.not_applicable_reason, 'not_applicable_reason')
            if targets or checks:
                raise ValueError('Scope nonapplicability requires an empty scope inventory')
        object.__setattr__(self, 'target_ids', targets)
        object.__setattr__(self, 'checks', checks)

    @property
    def missing_target_ids(self):
        assessed = {check.target_id for check in self.checks}
        return tuple((target for target in self.target_ids if target not in assessed))

    @property
    def unresolved_checks(self):
        return tuple((check for check in self.checks if check.status in ('needs_evidence', 'error')))

    @property
    def status(self):
        statuses = {check.status for check in self.checks}
        if 'error' in statuses:
            return 'error'
        if 'not_met' in statuses:
            return 'not_met'
        if self.not_applicable_reason is not None:
            return 'not_applicable'
        if not self.target_ids or self.missing_target_ids or 'needs_evidence' in statuses:
            return 'needs_evidence'
        return 'met' if 'met' in statuses else 'not_applicable'

    @property
    def provenance_sha256(self):
        return provenance_sha256(self)

    def as_dict(self):
        """See the public API and extraction documentation."""
        return dict(scope=self.scope, target_ids=self.target_ids, checks=self.checks, status=self.status, missing_target_ids=self.missing_target_ids, not_applicable_reason=self.not_applicable_reason, engineering_approval='not_evaluated')
