#!/usr/bin/env python3
"""i17-bb15.py ROOT...: the speaker driver runs without a boot argument (Claude 12-18).
iOS 17 had no sound although the volume slider moved: Kerfand f0ae963's AudioProbe.cpp, the HAL plug-in (ShengAudio.driver, mounted at
stage 5 in every log) and the ADSP (sheng-adsp=2) are all there, but sheng_audio_probe() returns at once without sheng-audio, and the
boot arguments are full (990 of 994 bytes). The default becomes 1 (serve the plug-in: speaker playback, no test tone, no microphone);
sheng-audio=0 still turns it off, other values as before."""
import pathlib, sys
A = '    if (!PE_parse_boot_argn("sheng-audio", &mode, sizeof mode) || !mode || mode > 15 || native_audio_stats[0]) return;\n'
B = ('    mode = 1;   /* i17-bb15: on by default, the boot arguments are full */\n'
     '    (void)PE_parse_boot_argn("sheng-audio", &mode, sizeof mode);\n'
     '    if (!mode || mode > 15 || native_audio_stats[0]) return;\n'
     '    IOLog("fuxi audio: i17-bb15 mode %u\\n", mode);\n')
done = 0; seen = set()
for root in sys.argv[1:]:
    for p in pathlib.Path(root).rglob('AudioProbe.cpp'):
        if p.resolve() in seen or not p.is_file(): continue
        seen.add(p.resolve()); s = p.read_text()
        if A not in s: print('i17-bb15: skip', p); continue
        assert s.count(A) == 1
        p.write_text(s.replace(A, B)); done += 1; print('i17-bb15:', p)
assert done, 'AudioProbe.cpp with the sheng-audio gate not found'
