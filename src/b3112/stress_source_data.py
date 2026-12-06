"""Generated B31.12-2014 software source profile, not engineering approval.

Original data remains unapproved for independent engineering/source authority.
The hashes bind software lookup evidence to the fixed current extracted source.
Regenerate deliberately with C01/build_stress_source_profile.py after review.
"""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from types import MappingProxyType
VERSION = 'b3112.stress-source/1'
EDITION = 'B31.12-2014'
DOCUMENT_SHA256 = _piping_reference_rc3('rc3:b3112.stress_source_data:12:16')
DATASET_SHA256 = _piping_reference_rc3('rc3:b3112.stress_source_data:13:15')
CLAUSE_IP227_SHA256 = _piping_reference_rc3('rc3:b3112.stress_source_data:14:20')
ROW_DIGESTS = MappingProxyType(_piping_reference('b3112.stress_source_data:13:29'))
_CONTEXTS = _piping_reference('b3112.stress_source_data:591:10')
NOTE_CONTEXT_DIGESTS = MappingProxyType({k: MappingProxyType(v) for k, v in _CONTEXTS.items()})
del _CONTEXTS
TYPOGRAPHY_DIGESTS = MappingProxyType(_piping_reference('b3112.stress_source_data:14439:36'))
ANNEALED_HANDOFFS = MappingProxyType(_piping_reference('b3112.stress_source_data:15615:35'))
FITTING_GRADE_DIGESTS = MappingProxyType(_piping_reference('b3112.stress_source_data:15630:39'))
