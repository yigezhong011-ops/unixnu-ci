#!/usr/bin/env python3
"""i17-bb17.py DEVICE...: the boot-time GPU addon install reports what it did, and replaces a file it cannot overwrite (Claude 12-18).
From 08:49 on 12-18 every image whose trust cache held only a new driver (nm17k6/k7a/k7b, bb14 or bb15) had NativeAdrenoMetal rejected by
AMFI 48 times, while an image trusting both the old nm17k5 and the new hash loaded a driver without the new driver's log line: the file
under /private/var/ngpu stayed the nm17k5 one, so native_gpu_addon_write() failed silently (only a counter nobody prints).
Now each failed file is logged with its error, a failed overwrite is retried once after unlinking the old file (unlink syscall on the same
user scratch page native_gpu_addon_parents() uses for mkdir), and one summary line gives files/written/same/failed/error.
Patches device/patches/xnu/zzy-native-gpu-addon-mount.patch and fixes both hunk headers."""
import pathlib, re, sys
A = ('+		if (!error) {\n'
     '+			error = native_gpu_addon_write(path, data, size, mode, ctx);\n'
     '+			if (error == ENOENT && !(error = native_gpu_addon_parents(p, scratch, path))) {\n'
     '+				error = native_gpu_addon_write(path, data, size, mode, ctx);\n'
     '+			}\n'
     '+		}\n')
B = A + ('+		if (error > 0) {   /* i17-bb17: say why, then replace the file once (unlink, write again) */\n'
         '+			int first = error;\n'
         '+			struct unlink_args gone = {.path = scratch + 0xc00};\n'
         '+			int32_t gone_result = 0;\n'
         '+			int gone_error = copyout(path, gone.path, strlen(path) + 1);\n'
         '+			if (!gone_error) {\n'
         '+				gone_error = unlink(p, &gone, &gone_result);\n'
         '+			}\n'
         '+			if (!gone_error) {\n'
         '+				error = native_gpu_addon_write(path, data, size, mode, ctx);\n'
         '+			}\n'
         '+			printf("fuxi addon: %s write error %d, unlink %d, again %d\\n", path, first, gone_error, error);\n'
         '+		}\n')
C = ('+		at += (packed + 7) & ~7ULL;\n'
     '+	}\n'
     '+}\n')
D = ('+		at += (packed + 7) & ~7ULL;\n'
     '+	}\n'
     '+	printf("fuxi addon: files %d written %d same %d failed %d error %d\\n", native_gpu_addon_files, native_gpu_addon_written,\n'
     '+	    native_gpu_addon_same, native_gpu_addon_failed, native_gpu_addon_error);\n'
     '+}\n')
done = 0
for root in sys.argv[1:]:
    for p in pathlib.Path(root).rglob('zzy-native-gpu-addon-mount.patch'):
        s = p.read_text()
        if 'i17-bb17' in s: continue
        assert s.count(A) == 1 and s.count(C) == 1, (p, s.count(A), s.count(C))
        n = (B.count('\n') - A.count('\n')) + (D.count('\n') - C.count('\n'))
        s = s.replace(A, B).replace(C, D)
        h1 = '@@ -7193,6 +7193,321 @@'; h2 = '@@ -7251,6 +7566,7 @@'
        assert s.count(h1) == 1 and s.count(h2) == 1, p
        s = s.replace(h1, '@@ -7193,6 +7193,%d @@' % (321 + n)).replace(h2, '@@ -7251,6 +%d,7 @@' % (7566 + n))
        p.write_text(s); done += 1; print('i17-bb17:', p, '+%d lines' % n)
assert done, 'no zzy-native-gpu-addon-mount.patch found'
