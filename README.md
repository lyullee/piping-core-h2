# piping-core-h2

**Python calculations and traceable local Snapshot workflows for hydrogen piping.**

Use the standalone pressure, stress and thermal calculations in Python
scripts or notebooks. Connect a separately supplied B31.12-2014 Snapshot
for catalog queries, rule wrappers and typed execution records. The optional
extractor regenerates a local candidate from reviewed reference inputs.

| Item | Release 0.1.0rc3 |
| --- | --- |
| Core package and import | `piping-core-h2` / `piping_core_h2` |
| Snapshot runtime import | `b3112` |
| Optional extractor and import | `piping-core-h2-extract` / `extraction` |
| Python | 3.12 or newer |
| Core runtime dependencies | Python standard library |
| Software license | MIT |
| Packages on PyPI | [Core](https://pypi.org/project/piping-core-h2/0.1.0rc3/) · [Extractor](https://pypi.org/project/piping-core-h2-extract/0.1.0rc3/) |
| Release files, checksums and verification | [GitHub v0.1.0rc3](https://github.com/lyullee/piping-core-h2/releases/tag/v0.1.0rc3) |
| Versioned software archive | [Zenodo DOI 10.5281/zenodo.24912200](https://doi.org/10.5281/zenodo.24912200) |

## Contents

- [Installation](#installation)
- [First calculation without reference data](#first-calculation-without-reference-data)
- [Open a local Snapshot](#open-a-local-snapshot)
- [Regenerate a local Snapshot](#regenerate-a-local-snapshot)
- [API and reproducibility](#api-and-reproducibility)
- [Verification](#verification)
- [License and citation](#license-and-citation)

## Installation

Create an isolated Python environment before installing the packages.

```console
python -m venv .venv
```

Activate it with `source .venv/bin/activate` on Linux or macOS, or
`./.venv/Scripts/Activate.ps1` in Windows PowerShell. Install the pre-release by pinning its version.

```console
python -m pip install piping-core-h2==0.1.0rc3
```

For a wheel install, download the core wheel from the
[GitHub release](https://github.com/lyullee/piping-core-h2/releases/tag/v0.1.0rc3)
and compare its digest with `SHA256SUMS`. Run the following from the directory
containing the wheel.

```console
python -m pip install ./piping_core_h2-0.1.0rc3-py3-none-any.whl
python -c "import piping_core_h2; from importlib.metadata import version; print(version('piping-core-h2')); print(piping_core_h2.__file__)"
```

For a source install, unpack the release ZIP and run
`python -m pip install .` from the source directory. The optional PDF
extractor is installed separately.

## First calculation without reference data

Use one length unit throughout and use the same stress unit for pressure and
strength. Resolve the governing factors separately for the intended use.

```python
from fractions import Fraction
from piping_core_h2 import design_pressure, required_nominal_wall

basis = dict(
    nominal_od=100, smys=300,
    design_factor=Fraction(1, 2), joint_factor=Fraction(4, 5),
    temperature_factor=Fraction(9, 10),
    material_performance_factor=Fraction(3, 4),
)
pressure = design_pressure(4, **basis)
assert pressure == Fraction(162, 25)  # 6.48 MPa
assert required_nominal_wall(pressure, **basis) == 4  # mm
```

The example calculates formula pressure and pressure-only wall thickness.
The factors are synthetic. Project checks for material, tests, allowances,
fabrication, and operation require their own inputs and review.

### Supply thermal properties

Implement `PropertyProvider.at(material, temperature, unit)`.
Return a `PropertyPoint(cumulative_strain, elastic_modulus, source)` from
the selected data. Use a common strain reference basis and one modulus unit
for all requested points. The provider can raise an error when a lookup is
outside its qualified range. The package propagates that error.

```python
from decimal import Decimal as D
from piping_core_h2 import PropertyPoint, TemperatureUnit, ThermalInputs, thermal_inputs

class ExampleProperties:
    def at(self, material, temperature, unit):
        return PropertyPoint(temperature * D("0.00001"), D("200000"), "synthetic-example")

design = ThermalInputs(
    "synthetic", D("1000"), D("0"), D("100"), D("20"), D("20"), TemperatureUnit.CELSIUS,
)
result = thermal_inputs(design, ExampleProperties())
assert result.stress_range_displacement == D("1")  # mm
```

## Open a local Snapshot

The core wheel also installs the `b3112` runtime, including the Snapshot,
rule wrappers, catalog queries and typed execution reports. Provide these
local files for the B31.12-2014 Snapshot:

| Local input | Purpose |
| --- | --- |
| `b3112-reference-literals.json` | Version-pinned reference pack for the installed runtime and extraction tools |
| `candidate_identity.json` | Verified edition and source, catalog and staging SHA-256 digests |
| A complete Snapshot data folder | `catalog.sqlite`, `staging.sqlite`, page images and generated files used by source lookups |

Obtain the reference pack and Snapshot inputs through an authorized source.
Review your license and permissions for local extraction and digitization.
See [ASME's permissions information](https://www.asme.org/codes-standards/find-codes-standards/use-of-asme-copyrighted-information).

```python
from piping_core_h2 import open_snapshot

with open_snapshot(
    "local/snapshot/data",
    reference_pack="local/b3112-reference-literals.json",
    identity_path="local/snapshot/candidate_identity.json",
) as snapshot:
    assert snapshot.edition == "B31.12-2014"
    print(len(snapshot.tables()), len(snapshot.figures()))
```

For direct `b3112` framework imports, first set
`PIPING_CORE_H2_REFERENCE_DATA` to the local pack path or call
`piping_core_h2.configure_reference_data(path)`. The loader checks the pack
digest. The Snapshot checks the supplied release identity and opens its
databases read-only. Keep the identity record from a verified release.

## Regenerate a local Snapshot

Install the core and extractor in the same environment.

```console
python -m pip install piping-core-h2==0.1.0rc3 piping-core-h2-extract==0.1.0rc3
```

To install the two downloaded GitHub wheels, run the following from the
directory containing them.

```powershell
python -m pip install .\piping_core_h2-0.1.0rc3-py3-none-any.whl .\piping_core_h2_extract-0.1.0rc3-py3-none-any.whl
python -m extraction.installed_rebuild --help
```

From the extracted source folder, install both projects with
`python -m pip install . ./extractor`. The optional extractor uses the
PDF packages specified in [extractor/pyproject.toml](extractor/pyproject.toml).

Prepare a licensed PDF, its matching source index, the local reference pack,
the reviewed regeneration recipe and its SHA-256, and the complete retained
input folder recorded in that recipe. Retained inputs include manual
transcriptions and reviewed replacements for specific generator outputs.

```powershell
$recipe = ".\local\recipe.json"
$recipeHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $recipe).Hash.ToLowerInvariant()
python -m extraction.installed_rebuild `
  --reference-pack .\local\b3112-reference-literals.json `
  --recipe $recipe --recipe-sha256 $recipeHash `
  --pdf .\local\ASME-B31.12.pdf --index .\local\source-index.md `
  --inputs .\local\retained_inputs --output .\local\new-candidate
```

Compare the recipe SHA-256 with the verified receipt before running the
command. The output path must be new. Input hashes are checked before use.
For a replay, add `--raw-stage <folder> --staging-sha256 <sha256>` to reuse a
verified raw staging database and its page images. The default builds raw
staging from the PDF. Open the resulting `data` folder and
`candidate_identity.json` with `open_snapshot`.

The wheels and source archive contain Python code, documentation, build
metadata and licensing notices. The PDF, source index, table and figure
transcriptions, SQLite databases, page images, regeneration recipe, and
reviewed inputs are supplied locally under their respective terms.

## API and reproducibility

| API | Result |
| --- | --- |
| `design_pressure` and `required_nominal_wall` | Exact rational results from explicit factors |
| `straight_bending_stress` and `external_axial_stress` | Signed stress in consistent units |
| `internal_pressure_end_force` | Thrust from pressure and internal area |
| `thermal_inputs` | Exact decimal displacements, supplied modulus values, and source identifiers |

Pressure and stress functions accept integers, finite `Decimal` values and
`Fraction` values. Thermal inputs require finite `Decimal` quantities.
Invalid physical or numeric inputs raise `ValueError`.

Run `python examples/pressure_study.py --output pressure_study.json` after
installation for an exact parameter sweep. Change the list of trial walls to
study another case. The JSON includes the package version, exact numeric inputs,
input digest, and results.

## Verification

The rc3 release was verified on Windows with CPython 3.12. Both installation
paths passed the standalone tests. The local Snapshot was opened with its
pinned data pack, 1,099 catalog links were checked, and 21 execution records
completed a typed SQLite round trip. The extractor completed the full
pipeline from the licensed PDF and from verified staging. Both paths reproduced
136 output files and the established catalog and staging digests.

The [release verification record](https://github.com/lyullee/piping-core-h2/releases/download/v0.1.0rc3/VERIFICATION.json)
gives the checks and scope. Use the `v0.1.0rc3` tag for the source corresponding
to the published wheels.

For local development, run `python -m pip install -e .` and
`python -m unittest discover -s tests -v`. To rebuild the release from its
tagged source, run `python tools/check_public_boundary.py` and
`python tools/build_release.py` in an environment with setuptools and wheel.

## License and citation

[MIT](LICENSE) covers the project software and its own documentation.
Use the applicable terms for ASME source material and local reference data.
See [NOTICE](NOTICE) and [ASME's permissions information](https://www.asme.org/codes-standards/find-codes-standards/use-of-asme-copyrighted-information).

Use [CITATION.cff](CITATION.cff) and cite the [versioned DOI](https://doi.org/10.5281/zenodo.24912200). Engineering
application requires review of the design, inputs and applicable edition.
