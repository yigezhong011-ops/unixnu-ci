#!/usr/bin/env python3
"""i17-ls-keep.py DEVICE... (Claude 12-17): keep LaunchServices' database across boots. fuxi_boot_ls_drop() deleted it at every boot, and lsd
then used 80-95 % of one CPU for about 100 s after the desktop came up. After one rebuild a marker is written and later boots keep the store.
As FoXLinne/UniXNU_marble 304e7e0 found, lsd empties containers when the semaphore com.apple.lsd.firstboot is missing, so it is created first
(that may also be why a kept store broke Safari's WebContent here in November). fuxi-ls-rebuild=1 forces a rebuild; a new set of built-in apps
needs that or a new marker name."""
import pathlib, sys
A = ''' PE_parse_boot_argn("fuxi-ls-rebuild", &want, sizeof(want));
 if (want != 1) {printf("fuxi ls store: kept\\n"); return;}
'''
B = ''' want = 2;   // i17-ls-keep: 2 = only when the marker is missing
 PE_parse_boot_argn("fuxi-ls-rebuild", &want, sizeof(want));
 static const char marker[] = "/private/var/db/.fuxi-ls-keep-v1";
 vnode_t mvp = NULLVP;
 if (want == 2 && vnode_lookup(marker, VNODE_LOOKUP_NOFOLLOW, &mvp, vfs_context_current()) == 0) {vnode_put(mvp); want = 0;}
 if (want == 0) {
  static const char sem[] = "com.apple.lsd.firstboot";
  struct umask_args um = {.newmask = 0};
  int32_t old = 022, rv = 0;
  (void)umask(p, &um, &old);   // lsd opens it as mobile
  int error = copyout(sem, scratch + 0x200, sizeof(sem));
  if (!error) {
   struct sem_open_args so = {.name = scratch + 0x200, .oflag = O_CREAT, .mode = 0666, .value = 0};
   user_addr_t fd = 0;
   error = sem_open(p, &so, &fd);
   if (!error) {struct sem_close_args sc = {.sem = fd}; (void)sem_close(p, &sc, &rv);}
  }
  um.newmask = old;
  (void)umask(p, &um, &rv);
  printf("fuxi ls store: kept, firstboot semaphore rc %d\\n", error);
  return;
 }
'''
C = ''' printf("fuxi ls store: %u containers, %d removed, %d failed\\n", n, removed, failed);
'''
D = C + ''' if (!failed && removed) {   // no store yet (first boot after a wipe): mark on the next boot, once one was rebuilt
  mvp = NULLVP;
  int error = vnode_open(marker, O_CREAT | FWRITE | O_TRUNC, 0600, 0, &mvp, vfs_context_current());
  if (!error && mvp) (void)vnode_close(mvp, FWRITE, vfs_context_current());
  printf("fuxi ls store: marker rc %d, the next boots keep the store\\n", error);
 }
'''
seen = set(); n = 0
for root in sys.argv[1:]:
    for q in pathlib.Path(root).rglob('BootWatchdogPolicy.c'):
        if q.resolve() in seen: continue
        seen.add(q.resolve()); s = q.read_text()
        if 'fuxi_boot_ls_drop' not in s: print('i17-ls-keep: no drop in', q); continue
        assert s.count(A) == 1 and s.count(C) == 1 and 'int on = 0, want = 1;' in s, q
        q.write_text(s.replace(A, B).replace(C, D)); n += 1; print('i17-ls-keep:', q)
assert n
