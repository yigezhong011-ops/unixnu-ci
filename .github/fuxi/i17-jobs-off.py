#!/usr/bin/env python3
"""i17-jobs-off.py DEVICE... (Claude 12-17): services that only upload telemetry are disabled (FoXLinne/UniXNU_marble 7bcab36 does the same).
analyticsd crashed six times in every iOS 17 boot here and ReportCrash wrote a report each time. fuxi-keep-bg=1 keeps them."""
import pathlib, sys
A = ' if(!enabled && !jobs[0] && !lite && !no_fairplay)return 0;\n'
B = ' for(const char *c=jobs;*c;) {if((error=append_job(&c)))return error;}\n'
N = ''' {
  static const char bg_jobs[]="com.apple.analyticsd,com.apple.audioanalyticsd,com.apple.wifianalyticsd,com.apple.hangtelemetryd";   // i17-jobs-off
  int keep_bg=0;PE_parse_boot_argn("fuxi-keep-bg",&keep_bg,sizeof(keep_bg));
  if(keep_bg!=1)for(const char *c=bg_jobs;*c;) {if((error=append_job(&c)))return error;}
 }
'''
seen = set(); n = 0
for root in sys.argv[1:]:
    for q in pathlib.Path(root).rglob('BootWatchdogPolicy.c'):
        if q.resolve() in seen: continue
        seen.add(q.resolve()); s = q.read_text()
        if s.count(A) != 1 or s.count(B) != 1: print('i17-jobs-off: skip', q); continue
        q.write_text(s.replace(B, B + N)); n += 1; print('i17-jobs-off:', q)
assert n
