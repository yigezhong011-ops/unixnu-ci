#!/usr/bin/env python3
"""i17-bb16.py GOP_DIR: USB screenshots show the surface on screen under direct scanout (Claude 12-18, asked for by the user).
usbShotCapture() reads the GOP boot framebuffer. With direct scanout the panel scans a GPU surface (directSlots[shownSlot]), so every
shot of 12-17/12-18 was one flat black picture (identical size for the desk and both wake shots of a boot the user saw lit).
GopFramebuffer 96c1834 already has native_legacy_direct_snapshot() -> snapshotLocked(), which copies the shown slot into the boot
framebuffer (pinning the slot meanwhile) and returns at once when direct scanout is off; nothing calls it. gop-shot-direct.py (12-04)
patched device/ios17/submodule-patches/GopFramebuffer.patch, which grandslam no longer applies. This calls it at the top of
usbShotCapture() in the file that is built."""
import pathlib, sys
p = pathlib.Path(sys.argv[1]) / 'NativeLegacyDisplay.cpp'; s = p.read_text()
A = 'namespace {\nstruct UsbShot {'
B = ('extern "C" void native_legacy_direct_snapshot(void);   /* i17-bb16: defined at the end of this file */\n' + A)
C = '    const UsbShot &s=*static_cast<const UsbShot *>(cookie);\n'
D = '    native_legacy_direct_snapshot();   /* i17-bb16: under direct scanout, copy the shown surface into the boot framebuffer first */\n' + C
assert s.count(A) == 1 and s.count(C) == 1, (s.count(A), s.count(C))
p.write_text(s.replace(A, B).replace(C, D)); print('i17-bb16:', p)
