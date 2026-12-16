"""Run Privata against the add-on package, excluding third-party code."""

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASELINE = ROOT / "scripts" / "privata-baseline.txt"
FINDING = re.compile(r"^  src/foobar/(.+?):\d+: (.+)$")


def main():
    with tempfile.TemporaryDirectory() as temp:
        package = Path(temp) / "src" / "foobar"
        package.mkdir(parents=True)
        for source in (ROOT / "src").glob("*.py"):
            shutil.copy2(source, package / source.name)
        result = subprocess.run(
            [sys.executable, "-W", "ignore::SyntaxWarning", "-m", "privata", temp],
            capture_output=True,
            text=True,
        )
    findings = set()
    for line in result.stdout.splitlines():
        match = FINDING.match(line)
        if match:
            findings.add(f"{match.group(1)}: {match.group(2)}")
        elif line and not line.startswith("Found ") and line != "No module privacy issues found.":
            print(line, file=sys.stderr)
            return 1
    if result.returncode not in (0, 1) or result.stderr:
        print(result.stderr, file=sys.stderr)
        return 1
    baseline = set(BASELINE.read_text(encoding="utf-8").splitlines())
    new = findings - baseline
    stale = baseline - findings
    for item in sorted(new):
        print(f"New: {item}")
    for item in sorted(stale):
        print(f"Resolved: {item}")
    if new or stale:
        return 1
    print(f"Privata: {len(findings)} existing findings, no changes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
