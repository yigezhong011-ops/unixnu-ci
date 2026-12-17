#!/usr/bin/env python3
"""gop-retire-fix.py GOPDIR (Claude 12-17): UniXNU/GopFramebuffer 33e1ccb (PR #16) "avoid wedging transferred when retireSwap fails",
ported onto 96c18349 with the fuxi display patch. Only context differs from upstream. The hardware VBlank half of PR #16 is not taken."""
import sys
from pathlib import Path
p = Path(sys.argv[1]) / 'NativeLegacyDisplay.cpp'; s = p.read_text()
E = [
('''                if(d->retireSwap(req,true,rel.retireTime)) {
                    if(d->stagedRequest) {
                        if(d->stagedReady)d->flipStagedNow();
                    } else {
                        d->transferred=false;
                        d->timedKickDeferred=false;
                        d->kickSwapQueue();
                    }
''','''                const bool retired=d->retireSwap(req,true,rel.retireTime);
                if(!retired)d->removeValidated(req);
                if(d->stagedRequest) {
                    if(d->stagedReady)d->flipStagedNow();
                } else {
                    d->transferred=false;
                    d->timedKickDeferred=false;
                    const auto *head=d->pendingSwapRequest();
                    if(retired || (head && head!=req))d->kickSwapQueue();
'''),
('''        if(!retireSwap(request,true,confirmedTime))return;
        if(stagedRequest) {
''','''        if(!retireSwap(request,true,confirmedTime)) {
            removeValidated(request);
            if(stagedRequest) {
                if(stagedReady)flipStagedNow();
                return;
            }
            transferred=false;
            timedKickDeferred=false;
            const OriginalLegacySwapRequest *head=pendingSwapRequest();
            if(head && head!=request)kickSwapQueue();
            return;
        }
        if(stagedRequest) {
'''),
('''    bool retireSwap(const OriginalLegacySwapRequest *request,bool force,uint64_t confirmedTime=0) {
''','''    bool retirementEnabled(bool force) const {
        if(force)return true;
        unsigned retire=0,cpuPresent=0;
        PE_parse_boot_argn("offline-legacy-retire",&retire,sizeof(retire));
        PE_parse_boot_argn("offline-legacy-cpu-present",&cpuPresent,sizeof(cpuPresent));
        return retire==1 || cpuPresent==1;
    }
    bool retireSwap(const OriginalLegacySwapRequest *request,bool force,uint64_t confirmedTime=0) {
'''),
('''        if(!retireSwap(request,force,confirmedTime))return;
''','''        if(!retireSwap(request,force,confirmedTime)) {
            if(!retirementEnabled(force))return;
            removeValidated(request);
            transferred=false;
            timedKickDeferred=false;
            const OriginalLegacySwapRequest *head=pendingSwapRequest();
            if(head && head!=request)kickSwapQueue();
            return;
        }
'''),
]
for o, w in E:
    assert s.count(o) == 1, (s.count(o), o[:90]); s = s.replace(o, w)
p.write_text(s); print(p, ': 33e1ccb retire fix')
