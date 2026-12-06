"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference
import hashlib, json
PROFILE_JSON = _piping_reference('b3112.case186_numeric_profile:6:15')
PROFILE_SHA256 = '8a8e8cfddb9ee851623e32284f31c8dfa3a5f0bfba5fe5c16013d23cdb3b5389'

def numeric_profile():
    if hashlib.sha256(PROFILE_JSON.encode()).hexdigest() != PROFILE_SHA256:
        raise ValueError('Case186 numeric profile digest mismatch')
    return json.loads(PROFILE_JSON)
