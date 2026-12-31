"""Relay for Windows - Step 1 core: pair and connect to a phone over Wi-Fi.

Pure logic lives here (no GUI imports) so it can be unit-tested anywhere.
The phone side is Android wireless debugging (adb). The owner pairs once
with a 6-digit code shown on the phone, then connects on a second port
the phone shows on the same screen.
"""
import os
import shutil
import subprocess

PAIR_TIMEOUT_S = 35
CONNECT_TIMEOUT_S = 35


def validate_ipv4(text):
    parts = text.strip().split(".")
    if len(parts) != 4:
        return False
    for p in parts:
        if not p.isdigit() or not (0 <= int(p) <= 255):
            return False
    return True


def validate_port(text):
    t = text.strip()
    return t.isdigit() and 1 <= int(t) <= 65535


def validate_pairing_code(text):
    t = text.strip()
    return t.isdigit() and len(t) == 6


def find_adb(extra_dirs=None):
    """Return the path to adb, or None. Looks beside the program first,
    then in the standard Android SDK locations, then on PATH."""
    here = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        os.path.join(here, "adb.exe"),
        os.path.join(here, "platform-tools", "adb.exe"),
        os.path.join(here, "adb"),
        os.path.join(here, "platform-tools", "adb"),
    ]
    local = os.environ.get("LOCALAPPDATA", "")
    home = os.path.expanduser("~")
    for base in (local, home):
        if base:
            candidates.append(os.path.join(
                base, "Android", "Sdk", "platform-tools", "adb.exe"))
    for d in (extra_dirs or []):
        candidates.append(os.path.join(d, "adb.exe"))
        candidates.append(os.path.join(d, "adb"))
    for c in candidates:
        if os.path.isfile(c):
            return c
    return shutil.which("adb")


def pair_succeeded(output):
    return "Successfully paired" in output


def connect_succeeded(output):
    return "connected to" in output or "already connected" in output


def device_is_connected(devices_output, serial):
    """adb devices output: one line per device, '<serial>\\tdevice'."""
    for line in devices_output.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[0] == serial and parts[1] == "device":
            return True
    return False


