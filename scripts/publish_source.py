import hashlib
import json
import plistlib
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ipa = Path("dist/StikDebug-3.4.0-logging.ipa")
expected = "9ea40bc26bc6f92d3e051c7fe6cbe68a5ac3e9d6cd1bd7d6ba188a4927593285"
assert hashlib.sha256(ipa.read_bytes()).hexdigest() == expected, "IPA checksum mismatch"
with zipfile.ZipFile(ipa) as archive:
    assert archive.testzip() is None, "Damaged IPA"
    info = plistlib.loads(archive.read("Payload/StikDebug.app/Info.plist"))
assert info["CFBundleShortVersionString"] == "3.4.0", info
name = "StikDebug (Logging Patch)"
version = info["CFBundleShortVersionString"]
build = str(info["CFBundleVersion"])
date = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
repo = "andr-line/StikDebug-patched"
source_url = f"https://raw.githubusercontent.com/{repo}/main/source.json"
download = f"https://github.com/{repo}/releases/download/v3.4.0-logging-r1/{ipa.name}"
icon = "https://raw.githubusercontent.com/StikDebug/StikDebug/a70698fb4d720c8dfcbe98b444e28ebfb8fe2b36/assets/StikDebug_Rounded_Corners.png"
description = (
    "Unofficial patch of StikDebug 3.4.0 (upstream commit a70698f). "
    "Created to address excessive CPU and memory use when enabling JIT for Madeira on iPadOS. "
    "Crash diagnostics identified native LogManager.addLog and logs.modify as hotspots; "
    "iPadOS terminated StikDebug for excessive CPU use, interrupting the debugger session. "
    "This build bounds retained logs and pending work, batches UI updates, applies backpressure, "
    "and offers optional Quiet Live Logs to suppress routine entries. "
    "Debugger and JIT protocol behavior are unchanged by the logging patch. "
    "Native logging regression tests passed, but the fix is not yet verified on a physical device. "
    "The experimental heartbeat backoff is not included."
)
release_notes = (
    "Logging patch r1 for upstream StikDebug 3.4.0. "
    "Bounded and batched native logging with backpressure and optional Quiet Live Logs. "
    "Addresses the CPU and memory overload observed during Madeira JIT sessions. "
    "Unsigned IPA for sideloading; native regression tests passed; device validation pending."
)
entry = {
    "version": version, "buildVersion": build, "date": date,
    "localizedDescription": release_notes, "downloadURL": download,
    "size": ipa.stat().st_size,
}
if info.get("MinimumOSVersion"):
    entry["minOSVersion"] = info["MinimumOSVersion"]
source = {
    "name": "andr-line StikDebug Patched",
    "identifier": "io.github.andr-line.stikdebug-patched",
    "sourceURL": source_url,
    "subtitle": "StikDebug 3.4.0 native logging fix",
    "description": description,
    "iconURL": icon,
    "apps": [{
        "name": name,
        "bundleIdentifier": info["CFBundleIdentifier"],
        "developerName": "StikDebug contributors / andr-line",
        "subtitle": "Unofficial logging stability patch",
        "localizedDescription": description,
        "iconURL": icon,
        "versions": [entry],
        "version": version,
        "versionDate": date,
        "versionDescription": release_notes,
        "downloadURL": download,
        "size": entry["size"],
    }],
    "news": [],
}
# The bootstrap workflow must never reset a populated source on rerun.
source_path = Path("source.json")
if source_path.exists():
    existing = json.loads(source_path.read_text())
    if existing.get("identifier") != source["identifier"]:
        raise ValueError("Unexpected existing source identifier")
    if not any(v["version"] == version and v["buildVersion"] == build
               for app in existing["apps"] if app["bundleIdentifier"] == info["CFBundleIdentifier"]
               for v in app["versions"]):
        raise ValueError("Existing source does not contain bootstrap release; refusing to overwrite")
    print("Existing source preserved.")
else:
    source_path.write_text(json.dumps(source, indent=2) + "\n")
Path("dist/release-notes.md").write_text(description + "\n\n" + release_notes + "\n\nSHA-256: `" + expected + "`\n")
print(f"Validated {info['CFBundleIdentifier']} version {version} ({build}), {entry['size']} bytes.")
