#!/usr/bin/env python3
"""i17-vsync-fixed.py GOP_DIR (Claude 12-18, i17-bb23): vsync-fixed defaults to 1, so the render server is offered one fixed 120 Hz
interval instead of a 24..120 Hz range (UniXNU-sheng passes vsync-fixed=1; our boot args are at the 1000-byte limit). vsync-fixed=0
still turns it off."""
import sys
from pathlib import Path
p = Path(sys.argv[1]) / 'NativeLegacyDisplay.cpp'; s = p.read_text()
o = 'unsigned locked=0;PE_parse_boot_argn("vsync-fixed",&locked,sizeof(locked));'
assert s.count(o) == 1, s.count(o)
p.write_text(s.replace(o, 'unsigned locked=1;PE_parse_boot_argn("vsync-fixed",&locked,sizeof(locked));   /* i17-bb23: default on */'))
print('i17-vsync-fixed: default 1')
