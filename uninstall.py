# -*- coding: utf-8 -*-
"""Shortcut for `python install.py --uninstall` (same options, e.g. --claude-dir <folder>)."""
import os
import subprocess
import sys

here = os.path.dirname(os.path.abspath(__file__))
sys.exit(subprocess.call([sys.executable, os.path.join(here, "install.py"), "--uninstall"] + sys.argv[1:]))
