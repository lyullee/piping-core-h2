"""Evaluate the depth comparisons printed in Case 186 Fig. 5."""
from fractions import Fraction

from .pl231_reinforcement import _dimension
from .case186_validation import assessed


@assessed('aligned')
def review_aligned_flaw_depth(rule, *, measured_depths, allowable_depths,validation_basis=None):
    """Evaluate one selected figure note using depths in a common length unit."""
    if rule["operator"] != "<=" or rule["divisor"] != len(rule["allowable_terms"]) or rule["divisor"] < 1:
        raise ValueError("Unexpected Case 186 comparison rule")

    def collect(terms, values):
        unknown = values.keys() - set(terms)
        if unknown:
            raise ValueError(f"Depth terms outside Figure 5 note {rule['note']}: {sorted(unknown)}")
        present = {}
        for term in terms:
            value = values.get(term)
            if value is not None:
                present[term] = _dimension(value, term, allow_zero=True)
        return present, tuple(term for term in terms if term not in present)

    measured, missing_measured = collect(rule["depth_terms"], measured_depths)
    allowable, missing_allowable = collect(rule["allowable_terms"], allowable_depths)
    total = None if missing_measured else sum(measured.values(), Fraction())
    limit = None if missing_allowable else sum(allowable.values(), Fraction()) / rule["divisor"]
    margin = None if total is None or limit is None else limit - total
    status = "needs_evidence" if margin is None else "met" if margin >= 0 else "not_met"
    return {"status": status, "measured_total": total, "allowable_limit": limit,
            "measured_depths": measured, "allowable_depths": allowable,
            "margin": margin, "missing_measured_terms": missing_measured,
            "missing_allowable_terms": missing_allowable, "rule": rule}
