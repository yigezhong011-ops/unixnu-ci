#!/usr/bin/env python3
"""i17-seq-sr.py ROOT... (Claude 12-18, i17-bb22): two more per-frame rows after i17-seq.py's V/F/L. 93 % of the frames that miss a
120 Hz refresh have V >= 12 ms: backboardd handed them over late, the GPU and the latch were on time. Is it waiting for a buffer back?
S ms from the last retire (event 6, the swap handed back to the compositor) to this frame's validation: ~0 on the late frames means
    the compositor submits as soon as it gets a buffer back, i.e. it waits for us.
R ms from a frame's latch (event 5) to its retire (event 6): how long we keep a shown frame before handing it back.
Same base-36 digits as V/F/L ('.' not seen, '+' over 35 ms). Only the logging thread changes; the display driver is untouched."""
import sys
from pathlib import Path
EDITS = [
    ('    static char seq[3][512];\n',
     '    static char seq[5][512];   // i17-bb22: [3] S retire -> validation, [4] R latch -> retire\n'
     '    static uint64_t lastRetire, latchAt[64];\n'),
    ('            frameOf[tag & 63] = frames;\n',
     '            frameOf[tag & 63] = frames;\n'
     '            if (lastRetire && us >= lastRetire) seq[3][frames & 511] = digit(us - lastRetire);\n'),
    ('            lastLatch = us;\n',
     '            lastLatch = us;\n'
     '            latchAt[tag & 63] = us;\n'
     '        } else if (ev == 6) {\n'
     '            if (tagOf[tag & 63] == tag && latchAt[tag & 63] && us >= latchAt[tag & 63]) seq[4][frameOf[tag & 63] & 511] = digit(us - latchAt[tag & 63]);\n'
     '            lastRetire = us;\n'),
    ('        static char line[3][151];\n', '        static char line[5][151];\n'),
    ('            for (unsigned row = 0; row < 3; ++row) {\n', '            for (unsigned row = 0; row < 5; ++row) {\n'),
    ('IOLog("fuxi seq L%u %s\\n", part, line[2]);\n',
     'IOLog("fuxi seq L%u %s\\n", part, line[2]);\n'
     '            IOLog("fuxi seq S%u %s\\n", part, line[3]); IOLog("fuxi seq R%u %s\\n", part, line[4]);\n'),
]
n = 0
for r in sys.argv[1:]:
    for p in sorted(Path(r).rglob('FuxiCpuFreqLog.cpp')):
        s = p.read_text()
        if 'fuxi seq' not in s or 'i17-bb22' in s: continue
        for o, w in EDITS:
            assert s.count(o) == 1, (str(p), o[:60], s.count(o)); s = s.replace(o, w)
        p.write_text(s); n += 1; print('i17-seq-sr:', p)
assert n, 'no FuxiCpuFreqLog.cpp with fuxi seq'
