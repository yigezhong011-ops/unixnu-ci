#!/usr/bin/env python3
"""i17-bb12.py ROOT...: the modem is restarted after it crashed (Claude 12-17, asked for by the user).
12 of 41 boots of 12-17 ended with the modem's fatal bit 30-45 s after the start, and the modem stayed dead for the rest of the boot.
The order is Linux's (remoteproc recovery; qcom_q6v5_pas.c, qcom_q6v5.c): the crash reason, the dead modem's SMEM lock released,
load_state off, PAS shutdown, then load, load_state on, reset, ready, GLINK and QRTR from the start. The bridge forgets the old
modem's services, clients and queued requests, and CommCenter is ended once so launchd starts it again and it runs its own bring-up
against the new modem. At most 3 restarts per boot; boot-arg mssr=0 turns it off."""
import pathlib, sys

def sub(s, a, b, what):
    assert s.count(a) == 1, (what, s.count(a))
    return s.replace(a, b)

def probe(s):
    s = sub(s, 'int stepQmpLoadState()\n{\n', 'int stepQmpLoadState(const char *message = kLoadStateMessage)\n{\n', 'qmp sig')
    s = sub(s, 'qcom_qmp_send(&gOwner.qmp, kLoadStateMessage)', 'qcom_qmp_send(&gOwner.qmp, message)', 'qmp send')
    s = sub(s, 'void serviceLink()\n{\n', r'''int waitReady();   /* defined below */

int endCommCenter(void *proc, void *count)
{
    const char *name = proc_name_address(proc);
    if (name && !strcmp(name, "CommCenter")) {
        fuxi_ssr_signal(proc, 9);   /* SIGKILL */
        ++*static_cast<unsigned *>(count);
    }
    return 0;   /* PROC_RETURNED: go on */
}

/* One restart of a crashed modem. Runs on the owner thread, so nothing else touches the link while it is taken apart. */
int restartModem(unsigned number)
{
    printf("FUXI_SSR: restart %u begins\n", number);
    readCrashReason();
    /* The dead modem may hold the SMEM lock (Linux: qcom_smem_bust_hwspin_lock_by_host); the owner word is the host + 1. */
    if (rd(gOwner.mutex_window, 0) == kModemPid + 1u) {
        wr(gOwner.mutex_window, 0, 0);
        printf("FUXI_SSR: the SMEM lock was the modem's and is released\n");
    }
    /* qcom_q6v5_pas.c, qcom_pas_stop: this modem is decrypt_shutdown, the secure world refuses the shutdown while it works on the
     * crashed image, so it is asked again every 100 ms, 50 times at most. Then the device tree blob, then load_state off. */
    unsigned tries = 0;
    bool stopped = false;
    for (; tries <= 50 && !stopped; ++tries) {
        if (tries) IOSleep(100);
        const ScmResult off = secureCall(QCOM_SCM_PAS_SHUTDOWN, qcom_scm_args(1, 0, 0, 0), fuxi_modem_pas_id(FuxiModemPasImageModem), 0, 0, 0);
        stopped = fuxi_modem_scm_ok(off.x0, off.x1);
        if (!tries || stopped || tries == 50)
            printf("FUXI_SSR: modem shutdown try %u answers %u/%u\n", tries, static_cast<uint32_t>(off.x0), static_cast<uint32_t>(off.x1));
    }
    if (!stopped) return -4;
    const ScmResult dtb_off = secureCall(QCOM_SCM_PAS_SHUTDOWN, qcom_scm_args(1, 0, 0, 0), fuxi_modem_pas_id(FuxiModemPasImageDtb), 0, 0, 0);
    printf("FUXI_SSR: dtb shutdown answers %u/%u\n", static_cast<uint32_t>(dtb_off.x0), static_cast<uint32_t>(dtb_off.x1));
    if (stepQmpLoadState("{class: image, res: load_state, name: modem, val: off}")) printf("FUXI_SSR: load_state off was not taken\n");
    releaseImage(gOwner.modem);
    releaseImage(gOwner.dtb);
    int rc = stepFirmware();
    if (!rc) rc = stepPasLoad();      /* shuts both PAS images down first */
    if (rc) return rc;
    /* The stopped modem's ready and fatal bits are still in its item: the wait below must see the new modem's. */
    if (gOwner.smp2p.in) {
        const int in = qcom_smp2p_find_in(&gOwner.smp2p, "slave-kernel");
        if (in >= 0) {
            gOwner.smp2p.in[5 + 5 * in + 4] = 0;
            __asm__ volatile("dsb sy" ::: "memory");
        }
    }
    gOwner.fatal = false;
    gOwner.handover = false;
    gOwner.smp2p_ready = 0;
    gOwner.glink_up = false;
    gOwner.crash_reason_read = false;
    gOwner.last_glink_rx = 0;
    rc = stepQmpLoadState();
    if (rc) return rc;
    (void)stepIpaHw();
    rc = stepPasStart();
    if (!rc) rc = waitReady();
    releaseImage(gOwner.modem);
    releaseImage(gOwner.dtb);
    if (rc) return rc;
    printf("FUXI_SSR: the modem is ready again\n");
    coachz_baseband_restart();
    rc = stepGlink();
    if (!rc) rc = stepAdapter();
    if (!rc) rc = waitLink();
    if (rc) return rc;
    setStage(kStUp);
    return 0;
}

void serviceLink()
{
    unsigned restarts = 0, endAt = 0, want = 1;
    (void)PE_parse_boot_argn("mssr", &want, sizeof want);
''', 'serviceLink')
    s = sub(s, '''            gOwner.last_glink_rx = status.glink_rx_messages;
            syncStats();
        }
    }
}
''', '''            gOwner.last_glink_rx = status.glink_rx_messages;
            syncStats();
        }
        if (want && gOwner.fatal && restarts < 3) {
            ++restarts;
            endAt = 0;
            const int rc = restartModem(restarts);
            printf("FUXI_SSR: restart %u %s (%d) at %u s\\n", restarts, rc ? "FAILED" : "done, the link is up", rc, second);
            if (rc) {
                restarts = 3;   /* a half-started modem is left alone; the rest of the phone does not depend on it */
            } else {
                endAt = second + 4;   /* the new modem announces its services first */
            }
            clock_interval_to_deadline(1, kSecondScale, &next_report);
        }
        if (endAt && second >= endAt) {
            endAt = 0;
            unsigned ended = 0;
            proc_iterate(1 /* PROC_ALLPROCLIST */, endCommCenter, &ended, nullptr, nullptr);
            printf("FUXI_SSR: CommCenter ended %u time(s) at %u s, launchd starts it again\\n", ended, second);
        }
    }
}
''', 'loop end')
    s = sub(s, 'extern "C" void fuxi_modem_poll(void);\n', 'extern "C" void fuxi_modem_poll(void);\nextern "C" void coachz_baseband_restart(void);\n'
            'extern "C" int proc_iterate(unsigned flags, int (*callout)(void *, void *), void *arg, int (*filter)(void *, void *), void *filterarg);\n'
            'extern "C" const char *proc_name_address(void *p);\nextern "C" void fuxi_ssr_signal(void *p, int signum) __asm__("_psignal");   /* bsd/kern/kern_sig.c */\n', 'externs')
    return s

