#!/bin/sh
# Copyright (c) 2026 Rieger Gergő and the ATSB contributors
#
# Before the files are put in place: the service of an earlier version ends, and is waited for, since launchd refuses to
# start a job whose old one still runs. The app ends too: one of 0.2.0 that stayed open would not hold the unit on the network,
# and a new one would only bring it to the front. Without an earlier version there is nothing to do.
pkill -f '^/Applications/ATSB VSC.app/Contents/MacOS/'
JOB=system/com.riegergeri.atsb.aoip
launchctl bootout "$JOB" 2>/dev/null
tries=0
while launchctl print "$JOB" >/dev/null 2>&1; do
    tries=$((tries + 1))
    [ "$tries" -lt 50 ] || { echo "The running service of ATSB VSC does not end."; exit 1; }
    sleep 0.2
done
exit 0
