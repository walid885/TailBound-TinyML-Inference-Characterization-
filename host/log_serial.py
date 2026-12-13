"""
log_serial.py - capture a board's benchmark output into data/raw/ with a provenance header.

Usage:
    ESP32 (serial):    python host/log_serial.py --port /dev/ttyUSB0 --reset-esp --out data/raw/esp32_s1.txt
    STM32 (SWO trace): python host/log_serial.py --st-trace --firmware firmware/stm32/build/tailbound_stm32.bin \
                           --out data/raw/stm32_s1.txt
--st-trace reads the Cortex-M4 SWO output through the ST-LINK with `st-trace` (stlink tools), which
resets the board on connection, so the log starts at boot. --firmware records the SHA-256 of the
binary that was flashed, as the log's build identity (analyze.py never pools different builds).

Stops at the line "# done" (printed by the firmware) or after --timeout seconds.
Without --reset-esp / --st-trace, press the board's reset button after starting this script.

Provenance: the header line records the commit (`-dirty` if this project's tracked files changed). Logging refuses to start when tracked
files have uncommitted changes, because then the commit would not describe the firmware that ran.
Commit first (or pass --allow-dirty for a throw-away test; the header then says "-dirty").
"""
import argparse
import datetime
import hashlib
import pathlib
import queue
import re
import subprocess
import sys
import threading
import time

import serial  # pip install pyserial

ap = argparse.ArgumentParser()
ap.add_argument("--port", help="serial port (not needed with --st-trace)")
ap.add_argument("--st-trace", action="store_true", help="read SWO output via st-trace (STM32)")
ap.add_argument("--core-mhz", type=int, default=168, help="core clock for st-trace (default 168)")
ap.add_argument("--firmware", help="flashed binary; its SHA-256 goes into the header as build id")
ap.add_argument("--baud", type=int, default=115200)
ap.add_argument("--out", required=True)
ap.add_argument("--note", default="")
ap.add_argument("--timeout", type=float, default=300.0)
ap.add_argument("--reset-esp", action="store_true",
                help="pulse RTS to reset an ESP32 dev board after opening the port")
ap.add_argument("--allow-dirty", action="store_true",
                help="log even if tracked files have uncommitted changes (test runs only)")
args = ap.parse_args()
if not args.st_trace and not args.port:
    ap.error("--port is required unless --st-trace is given")

repo = pathlib.Path(__file__).resolve().parent.parent
try:
    commit = subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=repo, text=True).strip()
    # tracked changes in this project, except Claude Code's own settings (they never reach a board)
    changed = subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=no", "--",
                                       ".", ":(exclude).claude"], cwd=repo, text=True).strip()
    commit += "-dirty" if changed else ""
except Exception:
    commit, changed = "unknown", ""
if changed and not args.allow_dirty:
    sys.exit("uncommitted changes in tracked files - commit first so the log names the code that ran:\n"
             + changed)

out = pathlib.Path(args.out)
out.parent.mkdir(parents=True, exist_ok=True)
if out.exists():
    sys.exit(f"{out} already exists - raw logs are never overwritten; pick a new name")

firmware = ""
if args.firmware:
    firmware = " firmware=" + hashlib.sha256(pathlib.Path(args.firmware).read_bytes()).hexdigest()[:12]

lines = queue.Queue()                       # (decoded line) from a reader thread, so timeouts work
if args.st_trace:
    source = f"st-trace@{args.core_mhz}MHz"
    proc = subprocess.Popen(["st-trace", f"--clock={args.core_mhz}"], stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL)

    def reader():
        for raw in proc.stdout:
            lines.put(raw.decode("utf-8", errors="replace"))

    def close():
        proc.terminate()
        proc.wait(timeout=5)
else:
    source = f"{args.port}@{args.baud}"
    ser = serial.Serial(args.port, args.baud, timeout=1)
    if args.reset_esp:                      # EN is wired to RTS on most ESP dev boards
        ser.dtr = False
        ser.rts = True
        time.sleep(0.1)
        ser.rts = False
        ser.reset_input_buffer()

    def reader():
        while True:
            try:
                raw = ser.readline()
            except Exception:
                return
            if raw:
                lines.put(raw.decode("utf-8", errors="replace"))

    def close():
        ser.close()

threading.Thread(target=reader, daemon=True).start()

n_samples = 0
with open(out, "w", encoding="utf-8") as f:
    f.write(f"# log_serial: {datetime.datetime.now().isoformat(timespec='seconds')} "
            f"source={source} commit={commit}{firmware} note={args.note}\n")
    t0 = time.time()
    print(f"logging {source} -> {out}" +
          ("" if (args.reset_esp or args.st_trace) else "  (reset the board now if needed)"))
    while time.time() - t0 < args.timeout:
        try:
            line = lines.get(timeout=1).strip()
        except queue.Empty:
            continue
        if not line:
            continue
        f.write(line + "\n")
        if line.startswith("#"):
            print(line)
        elif re.fullmatch(r"[A-Z]\d+(r\d+)?,\d+", line):   # a "TAG,cycles" sample (not boot ROM text)
            n_samples += 1
            if n_samples % 250 == 0:
                print(f"  {n_samples} samples")
        if line.startswith("# done"):
            break
    else:
        print("timeout reached before '# done'")
close()
print(f"saved {n_samples} samples to {out}")
