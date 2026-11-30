#!/usr/bin/env python3
"""Repair active Vesktop microphone routing on the ASUS X415JAB."""
import argparse
import fcntl
import json
import shlex
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

CARD_LONG_NAME = "ASUSTeKCOMPUTERINC.-VivoBook_ASUSLaptopX415JAB_X415JA-1.0-X415JAB"
CARD_BUS_PATH = "pci-0000:00:1f.3-platform-skl_hda_dsp_generic"
PROFILE_ORDER = ("HiFi", "MicOnly")
VESKTOP_ID = "dev.vencord.vesktop"
SHARE_SOURCE = "vencord-screen-share"
COMMAND_TIMEOUT = 5
SETTLE_TIMEOUT = 3
DATA_ERRORS = (AttributeError, KeyError, TypeError, ValueError)


class AudioError(RuntimeError):
    exit_code = 4


class DeviceUnavailable(AudioError):
    exit_code = 3


class RollbackError(AudioError):
    exit_code = 5


class CommandTimeout(AudioError):
    pass


@dataclass
class StreamMove:
    stream: dict
    previous_source: str
    target_index: int
    may_be_pending: bool = False


class Audio:
    def __init__(self, verbose):
        self.verbose = verbose

    def debug(self, message):
        if self.verbose:
            print(message, file=sys.stderr, flush=True)

    def run(self, *args):
        command = shlex.join(args)
        self.debug(f"Running {command}")
        try:
            result = subprocess.run(args, capture_output=True, text=True, timeout=COMMAND_TIMEOUT)
        except subprocess.TimeoutExpired as error:
            raise CommandTimeout(f"{command} timed out after {COMMAND_TIMEOUT} seconds") from error
        except OSError as error:
            raise AudioError(f"Cannot run {args[0]}: {error.strerror}") from error
        if result.returncode:
            detail = result.stderr.strip() or result.stdout.strip()
            raise AudioError(f"{command} failed ({result.returncode}): {detail or 'no error output'}")
        return result.stdout.strip()

    def objects(self, *args):
        try:
            rows = json.loads(self.run(*args))
        except json.JSONDecodeError as error:
            raise AudioError(f"{shlex.join(args)} returned invalid JSON") from error
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            raise AudioError(f"{shlex.join(args)} returned an unexpected object list")
        return rows

    def list(self, kind):
        return self.objects("pactl", "--format=json", "list", kind)

    def set_profile(self, card, name):
        # pactl and wpctl save profile selections. A repair must leave the
        # user's saved WirePlumber preference intact.
        props = properties(card)
        object_id = str(props.get("object.id", ""))
        serial = str(props.get("object.serial", ""))
        if not object_id.isdecimal() or not serial.isdecimal():
            raise AudioError("The Intel card is missing its PipeWire object ID or serial")

        native = next((row for row in self.objects("pw-dump", object_id)
                       if str(row.get("id")) == object_id
                       and row.get("type") == "PipeWire:Interface:Device"), None)
        if native is None:
            raise AudioError("The Intel card disappeared from PipeWire")
        info = native.get("info", {})
        native_props = info.get("props", {})
        if (not is_intel_card(native_props) or native_props.get("device.name") != card.get("name")
                or str(native_props.get("object.serial")) != serial):
            raise AudioError("The PulseAudio and PipeWire queries disagree about the Intel card")

        params = info.get("params", {})
        if not any(profile.get("name") == active_profile(card)
                   for profile in params.get("Profile", [])):
            raise AudioError("The Intel profile changed while it was being inspected")
        profile = next((item for item in params.get("EnumProfile", [])
                        if item.get("name") == name), {})
        index = profile.get("index")
        if not isinstance(index, int) or availability(profile) is False:
            raise DeviceUnavailable(f"Intel profile {name} is unavailable in PipeWire")
        self.run("pw-cli", "set-param", object_id, "Profile",
                 json.dumps({"index": index, "save": False}))


def properties(row):
    return row.get("properties") or {}


def is_intel_card(props):
    return (
        props.get("api.alsa.card.longname") == CARD_LONG_NAME
        and props.get("device.bus_path") == CARD_BUS_PATH
        and str(props.get("device.vendor.id", "")).lower() in ("0x8086", str(0x8086))
        and str(props.get("device.product.id", "")).lower() in ("0x34c8", str(0x34C8))
    )


