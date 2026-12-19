#!/usr/bin/env python3
"""i17-bb27-txdiag.py ROOT...: diagnostic only (Claude 12-19). One line per QMI frame the bridge hands to the link:
COACHZ txdiag: sent|refused node N port P local L txn T msg 0xM len B rc R t MS
The first 800 frames are all printed, later only refusals at powers of two. Question it answers: in the boots that end with
CommCenter re-opening sahara, the CommCenter requests that never got an answer -- did they go out on the link or not?
Applied after i17-bb26-rails.py. No behaviour change."""
import pathlib, sys
A = ('    const int sent_rc = bb_send(batch[i].local_port, batch[i].node, batch[i].port, batch[i].data, batch[i].len);\n'
     '    bb_dms2e_note(sent_rc == 0 ? "sent" : "refused", batch[i].local_port, batch[i].data, batch[i].len, sent_rc);\n')
B = A + ('    {\n'
     '      /* i17-bb27 diagnostic: every frame that reaches the link, sent or refused */\n'
     '      static uint32_t txdiag_n, txdiag_late_refused;\n'
     '      const uint8_t *d = (const uint8_t *)batch[i].data;\n'
     '      bool print = batch[i].len >= 5u && txdiag_n < 800u;\n'
     '      if (!print && sent_rc && batch[i].len >= 5u) { ++txdiag_late_refused; print = !(txdiag_late_refused & (txdiag_late_refused - 1u)); }\n'
     '      if (print) {\n'
     '        txdiag_n++;\n'
     '        printf("COACHZ txdiag: %s node %u port %u local %u txn %u msg 0x%x len %u rc %d t %u\\n", sent_rc ? "refused" : "sent",\n'
     '               (unsigned)batch[i].node, (unsigned)batch[i].port, (unsigned)batch[i].local_port, (unsigned)(d[1] | d[2] << 8),\n'
     '               (unsigned)(d[3] | d[4] << 8), (unsigned)batch[i].len, sent_rc, (unsigned)bb_now_ms());\n'
     '      }\n'
     '    }\n')
n = 0; seen = set()
for root in sys.argv[1:]:
    for p in pathlib.Path(root).rglob('coachz_baseband.cpp'):
        if p.resolve() in seen or not p.is_file(): continue
        seen.add(p.resolve()); s = p.read_text()
        if s.count(A) != 1: print('i17-bb27-txdiag: skip', p, s.count(A)); continue
        p.write_text(s.replace(A, B)); n += 1; print('i17-bb27-txdiag:', p)
assert n, 'coachz_baseband.cpp not patched'
