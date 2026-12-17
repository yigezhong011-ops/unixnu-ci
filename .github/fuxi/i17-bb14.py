#!/usr/bin/env python3
"""i17-bb14.py ROOT...: after a modem restart the IPA handshake says the microcontroller is already loaded (Claude 12-18).
i17-bb13 restarted a crashed modem once (12-17 22:18), but the new modem died a few seconds later in ipa_hwp_init.c:422, the IPA
microcontroller not answering. INIT_MODEM_DRIVER (0x21) always carried skip_uc_load = 0. Linux (drivers/net/ipa/ipa_qmi.c:
ipa_qmi_init_modem_request, req.skip_uc_load = ipa->uc_loaded; comment above ipa_qmi_ready: zero for an initial boot, non-zero for a
subsequent (SSR) boot) tells a restarted modem not to load the microcontroller again, because it kept running. Here the flag is set
when the first modem's DRIVER_INIT_COMPLETE (0x35) has been answered (the modem sends it once it has loaded the microcontroller) and
lives outside the link, which a restart clears. The first boot sends 0 as before."""
import pathlib, sys

def sub(s, a, b, what):
    assert s.count(a) == 1, (what, s.count(a))
    return s.replace(a, b)

def modem(s):
    s = sub(s, '#include "fuxi_servreg.h"\n', '#include "fuxi_servreg.h"\n\n'
            '/* i17-bb14: the IPA microcontroller was loaded by an earlier modem; kept across modem restarts (the link is cleared). */\n'
            'static int fuxi_ipa_uc_loaded;\n', 'static')
    s = sub(s, '                        ci_on_driver_init_complete_answered(&link->ipa_hs);\n',
            '                        ci_on_driver_init_complete_answered(&link->ipa_hs);\n'
            '                        fuxi_ipa_uc_loaded = 1;   /* i17-bb14 */\n', '0x35')
    s = sub(s, 'ci_init_driver_req_v55(req, sizeof req, ++link->ipa_txn, 0u, 0);',
            'ci_init_driver_req_v55(req, sizeof req, ++link->ipa_txn, 0u, fuxi_ipa_uc_loaded);', '0x21 flag')
    s = sub(s, 'printf("FUXI_MODEM: the ipa handshake sent 0x0021 (INIT_MODEM_DRIVER v5.5, %zu B) to %u:%u\\n",\n                       n, ',
            'printf("FUXI_MODEM: the ipa handshake sent 0x0021 (INIT_MODEM_DRIVER v5.5, %zu B, skip_uc_load %d) to %u:%u\\n",\n                       n, fuxi_ipa_uc_loaded, ', '0x21 log')
    return s

done = 0; seen = set()
for root in sys.argv[1:]:
    for p in pathlib.Path(root).rglob('fuxi_modem.c'):
        if p.resolve() in seen or not p.is_file(): continue
        seen.add(p.resolve()); s = p.read_text()
        if 'ci_init_driver_req_v55(' not in s: print('i17-bb14: skip', p); continue
        p.write_text(modem(s)); done += 1; print('i17-bb14:', p)
assert done, 'fuxi_modem.c not found'
