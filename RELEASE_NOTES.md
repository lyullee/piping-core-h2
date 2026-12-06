# piping-core-h2 0.1.0rc3

This candidate moves source-matching text, parsing patterns, and additional
reference numbers to the separately managed local pack. Use the rc3 pack with
these wheels.

Includes the full B31.12-2014 Snapshot runtime and a separate extraction wheel.
The two distributions use a separately managed, SHA-256-pinned reference
pack. The release includes a wrapper for opening a verified local Snapshot
and a command for running a reviewed regeneration recipe.

The standalone calculations continue to accept caller-supplied inputs.
Installation, reference data requirements and regeneration are documented in
[README.md](README.md). Project-specific engineering approval remains open.
