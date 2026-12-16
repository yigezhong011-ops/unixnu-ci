  static uint8_t bb_wda_copy[256];
  static uint32_t bb_wda_clamp_on = 2u, bb_wda_clamps;
  if (bb_wda_clamp_on == 2u && !PE_parse_boot_argn("fuxi-wda-clamp", &bb_wda_clamp_on, sizeof bb_wda_clamp_on)) bb_wda_clamp_on = 1u;
  if (bb_wda_clamp_on && r.service == CBD_SVC_WDA && r.len <= sizeof bb_wda_copy) {
    uint32_t before[4];
    memcpy(bb_wda_copy, sdu, r.len);
    const uint32_t changed = cbd_wda_clamp(bb_wda_copy, r.len, before);
    if (changed) {
      sdu = bb_wda_copy;
      if (bb_wda_clamps++ < 8)
        printf("COACHZ baseband: WDA set data format from host clamped (mask %#x): ul %#x dl %#x dl_datagrams %#x dl_size %#x -> %u %u %u %u\n",
               changed, before[0], before[1], before[2], before[3], CBD_DAP_QMAP, CBD_DAP_QMAP, CBD_DL_MAX_DATAGRAMS, CBD_DL_MAX_SIZE);
    }
  }
