#!/usr/bin/env python3
"""fuxi-patch-cc-compat-mount.py PATCH_FILE... : 把"解除 CommCenter 移动数据拦截"的内核挂载逻辑注入
zzy-native-gpu-addon-mount.patch（即 bsd/kern/kern_exec.c 那个大 hunk），复用 native_gpu_addon_mount 原语。

做两处插入（都在同一个 @@ hunk 内，末尾统一调整 +count）：
  1) 在 native_gpu_addon_prepare 之前加两个静态函数：
       native_cc_compat_verify() —— 分块 sha256 已安装的 patched CommCenter，与 ADT
         /chosen/coachz-cellular-compat-sha256 比对；
       native_cc_compat_mount()  —— 仅 sheng-cc-compat=1 时，校验通过后 bindfs union-mount
         /private/var/ngpu/owner-apps/coachz-compat 到 CoreTelephony 的 Support。
  2) 在 native_gpu_addon_prepare 末尾（壁纸挂载之后）调用 native_cc_compat_mount(p, scratch)。
     文件由本函数前面的 native_gpu_addon_install 从 GPU addon 载荷写入，所以挂载时已存在。

安全：任何一步失败（ADT 缺项 / 文件缺失 / sha 不符）只记录状态、跳过挂载，回落到被封的原 CommCenter，
绝不 panic；AMFI 仍按已载入 trust cache 的 cdhash 把关。信号/短信不经过这条 Internet-context 判断。

为什么注入现成 patch 而非单独 .patch：build-xnu-*-baseline.sh 第 2 遍会对每个 patch 跑
git apply --reverse --check；单独 patch 去改另一 patch 新增的代码会破坏后者的 reverse 检查
（见 fuxi-patch-bb-fw-mount.py 的说明）。
"""
import pathlib
import re
import sys

# --- 插入点 1：两个静态函数，放在 native_gpu_addon_prepare 之前 ---
HELPER_ANCHOR = '+static void\n+native_gpu_addon_prepare(proc_t p, user_addr_t scratch)\n+{\n'
HELPER_LINES = [
    '+/* fuxi cellular compat: 把 patched CommCenter(site1 postponement 闸门已翻,0x101043930 tbnz->b)union-mount 到',
    '+ * CoreTelephony 的 Support,解除 iOS 17 拿不到 Apple postponement ticket 时对 Internet context 的拦截。',
    '+ * 开机先用 ADT /chosen/coachz-cellular-compat-sha256 校验安装副本的 sha256 再挂载;AMFI 仍按 trust cache 的 cdhash 把关。',
    '+ * 任何一步失败只记录状态、跳过挂载(回落到被封的原 CommCenter),绝不 panic。仅 sheng-cc-compat=1。*/',
    '+extern int SecureDTLookupEntry(const void *, const char *, void **);',
    '+extern int SecureDTGetProperty(const void *, const char *, void const **, unsigned int *);',
    '+volatile int native_cc_compat_stage = 0;',
    '+volatile int native_cc_compat_status = -1;',
    '+static int',
    '+native_cc_compat_verify(const char *path, const uint8_t want[32])',
    '+{',
    '+\tvnode_t vp = NULLVP;',
    '+\tint error = vnode_lookup(path, 0, &vp, vfs_context_current());',
    '+\tif (error) {',
    '+\t\treturn error;',
    '+\t}',
    '+\tuint8_t *buf = kalloc_data(0x10000, Z_WAITOK);',
    '+\tif (!buf) {',
    '+\t\tvnode_put(vp);',
    '+\t\treturn ENOMEM;',
    '+\t}',
    '+\tSHA256_CTX ctx;',
    '+\tSHA256_Init(&ctx);',
    '+\toff_t at = 0;',
    '+\terror = 0;',
    '+\tfor (;;) {',
    '+\t\tint resid = 0;',
    '+\t\tint e = vn_rdwr(UIO_READ, vp, (caddr_t)buf, 0x10000, at, UIO_SYSSPACE,',
    '+\t\t    IO_NODELOCKED, vfs_context_ucred(vfs_context_current()), &resid, current_proc());',
    '+\t\tif (e) {',
    '+\t\t\terror = e;',
    '+\t\t\tbreak;',
    '+\t\t}',
    '+\t\tint got = 0x10000 - resid;',
    '+\t\tif (got <= 0) {',
    '+\t\t\tbreak;',
    '+\t\t}',
    '+\t\tSHA256_Update(&ctx, buf, got);',
    '+\t\tat += got;',
    '+\t\tif (resid) {',
    '+\t\t\tbreak;',
    '+\t\t}',
    '+\t}',
    '+\tkfree_data(buf, 0x10000);',
    '+\tvnode_put(vp);',
    '+\tif (error) {',
    '+\t\treturn error;',
    '+\t}',
    '+\tuint8_t have[32];',
    '+\tSHA256_Final(have, &ctx);',
    '+\treturn memcmp(have, want, 32) ? EAUTH : 0;',
    '+}',
    '+static void',
    '+native_cc_compat_mount(proc_t p, user_addr_t scratch)',
    '+{',
    '+\tuint32_t enabled = 0;',
    '+\tif (!PE_parse_boot_argn("sheng-cc-compat", &enabled, sizeof(enabled)) || enabled != 1) {',
    '+\t\treturn;',
    '+\t}',
    '+\tnative_cc_compat_stage = 1;',
    '+\tvoid *chosen = NULL;',
    '+\tvoid const *prop = NULL;',
    '+\tunsigned int plen = 0;',
    '+\tif (SecureDTLookupEntry(NULL, "/chosen", &chosen) != 0 ||',
    '+\t    SecureDTGetProperty(chosen, "coachz-cellular-compat-sha256", &prop, &plen) != 0 || plen != 32) {',
    '+\t\tnative_cc_compat_status = ENOENT;',
    '+\t\treturn;',
    '+\t}',
    '+\tstatic const char cc_file[] = "/private/var/ngpu/owner-apps/coachz-compat/CommCenter";',
    '+\tnative_cc_compat_stage = 2;',
    '+\tint error = native_cc_compat_verify(cc_file, (const uint8_t *)prop);',
    '+\tif (error) {',
    '+\t\tnative_cc_compat_status = error;',
    '+\t\treturn;',
    '+\t}',
    '+\tnative_cc_compat_stage = 3;',
    '+\tstatic const char cc_source[] = "/private/var/ngpu/owner-apps/coachz-compat",',
    '+\t    cc_point[] = "/System/Library/Frameworks/CoreTelephony.framework/Support";',
    '+\tnative_gpu_addon_mount(p, scratch, 0xc00, cc_source, sizeof(cc_source), cc_point, sizeof(cc_point),',
    '+\t    "/System/Library/Frameworks/CoreTelephony.framework/Support",',
    '+\t    "/System/Library/Frameworks/CoreTelephony.framework/Support/CommCenter",',
    '+\t    &native_cc_compat_stage, &native_cc_compat_status);',
    '+}',
]

