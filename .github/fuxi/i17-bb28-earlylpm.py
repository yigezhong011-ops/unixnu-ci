#!/usr/bin/env python3
"""i17-bb28-earlylpm.py ROOT...: with sheng-bb-lpm=1 the boot low-power handshake happens early only (Claude 12-19).
bb27 txdiag: in the boots that end with CommCenter re-opening sahara, the requests CommCenter sends when it starts all
reached the link and the modem never answered them. At that same moment (<50 ms) the bridge puts the modem in low power
(DMS 0x2e mode 1), armed on ABM's first sahara open. sheng-bb-lpm=1 already runs the handshake early, on the bridge's
own first DMS answer; this makes ABM's first open skip it when it already ran, so the modem is in low power long before
CommCenter's burst. Use with fuxi-bb-post-online=0 so the bridge does not take it online before CommCenter does.
No change without sheng-bb-lpm=1."""
import pathlib, sys
A = ('  if (!lpm_armed_once) {\n'
     '    lpm_armed_once = true;\n'
     '    bb_lpm_pending = 1;\n'
     '    bb_lpm_step = 0;\n'
     '  }\n')
B = ('  if (!lpm_armed_once) {\n'
     '    lpm_armed_once = true;\n'
     '    if (bb_lpm_tried) {   /* i17-bb28: sheng-bb-lpm=1 already put the modem in low power before CommCenter started */\n'
     '      printf("COACHZ baseband: low power already set early, not again on ABM\'s first open\\n");\n'
     '    } else {\n'
     '      bb_lpm_pending = 1;\n'
     '      bb_lpm_step = 0;\n'
     '    }\n'
     '  }\n')
n = 0; seen = set()
for root in sys.argv[1:]:
    for p in pathlib.Path(root).rglob('coachz_baseband.cpp'):
        if p.resolve() in seen or not p.is_file(): continue
        seen.add(p.resolve()); s = p.read_text()
        if s.count(A) != 1: print('i17-bb28-earlylpm: skip', p, s.count(A)); continue
        p.write_text(s.replace(A, B)); n += 1; print('i17-bb28-earlylpm:', p)
assert n, 'coachz_baseband.cpp not patched'
