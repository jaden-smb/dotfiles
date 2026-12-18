#!/usr/bin/env bash
# Toggle a screen recording of a selected region, with desktop audio.
# gpu-screen-recorder encodes on the GPU (VA-API), so the CPU stays mostly idle.
# Recordings go to ~/Videos/Recordings; SIGINT stops and saves the file.
set -euo pipefail

state="${XDG_RUNTIME_DIR:-/tmp}/screen-recording"

if [[ -f $state ]] && kill -0 "$(<"$state")" 2>/dev/null; then
    kill -INT "$(<"$state")"
    rm -f -- "$state"
    notify-send -a 'Screen recording' -i media-record 'Recording saved' "$HOME/Videos/Recordings"
    exit 0
fi

geometry=$(slurp -f '%wx%h+%x+%y') || exit 0
[[ -n $geometry ]] || exit 0

directory="$HOME/Videos/Recordings"
mkdir -p -- "$directory"
output="$directory/$(date +%Y-%m-%d_%H-%M-%S).mp4"

gpu-screen-recorder -w region -region "$geometry" -f 60 -a default_output -o "$output" &
echo $! >"$state"
notify-send -a 'Screen recording' -i media-record 'Recording started' 'Press SUPER+SHIFT+R again to stop.'
