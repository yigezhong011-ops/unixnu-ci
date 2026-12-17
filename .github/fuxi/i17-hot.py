#!/usr/bin/env python3
"""i17-hot.py PATCHDIR DEVICE... (Claude 12-17): when backboardd or SpringBoard uses over 60 % of one CPU for a whole report window, print the
user stacks of its running threads (frame pointer walk, each address as image base + offset). Reads only, at most 20 samples a boot.
nm17a: the native driver's backboardd spun at 89 % with the GPU idle and no new frames; this tells in which function."""
import pathlib, re, sys
C = r'''

/* i17-hot (fuxi 12-17): user stacks of the running threads of one process. Reads only. */
extern struct arm_saved_state *get_user_regs(thread_t thread);
static uint64_t
unixnu_hot_image(vm_map_t map, uint64_t pc)
{
	uint64_t at = pc & ~0xfffULL;
	for (unsigned int i = 0; i < 12288 && at > 0x100000000ULL; i++, at -= 4096) {
		uint32_t magic = 0;
		if (vm_map_read_user(map, (vm_map_address_t)at, &magic, sizeof(magic)) != KERN_SUCCESS) {
			return 0;
		}
		if (magic == 0xfeedfacfU) {
			return at;
		}
	}
	return 0;
}
void unixnu_hot_stacks(int pid);
void
unixnu_hot_stacks(int pid)
{
	task_t found = TASK_NULL, t;
	lck_mtx_lock(&tasks_threads_lock);
	queue_iterate(&tasks, t, task_t, tasks) {
		if (get_bsdtask_info(t) && task_pid(t) == pid) {
			task_reference(t);
			found = t;
			break;
		}
	}
	lck_mtx_unlock(&tasks_threads_lock);
	if (found == TASK_NULL) {
		return;
	}
	struct {
		uint64_t tid, pc, lr, fp;
	} th[4];
	int n = 0;
	thread_t thr;
	task_lock(found);
	queue_iterate(&found->threads, thr, thread_t, task_threads) {
		struct arm_saved_state *s = get_user_regs(thr);
		if (n >= 4 || !s || !(thr->state & TH_RUN)) {
			continue;
		}
		th[n].tid = thr->thread_id;
		th[n].pc = (uint64_t)ptrauth_strip((void *)get_saved_state_pc(s), ptrauth_key_return_address);
		th[n].lr = (uint64_t)ptrauth_strip((void *)get_saved_state_lr(s), ptrauth_key_return_address);
		th[n].fp = get_saved_state_fp(s);
		n++;
	}
	task_unlock(found);
	vm_map_t map = get_task_map_reference(found);
	for (int i = 0; map && i < n; i++) {
		uint64_t fp = th[i].fp, at = th[i].pc;
		for (int k = 0; k < 24 && at > 0x100000000ULL; k++) {
			uint64_t base = unixnu_hot_image(map, at);
			printf("unixnu hot pid %d t%llx #%d %#llx base %#llx +%#llx\n", pid, th[i].tid, k, at, base, base ? at - base : 0);
			if (k == 0) {
				at = th[i].lr;
				continue;
			}
			uint64_t pair[2] = {0, 0};
			if (!fp || (fp & 7) || vm_map_read_user(map, (vm_map_address_t)fp, pair, sizeof(pair)) != KERN_SUCCESS || pair[0] <= fp) {
				break;
			}
			fp = pair[0];
			at = (uint64_t)ptrauth_strip((void *)pair[1], ptrauth_key_return_address);
		}
	}
	if (map) {
		vm_map_deallocate(map);
	}
	task_deallocate(found);
}'''
p = pathlib.Path(sys.argv[1]) / 'zz-task-sample-probe.patch'; s = p.read_text(); assert 'unixnu_hot_stacks' not in s
m = re.findall(r'^@@ -(\d+),(\d+) \+(\d+),(\d+) @@', s, re.M); assert len(m) == 1, m
add = C.split('\n')[1:]
if not s.endswith('\n'): s += '\n'
s = s.replace('@@ -%s,%s +%s,%s @@' % m[0], '@@ -%s,%s +%s,%d @@' % (m[0][0], m[0][1], m[0][2], int(m[0][3]) + len(add)))
p.write_text(s + ''.join('+' + l + '\n' for l in add)); print('i17-hot:', p, len(add), 'lines')
n = 0; seen = set()
for root in sys.argv[2:]:
    for q in pathlib.Path(root).rglob('FuxiCpuFreqLog.cpp'):
        if q.resolve() in seen: continue
        seen.add(q.resolve()); s = q.read_text()
        A = '        best->delta = 0;\n'; B = 'struct CpuSlot {int pid; uint64_t last; uint64_t delta;};\n'
        E_ = '    IOLog("%s\\n", row);\n}\n\n// fuxi probe (2026-11-13'
        D = '    for (unsigned k = 0; k < 7; ++k) {\n'
        if [s.count(x) for x in (A, B, E_, D)] != [1, 1, 1, 1]: print('i17-hot: skip', q, [s.count(x) for x in (A, B, E_, D)]); continue
        s = s.replace(B, B + 'extern "C" void unixnu_hot_stacks(int pid) __attribute__((weak_import));\n')
        s = s.replace(D, '    int hot = 0;   // i17-hot\n' + D)
        s = s.replace(A, '        if (!hot && best->delta * 100 / window >= 60 && (!strncmp(name, "backboardd", 10) || !strncmp(name, "SpringBoard", 11) || !strncmp(name, "mobiletimerd", 12))) hot = best->pid;\n' + A)
        s = s.replace(E_, E_.replace('}\n\n//', '    static unsigned hotLeft = 20;\n    if (hot && hotLeft && unixnu_hot_stacks) {--hotLeft; unixnu_hot_stacks(hot);}\n}\n\n//'))
        q.write_text(s); n += 1; print('i17-hot:', q)
assert n, 'no FuxiCpuFreqLog.cpp'
