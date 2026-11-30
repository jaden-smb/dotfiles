#!/usr/bin/env python3
"""Inspect or repair ASUS X415JAB HDMI audio from the desktop session."""
import argparse
import json
import subprocess
import sys
import time

sys.dont_write_bytecode = True
import setup

CARD = "alsa_card.pci-0000_00_1f.3-platform-skl_hda_dsp_generic"
HDMI_PREFIX = "alsa_output.pci-0000_00_1f.3-platform-skl_hda_dsp_generic.HiFi__HDMI"
SPEAKERS = "alsa_output.usb-ASUSTeK_COMPUTER_INC._C-Media_R__Audio-00.analog-stereo"


def run(*args):
    result = subprocess.run(args, capture_output=True, text=True, timeout=5)
    if result.returncode:
        raise setup.SetupError(f"{' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout.strip()


def objects(kind):
    return json.loads(run("pactl", "--format=json", "list", kind))


def ports(row):
    values = row.get("ports") or []
    return [dict(info, name=name) for name, info in values.items()] if isinstance(values, dict) else values


def pcm_property(row):
    properties = row.get("properties", {})
    return properties.get("api.alsa.pcm.device", properties.get("alsa.device"))


def read_status():
    card = next((card for card in objects("cards")
                 if card["name"] == CARD
                 and card.get("properties", {}).get("api.alsa.card.longname") == setup.CARD_LONG_NAME), None)
    if card is None:
        raise setup.SetupError("The ASUS Intel SOF card is missing from PipeWire")
    hdmi_ports = [port for port in ports(card) if port.get("type", "").lower() == "hdmi"]
    sources = objects("sources")
    mic = [source for source in sources
           if (source.get("properties", {}).get("api.alsa.card.longname") == setup.CARD_LONG_NAME
               and str(pcm_property(source)) == "6"
               and not source.get("monitor_source")
               and source.get("properties", {}).get("api.alsa.pcm.stream") == "capture")]
    sinks = [sink for sink in objects("sinks")
             if sink["name"] == SPEAKERS or sink["name"].startswith(HDMI_PREFIX)]
    default = run("pactl", "get-default-sink")
    return card["active_profile"], hdmi_ports, mic, sinks, default


def print_status(snapshot):
    profile, hdmi_ports, mic, sinks, default = snapshot
    print(f"Intel SOF profile: {profile}")
    for port in hdmi_ports:
        print(f"{port['name']}: {port.get('availability', 'unknown')}")
    print(f"Intel PCM 6 capture: {', '.join(source['name'] for source in mic) or 'missing'}")
    for sink in sinks:
        props = sink.get("properties", {})
        print(f"{sink['name']} ({props.get('api.alsa.path', '?')}, "
              f"priority {props.get('priority.session', '?')})")
    print(f"Default output: {default}")


def verify(snapshot):
    profile, hdmi_ports, mic, sinks, _ = snapshot
    available = any(port.get("availability") == "available" for port in hdmi_ports)
    expected = "HiFi" if available else "MicOnly"
    if profile != expected:
        raise setup.SetupError(f"Expected {expected} with the current HDMI availability. "
                               f"Found {profile}. Check saved profile selections")
    if len(mic) != 1 or not mic[0]["name"].endswith(".HiFi__Mic1__source"):
        raise setup.SetupError("Expected one Intel PCM 6 capture node with the shared HiFi source name")
    if not any(sink["name"] == SPEAKERS for sink in sinks):
        raise setup.SetupError("The C-Media analog sink is missing")
    usable = []
    for sink in sinks:
        if not sink["name"].startswith(HDMI_PREFIX):
            continue
        active = sink.get("active_port")
        if isinstance(active, dict):
            active = active.get("name")
        if any(port["name"] == active and port.get("availability") == "available" for port in ports(sink)):
            usable.append(sink["name"])
        number = sink["name"].removeprefix(HDMI_PREFIX).removesuffix("__sink")
        props = sink.get("properties", {})
        path = props.get("api.alsa.path", "")
        if number not in ("1", "2", "3") or (str(pcm_property(sink)) != number and not path.endswith(f",{number}")):
            raise setup.SetupError(f"{sink['name']} does not use the expected HDMI PCM")
        if str(props.get("priority.session")) != "1400":
            raise setup.SetupError(f"The HDMI routing priority did not apply to {sink['name']}")
    if available and not usable:
        raise setup.SetupError("An available HDMI card port has no usable playback sink")
    return usable


def enable_automatic_output(usable):
    if not usable:
        raise setup.SetupError("Connect and power on an HDMI audio endpoint first")
    # Only forget the saved output, preserving the user's microphone default.
    run("wpctl", "clear-default", "0")
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        sink = run("pactl", "get-default-sink")
        if sink in usable:
            print(f"Automatic HDMI output selected: {sink}")
            return
        time.sleep(0.2)
    raise setup.SetupError("Cleared the output pin, but WirePlumber did not select an HDMI sink")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="operation", required=True)
    for operation in ("apply", "restore"):
        commands.add_parser(operation).add_argument("--dry-run", action="store_true")
    for operation in ("status", "verify", "automatic-output"):
        commands.add_parser(operation)
    args = parser.parse_args(argv)
    if args.operation in ("apply", "restore"):
        operation = "install" if args.operation == "apply" else "rollback"
        return setup.main([operation] + (["--dry-run"] if args.dry_run else []))
    try:
        setup.check_hardware()
        snapshot = read_status()
        print_status(snapshot)
        if args.operation != "status":
            usable = verify(snapshot)
            if args.operation == "automatic-output":
                enable_automatic_output(usable)
            else:
                print("Verified the live profile, PCM 6 source, and available playback routes.")
    except (setup.SetupError, subprocess.SubprocessError, OSError, ValueError, KeyError, TypeError) as error:
        print(f"ASUS HDMI audio: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
