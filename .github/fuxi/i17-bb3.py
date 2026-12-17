#!/usr/bin/env python3
"""i17-bb3.py ROOT...: three small ports on top of i17-bb2 (Claude 12-17).
1. GpuPowerProbe: UniXNU-sheng 27414a0, the GPU counts as idle only after 80 ms without work (log 12-17: busy 0 %, ~240 level changes per report).
2. CpuFreqProbe: frame floor default 60 -> 100 % (Kerfand edb3f54); sheng-cpufreq-frame-pct still overrides.
3. coachz bridge: iola1999 a0b48ed, private AUDIO (0xe1) NotifyIpVersion (0x0038) answered with success."""
import pathlib, sys
E = {
 'GpuPowerProbe.cpp': [
  ('        unsigned want = cur;\n        if (busyNs * 100 > ns * 85', '        unsigned want = cur;\n        bool rested = false;\n        if (busyNs * 100 > ns * 85'),
  ('            if (idle >= 80000000ull) want = floor;\n', '            if (idle >= 80000000ull) {want = floor; rested = true;}\n'),
  ('        if (!active && want == floor) idle = true;\n', '        if (rested) idle = true;   // 27414a0: one empty window at the floor is a gap between light frames, not a rest\n')],
 'CpuFreqProbe.cpp': [('boostMs = 1000, frameMs = 300, framePct = 60;', 'boostMs = 1000, frameMs = 300, framePct = 100;')],
 'coachz_baseband.cpp': [('  // Carrier bundle files (coachz_bb_data.h): accepted and dropped',
  '  // iola1999/hackios-xnu-kernel a0b48ed: private AUDIO NotifyIpVersion, an error here ends the call setup (RTPManager::stackError)\n'
  '  if (r.service == 0xe1u && message == 0x0038u) {\n'
  '    const uint32_t n = cbq_private_answer(sdu, r.service, r.cid, 0u, nullptr, 0u, bb_out, sizeof bb_out);\n'
  '    if (n) bb_push(channel, bb_out, n);\n    return 1;\n  }\n'
  '  // Carrier bundle files (coachz_bb_data.h): accepted and dropped')]}
done = {k: 0 for k in E}; seen = set()
for root in sys.argv[1:]:
    for p in pathlib.Path(root).rglob('*.cpp'):
        if p.name not in E or p.resolve() in seen or not p.is_file(): continue
        seen.add(p.resolve()); s = p.read_text()
        if any(s.count(a) != 1 for a, _ in E[p.name]): print('i17-bb3: skip', p, [s.count(a) for a, _ in E[p.name]]); continue
        for a, b in E[p.name]: s = s.replace(a, b)
        p.write_text(s); done[p.name] += 1; print('i17-bb3:', p)
assert all(done.values()), done
