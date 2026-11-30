#!/usr/bin/env python3
"""Run KiCad's design-rule check on the generated board; exit 1 on any error."""
import os
import re
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
board = pcbnew.LoadBoard(os.path.join(HERE, "worker_safety_carrier.kicad_pcb"))
report = os.path.join(HERE, "drc_report.txt")
pcbnew.WriteDRCReport(board, report, pcbnew.EDA_UNITS_MILLIMETRES, True)
text = open(report).read()
print(text)
errors = len(re.findall(r"Severity: error", text))
unconnected = re.search(r"\*\* Found (\d+) unconnected pads", text)
n_unc = int(unconnected.group(1)) if unconnected else 0
print(f"DRC: {errors} errors, {n_unc} unconnected")
sys.exit(1 if errors or n_unc else 0)
