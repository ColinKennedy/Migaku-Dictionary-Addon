"""Run make-space over every tracked Python file except the vendored ones."""

import subprocess
import sys

_files = subprocess.check_output(
    ["git", "ls-files", "*.py", ":(exclude)src/vendors"], text=True
).splitlines()

sys.exit(subprocess.call(["make-space", "check", *_files]))
