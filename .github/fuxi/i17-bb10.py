#!/usr/bin/env python3
"""i17-bb10.py ROOT...: GPU governor keeps the top level until the animation a touch started has ended (Claude 12-17).
The touch boost ends 1 s after the last touch report, also in the middle of an animation. From then on the 16 ms window sees a GPU that is
about 35 % busy (3 ms of work per 8.3 ms frame) and steps down to 348 MHz, where the same frame takes 7..9 ms. Four runs of 12-17: frames
with a GPU wait of 7 ms or more are late on the panel in 52..55 % of the cases, frames below 5 ms in 9..19 %.
So after the boost the top level stays while work keeps coming, until the first 80 ms without work or `sheng-gpu-dcvs-anim-ms`
(default 3000, 0 = off) after the boost. Runs after i17-bb3.py."""
import pathlib, sys
E = [
 ('    uint64_t boostAbs = 0, touchEnd = 0, wakeEnd = 0, wakeAbs = 0;\n',
  '    uint64_t boostAbs = 0, touchEnd = 0, wakeEnd = 0, wakeAbs = 0, animAbs = 0;\n'
  '    bool anim = false;   // work has kept coming since the last touch boost\n'
  '    nanoseconds_to_absolutetime((uint64_t)bootArg("sheng-gpu-dcvs-anim-ms", 3000) * 1000000, &animAbs);\n'),
 ('        if (t < touchEnd) want = kGpuTop;\n        else if (t < wakeEnd) {\n',
  '        if (t < touchEnd) {want = kGpuTop; anim = true;}\n'
  '        else if (anim && (rested || t >= touchEnd + animAbs)) anim = false;\n'
  '        if (anim) want = kGpuTop;\n'
  '        else if (t < wakeEnd) {\n')]
n = 0; seen = set()
for root in sys.argv[1:]:
    for p in pathlib.Path(root).rglob('GpuPowerProbe.cpp'):
        if p.resolve() in seen or not p.is_file(): continue
        seen.add(p.resolve()); s = p.read_text()
        if any(s.count(a) != 1 for a, _ in E): print('i17-bb10: skip', p, [s.count(a) for a, _ in E]); continue
        for a, b in E: s = s.replace(a, b)
        p.write_text(s); n += 1; print('i17-bb10:', p)
assert n, 'GpuPowerProbe.cpp not patched'
