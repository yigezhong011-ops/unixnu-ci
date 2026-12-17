#!/usr/bin/env python3
"""port-wipe27.py ROOT... : adds the iOS 27 leftover wipe to NativeUfs (branch i17-wipe only, never in daily kernels).
Zeroes ONE hard-coded LBA range from inside iOS, where the Gunyah watchdog runs (fastboot has none). Inert until the USB control
frame INPUT 3 2727 <start, in 64 MiB units>; INPUT 3 2726 <unit> only checks and reads, writes nothing; INPUT 3 2725 0 stops it."""
import pathlib, sys
RC = '''
// ---- iOS 27 leftover wipe (claude 12-17, branch i17-wipe) ----------------------------------------------------------
// A third range that can only ever be filled with zeros, separate from hostInWindow: the Data store and the log cannot write here
// and this cannot write there. The numbers are mk-wipe27.py's: userdata 3110976..61850618, iOS 17 store window at 0x2ebc27a.
static constexpr uint64_t kWipeFirst = 30392386, kWipeEnd = 49004922;   // [first, end), ends 1 MiB before the iOS 17 header
static constexpr uint64_t kWipeUserFirst = 3110976, kWipeUserLast = 61850618, kWipeStoreFirst = 0x2ebc27a, kWipeStoreBlocks = 12583297;
static_assert (kWipeFirst < kWipeEnd && kWipeEnd + 256 == kWipeStoreFirst && kWipeStoreFirst + kWipeStoreBlocks < kWipeUserLast, "wipe range");

static bool hostWipeInRange (uint64_t lba, uint32_t blocks)
{
  return gStoreOpen && gStoreFirst == kWipeStoreFirst && gStoreBlocks == kWipeStoreBlocks && blocks && lba >= kWipeFirst &&
         lba < kWipeEnd && blocks <= kWipeEnd - lba;
}

static IOReturn hostWipe4k (uint64_t lba, uint32_t blocks)
{
  if (!gHost.ready || blocks > kDataMax / 4096 || !hostWipeInRange (lba, blocks)) return kIOReturnBadArgument;
  IOLockLock (gHost.lock);
  gRootDiagnostic.lba = lba;
  memset (gHost.virt + kDataOffset, 0, blocks * 4096U);
  uint8_t cdb[10] = { 0x2a, 0, uint8_t (lba >> 24), uint8_t (lba >> 16), uint8_t (lba >> 8), uint8_t (lba),
                      0, uint8_t (blocks >> 8), uint8_t (blocks), 0 };
  uint32_t scsi = 0;
  IOReturn status = hostScsiDir (0, cdb, 10, 1, blocks * 4096U, 2000000, &scsi);
  IOLockUnlock (gHost.lock);
  return status;
}
'''
NU = '''
// ---- iOS 27 leftover wipe (claude 12-17, branch i17-wipe): see RootCommands.h. Runs in its own thread, one 64 MiB unit at a time,
// with a cache flush and a progress line per unit; stops at the first error, and can be started again at any unit.
static constexpr uint32_t kWipeUnit = 16384;
static uint32_t gWipeState;   // 0 idle, 1 running, 2 asked to stop

static const char *wipeRefusal (uint32_t unit)
{
  if (!gStoreGeometry.valid || !gHost.ready || storeMode () != 2) return "store not writable";
  if (gStoreGeometry.first != kWipeUserFirst || gStoreGeometry.last != kWipeUserLast) return "userdata differs";
  if (gStoreRegionFirst != kWipeStoreFirst || gStoreRegionBlocks != kWipeStoreBlocks) return "store window differs";
  if (gStoreGeometry.first + (gStoreGeometry.imageBytes + 4095) / 4096 + 1048576 > kWipeFirst) return "too near the root image";
  if (static_cast<uint64_t> (unit) * kWipeUnit >= kWipeEnd - kWipeFirst) return "start past the end";
  if (native_ufs_store_gpt_check ()) return "GPT changed";
  return nullptr;
}

static void wipeThread (void *argument, wait_result_t)
{
  uint32_t unit = static_cast<uint32_t> (reinterpret_cast<uintptr_t> (argument));
  const uint64_t units = (kWipeEnd - kWipeFirst + kWipeUnit - 1) / kWipeUnit;
  const char *end = "done";
  for (; unit < units; unit++) {
    if (__atomic_load_n (&gWipeState, __ATOMIC_ACQUIRE) != 1) { end = "stopped"; break; }
    uint64_t lba = kWipeFirst + static_cast<uint64_t> (unit) * kWipeUnit;
    uint64_t stop = lba + kWipeUnit < kWipeEnd ? lba + kWipeUnit : kWipeEnd;
    IOReturn status = kIOReturnSuccess;
    while (lba < stop && status == kIOReturnSuccess) {
      uint32_t n = static_cast<uint32_t> (stop - lba < kDataMax / 4096 ? stop - lba : kDataMax / 4096);
      status = hostWipe4k (lba, n);
      lba += n;
      if (!(lba & 1023)) IOSleep (1);   // let the system's own reads in
    }
    if (status == kIOReturnSuccess) status = hostSyncCache ();
    if (status != kIOReturnSuccess) { IOLog ("wipe27: unit %u error %x\\n", unit, status); end = "failed"; break; }
    if (!(unit & 15)) IOLog ("wipe27: unit %u of %llu written\\n", unit, units);
  }
  IOLog ("wipe27: %s, next unit %u of %llu\\n", end, unit, units);
  __atomic_store_n (&gWipeState, 0U, __ATOMIC_RELEASE);
}

extern "C" int native_ufs_wipe27 (unsigned command, unsigned unit)
{
  if (command == 0x2725) {
    uint32_t running = 1;
    return __atomic_compare_exchange_n (&gWipeState, &running, 2U, false, __ATOMIC_ACQ_REL, __ATOMIC_ACQUIRE);
  }
  if (command != 0x2726 && command != 0x2727) return 0;
  uint32_t idle = 0;
  if (!__atomic_compare_exchange_n (&gWipeState, &idle, 1U, false, __ATOMIC_ACQ_REL, __ATOMIC_ACQUIRE)) {
    IOLog ("wipe27: already running\\n");
    return 0;
  }
  const char *refusal = wipeRefusal (unit);
  IOLog ("wipe27: %s lba %llu..%llu from unit %u: %s\\n", command == 0x2727 ? "WIPE" : "check", kWipeFirst, kWipeEnd - 1, unit,
         refusal ? refusal : "ok");
  if (!refusal && command == 0x2727) {
    thread_t thread = nullptr;
    if (kernel_thread_start (wipeThread, reinterpret_cast<void *> (static_cast<uintptr_t> (unit)), &thread) == KERN_SUCCESS) {
      thread_deallocate (thread);
      return 1;
    }
    IOLog ("wipe27: no thread\\n");
  }
  if (!refusal && command == 0x2726) {
    uint8_t *page = static_cast<uint8_t *> (IOMalloc (4096));
    const uint64_t at[3] = { kWipeFirst + static_cast<uint64_t> (unit) * kWipeUnit, kWipeEnd - 1, kWipeStoreFirst };
    for (unsigned i = 0; page && i < 3; i++) {
      IOReturn status = hostRead4k (0, at[i], 1, page);
      unsigned used = 0;
      for (unsigned k = 0; k < 4096; k++) used += page[k] != 0;
      IOLog ("wipe27: lba %llu read %x, %u bytes not zero%s\\n", at[i], status, used, i == 2 ? " (iOS 17 header, must not be 0)" : "");
    }
    if (page) IOFree (page, 4096);
  }
  __atomic_store_n (&gWipeState, 0U, __ATOMIC_RELEASE);
  return !refusal;
}
'''
A_RC = '// SYNCHRONIZE CACHE(10) for the whole LUN: everything written so far is on the medium when this returns.\n'
A_NU = '// lets the consumer inspect its header.'   # only a sanity check that this is the expected file
A_GPT = 'extern "C" unsigned native_ufs_store_gpt_check (void)'
A_IN = ' if(op==3){\n'
done = dict(rc=0, nu=0, inp=0); seen = set()
for root in sys.argv[1:]:
    for p in pathlib.Path(root).rglob('*'):
        if p.name not in ('RootCommands.h', 'NativeUfs.cpp', 'FuxiButtons.cpp') or not p.is_file() or p.resolve() in seen: continue
        seen.add(p.resolve()); s = p.read_text()
        if 'wipe27' in s or 'hostWipe4k' in s: sys.exit(f'{p}: already patched')
        if p.name == 'RootCommands.h':
            assert s.count(A_RC) == 1, p; p.write_text(s.replace(A_RC, RC.lstrip('\n') + '\n' + A_RC)); done['rc'] += 1
        elif p.name == 'NativeUfs.cpp':
            assert s.count(A_NU) == 1 and s.count(A_GPT) == 1, p
            end = s.index('\n}\n', s.index(A_GPT)) + 3; p.write_text(s[:end] + NU + s[end:]); done['nu'] += 1
        else:
            fn = s.index('extern "C" int fuxi_control_input('); assert s.count(A_IN, fn) == 1, p
            at = s.index(A_IN, fn) + len(A_IN)
            s = s[:at] + '  if(a>=0x2725u && a<=0x2727u)return native_ufs_wipe27(a,b);\n' + s[at:]
            p.write_text(s[:fn] + 'extern "C" int native_ufs_wipe27(unsigned command, unsigned unit);\n' + s[fn:]); done['inp'] += 1
assert all(done.values()), done; print('port-wipe27:', done)
