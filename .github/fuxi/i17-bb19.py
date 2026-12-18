#!/usr/bin/env python3
"""i17-bb19.py DEVICE...: a changed GPU addon file is replaced by a new file (unlink, create), never overwritten in place (Claude 12-18).
i17-bb17 showed the install writing nm17k6 over nm17k5 without errors (files 42 written 3 same 39 failed 0), yet AMFI still rejected
NativeAdrenoMetal unless the nm17k5 CDHash was trusted too (w17x: k6 on disk, k5+k6 trusted, loads; w171: k6 trusted only, 48 rejections).
The signature AMFI checks follows the old file, not the new bytes written into the same vnode. A new file gets a new vnode, so a file
whose contents differ is unlinked first (unlink syscall on the user scratch page, as native_gpu_addon_parents() does mkdir).
Runs after i17-bb17.py on device/patches/xnu/zzy-native-gpu-addon-mount.patch and fixes both hunk headers again."""
import pathlib, re, sys
A = ('+			error = native_gpu_addon_write(path, data, size, mode, ctx);\n'
     '+			if (error == ENOENT && !(error = native_gpu_addon_parents(p, scratch, path))) {\n')
B = ('+			{   /* i17-bb19: a file whose contents differ is unlinked first, so the new contents get a new vnode */\n'
     '+				vnode_t old_vp = NULLVP;\n'
     '+				if (!vnode_open(path, FREAD | O_NOFOLLOW, 0, 0, &old_vp, ctx)) {\n'
     '+					int old_same = native_gpu_addon_equal(old_vp, data, size, mode, ctx);\n'
     '+					vnode_close(old_vp, FREAD, ctx);\n'
     '+					if (!old_same) {\n'
     '+						struct unlink_args old_gone = {.path = scratch + 0xc00};\n'
     '+						int32_t old_result = 0;\n'
     '+						int old_error = copyout(path, old_gone.path, strlen(path) + 1);\n'
     '+						if (!old_error) {\n'
     '+							old_error = unlink(p, &old_gone, &old_result);\n'
     '+						}\n'
     '+						printf("fuxi addon: %s changed, unlink %d\\n", path, old_error);\n'
     '+					}\n'
     '+				}\n'
     '+			}\n') + A
done = 0
for root in sys.argv[1:]:
    for p in pathlib.Path(root).rglob('zzy-native-gpu-addon-mount.patch'):
        s = p.read_text()
        if 'i17-bb19' in s: continue
        assert 'i17-bb17' in s, 'run i17-bb17.py first'
        assert s.count(A) == 1, (p, s.count(A))
        n = B.count('\n') - A.count('\n')
        s = s.replace(A, B)
        m1 = re.search(r'@@ -7193,6 \+7193,(\d+) @@', s); m2 = re.search(r'@@ -7251,6 \+(\d+),7 @@', s)
        assert m1 and m2, p
        s = s.replace(m1.group(0), '@@ -7193,6 +7193,%d @@' % (int(m1.group(1)) + n)).replace(m2.group(0), '@@ -7251,6 +%d,7 @@' % (int(m2.group(1)) + n))
        p.write_text(s); done += 1; print('i17-bb19:', p, '+%d lines' % n)
assert done, 'no patched zzy-native-gpu-addon-mount.patch found'
