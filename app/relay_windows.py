"""Relay for Windows - Step 1 v0.2.0: one window, one job.

Pairs this Windows computer to the owner's phone over Wi-Fi, so the
owner's Muse can later drive the phone through this program.

v0.2 (2026-12-31, Joshua's go): the look from mock v0.2 that he
approved the rebuild on - Relay's own locked palette (the Android
app's colors.xml, sampled from the real reference screenshots), a
calm status dot instead of a headline (design-rules U16), a plain
explanation under anything that needs one (U20), a menu row (U38),
glass as the window layer only with a solid-enough working surface
(Part 3 technique 7) and a faint ember glow along the bottom edge.

Setup is automatic now (Fauve usability requirements, 2026-12-31):
the program bundles the Android tools, finds the phone on the same
Wi-Fi by itself, and connects on ONE button. Installing the Relay
app is either a quiet push over that connection, or a QR code she
scans. The typed-numbers pairing from v0.1 survives only as the
hidden fallback behind 'Need help connecting?'.
"""
import os
import queue
import sys
import threading
import tkinter as tk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import relay_core as core  # noqa: E402

VERSION = "0.2.0"

CANVAS = "#0A0A0B"
SURFACE = "#17171A"
CARD = "#232327"
INK = "#F5F5F2"
MUTED = "#9D9DA6"
ACCENT = "#E07B00"
ACCENT_ACTIVE = "#B85F00"
STOP = "#D43A2F"
HAIRLINE = "#333338"
QR_BG = "#F5F5F2"

W, H = 480, 660


