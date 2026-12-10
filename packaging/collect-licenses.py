"""Copy dependency license notices into the portable distribution."""
import importlib.metadata as metadata
import shutil
import sys
from pathlib import Path

target = Path(sys.argv[1]) / "licenses"
target.mkdir(parents=True, exist_ok=True)
python_license = Path(sys.base_prefix) / "LICENSE.txt"
if python_license.exists():
    shutil.copy2(python_license, target / "Python-LICENSE.txt")
for name in ("pypdf", "Pillow", "pypdfium2", "PyInstaller", "pyinstaller-hooks-contrib", "packaging", "altgraph", "pefile", "pywin32-ctypes", "cryptography"):
    try:
        dist = metadata.distribution(name)
    except metadata.PackageNotFoundError:
        continue
    for entry in dist.files or []:
        if any(word in entry.name.lower() for word in ("license", "copying", "notice")):
            path = Path(dist.locate_file(entry))
            if path.is_file():
                shutil.copy2(path, target / f"{name}-{entry.name}")
