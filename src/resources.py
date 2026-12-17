"""Locate bundled resources and their counterparts in a source checkout."""
from pathlib import Path
import sys

_HERE = Path(__file__).resolve().parent
_FROZEN = getattr(sys, "frozen", False)
ROOT = _HERE if _FROZEN else _HERE.parent
ASSETS = ROOT / "assets"
NATIVE = ROOT if _FROZEN else ROOT / "native" / "bin"
GENERATED = ROOT if _FROZEN else ROOT / "build"