def bridge(s):
    s = sub(s, '  static bool lpm_armed_once;\n', '', 'lpm static')
    s = sub(s, 'static void bb_sahara_restart(void)\n{\n', 'static bool lpm_armed_once;   /* i17-bb12: cleared with a restarted modem */\nstatic void bb_sahara_restart(void)\n{\n', 'lpm file')
    s = sub(s, 'extern "C" void coachz_baseband_new_server(', r'''/* i17-bb12: the modem was restarted. Its services, its clients and every request queued for the old one are gone; the
   published services, the locks and the buffers stay. The state is what it was before the first service was announced. */
extern "C" void coachz_baseband_restart(void)
{
  if (!bb_lock) return;
  IOLockLock(bb_lock);
  while (bb_tx_count) {
    IOFreeData(bb_txq[bb_tx_head].data, bb_txq[bb_tx_head].len);
    bb_tx_head = (bb_tx_head + 1) % BB_TX;
    bb_tx_count--;
  }
  cbq_init(&bb_qmux);
  bzero(bb_pdp_clients, sizeof bb_pdp_clients);
  bzero(bb_pdp_owners, sizeof bb_pdp_owners);
  bzero(&bb_data, sizeof bb_data);
  bb_data_slot[0] = bb_data_slot[1] = -1;
  bb_esim_slot = bb_ssctl_slot = bb_uim_slot = bb_dms_slot = bb_serving_slot = bb_signal_slot = bb_reg_slot = -1;
  bzero(&bb_ssctl, sizeof bb_ssctl);
  bzero(&bb_uim, sizeof bb_uim);
  bzero(&bb_dms, sizeof bb_dms);
  bzero(&bb_serving, sizeof bb_serving);
  bzero(&bb_signal, sizeof bb_signal);
  bzero(&bb_reg, sizeof bb_reg);
  bzero(&bb_radio, sizeof bb_radio);
  bb_session_tries = bb_session_at = bb_uim_seq = bb_uim_seq_at = bb_uim_poll_at = bb_uim_poll_count = bb_uim_ready = 0;
  bb_radio_next = bb_radio_tries = bb_reg_tries = 0;
  bb_reg_step = 0;
  bb_reg_next_ms = 0;
  bb_reg_kick = 0;
  bb_lpm_pending = bb_lpm_step = bb_lpm_tried = 0;
  lpm_armed_once = false;
  bb_online_state = bb_post_online_state = 0;
  bb_iccid_known = bb_imsi_known = bb_act_known = 0;
  bzero(bb_sim_reads, sizeof bb_sim_reads);
  bb_boot_image_sent = false;
  cbc_init(&bb_control);
  for (uint32_t c = 0; c < CBH_PUBLISHED; c++) bb_flush(c);
  IOLockUnlock(bb_lock);
  printf("FUXI_SSR: the bridge forgot the old modem\n");
}

extern "C" void coachz_baseband_new_server(''', 'bridge restart') if s.count('extern "C" void coachz_baseband_new_server(') == 1 else s
    return s

done = {'FuxiModemProbe.cpp': 0, 'coachz_baseband.cpp': 0}
seen = set()
for root in sys.argv[1:]:
    for name, f in (('FuxiModemProbe.cpp', probe), ('coachz_baseband.cpp', bridge)):
        for p in pathlib.Path(root).rglob(name):
            if p.resolve() in seen or not p.is_file(): continue
            seen.add(p.resolve()); s = p.read_text()
            if name == 'FuxiModemProbe.cpp' and 'the proxy vote %s' not in s: print('i17-bb12: skip', p); continue
            if name == 'coachz_baseband.cpp' and 'bb_post_online_state' not in s: print('i17-bb12: skip', p); continue
            t = f(s)
            p.write_text(t); done[name] += 1; print('i17-bb12:', p)
            if name == 'coachz_baseband.cpp': assert 'coachz_baseband_restart(void)' in t
assert all(done.values()), done
