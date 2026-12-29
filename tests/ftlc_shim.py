#!/usr/bin/env python3
"""Stand-in for ftlc (used only when real FTLC is unavailable): forwards to g++."""
import subprocess, sys
a = sys.argv[1:]
if a[:1] == ["--version"]:
    print("ftlc-shim 0"); sys.exit(0)
a = [x for x in a if not x.startswith("--diagnostics-format")]
sys.exit(subprocess.call(["g++", "-std=c++2b"] + a))
