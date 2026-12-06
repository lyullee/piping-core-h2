"""Pinned local 2014 Charpy extraction profile, not independently qualified source.

Explicit inventories detect missing/changed extraction records. Updating a profile
requires reviewing its source and engine assumptions; a match is not approval.
"""

from b3112._reference_data import reference_literal as _piping_reference

LINKS = _piping_reference('b3112.charpy_profile:7:8')

CANDIDATE_SHA256 = _piping_reference('b3112.charpy_profile:336:19')

STRUCTURED_ROWS = _piping_reference('b3112.charpy_profile:375:18')

RAW_TABLES = _piping_reference('b3112.charpy_profile:809:13')

CLAUSE_PAGE_SHA256 = _piping_reference('b3112.charpy_profile:816:21')

BODY_LINK_SHA256 = _piping_reference('b3112.charpy_profile:825:19')


BOUND_CLAUSE_PAGE_SHA256 = _piping_reference('b3112.charpy_profile:839:27')



SMALL_SPECIMEN_IX1A_ROWS = _piping_reference('b3112.charpy_profile:850:27')
