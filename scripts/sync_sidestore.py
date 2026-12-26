"""Update the existing AltSource from a verified GitHub release IPA."""
import argparse
import hashlib
import json
import plistlib
import zipfile
from datetime import datetime
from pathlib import Path

def version_key(entry):
    return tuple(int(x) for x in entry["version"].split(".")), int(entry["buildVersion"])

def sync(source, release, ipa, expected_version, expected_build, repository):
    if release["draft"]:
        raise ValueError("Cannot catalogue a draft release")
    asset, = [a for a in release["assets"] if a["name"] == ipa.name and a["state"] == "uploaded"]
    digest = hashlib.sha256(ipa.read_bytes()).hexdigest()
    if asset["size"] != ipa.stat().st_size or asset.get("digest") != "sha256:" + digest:
        raise ValueError("Release asset checksum or size mismatch")
    url = f"https://github.com/{repository}/releases/download/{release['tag_name']}/{ipa.name}"
    if asset["browser_download_url"] != url:
        raise ValueError("Unexpected download URL")
    with zipfile.ZipFile(ipa) as archive:
        if archive.testzip() is not None:
            raise ValueError("Corrupt IPA")
        info = plistlib.loads(archive.read("Payload/StikDebug.app/Info.plist"))
    package = info["CFBundleIdentifier"]
    version = info["CFBundleShortVersionString"]
    build = str(info["CFBundleVersion"])
    if package != "com.stik.stikdebug" or version != expected_version or build != expected_build:
        raise ValueError(f"Unexpected IPA identity: {package} {version} ({build})")
    date = release["published_at"]
    datetime.fromisoformat(date.replace("Z", "+00:00"))
    app, = [a for a in source["apps"] if a["bundleIdentifier"] == package]
    entry = {
        "version": version, "buildVersion": build, "date": date,
        "localizedDescription": release["body"].strip(),
        "downloadURL": url, "size": asset["size"],
        "minOSVersion": info["MinimumOSVersion"],
    }
    versions = app["versions"]
    matches = [e for e in versions if version_key(e) == version_key(entry)]
    if any(e["downloadURL"] != url or e["size"] != entry["size"] for e in matches):
        raise ValueError("Version/build collision: refusing to replace an existing release")
    versions = [e for e in versions if version_key(e) != version_key(entry)] + [entry]
    versions.sort(key=version_key, reverse=True)
    app["versions"] = versions
    latest = versions[0]
    app.update({
        "version": latest["version"], "versionDate": latest["date"],
        "versionDescription": latest["localizedDescription"],
        "downloadURL": latest["downloadURL"], "size": latest["size"],
        "subtitle": "Unofficial StikDebug 3.4.0 stability patches",
    })
    description = (
        "Unofficial patches of upstream StikDebug 3.4.0 (commit a70698f). "
        "Created to address excessive CPU and memory use while enabling Madeira JIT: "
        "crash diagnostics identified LogManager.addLog and logs.modify as hotspots. "
        "Revision 1 bounds and batches native logging, applies backpressure and offers optional Quiet Live Logs; "
        "one hour of stable gameplay was reported on a physical iPad. "
        "Newer builds also wait 250 ms after failed heartbeat calls to reduce rapid retries on closed connections. "
        "The heartbeat fix is experimental until tested on a physical device. "
        "SideStore-facing version numbers increment independently of the original upstream version. "
        "Previous releases remain available in the version history."
    )
    source["description"] = description
    app["localizedDescription"] = description
    return source

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source", type=Path, default=Path("source.json"))
    p.add_argument("--release", type=Path, required=True)
    p.add_argument("--ipa", type=Path, required=True)
    p.add_argument("--version", required=True)
    p.add_argument("--build", required=True)
    p.add_argument("--repository", required=True)
    args = p.parse_args()
    result = sync(json.loads(args.source.read_text()), json.loads(args.release.read_text()),
                  args.ipa, args.version, args.build, args.repository)
    args.source.write_text(json.dumps(result, indent=2) + "\n")
    print(f"Verified and catalogued {args.version} ({args.build}).")

if __name__ == "__main__":
    main()
