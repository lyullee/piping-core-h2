"""Regenerate a private Snapshot using the installed Python extraction tools."""

import argparse
import hashlib
import os
from pathlib import Path
from shutil import copyfile, copyfileobj
from tempfile import TemporaryDirectory

import b3112
from b3112._reference_data import REFERENCE_DATA_ENV, configure_reference_data


def _capture(path, row, root):
    from . import regeneration

    target = regeneration._path(root, row["path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    with Path(path).open("rb") as source, target.open("xb") as output:
        copyfileobj(source, output)
    regeneration._checked(root, row)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-pack", type=Path, required=True)
    parser.add_argument("--recipe", type=Path, required=True)
    parser.add_argument("--recipe-sha256", required=True)
    parser.add_argument("--pdf", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--raw-stage", type=Path)
    parser.add_argument("--staging-sha256")
    args = parser.parse_args()

    with TemporaryDirectory(prefix="piping_snapshot_code_") as directory:
        root = Path(directory).resolve()
        pack = root / "reference-literals.json"
        with args.reference_pack.open("rb") as source, pack.open("xb") as output:
            copyfileobj(source, output)
        configure_reference_data(pack)
        from . import regeneration

        raw = args.recipe.read_bytes()
        if hashlib.sha256(raw).hexdigest() != args.recipe_sha256:
            raise ValueError("Input recipe SHA-256 mismatch")
        recipe = regeneration.validate_recipe(regeneration._json(raw))
        _capture(args.pdf, recipe["source_pdf"], root)
        _capture(args.index, recipe["source_index"], root)
        for name, folder in (
            ("b3112", Path(b3112.__file__).resolve().parent),
            ("extraction", Path(__file__).resolve().parent),
        ):
            destination = root / name
            destination.mkdir()
            for source in folder.glob("*.py"):
                copyfile(source, destination / source.name)
        recipe["code_files"] = [
            regeneration._entry(root, path) for path in sorted(root.glob("*/*.py"))
        ]
        recipe["installed_input_recipe_sha256"] = args.recipe_sha256
        recipe["installed_reference_pack_sha256"] = regeneration.sha(pack)
        pinned = root / "installed_recipe.json"
        regeneration._write(pinned, recipe)
        os.environ[REFERENCE_DATA_ENV] = str(pack)
        result = regeneration.run(
            pinned,
            expected_sha256=regeneration.sha(pinned),
            root=root,
            inputs=args.inputs,
            output=args.output,
            raw_stage=args.raw_stage,
            expected_staging_sha256=args.staging_sha256,
        )
        print(f"{result['state']} ({len(result['completed_steps'])} steps)")
        print(f"catalog SHA-256 {result['catalog_sha256']}")


if __name__ == "__main__":
    main()
