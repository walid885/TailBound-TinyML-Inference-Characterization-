# TailBound – instructions for Claude Code

## What this project is
TailBound measures the **latency distribution** (not just the mean) of one int8 neural-network
inference on microcontrollers, under deliberate interference, and shows which mitigations restore
predictability. It is a portfolio project for PhD applications on predictable / real-time edge AI.
Deadline: results and README must be public on GitHub by Sunday 13 Dec 2026.

## Machine
Ubuntu Linux. Shell is bash. ESP-IDF is loaded in the shell (`idf.py` on PATH, its own Python).
The project's host Python is **`.venv/bin/python`** – always call host scripts with it; never activate
`.venv` in the same shell as ESP-IDF (it would break `idf.py`).

## Hardware (all on this PC's USB ports)
- ESP32 dev board (Xtensa LX6, 2 cores, 240 MHz) – inference target, experiments E1–E3
- STM32F407G-DISC1 (Cortex-M4F, 168 MHz) – inference target, experiments S1–S3
- ESP8266 – interference source only (soft-AP "benchnet" + UDP broadcast flood)
Serial ports (`/dev/ttyUSB*` for ESP boards, `/dev/ttyACM*` for the ST-LINK) are set in `.claude/settings.local.json` (`ESPPORT`, `TB_ESP8266_PORT`, `TB_STM32_PORT`).

## Layout
- `firmware/esp32/` – ESP-IDF v5.5 project (`main/main.cc`, `BENCH_MODE` 1/2/3 = E1/E2/E3)
- `firmware/stm32/` – STM32CubeMX-generated CMake project + `bench_stm32.c`
- `firmware/esp8266/flood/` – Arduino sketch, built with `arduino-cli`
- `host/` – `make_headers.py`, `log_serial.py`, `analyze.py`
- `data/raw/` – raw serial logs. **Immutable.**
- `results/` – generated table and plots. Regenerate, never hand-edit.
- `docs/TailBound_build_plan.pdf` – requirements R1–R10, timeline, scope tiers

## Commands
- Model headers: `.venv/bin/python host/make_headers.py host/kws_ref_model.tflite`, then copy `model_data.h`
  and `input_data.h` into `firmware/esp32/main/`
- ESP32 build: `cd firmware/esp32 && idf.py build` (target already esp32; port comes from `ESPPORT`)
- ESP32 flash: `cd firmware/esp32 && idf.py flash`
- ESP32 log (non-interactive – never use `idf.py monitor`, it blocks):
  `.venv/bin/python host/log_serial.py --port $ESPPORT --reset-esp --out data/raw/esp32_E1_s1.txt --note "E1 no wifi core0"`
- ESP8266: `cd firmware/esp8266 && arduino-cli compile --fqbn esp8266:esp8266:nodemcuv2 flood && arduino-cli upload -p $TB_ESP8266_PORT --fqbn esp8266:esp8266:nodemcuv2 flood`
- Analysis: `.venv/bin/python host/analyze.py data/raw --out-dir results --deadline-ms 50`

## Rules (do not break these)
1. **Never edit, rename or delete anything in `data/raw/`.** New runs get new file names (`_s2`, `_s3`).
2. **Never edit `.ioc` files.** STM32 configuration changes are done by the user in STM32CubeMX;
   tell them exactly what to change. In CubeMX-generated files, only write inside `USER CODE BEGIN/END`.
3. Only the inference call is inside the timed region. Nothing is printed inside the measured loop.
4. One factor changes per experiment; clock, model, input and build flags stay fixed per board.
5. Say **"observed maximum"**, never "WCET". Report n. Do not overstate results.
6. Every number in the README must come from `results/results.md`, which comes from `data/raw/`.
7. Check every return code in firmware; no dynamic allocation inside the timed loop; fix warnings.
8. Do not `git push` – the user pushes. Commit only when asked.
9. The user must physically press reset / plug boards; ask when a step needs hands on hardware.

## Definition of done for tonight
Must: E1–E3 logged, bit-exact output confirmed, `results.md` + 2 plots, README with three findings
(each with a number), limitations, reproduce section. Should: S1–S3 and the memory table.
