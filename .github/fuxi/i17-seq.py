#!/usr/bin/env python3
"""i17-seq.py ROOT... (Claude 12-17): per-frame pacing strings. On a scroll 12-13 % of the frames are one refresh late whatever the driver does;
the histogram cannot show which stage is late or whether it is periodic. One base-36 digit per frame, newest 450 frames of a busy report:
V ms between validated swaps (the compositor's pace), F ms from validation to flip (the GPU fence), L ms between latches (what the eye sees)."""
import sys
from pathlib import Path
A = '    static uint32_t seen;\n    static uint64_t lastValidated;\n'
A2 = A + '    static char seq[3][512];\n    static uint32_t frameOf[64];\n    static uint64_t lastLatch;\n    memset(seq, 46, sizeof seq);   // 46: a dot, the stage was not seen\n    const auto digit = [](uint64_t us) -> char {const uint64_t ms = (us + 500) / 1000; return char(ms < 10 ? 48 + ms : ms < 36 ? 87 + ms : 43);};\n'
B = '            ++frames;\n            if (lastValidated && us > lastValidated) {\n'
B2 = '            frameOf[tag & 63] = frames;\n            if (lastValidated && us > lastValidated) seq[0][frames & 511] = digit(us - lastValidated);\n' + B
C = '        } else if (ev == 7 && tagOf[tag & 63] == tag && tagAt[tag & 63] && us >= tagAt[tag & 63]) {\n'
C2 = ('        } else if (ev == 4 && tagOf[tag & 63] == tag && tagAt[tag & 63] && us >= tagAt[tag & 63]) {\n'
      '            seq[1][frameOf[tag & 63] & 511] = digit(us - tagAt[tag & 63]);\n'
      '        } else if (ev == 5) {\n'
      '            if (tagOf[tag & 63] == tag && lastLatch && us > lastLatch) seq[2][frameOf[tag & 63] & 511] = digit(us - lastLatch);\n'
      '            lastLatch = us;\n') + C
D = '    IOLog("fuxi frames: %u frames, gaps'
D2 = ('    if (frames >= 300) {\n        static char line[3][151];\n'
      '        for (unsigned part = 0; part < 3; ++part) {\n            for (unsigned row = 0; row < 3; ++row) {\n'
      '                for (unsigned k = 0; k < 150; ++k) {const uint32_t at = frames - 450 + part * 150 + k; line[row][k] = frames >= 450 || at < frames ? seq[row][at & 511] : 46;}\n'
      '                line[row][150] = 0;\n            }\n'
      '            IOLog("fuxi seq V%u %s\\n", part, line[0]); IOLog("fuxi seq F%u %s\\n", part, line[1]); IOLog("fuxi seq L%u %s\\n", part, line[2]);\n        }\n    }\n') + D
n = 0
for r in sys.argv[1:]:
    for p in sorted(Path(r).rglob('FuxiCpuFreqLog.cpp')):
        s = p.read_text()
        if 'fuxi seq' in s: continue
        for o, w in ((A, A2), (B, B2), (C, C2), (D, D2)):
            assert s.count(o) == 1, (str(p), o[:50], s.count(o)); s = s.replace(o, w)
        p.write_text(s); n += 1; print('i17-seq:', p)
assert n, 'no FuxiCpuFreqLog.cpp'
