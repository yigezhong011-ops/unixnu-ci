#!/usr/bin/env python3
"""i17-bb29-qrtr-safe-recov.py ROOT... : stop qrtr_flow_tick (flow recovered) from poisoning the shared GLINK TX FIFO (g2 12-19).
L28a / d27a / d27b / h242 / r26a all show the exact same failure signature:
- Healthy boots (g25a, c232): flow recovered = 0, glink heldMax = 8, sahara = 1.
- Silent-reset boots: flow recovered = 2, glink heldMax = 24..26 (out of 30), sahara = 6..21.
When port 65 (NAS) stalls and stops returning RESUME_TX, qrtr_flow_tick resets f->pending = 0 after 5 s and unleashes
10-packet bursts twice, pinning 24..26 GLINK intents and filling the shared Host->Modem SMEM TX FIFO (ModemGlink.c:534
returns ModemGlinkAgain 169 times with no_intent == 0). That starves VOICE (port 64, sent 0 / refused 113) and triggers
ATCS_TIMEOUT silent reset while Modem->Host RX is still alive.

Fix:
1. fuxi_modem.c: only run qrtr_flow_tick when fewer than 10 remote GLINK intents are held.
2. modem_qrtr.c: recover only 1 probe slot (QRTR_TX_FLOW_HIGH - 1) instead of 0, and set confirm_rx on that probe.
3. ModemGlink.c: log TX FIFO full at powers of two to distinguish TX FIFO backpressure from no_intent.
"""
import pathlib, sys

M_OLD = '    qrtr_flow_tick(&link->qrtr, fuxi_modem_now_ms());   /* ljhhkx529 059b3efe: stalled credit comes back */\n'
M_NEW = (
    '    {\n'
    '        /* i17-bb29: never bypass QRTR backpressure when the modem is already holding >=10 GLINK intents */\n'
    '        unsigned glink_held = 0;\n'
    '        for (unsigned k = 0; k < MODEM_GLINK_MAX_REMOTE_INTENTS; ++k)\n'
    '            if (link->channel->remote[k].valid && link->channel->remote[k].busy) glink_held++;\n'
    '        if (glink_held < 10u)\n'
    '            qrtr_flow_tick(&link->qrtr, fuxi_modem_now_ms());   /* ljhhkx529 059b3efe: stalled credit comes back */\n'
    '    }\n'
)

Q1_OLD = (
    '        f->pending = 0;\n'
    '        f->high_since = 0;\n'
    '        q->flows_recovered++;\n'
)
Q1_NEW = (
    '        /* i17-bb29: release 1 probe slot instead of 10-packet burst so a stalled port cannot fill GLINK TX FIFO */\n'
    '        f->pending = QRTR_TX_FLOW_HIGH - 1u;\n'
    '        f->high_since = 0;\n'
    '        q->flows_recovered++;\n'
)

Q2_OLD = '        confirm_rx = flow->pending == QRTR_TX_FLOW_LOW;\n'
Q2_NEW = (
    '        /* i17-bb29: also ask for RESUME_TX on the single probe packet at QRTR_TX_FLOW_HIGH */\n'
    '        confirm_rx = flow->pending == QRTR_TX_FLOW_LOW || flow->pending == QRTR_TX_FLOW_HIGH;\n'
)

G_OLD = (
    '    if (tx(g, h, 16, (const uint8_t *)data, length)) {\n'
    '        /* Ask the remote to ring us once it has read, so the owner retries then. */\n'
)
G_NEW = (
    '    if (tx(g, h, 16, (const uint8_t *)data, length)) {\n'
    '        /* i17-bb29 diagnostic: distinguish TX FIFO full from no_intent */\n'
    '        static uint32_t tx_fifo_full_n;\n'
    '        ++tx_fifo_full_n;\n'
    '#if defined(KERNEL)\n'
    '        if (!(tx_fifo_full_n & (tx_fifo_full_n - 1u)))\n'
    '            kprintf("FUXI_MODEM: glink tx fifo full (#%u, avail %u, need %u)\\n",\n'
    '                    tx_fifo_full_n, modem_glink_tx_avail(&g->tx), align8(16u + length));\n'
    '#endif\n'
    '        /* Ask the remote to ring us once it has read, so the owner retries then. */\n'
)

def patch(p, pairs, mark):
    s = p.read_text()
    if mark in s:
        print('i17-bb29: already', p)
        return 1
    for old, new in pairs:
        if s.count(old) != 1:
            print('i17-bb29: skip', p, repr(old[:60]), s.count(old))
            return 0
        s = s.replace(old, new, 1)
    p.write_text(s)
    print('i17-bb29: patched', p)
    return 1

n = {'m': 0, 'q': 0, 'g': 0}
seen = set()
for root in sys.argv[1:]:
    for p in sorted(pathlib.Path(root).rglob('fuxi_modem.c')):
        if p.resolve() in seen or not p.is_file(): continue
        seen.add(p.resolve()); n['m'] += patch(p, [(M_OLD, M_NEW)], 'i17-bb29:')
    for p in sorted(pathlib.Path(root).rglob('modem_qrtr.c')):
        if p.resolve() in seen or not p.is_file(): continue
        seen.add(p.resolve()); n['q'] += patch(p, [(Q1_OLD, Q1_NEW), (Q2_OLD, Q2_NEW)], 'i17-bb29:')
    for p in sorted(pathlib.Path(root).rglob('ModemGlink.c')):
        if p.resolve() in seen or not p.is_file(): continue
        seen.add(p.resolve()); n['g'] += patch(p, [(G_OLD, G_NEW)], 'i17-bb29 diagnostic:')

print('i17-bb29:', n)
assert n['m'] and n['q'] and n['g'], n
