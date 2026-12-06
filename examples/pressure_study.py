"""Run a synthetic pressure sweep and save a traceable JSON record."""

import argparse
from fractions import Fraction
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path

from piping_core_h2 import design_pressure, required_nominal_wall


def study():
    basis = {
        "nominal_od": 100,
        "smys": 300,
        "design_factor": Fraction(1, 2),
        "joint_factor": Fraction(4, 5),
        "temperature_factor": Fraction(9, 10),
        "material_performance_factor": Fraction(3, 4),
    }
    walls = (2, 4, 6)
    inputs = {"basis": {key: str(value) for key, value in basis.items()}, "walls": walls,
              "length_unit": "mm", "stress_unit": "MPa"}
    results = []
    for wall in walls:
        pressure = design_pressure(wall, **basis)
        assert required_nominal_wall(pressure, **basis) == wall
        results.append({"wall_mm": wall, "formula_pressure_MPa": str(pressure)})
    digest = sha256(json.dumps(inputs, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return {"package_version": version("piping-core-h2"), "inputs": inputs,
            "inputs_sha256": digest, "results": results, "synthetic": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("pressure_study.json"))
    args = parser.parse_args()
    with args.output.open("x", encoding="utf8") as report:
        json.dump(study(), report, indent=2)
        report.write("\n")
