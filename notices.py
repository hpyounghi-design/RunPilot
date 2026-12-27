"""Collect license files from the Python environment used for the release."""
from importlib.metadata import distribution
from pathlib import Path
import sys


def notices():
    base = Path(sys.base_prefix)
    yield "Python", base / "LICENSE.txt"
    for file in sorted((base / "tcl").glob("*/license.terms")):
        yield file.parent.name, file
    for package in ("numpy", "opencv-python", "Pillow", "PyInstaller"):
        dist = distribution(package)
        found = False
        for entry in dist.files or ():
            name = entry.name.lower()
            if ".dist-info/" in str(entry) and name.startswith(("license", "copying", "notice")):
                found = True
                yield f"{package} {dist.version} - {entry.name}", Path(dist.locate_file(entry))
        if not found:
            raise FileNotFoundError(f"License missing for {package}")


if __name__ == "__main__":
    with Path("dist/THIRD-PARTY.txt").open("w", encoding="utf-8") as out:
        out.write("Third-party components retain their respective licenses.\n")
        out.write("Game artwork and trademarks belong to their respective owners.\n")
        for title, file in notices():
            out.write(f"\n--- {title} ---\n")
            out.write(file.read_text(encoding="utf-8", errors="replace"))