def find_card(cards):
    matches = [card for card in cards if is_intel_card(properties(card))]
    if len(matches) > 1:
        raise AudioError("More than one matching Intel SOF card was reported")
    return matches[0] if matches else None


def active_profile(card):
    active = card.get("active_profile")
    return active.get("name") if isinstance(active, dict) else active


def profiles(card):
    entries = card.get("profiles") or {}
    if isinstance(entries, list):
        return {entry["name"]: entry for entry in entries if entry.get("name")}
    return entries


def availability(profile):
    state = profile.get("available", profile.get("availability"))
    if isinstance(state, bool):
        return state
    if isinstance(state, str):
        state = state.casefold()
    if state in ("no", "not available", "unavailable"):
        return False
    if state in ("yes", "available", "unknown", "availability unknown"):
        return True
    return None


def is_share_source(source):
    props = properties(source)
    name = source.get("name", "")
    return (
        source.get("monitor_source") not in (None, "", "n/a")
        or name.endswith(".monitor")
        or SHARE_SOURCE in (name, props.get("node.name"))
    )


def find_mic(sources):
    matches = []
    for source in sources:
        props = properties(source)
        long_name = props.get("api.alsa.card.longname") or props.get("alsa.long_card_name")
        device = props.get("api.alsa.pcm.device", props.get("alsa.device"))
        path = str(props.get("api.alsa.path", "")).split(".")[-1]
        pcm_is_six = str(device) == "6" if device is not None else path.startswith("hw:") and path.endswith(",6")
        capture = props.get("api.alsa.pcm.stream")
        if capture is None and props.get("media.class") == "Audio/Source":
            capture = "capture"
        if long_name == CARD_LONG_NAME and pcm_is_six and capture == "capture" and not is_share_source(source):
            matches.append(source)
    if len(matches) > 1:
        raise AudioError("More than one capture source matches the Intel digital microphone on PCM 6")
    return matches[0] if matches else None


def is_vesktop(stream):
    props = properties(stream)
    app_id = str(props.get("application.id", "")).casefold()
    binary = Path(str(props.get("application.process.binary", ""))).name.casefold()
    return app_id == VESKTOP_ID or binary == "vesktop"


def is_mic_stream(stream, source):
    props = properties(stream)
    return (
        is_vesktop(stream)
        and stream.get("corked") is not True
        and props.get("media.role") != "Notification"
        and SHARE_SOURCE not in (props.get("media.name"), props.get("target.object"))
        and not is_share_source(source or {})
    )


def stream_key(stream):
    props = properties(stream)
    owner = props.get("object.serial") or (stream.get("client"), props.get("application.process.id"))
    return stream["index"], owner


def find_stream(audio, original):
    key = stream_key(original)
    return next((stream for stream in audio.list("source-outputs")
                 if is_vesktop(stream) and stream_key(stream) == key), None)


def source_index(sources):
    return {source["index"]: source for source in sources}


def wait_for(read, error):
    deadline = time.monotonic() + SETTLE_TIMEOUT
    while True:
        result = read()
        if result is not None:
            return result
        if time.monotonic() >= deadline:
            raise error
        time.sleep(0.15)


def current_card(audio):
    card = find_card(audio.list("cards"))
    if card is None:
        raise DeviceUnavailable("The ASUS Intel SOF audio card is missing")
    return card


def restore_profile(audio, previous_card, attempted):
    card = current_card(audio)
    previous = active_profile(previous_card)
    active = active_profile(card)
    if active == previous:
        return
    if properties(card).get("object.serial") != properties(previous_card).get("object.serial"):
        raise AudioError("The Intel card was re-created during repair. Its new profile was left in place")
    if active != attempted:
        raise AudioError(f"Intel profile changed to {active} during repair. That selection was left in place")
    audio.set_profile(card, previous)
    wait_for(lambda: True if active_profile(current_card(audio)) == previous else None,
             AudioError(f"Intel profile did not return to {previous}"))
    print(f"Restored Intel profile {previous}.", file=sys.stderr)


