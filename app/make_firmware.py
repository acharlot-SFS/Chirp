"""Packs the two built firmwares into one file the Chirp app can write: chirp-firmware.zip.

Run it after `idf.py build` in both firmware folders:

    python make_firmware.py [--dongle C:\\esp\\b\\cdg] [--handheld C:\\esp\\b\\fcf] [--out firmware\\chirp-firmware.zip]
"""
import argparse
import json
import zipfile
from pathlib import Path


def add_board(z, board, build):
    facts = json.loads((build / "flasher_args.json").read_text())
    files = []
    for offset, name in facts["flash_files"].items():
        inside = f"{board}/{Path(name).name}"
        z.write(build / name, inside)
        files.append({"offset": offset, "name": inside})
    return {"flash": facts["flash_settings"], "files": files}


def main():
    here = Path(__file__).parent
    options = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    options.add_argument("--dongle", type=Path, default=Path(r"C:\esp\b\cdg"), help="the dongle's build folder")
    options.add_argument("--handheld", type=Path, default=Path(r"C:\esp\b\fcf"), help="the handheld's build folder")
    options.add_argument("--out", type=Path, default=here / "firmware" / "chirp-firmware.zip")
    args = options.parse_args()

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(args.out, "w", zipfile.ZIP_DEFLATED) as z:
        boards = {"dongle": add_board(z, "dongle", args.dongle),
                  "handheld": add_board(z, "handheld", args.handheld)}
        z.writestr("manifest.json", json.dumps({"format": 1, "boards": boards}, indent=2))
        z.write(here.parent / "LICENSE", "LICENSE.txt")             # the licences travel with the binaries
        z.write(here.parent / "THIRD-PARTY-NOTICES.txt", "THIRD-PARTY-NOTICES.txt")

    import flasher                      # read it back the way the app will
    for board, firmware in flasher.load_package(args.out).items():
        print(f"{board}: version {firmware.version}, {sum(len(d) for _, d in firmware.files)} bytes")
    print("wrote", args.out)


if __name__ == "__main__":
    main()
