#!/usr/bin/env python3
"""i17-bb18.py GOP_DIR: a steadier software vsync (Claude 12-18).
GopFramebuffer has no vblank interrupt; an IOTimerEventSource stands in at 120 Hz and passes the time it actually ran to the compositor.
12-18 nm17k5 runs: the GPU took 2.4 ms a frame (never over 13 ms) and the CPU was idle, yet the compositor's swaps alternated 4 ms / 13 ms
and 18 % of the latches were one refresh late: the frame clock the compositor sees jitters with the timer's wake-up latency.
1. The tick timer is created with kIOTimerEventSourceOptionsPriorityHigh (above everything but realtime) and armed with zero leeway.
2. The compositor gets the tick's scheduled time (the phase the PLL keeps), not the late wake-up time, unless it ran half a period late.
3. Every 1200 ticks one line gives the wake-up lateness: average, maximum, ticks over 0.5 ms and over 1 ms (to measure 1 and 2).
upstream UniXNU-sheng bb65c5c moved sheng (SM8550) to a hardware DPU vblank; this is the small step before that."""
import pathlib, sys
p = pathlib.Path(sys.argv[1]) / 'NativeLegacyDisplay.cpp'; s = p.read_text()
R = [
 ('IOTimerEventSource *timer=IOTimerEventSource::timerEventSource(this,&NativeLegacyDisplay::vsyncFired);',
  'IOTimerEventSource *timer=IOTimerEventSource::timerEventSource(kIOTimerEventSourceOptionsPriorityHigh,this,&NativeLegacyDisplay::vsyncFired);   // i17-bb18'),
 ('        const uint64_t now=mach_absolute_time();\n        native_legacy_vsync_notify(this,now,mach_continuous_time(),vsyncInterval);\n',
  '        const uint64_t now=mach_absolute_time();\n'
  '        // i17-bb18: the compositor gets the scheduled tick time (the steady phase), not the wake-up time, unless the tick ran half a period late\n'
  '        const uint64_t late=now>vsyncNext?now-vsyncNext:0;\n'
  '        const bool onTime=vsyncNext && late<vsyncInterval/2;\n'
  '        native_legacy_vsync_notify(this,onTime?vsyncNext:now,mach_continuous_time()-(onTime?late:0),vsyncInterval);\n'
  '        {   // i17-bb18: wake-up lateness of the tick, one line every 1200 ticks\n'
  '            static uint64_t lateSum,lateMax;static uint32_t ticks,over500,over1000;uint64_t ns=0;absolutetime_to_nanoseconds(late,&ns);\n'
  '            lateSum+=ns;if(ns>lateMax)lateMax=ns;if(ns>500000)++over500;if(ns>1000000)++over1000;\n'
  '            if(++ticks>=1200){IOLog("fuxi vsync late: %u ticks avg %llu us max %llu us >0.5ms %u >1ms %u\\n",ticks,lateSum/ticks/1000,lateMax/1000,over500,over1000);\n'
  '                lateSum=lateMax=0;ticks=over500=over1000=0;}\n'
  '        }\n'),
 ('        vsyncArmed=true;vsyncTimer->wakeAtTime(vsyncNext);\n',
  '        vsyncArmed=true;{AbsoluteTime t,z;t=vsyncNext;z=0;vsyncTimer->wakeAtTime(kIOTimeOptionsWithLeeway,t,z);}   // i17-bb18: no leeway\n'),
 ('        vsyncTimer->wakeAtTime(vsyncNext);native_legacy_vsync_observed(0,vsyncHz);\n',
  '        {AbsoluteTime t,z;t=vsyncNext;z=0;vsyncTimer->wakeAtTime(kIOTimeOptionsWithLeeway,t,z);}native_legacy_vsync_observed(0,vsyncHz);   // i17-bb18\n'),
]
for a, b in R:
    assert s.count(a) == 1, (a[:60], s.count(a)); s = s.replace(a, b)
p.write_text(s); print('i17-bb18:', p)