def recovery_profiles(card):
    active = active_profile(card)
    entries = profiles(card)
    if not active:
        raise DeviceUnavailable("The active Intel profile is unknown. A rollback target is required")
    if active == "HiFi" and availability(entries.get(active, {})) is True:
        raise DeviceUnavailable("PCM 6 is missing from the available HiFi profile. "
                                "Switching to MicOnly would remove HDMI playback")
    choices = [
        name for name in PROFILE_ORDER
        if name != active and name in entries and entries[name].get("sources", 0) > 0
        and availability(entries[name]) is True
    ]
    if not choices:
        raise DeviceUnavailable("PCM 6 is missing and neither HiFi nor MicOnly is available as an alternate profile")
    return choices


def check_profile_switch(audio):
    # The default may follow a newly exposed source, and replacing an active
    # Intel profile can remove its playback or capture nodes.
    sources = source_index(audio.list("sources"))
    for stream in audio.list("source-outputs"):
        source = sources.get(stream["source"])
        if stream.get("corked") is not True and (not is_mic_stream(stream, source)
                or properties(source or {}).get("api.alsa.card.longname") == CARD_LONG_NAME):
            raise AudioError(f"Recording stream {stream['index']} could be interrupted by changing the Intel profile. "
                             "Stop that recording and retry")
    sinks = source_index(audio.list("sinks"))
    for stream in audio.list("sink-inputs"):
        sink = sinks.get(stream["sink"], {})
        if (stream.get("corked") is not True
                and properties(sink).get("api.alsa.card.longname") == CARD_LONG_NAME):
            raise AudioError("Playback is using the Intel card. Stop playback before retrying profile recovery")


def recover_mic(audio):
    card = current_card(audio)
    mic = find_mic(audio.list("sources"))
    if mic is not None:
        return mic, None
    previous = active_profile(card)
    choices = recovery_profiles(card)

    failures = []
    for profile in choices:
        card = current_card(audio)
        if active_profile(card) != previous:
            mic = find_mic(audio.list("sources"))
            if mic is not None:
                return mic, None
            raise AudioError("The Intel profile changed during repair and PCM 6 is still missing")
        if profile not in recovery_profiles(card):
            failures.append(DeviceUnavailable(f"{profile} became unavailable"))
            continue
        check_profile_switch(audio)
        change = (card, profile)
        try:
            audio.set_profile(card, profile)

            def active_mic():
                if active_profile(current_card(audio)) == profile:
                    return find_mic(audio.list("sources"))
                return None

            mic = wait_for(active_mic, DeviceUnavailable(f"Intel profile {profile} did not expose PCM 6"))
        except (AudioError, KeyboardInterrupt, *DATA_ERRORS) as error:
            rollback(audio, (), change, error)
            if not isinstance(error, AudioError):
                raise
            print(f"Could not use Intel profile {profile}: {error}", file=sys.stderr)
            failures.append(error)
        else:
            return mic, change
    error_type = DeviceUnavailable if all(isinstance(error, DeviceUnavailable) for error in failures) else AudioError
    raise error_type("Could not expose the digital microphone on PCM 6")


def verify_move(audio, stream, destination):
    def observed():
        current = find_stream(audio, stream)
        if current is None:
            return False
        sources = source_index(audio.list("sources"))
        return True if sources.get(current["source"], {}).get("name") == destination else None

    return wait_for(observed, AudioError(f"Vesktop stream {stream['index']} did not move to {destination}"))


def rollback(audio, moves, profile_change, cause):
    failures = []
    for move in reversed(moves):
        stream, old_name = move.stream, move.previous_source
        try:
            current = find_stream(audio, stream)
            if current is None:
                continue
            sources = source_index(audio.list("sources"))
            current_name = sources.get(current["source"], {}).get("name")
            if current_name == old_name and not move.may_be_pending:
                continue
            if current_name != old_name and current["source"] != move.target_index:
                raise AudioError(f"Vesktop stream {stream['index']} changed routing concurrently")
            if not any(source.get("name") == old_name for source in sources.values()):
                raise AudioError(f"Original source {old_name} disappeared")
            audio.run("pactl", "move-source-output", str(stream["index"]), old_name)
            if verify_move(audio, stream, old_name):
                print(f"Restored Vesktop stream {stream['index']} to {old_name}.", file=sys.stderr)
        except (AudioError, *DATA_ERRORS) as error:
            failures.append(str(error))
    if profile_change:
        try:
            restore_profile(audio, *profile_change)
        except (AudioError, *DATA_ERRORS) as error:
            failures.append(str(error))
    if failures:
        raise RollbackError(f"{cause}. Rollback incomplete. {' | '.join(failures)}")


