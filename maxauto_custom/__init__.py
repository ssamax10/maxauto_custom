from ._version import __version__

# Bridge package for legacy package layout where business modules live under
# the top-level `maxauto` package while Frappe app name is `maxauto_custom`.
import importlib
import sys

try:
	_maxauto = importlib.import_module("maxauto")
	sys.modules[__name__ + ".maxauto"] = _maxauto
except ImportError:
	# The business modules live under the top-level `maxauto` package, which
	# is importable when the app repo root is on sys.path (bench dev) or when
	# the wheel is installed (image). If it is not importable, let hooks and
	# boot still load; the failing import will surface where it is used.
	_maxauto = None
