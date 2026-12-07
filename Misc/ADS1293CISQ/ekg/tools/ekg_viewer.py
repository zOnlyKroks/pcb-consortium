"""
ADS1293 ECG monitor
Medical-style display for the ESP32-S3 firmware (src/main.cpp).

- ECG paper: 25 mm/s, 10 mm/mV, 1 mm / 5 mm grid
- Leads I, II and III (III = II - I), sweep display like a bedside monitor
- 0.5 Hz high-pass + 50 Hz notch (firmware) + 40 Hz low-pass (here)
- Heart rate from QRS detection, lead-off / RLD warnings from the board's status lines

Serial format: t_ms,code_ch1,leadI_mV,leadII_mV   ('#' lines = status)
Keys (forwarded to the board): r = RLD on/off, e = RLD electrode 4<->5, n = notch, l = lead-off detect, s = status
"""

import re
import sys
import time
from collections import deque

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import serial
import serial.tools.list_ports
from matplotlib.animation import FuncAnimation
from matplotlib.ticker import MultipleLocator

BAUD_RATE = 921600
FS = 320.0                 # firmware output rate
WINDOW_S = 6.0             # seconds across the screen
N = int(FS * WINDOW_S)
GAP = int(0.12 * FS)       # erase bar ahead of the sweep
Y_MV = 1.6                 # +- range per strip

PAPER = "#fffaf7"
GRID_MINOR = "#f6d3d0"
GRID_MAJOR = "#e9a19b"
TRACE = "#161616"
TRACE_OFF = "#b8b8b8"
OK_GREEN = "#2e7d32"
ALERT = "#c62828"

# free the command keys from matplotlib's default bindings
for k in ("keymap.home", "keymap.save", "keymap.back", "keymap.forward", "keymap.pan", "keymap.zoom",
          "keymap.grid", "keymap.grid_minor", "keymap.yscale", "keymap.xscale", "keymap.fullscreen"):
    if k in matplotlib.rcParams:
        matplotlib.rcParams[k] = [x for x in matplotlib.rcParams[k] if x not in tuple("renlsh")]


class Biquad:
    def __init__(self, b, a):
        self.b0, self.b1, self.b2 = b
        self.a1, self.a2 = a
        self.x1 = self.x2 = self.y1 = self.y2 = 0.0

    def step(self, x):
        y = self.b0 * x + self.b1 * self.x1 + self.b2 * self.x2 - self.a1 * self.y1 - self.a2 * self.y2
        self.x2, self.x1, self.y2, self.y1 = self.x1, x, self.y1, y
        return y


def lowpass(fc, fs, q=0.7071):
    w0 = 2 * np.pi * fc / fs
    al, c = np.sin(w0) / (2 * q), np.cos(w0)
    a0 = 1 + al
    return Biquad(((1 - c) / 2 / a0, (1 - c) / a0, (1 - c) / 2 / a0), (-2 * c / a0, (1 - al) / a0))


def bandpass(f0, fs, q):
    w0 = 2 * np.pi * f0 / fs
    al, c = np.sin(w0) / (2 * q), np.cos(w0)
    a0 = 1 + al
    return Biquad((al / a0, 0.0, -al / a0), (-2 * c / a0, (1 - al) / a0))


class QRSDetector:
    """Band-pass -> energy -> moving average -> adaptive threshold with refractory period."""

    def __init__(self, fs):
        self.fs = fs
        self.bp = bandpass(12.0, fs, 1.0)
        self.win = deque(maxlen=int(0.10 * fs))
        self.acc = 0.0
        self.peak = 0.0
        self.above = False
        self.n = 0
        self.last = None
        self.rr = deque(maxlen=8)

    def step(self, x):
        self.n += 1
        e = self.bp.step(x) ** 2
        if len(self.win) == self.win.maxlen:
            self.acc -= self.win[0]
        self.win.append(e)
        self.acc += e
        m = self.acc / len(self.win)
        self.peak = max(m, self.peak * 0.9993)          # decays ~20 %/s
        thr = 0.30 * self.peak
        beat = False
        refractory = self.last is not None and (self.n - self.last) < 0.25 * self.fs
        if not self.above and m > thr and not refractory and self.n > self.fs:
            self.above = True
            if self.last is not None:
                rr = (self.n - self.last) / self.fs
                if 0.27 < rr < 2.0:
                    self.rr.append(rr)
            self.last = self.n
            beat = True
        elif self.above and m < 0.5 * thr:
            self.above = False
        return beat

    def bpm(self):
        if len(self.rr) < 2 or self.last is None or (self.n - self.last) > 3 * self.fs:
            return None
        return 60.0 / float(np.median(self.rr))


