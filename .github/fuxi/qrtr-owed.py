#!/usr/bin/env python3
"""qrtr-owed.py ROOT... : the modem link no longer loses the control packets it owes (Claude 12-17; the same cure as iola1999/hackios-xnu-kernel 9568597, qrtr_pending_resumes). Runs after qrtr-stall.py.

Seen (COM3, 8 of 22 iOS 17 boots): 40-60 s after power-up the modem stops returning GLINK buffers ("done" frozen at 460-690, every remote intent
held), no QMI request gets in any more and CommCenter resets the radio every 26.2 s. The NAS service stops answering first.
In the code: a DATA packet with confirm_rx makes us owe a RESUME_TX (Linux net/qrtr/af_qrtr.c, qrtr_send_resume_tx). qrtr_receive sent it
once and ignored the result, so a moment without a free intent lost it and the modem's sender waits for ever. DEL_CLIENT had the same hole.
A bridge request the link refused was also kept in the one-packet hold AND reported as refused, so it went out twice, outside the credit.
Now: 1. owed RESUME_TX / DEL_CLIENT packets are queued and sent on the next poll; 2. bridge requests leave 6 intents free for control packets and for the
RMTFS/TFTP answers the modem may be waiting for; 3. the bridge retries its own packets, they are not held; 4. forged credit after 5 s, not 0.3 s."""
import sys
from pathlib import Path

H = [('    uint32_t flows_recovered;\n',
      '    uint32_t flows_recovered;\n'
      '    /* Control packets the link refused: sent again on the next poll (fuxi 12-17, qrtr-owed.py). */\n'
      '    struct qrtr_owed {\n        uint32_t src_port, node, port, type;\n        uint8_t body[20];\n    } owed[QRTR_MAX_OWED];\n'
      '    uint32_t owed_count, owed_total, owed_lost;\n'),
     ('void qrtr_flow_tick(struct qrtr_state *q, uint32_t now_ms);\n',
      'void qrtr_flow_tick(struct qrtr_state *q, uint32_t now_ms);\n/* Sends the control packets the link refused earlier, oldest first. */\nvoid qrtr_flush_owed(struct qrtr_state *q);\n')]
C = [('#define QRTR_FLOW_STALL_MS 300u\n', '#define QRTR_FLOW_STALL_MS 5000u\n'),
     ('/* Our credit is back: the peer asked for a RESUME_TX',
      'static void qrtr_owe(struct qrtr_state *q, uint32_t src_port, uint32_t node, uint32_t port, uint32_t type, const void *body)\n{\n'
      '    q->owed_total++;\n'
      '#ifdef KERNEL\n'
      '    if (q->owed_total <= 64u) printf("COACHZ qrtr: owed type %u from port %u to %u:%u (%u waiting)\\n", type, src_port, node, port, q->owed_count);\n'
      '#endif\n'
      '    if (q->owed_count >= QRTR_MAX_OWED) {\n        q->owed_lost++;\n        return;\n    }\n'
      '    struct qrtr_owed *o = &q->owed[q->owed_count++];\n'
      '    o->src_port = src_port;\n    o->node = node;\n    o->port = port;\n    o->type = type;\n    memcpy(o->body, body, sizeof o->body);\n}\n\n'
      'void qrtr_flush_owed(struct qrtr_state *q)\n{\n'
      '    uint32_t sent = 0;\n'
      '    while (sent < q->owed_count) {\n'
      '        const struct qrtr_owed *o = &q->owed[sent];\n'
      '        if (qrtr_send_from(q, o->src_port, o->node, o->port, o->type, o->body, sizeof o->body)) break;\n'
      '        if (o->type == QRTR_TYPE_RESUME_TX) q->resumes_sent++;\n'
      '        sent++;\n    }\n'
      '    if (!sent) return;\n'
      '    for (uint32_t i = sent; i < q->owed_count; i++) q->owed[i - sent] = q->owed[i];\n'
      '    q->owed_count -= sent;\n'
      '#ifdef KERNEL\n'
      '    if (q->owed_total <= 64u) printf("COACHZ qrtr: %u owed control packets went out, %u waiting\\n", sent, q->owed_count);\n'
      '#endif\n}\n\n'
      '/* Our credit is back: the peer asked for a RESUME_TX'),
     ('    if (result == 0) q->resumes_sent++;\n', '    if (result == 0) q->resumes_sent++;\n    else qrtr_owe(q, our_port, peer_node, peer_port, QRTR_TYPE_RESUME_TX, body);\n')]
