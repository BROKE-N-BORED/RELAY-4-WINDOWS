# Relay for Windows

**One program for a Windows computer that lets the owner's own Muse
control their phone** — the same phone harness already working from a
Linux computer, built for Windows, with Relay folded into the same
program instead of a second one.

The chain: the owner talks to their Muse → this program, running on
their Windows computer → the Relay app on their phone → the phone
does the work, and the owner watches it happen.

## Step 1 (this build, v0.2.0) — connect, automatically

One window, one job: connect this computer to the phone over Wi-Fi.
The owner presses **Find my phone** and the program does the rest:

1. It uses the Android tools bundled inside itself (no SDK to install).
2. It checks for a phone already connected, else finds the phone on
   the same Wi-Fi by itself (adb mDNS) and connects.
3. It shows the phone by name when connected, and keeps a short
   plain-words log of what happened.

Putting the Relay app on the phone is one more button: the program
push-installs it over the connection, or shows a **QR code** the
owner scans with the phone camera to download it. The old
type-the-numbers pairing survives only behind a "Need help
connecting?" link, as a fallback.
3. Checks the phone really shows as a ready device before it ever
   says "Connected". A task finishes, or it stops and says why.

No terminal is opened or needed at any point. Relay finds `adb` beside
itself, in a `platform-tools` folder, in the standard Android SDK
install location, or on PATH — and says so in plain words if it
cannot find it.

## What Step 1 is not yet

- No phone control yet (taps/typing) — that is Step 2, the hands.
- No live phone mirror on the PC yet — Step 3.
- No installer yet — Step 5. Until then the Windows build is produced
  by the GitHub Actions workflow in this repo (windows-latest,
  PyInstaller, one double-click `RelayForWindows.exe`).

## Files

- `app/relay_core.py` — pairing/connect logic, no GUI, unit-tested.
- `app/relay_windows.py` — the one window.
- `tests/test_core.py` — validation, output parsing, and the
  pair → connect → verify flow, including the failure paths.

Private project — Broke n' Bored Studio.