class ECGMonitor:
    LEADS = (("I", (1, 2)), ("II", (1, 3)), ("III", (2, 3)))

    def __init__(self, port):
        self.port = port
        self.ser = None
        self.rx = b""

        self.idx = 0
        self.data = np.full((3, N), np.nan)
        self.t = np.arange(N) / FS
        self.lp = [lowpass(40.0, FS) for _ in range(2)]
        self.qrs = QRSDetector(FS)
        self.beat_flash = 0

        self.leads_off = set()          # electrode numbers reported OFF
        self.flags = set()              # CMOR / RLDRAIL / ...
        self.rld_electrode = None
        self.last_rx = time.time()
        self.notice = ""

        self._build_figure()

    # ------------------------------------------------------------------ figure
    def _build_figure(self):
        self.fig = plt.figure(figsize=(15, 9.6), facecolor="white")
        self.fig.canvas.manager.set_window_title("ADS1293 ECG monitor")
        gs = self.fig.add_gridspec(4, 1, height_ratios=[0.55, 1, 1, 1], hspace=0.08,
                                   left=0.04, right=0.985, top=0.97, bottom=0.06)

        info = self.fig.add_subplot(gs[0])
        info.set_axis_off()
        info.set_xlim(0, 1)
        info.set_ylim(0, 1)
        self.heart = info.text(0.0, 0.42, "♥", fontsize=46, color="#e0e0e0", va="center")
        self.bpm_txt = info.text(0.055, 0.42, "--", fontsize=46, fontweight="bold", color="#202124", va="center")
        info.text(0.135, 0.30, "bpm", fontsize=16, color="#5f6368", va="center")
        self.status_txt = info.text(0.30, 0.62, "", fontsize=17, fontweight="bold", va="center")
        self.detail_txt = info.text(0.30, 0.22, "", fontsize=11, color="#5f6368", va="center")
        info.text(1.0, 0.62, "25 mm/s   10 mm/mV", fontsize=13, color="#3c4043", ha="right", va="center")
        info.text(1.0, 0.22, "0.5–40 Hz, 50 Hz notch", fontsize=11, color="#5f6368", ha="right", va="center")

        self.axes, self.lines, self.off_txt = [], [], []
        for i, (name, _) in enumerate(self.LEADS):
            ax = self.fig.add_subplot(gs[i + 1])
            ax.set_facecolor(PAPER)
            ax.set_xlim(0, WINDOW_S)
            ax.set_ylim(-Y_MV, Y_MV)
            ax.set_aspect(10.0 / 25.0, adjustable="box")      # 1 mV = 10 mm, 1 s = 25 mm
            ax.xaxis.set_major_locator(MultipleLocator(0.2))
            ax.xaxis.set_minor_locator(MultipleLocator(0.04))
            ax.yaxis.set_major_locator(MultipleLocator(0.5))
            ax.yaxis.set_minor_locator(MultipleLocator(0.1))
            ax.grid(which="minor", color=GRID_MINOR, linewidth=0.5)
            ax.grid(which="major", color=GRID_MAJOR, linewidth=0.9)
            ax.tick_params(which="both", length=0, labelbottom=False, labelleft=False)
            for s in ax.spines.values():
                s.set_color(GRID_MAJOR)
            ax.text(0.008, 0.88, name, transform=ax.transAxes, fontsize=15, fontweight="bold",
                    color="#202124", va="top")
            line, = ax.plot(self.t, self.data[i], color=TRACE, linewidth=1.25, animated=True)
            off = ax.text(0.5, 0.5, "", transform=ax.transAxes, ha="center", va="center", fontsize=20,
                          fontweight="bold", color=ALERT, animated=True)
            self.axes.append(ax)
            self.lines.append(line)
            self.off_txt.append(off)

        self.fig.text(0.04, 0.018, "keys:  r RLD on/off   e RLD electrode 4↔5   n notch   l lead-off detect   "
                      "s status", fontsize=10, color="#80868b")
        for a in (self.heart, self.bpm_txt, self.status_txt, self.detail_txt):
            a.set_animated(True)
        self.fig.canvas.mpl_connect("key_press_event", self.on_key)

    # ------------------------------------------------------------------ serial
    def connect(self):
        try:
            s = serial.Serial()
            s.port = self.port
            s.baudrate = BAUD_RATE
            s.timeout = 0
            s.dtr = False          # do not pulse EN/IO0 on open -> board keeps running
            s.rts = False
            s.open()
        except Exception as e:
            print(f"Error connecting: {e}")
            return False
        self.ser = s
        print(f"Connected to {self.port} at {BAUD_RATE} baud")
        return True

    def on_key(self, event):
        if self.ser and event.key in tuple("renlsh"):
            self.ser.write(event.key.encode())

    def handle_status(self, line):
        print(line)
        if line.startswith("# LEADS"):
            self.leads_off = {int(n) for n, st in re.findall(r"(\d):(ok|OFF)", line) if st == "OFF"}
        elif line.startswith("# STATS"):
            m = re.search(r"err=0x[0-9A-Fa-f]{2}((?: [A-Z0-9]+)*)", line)
            self.flags = set(m.group(1).split()) if m else set()
        elif line.startswith("# RLD"):
            m = re.search(r"electrode (\d)", line)
            if m:
                self.rld_electrode = int(m.group(1))
        elif "=== ADS1293" in line:
            self.notice = "board restarted"
            self.leads_off, self.flags = set(), set()

    def read_serial(self):
        n = self.ser.in_waiting
        if not n:
            return
        self.last_rx = time.time()
        self.rx += self.ser.read(n)
        *lines, self.rx = self.rx.split(b"\n")
        for raw in lines:
            line = raw.decode("utf-8", errors="ignore").strip()
            if not line:
                continue
            if line.startswith("#"):
                self.handle_status(line)
                continue
            parts = line.split(",")
            if len(parts) != 4:
                continue
            try:
                v1, v2 = float(parts[2]), float(parts[3])
            except ValueError:
                continue
            self.add_sample(v1, v2)

    def add_sample(self, v1, v2):
        l1 = self.lp[0].step(v1)
        l2 = self.lp[1].step(v2)
        l3 = l2 - l1
        i = self.idx
        self.data[0, i], self.data[1, i], self.data[2, i] = l1, l2, l3
        self.data[:, [(i + k) % N for k in range(1, GAP)]] = np.nan
        self.idx = (i + 1) % N

        src = l1 if 3 in self.leads_off else l2      # detect on lead II unless LL is off
        if not ({1, 2, 3} <= self.leads_off) and self.qrs.step(src):
            self.beat_flash = 6

    # ------------------------------------------------------------------ drawing
    def update(self, _frame):
        if self.ser:
            self.read_serial()

        for k, (name, elec) in enumerate(self.LEADS):
            off = [e for e in elec if e in self.leads_off]
            self.lines[k].set_ydata(np.clip(self.data[k], -Y_MV * 1.05, Y_MV * 1.05))
            self.lines[k].set_color(TRACE_OFF if off else TRACE)
            self.off_txt[k].set_text(f"LEAD OFF  (electrode {', '.join(map(str, off))})" if off else "")

        bpm = self.qrs.bpm()
        self.bpm_txt.set_text(f"{bpm:.0f}" if bpm else "--")
        self.heart.set_color("#e53935" if self.beat_flash > 0 else "#e0e0e0")
        self.beat_flash = max(0, self.beat_flash - 1)

        stale = time.time() - self.last_rx > 1.5
        if stale:
            self.status_txt.set_text("No data from board")
            self.status_txt.set_color(ALERT)
            self.detail_txt.set_text("check USB / COM port, or the board is restarting")
        elif self.leads_off:
            self.status_txt.set_text("Electrode off: " + ", ".join(map(str, sorted(self.leads_off))))
            self.status_txt.set_color(ALERT)
            hint = "if all are off: the right-leg / RLD electrode has no contact"
            self.detail_txt.set_text(hint if self.leads_off >= {1, 2, 3} else "press the pad on, plug fully in")
        elif self.flags & {"CMOR", "RLDRAIL"}:
            self.status_txt.set_text("Body not referenced (RLD)")
            self.status_txt.set_color(ALERT)
            self.detail_txt.set_text("right-leg drive electrode: contact / which electrode (key e)")
        else:
            self.status_txt.set_text("Leads OK")
            self.status_txt.set_color(OK_GREEN)
            rld = f"RLD on electrode {self.rld_electrode}" if self.rld_electrode else "RLD on"
            self.detail_txt.set_text(rld + (f"   ({self.notice})" if self.notice else ""))

        return (*self.lines, *self.off_txt, self.heart, self.bpm_txt, self.status_txt, self.detail_txt)

    def start(self):
        if not self.connect():
            return
        self._ani = FuncAnimation(self.fig, self.update, interval=40, blit=True, cache_frame_data=False)
        plt.show()
        self.ser.close()
        print("Disconnected")


def pick_port():
    ports = serial.tools.list_ports.comports()
    usb = [p for p in ports if "USB" in (p.hwid or "")]
    if len(usb) == 1:
        return usb[0].device
    print("\nAvailable COM ports:")
    for i, p in enumerate(ports):
        print(f"  {i + 1}. {p.device} - {p.description}")
    if not ports:
        sys.exit("No COM ports found!")
    sel = input("\nCOM port number (or name): ").strip()
    try:
        return ports[int(sel) - 1].device
    except (ValueError, IndexError):
        return sel


if __name__ == "__main__":
    port = sys.argv[1] if len(sys.argv) > 1 else pick_port()
    print(f"Using port: {port}")
    try:
        ECGMonitor(port).start()
    except KeyboardInterrupt:
        print("\nExiting...")
