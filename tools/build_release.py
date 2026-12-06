"""Build and inspect two wheels and a ZIP from only the reviewed public files."""

from email import message_from_bytes
from hashlib import sha256
import json
from pathlib import Path
from shutil import copy2
import subprocess
import sys
from tempfile import TemporaryDirectory
import tomllib
from zipfile import ZIP_DEFLATED, ZipFile

from check_public_boundary import MANIFEST, ROOT, check, file_sha256


def check_wheel(wheel, expected, project, subproject):
    layout = subproject + "src/"
    runtime = {name.removeprefix(layout): row["sha256"] for name, row in expected.items()
               if name.startswith(layout)}
    with ZipFile(wheel) as archive:
        names = archive.namelist()
        metadata, = (name for name in names if name.endswith(".dist-info/METADATA"))
        info = metadata.rsplit("/", 1)[0] + "/"
        info_paths = {info + name for name in ("METADATA", "WHEEL", "RECORD", "top_level.txt",
                                              "licenses/LICENSE", "licenses/NOTICE")}
        if set(names) != runtime.keys() | info_paths or len(names) != len(set(names)):
            raise ValueError("Unexpected wheel payload")
        for name, expected_hash in runtime.items():
            if sha256(archive.read(name)).hexdigest() != expected_hash:
                raise ValueError(f"Wheel source changed: {name}")
        for name in ("LICENSE", "NOTICE"):
            if archive.read(info + "licenses/" + name) != (ROOT / subproject / name).read_bytes():
                raise ValueError(f"Wheel notice differs: {name}")
        headers = message_from_bytes(archive.read(metadata))
        if (headers["Name"] != project["name"] or headers["Version"] != project["version"]
                or headers["License-Expression"] != "MIT" or sorted(headers.get_all("Requires-Dist", [])) != sorted(project["dependencies"])):
            raise ValueError("Unexpected wheel metadata")


def main():
    bounds = check()
    manifest = json.loads((ROOT / MANIFEST).read_text(encoding="utf8"))
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf8"))["project"]
    versioned_name = f"{project['name']}-{project['version']}"
    destination = ROOT / "dist"
    if destination.exists():
        raise FileExistsError("Use a clean release folder to preserve the existing dist directory")

    with TemporaryDirectory(prefix="piping_core_h2_build_") as scratch:
        source = Path(scratch) / "source"
        artifacts = Path(scratch) / "artifacts"
        artifacts.mkdir()
        approved = sorted([*manifest["files"], MANIFEST])
        for name in approved:
            target = source / name
            target.parent.mkdir(parents=True, exist_ok=True)
            copy2(ROOT / name, target)
        check(source)
        wheels = []
        for subproject in ("", "extractor/"):
            folder = source / subproject
            wheel_project = tomllib.loads((folder / "pyproject.toml").read_text(encoding="utf8"))["project"]
            wheel_output = Path(scratch) / wheel_project["name"]
            wheel_output.mkdir()
            subprocess.run(
                [sys.executable, "-I", "-B", "-c",
                 "from setuptools.build_meta import build_wheel; build_wheel(__import__('sys').argv[1])",
                 str(wheel_output)], cwd=folder, check=True, stdout=subprocess.DEVNULL,
            )
            wheel, = wheel_output.glob("*.whl")
            check_wheel(wheel, manifest["files"], wheel_project, subproject)
            wheels.append(wheel)

        bundle = artifacts / (versioned_name + "-source.zip")
        with ZipFile(bundle, "x", compression=ZIP_DEFLATED) as archive:
            for name in approved:
                archive.write(ROOT / name, versioned_name + "/" + name)
        with ZipFile(bundle) as archive:
            if sorted(archive.namelist()) != [versioned_name + "/" + name for name in approved]:
                raise ValueError("Source ZIP differs from the reviewed inventory")
            for name in approved:
                if sha256(archive.read(versioned_name + "/" + name)).hexdigest() != file_sha256(ROOT / name):
                    raise ValueError(f"Source ZIP file differs: {name}")

        destination.mkdir()
        for artifact in (*wheels, bundle):
            copy2(artifact, destination / artifact.name)
        sums = "\n".join(f"{file_sha256(p)}  {p.name}" for p in (*wheels, bundle))
        (destination / "SHA256SUMS").write_text(sums + "\n", encoding="ascii", newline="\n")
    print(json.dumps({**bounds, "version": project["version"], "artifact_dir": "dist"}, indent=2))


if __name__ == "__main__":
    main()