def repair_routes(audio, streams, mic, change):
    moves = []
    routed = 0
    already_correct = 0
    try:
        for stream in streams:
            current = find_stream(audio, stream)
            if current is None:
                audio.debug(f"Vesktop stream {stream['index']} closed before routing")
                continue
            sources = audio.list("sources")
            target = find_mic(sources)
            if target is None or target["name"] != mic["name"]:
                raise DeviceUnavailable("The Intel microphone disappeared during routing")
            original = source_index(sources).get(current["source"])
            if not is_mic_stream(current, original):
                continue
            if original is None:
                raise AudioError(f"Cannot identify the original source of Vesktop stream {stream['index']}")
            if original["index"] == target["index"]:
                already_correct += 1
                continue

            # Record the undo before issuing the move. A timed-out command
            # may have already changed the stream's route.
            move = StreamMove(stream, original["name"], target["index"])
            moves.append(move)
            try:
                audio.run("pactl", "move-source-output", str(stream["index"]), target["name"])
                move.may_be_pending = True
            except (CommandTimeout, KeyboardInterrupt):
                move.may_be_pending = True
                raise
            except AudioError:
                if find_stream(audio, stream) is not None:
                    raise
                audio.debug(f"Vesktop stream {stream['index']} closed during the move")
                continue
            verified = verify_move(audio, stream, target["name"])
            move.may_be_pending = False
            if verified:
                routed += 1
                audio.debug(f"Routed Vesktop stream {stream['index']} from {original['name']}")
    except (AudioError, KeyboardInterrupt, *DATA_ERRORS) as error:
        rollback(audio, moves, change, error)
        raise
    return routed, already_correct


def show_status(audio, sources, streams):
    print(f"Default input: {audio.run('pactl', 'get-default-source')}")
    card = find_card(audio.list("cards"))
    if card is None:
        print("Intel SOF card: missing")
    else:
        print(f"Intel SOF card: {card['name']} (active profile: {active_profile(card)})")
        for name, profile in profiles(card).items():
            state = profile.get("available", profile.get("availability", "unknown"))
            print(f"  {name} (availability: {state}, sources: {profile.get('sources', '?')})")
    mic = find_mic(sources)
    print(f"Intel PCM 6: {mic['name'] if mic else 'missing'}")
    for source in sources:
        if audio.verbose or not is_share_source(source):
            gain = ", ".join(channel.get("value_percent", "?")
                             for channel in (source.get("volume") or {}).values())
            print(f"Input {source['index']}: {source['name']} (mute: {source.get('mute')}, gain: {gain or '?'})")
    by_index = source_index(sources)
    vesktop = [stream for stream in streams if is_vesktop(stream)]
    for stream in vesktop:
        source = by_index.get(stream["source"])
        label = "mic candidate" if is_mic_stream(stream, source) else "excluded"
        print(f"Vesktop stream {stream['index']}: {source['name'] if source else 'unlinked'} ({label})")
    if not vesktop:
        print("No Vesktop recording streams.")


def show_plan(audio, sources, streams, mic, args):
    if mic is None:
        card = current_card(audio)
        choices = recovery_profiles(card)
        check_profile_switch(audio)
        print(f"Would try Intel profiles in order: {', '.join(choices)} (currently {active_profile(card)}).")

    by_index = source_index(sources)
    for stream in streams:
        original = by_index.get(stream["source"])
        if original is None:
            raise AudioError(f"Cannot identify the original source of Vesktop stream {stream['index']}")
        if mic is not None and original["index"] == mic["index"]:
            print(f"Vesktop stream {stream['index']} is already on Intel PCM 6.")
        else:
            print(f"Would move Vesktop stream {stream['index']} from {original['name']} to Intel PCM 6.")
    if args.unmute:
        print("Would unmute Intel PCM 6 if muted.")
    if args.gain is not None:
        print(f"Would set Intel PCM 6 gain to {args.gain}%.")
    if args.set_default:
        print("Would select Intel PCM 6 as the default input if needed.")


