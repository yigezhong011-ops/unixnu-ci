#!/usr/bin/env python3
"""i17-bb11.py ROOT...: the modem's proxy votes include the crystal clock, and a vote that did not complete is seen (Claude 12-17).
About one boot in five of 12-17 ends with mcpm_resrc_modem_offline.c:1365, "put offline pll back to run state failed", within the first
minute: the modem wakes from its own sleep and its PLL does not lock in 100 us. Linux (qcom_q6v5_pas) enables the `xo` clock next to the
cx and mss domains before it starts the modem; on this SoC that is rpmhcc RPMH_CXO_CLK, resource xo.lvl, on value 3 (clk-rpmh.c).
The probe voted cx.lvl and mss.lvl only. The vote also ignored its own result and did not wait for the TCS to be idle, which the touch
driver shares (TCS 2). Hypothesis, to be judged by the crash rate over many boots."""
import pathlib, sys
E = [
 ('    uint32_t addresses[2], values[2];\n    unsigned count = 0;\n    addresses[count] = cx.address;\n',
  '    uint32_t addresses[3], values[3];\n    unsigned count = 0;\n    QcomRpmhResource xo = {};\n'
  '    const bool xo_found = !qcom_cmd_db_find(copy.bytes, kCmdDbSize, "xo.lvl", &xo);\n    addresses[count] = cx.address;\n'),
 ('        values[count++] = mss_index;\n    }\n    QcomRpmhWrite writes[16];\n',
  '        values[count++] = mss_index;\n    }\n    if (xo_found) {\n        addresses[count] = xo.address;\n        values[count++] = 3;   /* clk-rpmh.c: bi_tcxo, "xo.lvl", on value 0x3 */\n    }\n'
  '    QcomRpmhWrite writes[16];\n    for (unsigned attempt = 0; attempt < 3; ++attempt) {\n'
  '    unsigned busy = 0;   /* the status reads non-zero while the TCS is idle; the touch driver uses the same one */\n'
  '    while (busy < 100 && !rd(gOwner.rsc_window, kRscTcsOffset + gOwner.layout.tcs_stride * kRscTcs + gOwner.layout.status)) {++busy; IOSleep(1);}\n'),
 ('    const unsigned finish = qcom_rpmh_finish(&gOwner.layout, kRscTcs, writes, 16);\n    for (unsigned i = 0; i < finish; ++i)\n'
  '        wr(gOwner.rsc_window, kRscTcsOffset + writes[i].offset, writes[i].value);\n    return 0;\n}\n',
  '    const unsigned finish = qcom_rpmh_finish(&gOwner.layout, kRscTcs, writes, 16);\n    for (unsigned i = 0; i < finish; ++i)\n'
  '        wr(gOwner.rsc_window, kRscTcsOffset + writes[i].offset, writes[i].value);\n'
  '    printf("FUXI_MODEM: the proxy vote %s: cx %u mss %u xo %s, attempt %u, waited %u ms for the TCS\\n", done ? "completed" : "did NOT complete",\n'
  '           cx_index, mss_index, xo_found ? "3" : "not in the database", attempt + 1, busy);\n'
  '    if (done) return 0;\n    }\n    return 0;   /* as before: the modem is started anyway, the line above tells */\n}\n')]
n = 0; seen = set()
for root in sys.argv[1:]:
    for p in pathlib.Path(root).rglob('FuxiModemProbe.cpp'):
        if p.resolve() in seen or not p.is_file(): continue
        seen.add(p.resolve()); s = p.read_text(); c = [s.count(a) for a, _ in E]
        if c != [1, 1, 1]: print('i17-bb11: skip', p, c); continue
        for a, b in E: s = s.replace(a, b)
        p.write_text(s); n += 1; print('i17-bb11:', p)
assert n, 'FuxiModemProbe.cpp not patched'
