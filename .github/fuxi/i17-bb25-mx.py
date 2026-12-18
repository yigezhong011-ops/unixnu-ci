#!/usr/bin/env python3
"""i17-bb25-mx.py ROOT...: the modem proxy vote also holds the mx rail at its highest corner (Claude 12-18).
About half of the boots end with mcpm_resrc_modem_offline.c:1365 (offline PLL does not lock in 100 us when the modem wakes).
cx, mss and xo are already held for good (bb11). On Linux many other drivers keep mx up; on iOS nothing votes it, so mx may drop
to retention while the modem sleeps. Hypothesis, judged by the crash rate. Applied after i17-bb11.py."""
import pathlib, sys
E = [
 ('    uint32_t addresses[3], values[3];\n', '    uint32_t addresses[4], values[4];\n    QcomRpmhResource mx = {};\n'
  '    const bool mx_found = !qcom_cmd_db_find(copy.bytes, kCmdDbSize, "mx.lvl", &mx) && mx.level_count;\n'),
 ('        values[count++] = 3;   /* clk-rpmh.c: bi_tcxo, "xo.lvl", on value 0x3 */\n    }\n',
  '        values[count++] = 3;   /* clk-rpmh.c: bi_tcxo, "xo.lvl", on value 0x3 */\n    }\n'
  '    if (mx_found) {\n        addresses[count] = mx.address;\n        values[count++] = fuxi_rpmh_highest_corner(&mx);\n    }\n'),
 ('    QcomRpmhWrite writes[16];\n    for (unsigned attempt = 0;', '    QcomRpmhWrite writes[24];   /* 4 commands need 3 * 4 + 6 = 18 writes */\n    for (unsigned attempt = 0;'),
 ('addresses, values, count, writes, 16);', 'addresses, values, count, writes, 24);'),
 ('    const unsigned finish = qcom_rpmh_finish(&gOwner.layout, kRscTcs, writes, 16);\n    for (unsigned i = 0; i < finish; ++i)\n        wr(gOwner.rsc_window, kRscTcsOffset + writes[i].offset, writes[i].value);\n    printf("FUXI_MODEM: the proxy vote',
  '    const unsigned finish = qcom_rpmh_finish(&gOwner.layout, kRscTcs, writes, 24);\n    for (unsigned i = 0; i < finish; ++i)\n        wr(gOwner.rsc_window, kRscTcsOffset + writes[i].offset, writes[i].value);\n    printf("FUXI_MODEM: the proxy vote'),
 ('cx %u mss %u xo %s, attempt', 'cx %u mss %u xo %s mx %d, attempt'),
 ('xo_found ? "3" : "not in the database", attempt + 1', 'xo_found ? "3" : "not in the database", mx_found ? (int)fuxi_rpmh_highest_corner(&mx) : -1, attempt + 1')]
n = 0; seen = set()
for root in sys.argv[1:]:
    for p in pathlib.Path(root).rglob('FuxiModemProbe.cpp'):
        if p.resolve() in seen or not p.is_file(): continue
        seen.add(p.resolve()); s = p.read_text(); c = [s.count(a) for a, _ in E]
        if c != [1] * len(E): print('i17-bb25-mx: skip', p, c); continue
        for a, b in E: s = s.replace(a, b)
        p.write_text(s); n += 1; print('i17-bb25-mx:', p)
assert n, 'FuxiModemProbe.cpp not patched'
