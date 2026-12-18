#!/usr/bin/env python3
"""i17-sig-poll.py DEVICE (Claude 12-18, i17-bb24): keep asking the signal after the modem registered.
bb_register_step() stopped all NAS polling once the serving system read registered. On boots where every signal answer before that
was error 74 (INFO_UNAVAILABLE), CommCenter never got one signal indication and the status bar stayed empty although the modem was
registered (12-18: 3 of 12 boots showed bars; those were exactly the boots with an error-0 signal answer before registration).
Now, registered: once Config Signal Info (NAS 0x50, no TLVs = the modem's default thresholds) so the modem measures and reports, then
every 3 s Get Signal Info (0x4f) and Get Serving System (0x24); their answers already go to CommCenter as 0x51 / 0x24 indications."""
import sys
from pathlib import Path
p = Path(sys.argv[1]) / 'package' / 'coachz_baseband.cpp'; s = p.read_text()
old = '''  if (bb_radio.have_serving && bb_radio.reg_state == CBN_REG_REGISTERED) {
    if (bb_reg_step != 2u) {
      bb_reg_step = 2u;
      bb_radio_log();
      printf("COACHZ register: the modem is registered\\n");
    }
    return;
  }
'''
new = '''  if (bb_radio.have_serving && bb_radio.reg_state == CBN_REG_REGISTERED) {
    if (bb_reg_step != 2u) {
      bb_reg_step = 2u;
      bb_radio_log();
      printf("COACHZ register: the modem is registered\\n");
      /* i17-bb24: Config Signal Info (0x50) with no TLVs, so the modem measures and reports with its default thresholds */
      const uint32_t c = cbn_build_request(sdu, sizeof sdu, ++bb_reg_txn, 0x0050u);
      if (c) bb_queue_tx(port, nas->node, nas->port, sdu, c);
      bb_reg_next_ms = now + 1000u;
      return;
    }
    /* i17-bb24: registered, keep asking every 3 s; the answers reach CommCenter as 0x51 / 0x24 indications */
    if (now < bb_reg_next_ms) return;
    bb_reg_next_ms = now + 3000u;
    uint32_t k = cbn_build_request(sdu, sizeof sdu, ++bb_reg_txn, CBN_NAS_GET_SIGNAL_INFO);
    if (k) bb_queue_tx(port, nas->node, nas->port, sdu, k);
    k = cbn_build_request(sdu, sizeof sdu, ++bb_reg_txn, CBN_NAS_GET_SERVING_SYSTEM);
    if (k) bb_queue_tx(port, nas->node, nas->port, sdu, k);
    return;
  }
'''
assert s.count(old) == 1, s.count(old)
s = s.replace(old, new)
# the 0x50 answer goes through the generic 'answer message 0x%x' print of the reg client; nothing else to route
p.write_text(s); print('i17-sig-poll: registered signal polling on')