GH = [('/* Queues one message on an open channel', '/* Free remote intents; *fits says whether one of them takes length bytes. */\nunsigned modem_glink_free(const ModemGlinkChannel *c, uint32_t length, int *fits);\n/* Queues one message on an open channel')]
GC = [('int modem_glink_send(ModemGlink *g,',
       'unsigned modem_glink_free(const ModemGlinkChannel *c, uint32_t length, int *fits)\n{\n    unsigned n = 0;\n    *fits = 0;\n'
       '    for (unsigned k = 0; k < MODEM_GLINK_MAX_REMOTE_INTENTS; ++k) {\n        if (!c->remote[k].valid || c->remote[k].busy) continue;\n'
       '        ++n;\n        if (c->remote[k].size >= length) *fits = 1;\n    }\n    return n;\n}\n\nint modem_glink_send(ModemGlink *g,')]
M = [('    if (!link->channel) return -1;\n    const int result = modem_glink_send(&link->glink, link->channel, data, length);\n    if (result == ModemGlinkAgain) {\n',
      '    if (!link->channel) return -1;\n'
      '    /* fuxi 12-17 (qrtr-owed.py): local ports from 0x4100 are the CommCenter bridge (CBQ_PORT_BASE). Its requests are many and it retries them\n'
      '       itself: they never take the last intents, which the RESUME_TX and the RMTFS/TFTP answers need, and they are not held here (a held packet\n'
      '       that is also reported as refused goes out twice). Type 1 is DATA. */\n'
      '    const int bridge = src_port >= 0x4100u && ((const uint8_t *)data)[4] == 1u;\n'
      '    if (bridge) {\n'
      '        int fits = 0;\n'
      '        const unsigned room = modem_glink_free(link->channel, length, &fits);\n'
      '        if (fits && room <= 6u) {\n            link->tx_again++;\n            return -1;\n        }\n    }\n'
      '    const int result = modem_glink_send(&link->glink, link->channel, data, length);\n'
      '    if (result == ModemGlinkAgain) {\n        if (bridge) {\n            link->tx_again++;\n            return -1;\n        }\n'),
     ('    qrtr_flow_tick(&link->qrtr, fuxi_modem_now_ms());   /* ljhhkx529 059b3efe: stalled credit comes back */\n    modem_glink_poll(&link->glink);\n',
      '    qrtr_flow_tick(&link->qrtr, fuxi_modem_now_ms());   /* ljhhkx529 059b3efe: stalled credit comes back */\n    modem_glink_poll(&link->glink);\n'
      '    if (link->qrtr.owed_count) {   /* qrtr-owed.py: only when an intent is free, the poll runs far more often than the modem answers */\n'
      '        int fits = 0;\n        if (modem_glink_free(link->channel, 64u, &fits) && fits) qrtr_flush_owed(&link->qrtr);\n    }\n')]
DEL_OLD = 'int qrtr_send_del_client('
n = {}
def patch(p, pairs):
    s = p.read_text()
    if 'qrtr-owed' in s or 'modem_glink_free' in s or 'qrtr_owe(' in s: print(p, ': already'); return
    for o, w in pairs:
        assert s.count(o) == 1, (str(p), o[:70], s.count(o)); s = s.replace(o, w, 1)
    if p.name == 'modem_qrtr.c':
        i = s.index(DEL_OLD); j = s.index('\n}\n', i); body = s[i:j + 3]
        import re
        m = re.search(r'    return qrtr_send_from\(q, ([^,]+), ([^,]+), ([^,]+), QRTR_TYPE_DEL_CLIENT, (\w+), sizeof \4\);\n', body) or re.search(r'    return qrtr_send\(q, ([^,]+), ([^,]+), QRTR_TYPE_DEL_CLIENT, (\w+), sizeof \3\);\n', body)
        assert m, body
        g = m.groups(); src, node, port, buf = g if len(g) == 4 else ('QRTR_PORT_CTRL',) + g
        new = body.replace(m.group(0), m.group(0).replace('return ', 'const int result = ') + '    if (result) qrtr_owe(q, %s, %s, %s, QRTR_TYPE_DEL_CLIENT, %s);\n    return result;\n' % (src, node, port, buf))
        s = s[:i] + "static void qrtr_owe(struct qrtr_state *q, uint32_t src_port, uint32_t node, uint32_t port, uint32_t type, const void *body);\n" + new + s[j + 3:]
    if p.name == 'modem_qrtr.h':
        k = s.index('#define QRTR_TX_FLOW_LOW '); s = s[:k] + '#define QRTR_MAX_OWED 64u\n' + s[k:]
    p.write_text(s); n[p.name] = n.get(p.name, 0) + 1; print(p, ': patched')
for root in sys.argv[1:]:
    for name, pairs in (('modem_qrtr.h', H), ('modem_qrtr.c', C), ('ModemGlink.h', GH), ('ModemGlink.c', GC), ('fuxi_modem.c', M)):
        for p in sorted(Path(root).rglob(name)): patch(p, pairs)
print(n); assert len(n) == 5 or not n, n