def _make_background():
    """Near-black canvas, one charcoal panel, faint ember glow along
    the bottom edge (the Forge-family pattern, Relay's own tokens)."""
    from PIL import Image, ImageDraw, ImageFilter
    img = Image.new("RGB", (W, H), (10, 10, 11))
    glow = Image.new("RGB", (W, H), (0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for i in range(90):
        a = int(120 * (1 - i / 90) ** 2)
        gd.line([(0, H - 1 - i), (W, H - 1 - i)], fill=(a, int(a * 0.45), 0))
    glow = glow.filter(ImageFilter.GaussianBlur(28))
    from PIL import ImageChops
    img = ImageChops.add(img, glow)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([10, 10, W - 11, H - 11], radius=18,
                        fill=(23, 23, 26), outline=(51, 51, 56), width=1)
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "_relay_bg.png")
    img.save(path)
    return path


class RelayWindow:
    def __init__(self, root):
        self.root = root
        self.q = queue.Queue()
        self.serial = None
        self.phone_name = None
        self.log_lines = []
        root.title("Relay for Windows  %s" % VERSION)
        root.geometry("%dx%d" % (W, H))
        root.resizable(False, False)
        root.configure(bg=CANVAS)

        self.bg_img = tk.PhotoImage(file=_make_background())
        bg = tk.Label(root, image=self.bg_img, bd=0)
        bg.place(x=0, y=0)

        self._label("File     Help", 34, 22, size=10, fg=MUTED)
        self._label("Relay for Windows", 34, 52, size=19, bold=True)
        self._label("Connect this computer to your phone.", 34, 92,
                    size=10, fg=MUTED)

        # status: small dot + small bold text (U16, calm - never a headline)
        self.dot = tk.Canvas(root, width=14, height=14, bg=SURFACE,
                             highlightthickness=0, bd=0)
        self.dot.place(x=34, y=140)
        self._dot(ACCENT)
        self.status = self._label("Not connected", 56, 134, size=12, bold=True)
        self.detail = self._label(
            "Press the button and this computer finds the phone by itself.",
            56, 162, size=9, fg=MUTED, wrap=390)

        self.main_widgets = []
        self._build_main()
        self._build_qr()
        self._build_help()
        self.show_main()
        self.root.after(120, self._poll)

    # ------------------------------------------------------------ pieces
    def _label(self, text, x, y, size=11, fg=INK, bold=False, wrap=None):
        w = tk.Label(self.root, text=text, bg=SURFACE, fg=fg,
                     font=("Segoe UI", size, "bold" if bold else ""),
                     anchor="w", justify="left",
                     wraplength=wrap or 1000)
        w.place(x=x, y=y)
        return w

    def _dot(self, color):
        self.dot.delete("all")
        self.dot.create_oval(2, 2, 12, 12, fill=color, outline="")

    def _button(self, text, x, y, w, command, loud=True):
        b = tk.Button(self.root, text=text,
                      bg=ACCENT if loud else SURFACE,
                      fg="#FFFFFF" if loud else MUTED,
                      activebackground=ACCENT_ACTIVE if loud else SURFACE,
                      activeforeground="#FFFFFF" if loud else INK,
                      relief="flat", bd=0, cursor="hand2",
                      font=("Segoe UI", 13 if loud else 10,
                            "bold" if loud else ""), command=command)
        b.place(x=x, y=y, width=w, height=52 if loud else 26)
        return b

    def _log(self, text):
        self.log_lines = (self.log_lines + [text])[-3:]
        self.log_label.config(text="\n".join(self.log_lines))

    def _set_status(self, dot_color, head, detail):
        self._dot(dot_color)
        self.status.config(text=head)
        self.detail.config(text=detail)

    # ------------------------------------------------------------ main view
    def _build_main(self):
        w = []
        w.append(self._label(
            "The phone and this computer must be on the same Wi-Fi.\n"
            "On the phone, Relay must be on and Wireless debugging on.",
            34, 214, size=10, fg=MUTED, wrap=410))
        self.find_btn = self._button("Find my phone", 34, 282, 412,
                                     self._find_clicked)
        w.append(self.find_btn)
        self.install_btn = self._button("Put Relay on the phone", 34, 346,
                                        412, self._install_clicked)
        self.install_btn.place_forget()
        w.append(self.install_btn)
        self.qr_btn = self._button("Show the install code (QR)", 34, 356,
                                   200, self.show_qr, loud=False)
        w.append(self.qr_btn)
        self.help_btn = self._button("Need help connecting?", 246, 356,
                                     200, self.show_help, loud=False)
        w.append(self.help_btn)
        w.append(self._label("What happened", 34, 420, size=10, fg=MUTED,
                             bold=True))
        self.log_head = w[-1]
        self.log_label = self._label("", 34, 446, size=9, fg=MUTED, wrap=410)
        w.append(self.log_label)
        self.disconnect_btn = self._button("Disconnect", 34, 560, 110,
                                           self._disconnect_clicked,
                                           loud=False)
        self.disconnect_btn.place_forget()
        w.append(self.disconnect_btn)
        self.main_widgets = w

    # ------------------------------------------------------------ QR view
    def _build_qr(self):
        w = []
        w.append(self._label("Point the phone camera at the code.", 34, 214,
                             size=11, bold=True))
        w.append(self._label(
            "It opens the Relay app download. Tap Install on the phone.",
            34, 242, size=9, fg=MUTED, wrap=410))
        self.qr_label = tk.Label(self.root, bg=SURFACE, bd=0)
        self.qr_label.place(x=140, y=286)
        self.qr_label.place_forget()
        w.append(self.qr_label)
        try:
            import io
            import segno
            qr = segno.make(core.APP_DOWNLOAD_URL)
            buf = io.BytesIO()
            qr.save(buf, kind="png", scale=5, border=1, dark="#0A0A0B",
                    light=QR_BG)
            import base64
            self._qr_img = tk.PhotoImage(
                data=base64.b64encode(buf.getvalue()).decode())
            self.qr_label.config(image=self._qr_img, bg=QR_BG)
        except Exception:
            self.qr_label.config(
                text="Open this on the phone:\n%s" % core.APP_DOWNLOAD_URL,
                fg=INK, bg=SURFACE, font=("Segoe UI", 9), justify="left")
        w.append(self._label(core.APP_DOWNLOAD_URL, 34, 520, size=8,
                             fg=MUTED, wrap=410))
        back = self._button("Back", 34, 556, 90, self.show_main, loud=False)
        w.append(back)
        self.qr_widgets = w
        for x in w:
            x.place_forget()

    # ------------------------------------------------------------ help view
    def _build_help(self):
        w = []
        w.append(self._label(
            "Only if the button could not find the phone. On the phone, "
            "open Wireless debugging, then 'Pair device with pairing "
            "code', and type what it shows:", 34, 214, size=9, fg=MUTED,
            wrap=410))
        self.entries = {}
        fields = [("ip", "Phone IP address"),
                  ("pair_port", "Pairing port"),
                  ("code", "Pairing code (6 digits)"),
                  ("connect_port", "Connect port (main screen)")]
        y = 292
        for key, label in fields:
            w.append(self._label(label, 34, y, size=10))
            e = tk.Entry(self.root, bg=CARD, fg=INK, insertbackground=INK,
                         relief="flat", font=("Segoe UI", 12),
                         highlightthickness=0, bd=0)
            e.place(x=34, y=y + 24, width=412, height=30)
            e.place_forget()
            w.append(e)
            self.entries[key] = e
            y += 66
        self.pair_btn = self._button("Pair with these numbers", 34, 292 + 4 * 66 + 2,
                                     412, self._pair_clicked)
        w.append(self.pair_btn)
        back = self._button("Back", 34, 292 + 4 * 66 + 66, 90,
                            self.show_main, loud=False)
        w.append(back)
        self.help_widgets = w
        for x in w:
            x.place_forget()

    # ------------------------------------------------------------ switching
    def _swap(self, show, hide_groups):
        for group in hide_groups:
            for x in group:
                x.place_forget()
        # re-place the group being shown by rebuilding its geometry:
        if show is self.main_widgets:
            self.show_main()
        elif show is self.qr_widgets:
            self.show_qr()
        else:
            self.show_help()

    def show_main(self):
        for x in self.qr_widgets + self.help_widgets:
            x.place_forget()
        m = self.main_widgets
        m[0].place(x=34, y=214)
        self.find_btn.place(x=34, y=282, width=412, height=52)
        if self.serial:
            self.install_btn.place(x=34, y=346, width=412, height=52)
            self.disconnect_btn.place(x=34, y=560, width=110, height=26)
            self.qr_btn.place(x=34, y=412, width=200, height=26)
            self.help_btn.place(x=246, y=412, width=200, height=26)
            self.log_head.place(x=34, y=470)
            self.log_label.place(x=34, y=496)
        else:
            self.install_btn.place_forget()
            self.disconnect_btn.place_forget()
            self.qr_btn.place(x=34, y=356, width=200, height=26)
            self.help_btn.place(x=246, y=356, width=200, height=26)
            self.log_head.place(x=34, y=420)
            self.log_label.place(x=34, y=446)

    def show_qr(self):
        for x in self.main_widgets + self.help_widgets:
            x.place_forget()
        q = self.qr_widgets
        q[0].place(x=34, y=214)
        q[1].place(x=34, y=242)
        qw = self._qr_img.width() if hasattr(self, "_qr_img") else 220
        qh = self._qr_img.height() if hasattr(self, "_qr_img") else 220
        self.qr_label.place(x=(W - qw) // 2, y=282)
        q[3].place(x=34, y=282 + qh + 16)
        q[4].place(x=34, y=282 + qh + 46, width=90, height=26)

    def show_help(self):
        for x in self.main_widgets + self.qr_widgets:
            x.place_forget()
        h = self.help_widgets
        h[0].place(x=34, y=214)
        y = 292
        idx = 1
        for key in ("ip", "pair_port", "code", "connect_port"):
            h[idx].place(x=34, y=y)
            self.entries[key].place(x=34, y=y + 24, width=412, height=30)
            idx += 2
            y += 66
        self.pair_btn.place(x=34, y=292 + 4 * 66 + 2, width=412, height=52)
        h[-1].place(x=34, y=292 + 4 * 66 + 66, width=90, height=26)

    # ------------------------------------------------------------ actions
    def _find_clicked(self):
        self._set_status(ACCENT, "Looking for the phone...",
                         "This can take a few seconds.")
        self.find_btn.config(state="disabled")
        threading.Thread(target=self._find_work, daemon=True).start()

    def _find_work(self):
        adb = core.find_adb()
        if not adb:
            self.q.put(("stopped", None, None,
                        "Relay cannot find its Android tools. They are "
                        "meant to be inside the program - this copy looks "
                        "incomplete. Nothing was changed."))
            return
        ok, serial, msg = core.discover_and_connect(
            adb, log=lambda s: self.q.put(("log", None, None, s)))
        if ok:
            name = core.phone_display_name(adb, serial)
            self.q.put(("connected", serial, name, msg))
        else:
            self.q.put(("stopped", None, None, msg))

    def _install_clicked(self):
        adb = core.find_adb()
        apk = core.bundled_apk_path()
        if not apk:
            self.show_qr()
            self._log("No app file beside the program - use the code.")
            return
        self._set_status(ACCENT, "Putting Relay on the phone...",
                         "Keep the phone nearby.")
        threading.Thread(target=self._install_work, args=(adb, apk),
                         daemon=True).start()

    def _install_work(self, adb, apk):
        ok, msg = core.install_app(adb, self.serial, apk)
        self.q.put(("log", None, None, msg))
        self.q.put(("refresh", None, None, ""))

    def _pair_clicked(self):
        ip = self.entries["ip"].get().strip()
        pp = self.entries["pair_port"].get().strip()
        code = self.entries["code"].get().strip()
        cp = self.entries["connect_port"].get().strip()
        if not core.validate_ipv4(ip):
            self._set_status(STOP, "Stopped - check the IP address",
                             "It should look like 192.168.1.5, from the phone.")
            return
        if not core.validate_port(pp) or not core.validate_port(cp):
            self._set_status(STOP, "Stopped - check the ports",
                             "Ports are numbers from the phone screens.")
            return
        if not core.validate_pairing_code(code):
            self._set_status(STOP, "Stopped - check the pairing code",
                             "The code is exactly 6 numbers.")
            return
        self._set_status(ACCENT, "Working...", "Pairing, then connecting.")
        self.pair_btn.config(state="disabled")
        threading.Thread(target=self._pair_work, args=(ip, pp, code, cp),
                         daemon=True).start()

    def _pair_work(self, ip, pp, code, cp):
        adb = core.find_adb()
        if not adb:
            self.q.put(("stopped", None, None,
                        "Relay cannot find its Android tools."))
            return
        ok, msg = core.pair_and_connect(
            adb, ip, pp, code, cp,
            log=lambda s: self.q.put(("log", None, None, s)))
        if ok:
            serial = "%s:%s" % (ip, cp)
            name = core.phone_display_name(adb, serial)
            self.q.put(("connected", serial, name, msg))
        else:
            self.q.put(("stopped", None, None, msg))

    def _disconnect_clicked(self):
        adb = core.find_adb()
        if adb and self.serial and ":" in self.serial:
            ip, _, cp = self.serial.rpartition(":")
            core.disconnect(adb, ip, cp)
        self.serial = None
        self.phone_name = None
        self._set_status(ACCENT, "Not connected",
                         "Press the button and this computer finds the "
                         "phone by itself.")
        self._log("Disconnected.")
        self.show_main()

    # ------------------------------------------------------------ results
    def _poll(self):
        try:
            while True:
                kind, serial, name, msg = self.q.get_nowait()
                if kind == "log":
                    self._log(msg)
                elif kind == "connected":
                    self.serial, self.phone_name = serial, name
                    self._set_status(
                        ACCENT, "Connected",
                        "This computer can see %s. Relay is ready to be "
                        "put on the phone, if it is not there already."
                        % (name or "the phone"))
                    self._log(msg)
                    self.find_btn.config(state="normal")
                    self.pair_btn.config(state="normal")
                    self.show_main()
                elif kind == "stopped":
                    self._set_status(STOP, "Stopped", msg)
                    self._log(msg)
                    self.find_btn.config(state="normal")
                    self.pair_btn.config(state="normal")
                elif kind == "refresh":
                    self.show_main()
        except queue.Empty:
            pass
        self.root.after(120, self._poll)


def main():
    root = tk.Tk()
    RelayWindow(root)
    root.mainloop()


if __name__ == "__main__":
    main()
