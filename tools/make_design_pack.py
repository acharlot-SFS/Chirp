"""Zips what someone needs to build a Chirp (case v7): the guide, wiring, print files and CAD model.

    python tools/make_design_pack.py OUT.zip

The folders inside mirror the repository, so the links in the guide work after unzipping.
"""
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOP = "Chirp-build-v7"
WANTED = [
    "docs/build-guide.md",
    "docs/chirp-wiring-diagram-v7.svg",
    "docs/chirp-wiring-diagram-v7.png",
    "cad/v7/Chirp_handheld_v7.FCStd",
    "cad/v7/chirp_handheld_v7.py",
    "cad/v7/stl/*.stl",
    "cad/v7/renders/*.png",
    "cad/reference/*",
    "LICENSE",
    "LICENSING.md",
]


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    with zipfile.ZipFile(sys.argv[1], "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(f"{TOP}/START-HERE.txt", "Read docs/build-guide.md")
        for pattern in WANTED:
            found = sorted(p for p in ROOT.glob(pattern) if p.is_file() and p.suffix != ".FCBak")
            if not found:
                sys.exit(f"nothing matches {pattern}")
            for path in found:
                z.write(path, f"{TOP}/{path.relative_to(ROOT).as_posix()}")
        names = z.namelist()
    print(*names, sep="\n")
    print(f"wrote {sys.argv[1]}: {len(names)} files")


if __name__ == "__main__":
    main()
