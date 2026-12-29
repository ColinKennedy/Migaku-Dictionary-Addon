"""Run Privata on the deployed package layout, excluding vendored code."""

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    """Run privatable on a temporary copy of the source without the vendored code."""
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        package = root / "src"
        shutil.copytree(
            ROOT / "src",
            package,
            ignore=shutil.ignore_patterns("vendors", "__pycache__"),
        )
        shutil.copy2(ROOT / "tach.toml", root / "tach.toml")

        return subprocess.call([sys.executable, "-m", "privata", str(root)])


if __name__ == "__main__":
    sys.exit(main())