# --- 插入点 2：native_gpu_addon_prepare 末尾调用（壁纸挂载之后、函数右括号之前）---
CALL_ANCHOR = ('&native_gpu_addon3_status);\n+}\n')
CALL_LINES = [
    '+\tprintf("fuxi gpu addon mounts done; cc compat next\\n");',
    '+\tnative_cc_compat_mount(p, scratch);',
]

HUNK_RE = re.compile(r'^(@@ -\d+,\d+ \+\d+,)(\d+)( @@.*)$', re.M)
MARK = 'native_cc_compat_mount'


def hunk_before(s, idx):
    hs = [m for m in HUNK_RE.finditer(s) if m.start() < idx]
    assert hs, 'no @@ hunk header before anchor'
    return hs[-1]


def verify_modified_hunk(s):
    """只校验含 MARK 的那个 hunk：声明的 old/new 行数必须与实际 body 相符。"""
    lines = s.split('\n')
    # 找含 MARK 的行，往上回溯到它所在的 @@ 头
    mark_i = next(i for i, ln in enumerate(lines) if MARK in ln)
    head_i = next(i for i in range(mark_i, -1, -1) if re.match(r'^@@ -\d+,\d+ \+\d+,\d+ @@', lines[i]))
    m = re.match(r'^@@ -\d+,(\d+) \+\d+,(\d+) @@', lines[head_i])
    want_old, want_new = int(m.group(1)), int(m.group(2))
    old = new = 0
    j = head_i + 1
    while j < len(lines) and not lines[j].startswith('@@') and not lines[j].startswith('diff '):
        ln = lines[j]
        if ln.startswith('+'):
            new += 1
        elif ln.startswith('-'):
            old += 1
        elif ln.startswith('\\'):
            pass  # "\ No newline at end of file"
        else:  # ' ...' 上下文行（空上下文行是单个空格，但容错空串）
            old += 1
            new += 1
        j += 1
    assert old == want_old and new == want_new, \
        'modified hunk header -,%d +,%d but counted old=%d new=%d' % (want_old, want_new, old, new)


n = 0
for arg in sys.argv[1:]:
    p = pathlib.Path(arg)
    if not p.is_file():
        continue
    s = p.read_text()
    if MARK in s:
        print('cc-compat-mount: already', p)
        n += 1
        continue
    assert s.count(HELPER_ANCHOR) == 1, '%s: helper anchor count=%d' % (p, s.count(HELPER_ANCHOR))
    assert s.count(CALL_ANCHOR) == 1, '%s: call anchor count=%d' % (p, s.count(CALL_ANCHOR))
    added = len(HELPER_LINES) + len(CALL_LINES)
    hm = hunk_before(s, s.index(HELPER_ANCHOR))
    new_cnt = int(hm.group(2)) + added
    s = s[:hm.start(2)] + str(new_cnt) + s[hm.end(2):]
    # 插入（注意先插后面的 call，再插前面的 helper，避免偏移；这里用 replace 安全）
    s = s.replace(HELPER_ANCHOR, '\n'.join(HELPER_LINES) + '\n' + HELPER_ANCHOR, 1)
    call_repl = '&native_gpu_addon3_status);\n' + '\n'.join(CALL_LINES) + '\n+}\n'
    s = s.replace(CALL_ANCHOR, call_repl, 1)
    verify_modified_hunk(s)
    p.write_text(s)
    n += 1
    print('cc-compat-mount: %s (hunk +%d -> +%d, 加 %d 行)' % (p, int(hm.group(2)), new_cnt, added))
assert n >= 1, 'no zzy-native-gpu-addon-mount.patch patched'
