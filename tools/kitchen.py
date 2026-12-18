"""Compatibility import for the offline routing utility."""
import runpy
from pathlib import Path

tickets = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                            'addons/moonlight_kitchen/routing.py'))['tickets']
