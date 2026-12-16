  /* 12-11, ported from breezeczz/unixnu-xigua (BSD-2-Clause-Patent, coachz_baseband.cpp): CommCenter's RFS sync is MFSE (0x2c)
     message 0x0020; answered "nothing to sync" (error 0x1f with TLV 0x11 = 0x1f) it completes, unanswered its 9 s watchdog
     requests a HardReset ("Remote FSSync Error", cc7). MFSE 0x0800 is answered with success. */
  if (r.service == 0x2cu && (message == 0x0020u || message == 0x0800u)) {
    const bool mfse_sync = message == 0x0020u;
    static const uint8_t kNoSync[7] = { 0x11, 4, 0, 0x1f, 0, 0, 0 };
    const uint32_t n = cbq_private_answer(sdu, r.service, r.cid, mfse_sync ? 0x1fu : 0u,
                                          mfse_sync ? kNoSync : nullptr, mfse_sync ? 7u : 0u, bb_out, sizeof bb_out);
    if (n) bb_push(channel, bb_out, n);
    static uint32_t mfse_seen;
    if (mfse_seen++ < 8) printf("COACHZ baseband: MFSE message 0x%x answered (%s)\n", message, mfse_sync ? "RFS sync: nothing to sync" : "ok");
    return 1;
  }
