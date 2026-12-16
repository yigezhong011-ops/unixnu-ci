/* Claude 2026-12-17: one switch for the five IPA steps (iOS 27: sheng-ipa-fw, fuxi-ipa-hs, fuxi-ipa-smp2p, sheng-ipa-hw,
 * fuxi-ipa-data, always set together). The boot arguments are at their 994-byte limit, so they are on; ipa17=0 turns all off. */
#ifndef FUXI_IPA17_H
#define FUXI_IPA17_H
#ifdef __cplusplus
extern "C" boolean_t PE_parse_boot_argn(const char *, void *, int);
#else
extern int PE_parse_boot_argn(const char *, void *, int);
#endif
static inline int fuxi_ipa17_arg(void *value, int size)
{
    unsigned on = 1;
    (void)size;
    if (!PE_parse_boot_argn("ipa17", &on, sizeof on)) on = 1;
    *(unsigned *)value = on ? 1u : 0u;
    return 1;
}
#endif
