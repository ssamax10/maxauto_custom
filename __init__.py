import os
import re
from pathlib import Path

# The app repo root doubles as the importable `maxauto_custom` package when
# bench puts it on sys.path, while the canonical installable package lives in
# the `maxauto_custom/` subdirectory (that is what the wheel ships and what
# packaged deployments import). Extend the package search path so every
# `maxauto_custom.*` submodule (hooks, patches, custom_fields, setup, ...)
# resolves from the canonical directory in BOTH contexts.
__path__.append(os.path.join(os.path.dirname(__file__), "maxauto_custom"))

# Read the version from the installable package's _version.py without
# importing it: importing the subpackage here would pull in the whole
# business-module bridge (and everything it needs on sys.path) just to
# read a version string.
_match = re.search(
	r"^__version__\s*=\s*[\"']([^\"']+)[\"']",
	(Path(__file__).parent / "maxauto_custom" / "_version.py").read_text(encoding="utf-8"),
)
__version__ = _match.group(1) if _match else "0.0.1"
