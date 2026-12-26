# StikDebug 3.4.0 — logging and heartbeat stability patches

This build kit is a patch overlay, not a complete copy of StikDebug or an IPA.
It targets upstream release 3.4.0 exactly:
https://github.com/StikDebug/StikDebug/tree/a70698fb4d720c8dfcbe98b444e28ebfb8fe2b36

The source remains under the upstream license. Preserve its license and notices
when redistributing a build.

## SideStore source and automatic updates

Add this URL once in SideStore:

    https://raw.githubusercontent.com/andr-line/StikDebug-patched/main/source.json

The **Build and publish patched StikDebug** workflow runs automatically after
changes to patches, regression tests, the catalogue updater, or the release
workflow on main. It can also be started manually in GitHub Actions. A
successful run tests and archives the IPA, publishes a versioned GitHub
release, downloads and validates the published IPA, then commits the new
version to source.json. Failed builds or mismatched metadata cannot update
the catalogue. The releases are marked experimental while heartbeat backoff
is untested on device. Previous catalogue versions and release assets remain
available.

The IPA marketing version increases with each new release run, starting at
3.4.1, because SideStore may not detect changes to CFBundleVersion alone.
These numbering changes are for the unofficial patched builds: the upstream
source remains StikDebug 3.4.0. The bundle ID remains unchanged. The older
logging-only workflow is retained for diagnostic builds; it does not update
the catalogue.

Revision 1 was reported stable for one hour of Madeira gameplay. The
heartbeat-backoff variant is not yet tested on device.

## Diagnostic build kit: build without Xcode on your own machine

1. Create an empty GitHub repository (public or private). Check any Actions
   macOS runner minute quotas/billing before using the workflow.
2. Extract this ZIP and upload the CONTENTS of the buildkit folder into the
   root of your repository, preserving the folders and the hidden .github
   folder. GitHub's browser editor can create nested paths by entering the
   full filename. Alternatively, use Git on your Mac as shown below.
The initial upload (and subsequent changes to the workflow file on main) automatically starts a logging-only build. For additional manual builds:

3. Open the repository's Actions tab. Enable Actions if GitHub asks you to.
4. Select **Build StikDebug 3.4.0 logging fix** → **Run workflow**.
   Leave heartbeat_backoff unchecked for the first build.
5. Once the job succeeds, download its IPA artifact from the run summary.
   A browser may wrap the download in a ZIP; extract the .ipa if necessary.
6. Install/sign the resulting IPA with SideStore. The build deliberately
   does not contain an Apple signing identity. Keep the original app and
   pairing file backed up. The original bundle ID and upstream entitlements
   are unchanged; the sideloader may replace an existing same-ID install.
   Do not delete an existing installation until your pairing data is backed up.

Example Git commands (run inside the extracted buildkit; create your empty
repository first and replace YOUR-OWNER/YOUR-REPO):

    git init
    git add .
    git commit -m "Build kit for StikDebug 3.4.0 bounded logging"
    git branch -M main
    git remote add origin https://github.com/YOUR-OWNER/YOUR-REPO.git
    git push -u origin main

The workflow fetches the exact upstream revision, validates and applies the
patches, runs a Swift/Combine regression program, and archives/packages the
device app using the upstream Debug configuration and Xcode 27.1 on the
xcode-27 runner. No secrets or developer certificate are required for the
unsigned IPA. SideStore performs signing. This diagnostic workflow does not automatically publish a release.

## Test on device

1. Use the updated Madeira's own JIT script, if one is supplied, with the
   logging-only StikDebug build. Keep the same VPN and pairing configuration.
2. Perform an idle-only Madeira test for at least 2 minutes, then launch the
   Windows desktop; test for 5–10 minutes if the first run is successful.
3. In StikDebug Settings → Debugging, optionally turn on **Quiet Live Logs**.
   It suppresses live messages submitted as Info or Debug to the global
   LogManager (including routine startup/connection logs); typed Warning/Error
   messages are independently rate-limited. It does not mute the separate
   script console or native idevice_log.txt file.
4. If still failing, try a second build with heartbeat_backoff checked.
   This variant waits 250 ms only after failed heartbeat operations; successful
   heartbeat behavior and debugger packet handling are unchanged. It may
   change recovery latency; keep the logging-only build as a control.
5. Compare Analytics Data reports: CPU resource kills, memory footprint,
   scene-update watchdog, and any remaining SIGTRAP crash. A summary row
   "Log rate limit: dropped …" in the App console indicates backpressure
   activated; its count is not the same as the number of retained errors.

## What the first patch changes

- At most one outstanding delayed main-queue flush (250 ms); admission quotas
  are reset by its completion on main, not by producer wall-clock time.
- At most 48 routine logs, 16 warnings and 16 errors per flush. Warnings cannot
  consume the dedicated error quota. Excess events are dropped and counted
  in an aggregate warning when the main thread can run again.
- 1,000 retained rows maximum; input messages are bounded to the first 2 KiB
  of UTF-8 (invalid trailing scalar may decode to a replacement character).
- One published log snapshot per flush, with retained error count recomputed.
  Producer state is protected by a lock; Combine publication occurs outside
  the lock. The sole scheduled callback does not capture any individual logs.
- Console imports still support replace/append/clear and preserve row IDs,
  apply the hard history limit, and are published in the same batch.
  File reads/imports themselves and the native Rust logger are untouched.
- Optional persistent Quiet Live Logs switch (off by default).
  It only affects live messages classified by callers as routine; an error
  misclassified by an upstream caller as Info can be hidden in quiet mode.

## Evidence and limitations

The symbolicated StikDebug watchdog report dated 2026-12-26 01:15:46 identifies
LogManager.logs.modify at image offset 173004 and the LogManager.addLog
dispatch closure at 182684. Earlier CPU resource samples show those same
offsets. The fatal CPU report at 01:18:48 shows a 48-second CPU limit,
99% CPU average and footprint growth from 155.44 MB to 1618.72 MB.

Upstream LogManager queues one main operation for every incoming log and
mutates an @Published array for each one; its row cap is applied only AFTER
that work reaches main. This patch targets this confirmed hot path. It does
not establish which upstream producer emits the storm. The heartbeat
worker immediately retries several failure paths, making it a plausible
producer now corroborated by the repeated BrokenPipe heartbeat warnings seen on device. The optional second patch only adds backoff there.

The separate native crash in getAppIcon / idevice transport was not fixed
here; it may require a separate investigation of connection lifetimes.
Nor does this patch change Madeira's JIT protocol, process flags, pairing,
memory permissions, or JIT memory allocation.

Local validation: exact upstream LogManager blob SHA checked
(6b9de52e44e551de91f4d3e2c5ff0faf2c1122b2); both patches checked/applied
against downloaded release source, compared against intended modified files,
and workflow YAML parsed. No Swift compiler or Xcode was available in the
Linux workspace. GitHub Actions subsequently passed the native logging regression
program and full IPA builds for revision 1 and the first heartbeat-backoff
variant. Revision 1 was reported stable in a one-hour Madeira session. The
heartbeat patch still requires on-device testing.

The regression program deliberately blocks the main queue while a 150,116-event
concurrent burst is produced, verifies one publication, independent admission
quotas and the drop count, then checks quiet mode, replenishment, bounded
history, imported IDs/error counts, message size, clear ordering and Combine
observer reentrancy.

Upstream source references:
- StikDebug/Core/LogManager.swift
- StikDebug/Views/SettingsView.swift
- StikDebug/Device/JITEnableContext.swift
- .github/workflows/build_ipa.yml

No private crash reports or pairing data are included in this build kit.
