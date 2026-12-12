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
STM32 toolchain: the `arm-none-eabi-gcc` first on PATH is Xilinx Vitis's – do **not** use it. Use ST's GCC 12.3 from CubeIDE:
`/opt/st/stm32cubeide_1.16.1/plugins/com.st.stm32cube.ide.mcu.externaltools.gnu-tools-for-stm32.12.3.rel1.linux64_1.0.200.202406132123/tools/bin`;
flash with `st-flash` (v1.7.0) or `STM32_Programmer_CLI` (2.17.0, in the CubeIDE `cubeprogrammer.linux64` plugin).

## Hardware (one board on USB at a time)
- ESP32 dev board (Xtensa LX6, 2 cores, 240 MHz) – inference target, experiments E1–E3
- STM32F407G-DISC1 (Cortex-M4F, 168 MHz) – inference target, experiments S1–S3
Only **one board is plugged in at a time**: the ESP32 appears as `/dev/ttyUSB0`, the ST-LINK as `/dev/ttyACM0`
(`ESPPORT`, `TB_STM32_PORT` in `.claude/settings.local.json`). Before flashing, check which board is connected
(`ls /dev/ttyUSB* /dev/ttyACM*`) and ask the user if it is not the expected one.
No external interference source: both boards generate the same internal load (10 kHz timer ISR copying 256 B as
64 volatile 32-bit words between RAM buffers; never `memcpy` - the C libraries differ per board).

## Layout
- `firmware/esp32/` – ESP-IDF v5.2.2 project (esp-tflite-micro 1.4.4 + esp-nn 1.6.0, pinned in `dependencies.lock`) (`main/main.cc`; one boot runs E1, E2, E3)
- **Firmware builds are measurement constants.** Any change, even a printf, moves the code layout and can shift
  latency (seen: 0.9 % on ESP32 E1); after a change, re-log every configuration of that board. `analyze.py` never pools builds and uses the newest one per board.
- `firmware/common/` – set-up shared by both boards: `bench_config.h` (runs, arena, ISR rate/size, experiment matrix),
  `bench_interference.h` (the ISR workload). Change the set-up here only, never per board.
- `firmware/stm32/` – hand-written CMake project on STM32Cube_FW_F4 V1.28.3 (no CubeMX): `bench_stm32.c`
  (S1–S3 + sweep), `infer_tflm.cc` (TFLM glue), `app/` (clock, TIM2, printf→SWO), `drivers/` (ST HAL, vendored),
  `tflm/` (TFLite Micro + CMSIS-NN, vendored). Output goes over **SWO** (`st-trace`), not the ST-LINK COM port.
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
  `.venv/bin/python host/log_serial.py --port $ESPPORT --reset-esp --out data/raw/esp32_s1.txt --note "E1-E3 one boot"`
- STM32 build: `cmake -S firmware/stm32 -B firmware/stm32/build -G Ninja && cmake --build firmware/stm32/build`
  (needs `TB_ARM_GCC_BIN` exported)
- STM32 flash: `st-flash --reset write firmware/stm32/build/tailbound_stm32.bin 0x08000000`
- STM32 log (SWO): `.venv/bin/python host/log_serial.py --st-trace --firmware firmware/stm32/build/tailbound_stm32.bin --timeout 1500 --out data/raw/stm32_s1.txt --note "..."`
- Analysis: `.venv/bin/python host/analyze.py data/raw --out-dir results --deadline-ms 50`

## Rules (do not break these)
1. **Never edit, rename or delete anything in `data/raw/`.** New runs get new file names (`_s2`, `_s3`).
2. **Do not edit vendored ST/TFLM code** (`firmware/stm32/drivers/`, `firmware/stm32/tflm/`, ST template files
   in `firmware/stm32/app/` other than `main.c`, `stm32f4xx_it.c`, `stm32f4xx_hal_msp.c`). The STM32 project is
   hand-written CMake (no CubeMX, no `.ioc`); list any change to a vendored file in `firmware/stm32/README.md`.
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
