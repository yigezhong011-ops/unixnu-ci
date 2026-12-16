#!/usr/bin/env python3
"""Claude 2026-12-17: port-i27-ipa.py ROOT... : the IPA data plane that worked on iOS 27 (unixnu-fuxi ios27-fi-1216, 24A446, same
Xiaomi 13: cellular data, 0 modem fatals in bb20-bb23) onto the iOS 17 tree. Runs right after port-ceb-baseband.py, whose files are the
common ancestor. The files are taken whole from .github/fuxi/i27-ipa/. Everything new is behind boot arguments (sheng-ipa-fw,
fuxi-ipa-hs, fuxi-ipa-smp2p, sheng-ipa-hw, fuxi-ipa-data); without them the modem path is as before.
Not taken: coachz_baseband.cpp's NAS relay and Fake Boot (CommCenter of iOS 27 only); of that file only the WDA clamp."""
import hashlib, pathlib, sys
SRC = pathlib.Path(__file__).parent / 'i27-ipa'
OLD = {l.split()[1]: l.split()[0] for l in (SRC / 'ancestor.sha256').read_text().splitlines() if l.strip()}
pk = sorted({p.parent for r in sys.argv[1:] for p in pathlib.Path(r).rglob('coachz_bb_pdp.cpp') if '.git' not in p.parts})
assert pk, 'no package dir with coachz_bb_pdp.cpp'
FIX = '  const struct cbd_fix f = cbd_endpoint_fix(r.service, sdu, r.len, bb_fix, sizeof bb_fix);\n'
CLAMP = (SRC / 'wda-clamp.inc').read_text()
for d in pk:
    for f in sorted(SRC.iterdir()):
        if f.suffix not in ('.c', '.h', '.cpp'): continue
        t = d / f.name
        if t.exists():
            h = hashlib.sha256(t.read_bytes().replace(b'\r\n', b'\n')).hexdigest()
            assert f.name in OLD and h == OLD[f.name], f'{t}: not the expected ancestor ({h[:12]})'
        t.write_bytes(f.read_bytes())
    t = d / 'coachz_baseband.cpp'; s = t.read_text(); assert s.count(FIX) == 1, 'cbd_endpoint_fix anchor'
    # 12-17: CommCenter reopened the baseband every ~27 s on iOS 17 (21 times in 9 min, modem fatal 0): AppleBasebandManager's
    # FSModuleSync "RFS sync watchdog timer expired", because the bridge refused its MFSE (0x2c) client. iOS 27 fix 6f50fe5.
    BSP = '  // Carrier bundle files (coachz_bb_data.h): accepted and dropped'; assert s.count(BSP) == 1, 'BSP anchor'
    s = s.replace(BSP, (SRC / 'mfse.inc').read_text() + BSP)
    t.write_text(s.replace(FIX, CLAMP + FIX))
    q = d / 'coachz_bb_qmux.h'; x = q.read_text(); PRIV = 'return service >= 0xe1u && service <= 0xeau; }'; assert x.count(PRIV) == 1, 'private service anchor'
    q.write_text(x.replace(PRIV, 'return (service >= 0xe1u && service <= 0xeau) || service == 0x2cu; }'))
    assert (d / 'SmmuBypass.h').exists(), f'{d}: SmmuBypass.h'
    print('i27 ipa:', d)
