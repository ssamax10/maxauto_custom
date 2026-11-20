import re
from pathlib import Path

# Read the version from the installable package's _version.py without
# importing it: importing the subpackage here would pull in the whole
# business-module bridge (and everything it needs on sys.path) just to
# read a version string.
_match = re.search(
	r"^__version__\s*=\s*[\"']([^\"']+)[\"']",
	(Path(__file__).parent / "maxauto_custom" / "_version.py").read_text(encoding="utf-8"),
)
__version__ = _match.group(1) if _match else "0.0.1"
