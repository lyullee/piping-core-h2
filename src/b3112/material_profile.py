"""Explicit local 2014 material extraction profile; not independent qualification.

This finite inventory detects source loss/change. Native condition truth, full
atomic obligations, physical material identity and owner authority are separate.
"""

from b3112._reference_data import reference_literal as _piping_reference

PROFILE = _piping_reference('b3112.material_profile:7:10')

PROFILE['source_ref_shapes'] = _piping_reference('b3112.material_profile:13241:31')