def apply_settings(audio, mic, args):
    # Apply explicit system-wide settings only after the routing transaction.
    name = mic["name"]
    if args.gain is not None:
        audio.run("pactl", "set-source-volume", name, f"{args.gain}%")
        print(f"Set Intel PCM 6 gain to {args.gain}%.")
    if args.unmute and mic.get("mute") is not False:
        audio.run("pactl", "set-source-mute", name, "0")
        print("Unmuted Intel PCM 6.")
    if args.set_default and audio.run("pactl", "get-default-source") != name:
        audio.run("pactl", "set-default-source", name)
        print("Selected Intel PCM 6 as the default input.")


def run(args):
    audio = Audio(args.verbose)
    sources = audio.list("sources")
    streams = audio.list("source-outputs")
    if args.status:
        show_status(audio, sources, streams)
        return

    by_index = source_index(sources)
    streams = [stream for stream in streams if is_mic_stream(stream, by_index.get(stream["source"]))]
    settings_requested = args.set_default or args.unmute or args.gain is not None
    if not streams and not settings_requested:
        print("No active Vesktop microphone streams. Start a mic test or call and retry.")
        return

    mic = find_mic(sources)
    if args.dry_run:
        show_plan(audio, sources, streams, mic, args)
        return
    change = None
    if mic is None:
        mic, change = recover_mic(audio)

    routed, already_correct = repair_routes(audio, streams, mic, change)
    if not routed and not already_correct and not settings_requested:
        rollback(audio, (), change, "Vesktop streams closed or changed")
        print("Vesktop has no remaining microphone streams to repair.")
        return

    if change:
        print(f"Activated Intel profile {change[1]} for this session.")
    if routed or already_correct:
        print(f"Vesktop streams on Intel PCM 6: {routed} moved, {already_correct} already correct.")
    if settings_requested:
        current_mic = find_mic(audio.list("sources"))
        if current_mic is None or current_mic["name"] != mic["name"]:
            raise DeviceUnavailable("The Intel microphone disappeared before applying the requested settings")
        apply_settings(audio, current_mic, args)


def gain_percent(value):
    try:
        percent = int(value.removesuffix("%"))
    except ValueError as error:
        raise argparse.ArgumentTypeError("gain must be a whole number from 0 to 100") from error
    if not 0 <= percent <= 100:
        raise argparse.ArgumentTypeError("gain must be a whole number from 0 to 100")
    return percent


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Exit status: 0 success or no work, 2 usage, 3 device/profile unavailable, "
               "4 audio command or routing error, 5 incomplete rollback, 130 interrupted.",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--status", "--diagnose", action="store_true", help="show the current audio configuration")
    mode.add_argument("--dry-run", action="store_true", help="preview changes without applying them")
    parser.add_argument("--verbose", "-v", action="store_true", help="show detailed diagnostics")
    parser.add_argument("--set-default", action="store_true", help="select the Intel mic as the default input")
    parser.add_argument("--unmute", action="store_true", help="unmute the Intel mic")
    parser.add_argument("--gain", type=gain_percent, metavar="PERCENT", help="set Intel mic gain from 0 to 100")
    args = parser.parse_args(argv)
    if args.status and (args.set_default or args.unmute or args.gain is not None):
        parser.error("--status cannot be combined with settings changes. Use --dry-run to preview them")

    try:
        if args.status or args.dry_run:
            run(args)
        else:
            with Path(__file__).open("rb") as lock:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError as error:
                    raise AudioError("Another Vesktop microphone repair is already running") from error
                run(args)
    except AudioError as error:
        print(f"Vesktop microphone repair: {error}", file=sys.stderr)
        return error.exit_code
    except DATA_ERRORS as error:
        print(f"Vesktop microphone repair: unexpected audio data ({error})", file=sys.stderr)
        return AudioError.exit_code
    except OSError as error:
        print(f"Vesktop microphone repair: {error}", file=sys.stderr)
        return AudioError.exit_code
    except KeyboardInterrupt:
        print("Vesktop microphone repair interrupted.", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
