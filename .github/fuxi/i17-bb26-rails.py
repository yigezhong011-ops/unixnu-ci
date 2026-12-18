#!/usr/bin/env python3
"""i17-bb26-rails.py ROOT...: the modem proxy vote also holds mxc, lmx and lcx at their highest corners (Claude 12-19).
bb25 (cx mss xo mx) still ends about half the boots with mcpm_resrc_modem_offline.c:1365 (offline PLL does not lock in
100 us when the modem wakes). Linux rpmhpd keeps every rail at its highest corner until sync_state, and on SM8550 PLLs
sit on MXC (videocc/camcc name mxc as their PLL rail). On iOS nothing else votes these rails. Hypothesis, judged by the
crash rate. Applied after i17-bb25-mx.py."""
import pathlib, sys
E = [
 ('    uint32_t addresses[4], values[4];\n', '    uint32_t addresses[8], values[8];\n'),
 ('    if (mx_found) {\n        addresses[count] = mx.address;\n        values[count++] = fuxi_rpmh_highest_corner(&mx);\n    }\n',
  '    if (mx_found) {\n        addresses[count] = mx.address;\n        values[count++] = fuxi_rpmh_highest_corner(&mx);\n    }\n'
  '    static const char *const kExtraRails[3] = {"mxc.lvl", "lmx.lvl", "lcx.lvl"};\n'
  '    int extra[3] = {-1, -1, -1};\n'
  '    for (unsigned r = 0; r < 3; ++r) {\n'
  '        QcomRpmhResource e = {};\n'
  '        if (qcom_cmd_db_find(copy.bytes, kCmdDbSize, kExtraRails[r], &e) || !e.level_count) continue;\n'
  '        addresses[count] = e.address;\n'
  '        values[count] = fuxi_rpmh_highest_corner(&e);\n'
  '        extra[r] = (int)values[count++];\n'
  '    }\n'),
 ('    QcomRpmhWrite writes[24];   /* 4 commands need 3 * 4 + 6 = 18 writes */\n', '    QcomRpmhWrite writes[40];   /* 7 commands need 3 * 7 + 6 = 27 writes */\n'),
 ('addresses, values, count, writes, 24);', 'addresses, values, count, writes, 40);'),
 ('qcom_rpmh_finish(&gOwner.layout, kRscTcs, writes, 24);', 'qcom_rpmh_finish(&gOwner.layout, kRscTcs, writes, 40);'),
 ('xo %s mx %d, attempt', 'xo %s mx %d mxc %d lmx %d lcx %d, attempt'),
 ('mx_found ? (int)fuxi_rpmh_highest_corner(&mx) : -1, attempt + 1', 'mx_found ? (int)fuxi_rpmh_highest_corner(&mx) : -1, extra[0], extra[1], extra[2], attempt + 1')]
n = 0; seen = set()
for root in sys.argv[1:]:
    for p in pathlib.Path(root).rglob('FuxiModemProbe.cpp'):
        if p.resolve() in seen or not p.is_file(): continue
        seen.add(p.resolve()); s = p.read_text(); c = [s.count(a) for a, _ in E]
        if c != [1] * len(E): print('i17-bb26-rails: skip', p, c); continue
        for a, b in E: s = s.replace(a, b)
        p.write_text(s); n += 1; print('i17-bb26-rails:', p)
assert n, 'FuxiModemProbe.cpp not patched'
