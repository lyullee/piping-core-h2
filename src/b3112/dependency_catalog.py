"""Original T30 external dependency domains, separate from18 Protocol roles.

This indexes known domains; absence of an ID never proves an input is internal.
No citation or caller assertion is an implemented/qualified external engine.
"""

from b3112._reference_data import reference_literal as _piping_reference
from types import MappingProxyType

DEPENDENCIES = MappingProxyType(_piping_reference('b3112.dependency_catalog:8:32'))




RELATED_WRAPPERS = MappingProxyType(_piping_reference('b3112.dependency_catalog:215:36'))


def dependency_ids(wrapper):
    possible = {k for k, row in DEPENDENCIES.items() if wrapper in row['wrappers']}
    possible.update(RELATED_WRAPPERS.get(wrapper, ()))
    return tuple(k for k in DEPENDENCIES if k in possible)


def public_dependency_wrappers():
    return frozenset(m for row in DEPENDENCIES.values() for m in row['wrappers']) | frozenset(RELATED_WRAPPERS)