def _run(adb, args, timeout):
    """Run one adb command. Returns (ok, plain_message). Never raises:
    every failure becomes a sentence the owner can act on."""
    try:
        proc = subprocess.run(
            [adb] + args, capture_output=True, text=True, timeout=timeout,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        out = (proc.stdout or "") + (proc.stderr or "")
        return proc.returncode, out.strip()
    except subprocess.TimeoutExpired:
        return None, "timed out"
    except OSError as exc:
        return None, str(exc)


def pair_and_connect(adb, ip, pair_port, code, connect_port, log=lambda s: None):
    """Pair, connect, then verify the phone really shows as a device.
    Returns (True, success sentence) or (False, exact reason it stopped)."""
    serial = "%s:%s" % (ip, connect_port)

    log("Pairing with %s:%s ..." % (ip, pair_port))
    rc, out = _run(adb, ["pair", "%s:%s" % (ip, pair_port), code],
                   PAIR_TIMEOUT_S)
    if rc is None:
        return False, ("Pairing timed out. Check the phone is on the same "
                       "Wi-Fi and the pairing code is still showing, then "
                       "try again.")
    if not pair_succeeded(out):
        return False, ("Pairing did not work. The phone said: %s. The usual "
                       "cause is an expired code - open 'Pair device with "
                       "pairing code' on the phone again for a fresh code."
                       % (out or "nothing"))

    log("Connecting to %s ..." % serial)
    rc, out = _run(adb, ["connect", serial], CONNECT_TIMEOUT_S)
    if rc is None:
        return False, ("Connecting timed out. Check the phone is on the "
                       "same Wi-Fi, then try again.")
    if not connect_succeeded(out):
        return False, ("Connect did not work. The phone said: %s. Use the "
                       "IP address and port on the main Wireless debugging "
                       "screen (not the pairing screen)." % (out or "nothing"))

    rc, out = _run(adb, ["devices"], CONNECT_TIMEOUT_S)
    if rc is None or not device_is_connected(out or "", serial):
        return False, ("Connected, but the phone does not show as ready. "
                       "Turn Wireless debugging off and on on the phone, "
                       "then try again.")
    return True, "Connected to the phone at %s. Relay can see the phone." % serial


def disconnect(adb, ip, connect_port):
    serial = "%s:%s" % (ip, connect_port)
    _run(adb, ["disconnect", serial], CONNECT_TIMEOUT_S)
    return "Disconnected from %s." % serial


# ---------------------------------------------------------------
# Step 1 v0.2: automatic setup. The owner presses one button; the
# program finds the phone on the same Wi-Fi itself (adb mDNS) and
# connects. The typed-numbers pairing above stays as the hidden
# fallback behind the program's help link.
# ---------------------------------------------------------------

APP_DOWNLOAD_URL = "https://github.com/BROKE-N-BORED/RELAY/releases/latest"
INSTALL_TIMEOUT_S = 120


def parse_mdns_services(output):
    """Parse `adb mdns services` output. Lines look like:
        adb-XXXX  _adb-tls-connect._tcp   192.168.1.5:37111
        adb-XXXX  _adb-tls-pairing._tcp   192.168.1.5:40222
    Returns [(name, kind, endpoint)] with kind 'connect' or 'pairing'."""
    found = []
    for line in output.splitlines():
        parts = line.split()
        if len(parts) < 3:
            continue
        name, svc, endpoint = parts[0], parts[1], parts[2]
        if svc.startswith("_adb-tls-connect"):
            kind = "connect"
        elif svc.startswith("_adb-tls-pairing"):
            kind = "pairing"
        else:
            continue
        host, _, port = endpoint.rpartition(":")
        if not validate_ipv4(host) or not validate_port(port):
            continue
        found.append((name, kind, endpoint))
    return found


def connected_serials(devices_output):
    out = []
    for line in devices_output.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[1] == "device":
            out.append(parts[0])
    return out


def phone_display_name(adb, serial):
    rc, out = _run(adb, ["-s", serial, "shell", "getprop",
                          "ro.product.model"], CONNECT_TIMEOUT_S)
    name = (out or "").strip()
    return name if name else serial


def discover_and_connect(adb, log=lambda s: None):
    """One-button setup: use an existing connection, else find the
    phone over mDNS and connect. Returns (ok, serial_or_None, msg)."""
    rc, out = _run(adb, ["devices"], CONNECT_TIMEOUT_S)
    serials = connected_serials(out or "")
    if serials:
        wifi = [s for s in serials if ":" in s]
        return True, (wifi[0] if wifi else serials[0]), \
            "Already connected to the phone."

    rc, out = _run(adb, ["mdns", "services"], CONNECT_TIMEOUT_S)
    services = parse_mdns_services(out or "")
    connects = [e for (_n, k, e) in services if k == "connect"]
    for ep in connects:
        log("Found the phone - connecting to %s ..." % ep)
        rc, cout = _run(adb, ["connect", ep], CONNECT_TIMEOUT_S)
        if connect_succeeded(cout or ""):
            rc2, dout = _run(adb, ["devices"], CONNECT_TIMEOUT_S)
            if device_is_connected(dout or "", ep):
                return True, ep, "Connected to the phone."
    if services and not connects:
        return False, None, (
            "Found the phone, but it is only offering pairing. Open "
            "Wireless debugging on the phone, tap 'Pair device with "
            "pairing code', then use the 'Need help connecting?' link.")
    return False, None, (
        "Could not find the phone on this Wi-Fi. Check the phone and "
        "this computer are on the same Wi-Fi and Wireless debugging "
        "is on, then try again.")


def install_app(adb, serial, apk_path):
    """Push-install the Relay app over the connection (no phone taps)."""
    rc, out = _run(adb, ["-s", serial, "install", "-r", apk_path],
                   INSTALL_TIMEOUT_S)
    if rc == 0 and "Success" in (out or ""):
        return True, "Relay is on the phone."
    return False, ("Installing did not work. The phone said: %s"
                   % (out or "nothing"))


def bundled_apk_path():
    here = os.path.dirname(os.path.abspath(__file__))
    for cand in (os.path.join(here, "relay.apk"),
                 os.path.join(os.path.dirname(here), "relay.apk")):
        if os.path.isfile(cand):
            return cand
    return None
