# TailBound
## How predictable is TinyML inference?
### Tail latency of an int8 keyword-spotting CNN on Cortex-M4 and ESP32 under interrupt and memory interference

**Question.** Edge AI is usually reported as *average* latency. Real-time systems need a *bound*.
How far does the worst case drift from the average on real microcontrollers, what causes it
(memory hierarchy, interrupts sharing the core), and which simple measures bring it back?

## Hardware
| Board | Role | Core | Clock |
|---|---|---|---|
| STM32F4-Discovery (STM32F407VG) | inference target | Cortex-M4F, 1 MB flash, 192 KB RAM, ART flash accelerator | 168 MHz |
| ESP32 | inference target | Xtensa LX6, 2 cores, integrated Wi-Fi | 240 MHz |

## Model
MLPerf Tiny keyword-spotting reference model (DS-CNN, int8), the same `.tflite` on both boards.
Same runtime on both: TensorFlow Lite Micro. STM32: CMSIS-NN kernels (tflite-micro tree in `firmware/stm32/tflm/`).
ESP32: esp-tflite-micro 1.4.4 with ESP-NN kernels.
Correctness: each board's output on a fixed input is compared with the host TFLite output (`host/make_headers.py`).

## Method
1000 measured runs per configuration after 20 warm-up runs, cycle-accurate (DWT `CYCCNT` on the
Cortex-M4, `esp_cpu_get_cycle_count()` on the ESP32). Results are printed only after measuring,
so serial traffic is never inside a measured run.

Both boards use the same set-up, defined once in `firmware/common/` (run counts, 64 KB arena, and the
interference load): a **10 kHz timer interrupt that copies 256 bytes** (a stand-in for driver work),
TIM2 on the STM32, a GPTimer on the ESP32. The copy is an explicit loop of 64 volatile 32-bit loads and
stores between RAM buffers, not `memcpy`: the boards' C libraries implement `memcpy` differently (ESP32 ROM:
word-wise; STM32 newlib-nano: byte-wise), which would make the "same" interrupt different work. The
disassembly of both ISRs shows 64 word loads and 64 word stores from internal RAM. What still differs is
real platform behaviour: interrupt entry/exit (Cortex-M vs Xtensa) and the vendor driver path
(ST HAL vs ESP-IDF GPTimer). No external interference source is used. One boot runs all
three configurations of a board; each log reports the interrupt rate actually observed and checks the
output against the host reference after every configuration.

| Tag | Configuration | Isolates the effect of |
|---|---|---|
| S1 | STM32, ART accelerator on, no timer interrupt | baseline |
| S2 | STM32, ART on + 10 kHz ISR (256 B copy) | interrupt interference |
| S3 | STM32, ART accelerator off, no timer interrupt | flash wait states / memory hierarchy |
| E1 | ESP32, inference on core 1, no timer interrupt | baseline |
| E2 | ESP32, + 10 kHz ISR (256 B copy) on core 1, the inference core | interrupt interference |
| E3 | ESP32, the same ISR moved to core 0 | core isolation as mitigation |
| S2r<hz> / E2r<hz> | Step-2 set-up (ISR on the inference core) at 1, 2, 5, 10, 20 kHz, both boards | whether the cost is linear in interrupts per inference |

S1/E1 and S2/E2 are the same experiment on both boards; step 3 uses what each architecture offers
(a flash cache to switch off on the STM32, a second core on the ESP32).

**Rate sweep and response-time model.** If each interrupt costs a fixed time *c*, an inference that
takes *C0* alone takes *R = C0 + ⌈R·f⌉·c* under a periodic interrupt at rate *f* (classic response-time
analysis). `host/analyze.py` fits *c* from the sweep, reports how well the model explains the means,
and checks whether the model's bound (built from the baseline observed maximum) stays above every
observed maximum. That bound is derived from measurements, not a WCET.

## Results
<!-- paste host/results.md here, then the two figures -->
_TODO: table_

![ECDF](latency_ecdf.png)
![Boxplot](latency_box.png)

## Findings
<!-- 3 bullets, each with a number. Only write what the data shows. Templates:
- Disabling the ART accelerator raised mean latency by X% and max/mean from A to B: on MCUs, memory
  placement dominates both speed and predictability.
- A 10 kHz interrupt load raised the p99 by X% while the mean moved only Y%: averages hide interference.
- On the ESP32, moving the interrupt to the other core brought max/mean from A back to B.
-->

## Why it matters beyond microcontrollers
The same mechanisms (contention on shared memory, interrupts and co-running system services) decide
whether larger models on edge SoCs and NPUs meet deadlines. Measuring the distribution, not the mean,
and isolating the causes is the first step to deadline-compliant edge inference.

## Limitations
Observed maximum, not a proven WCET bound. One model, one input (inference time on these
kernels does not depend on input values). The interference is synthetic (a periodic timer ISR), not a
real radio or DMA load; the OS/HAL tick interrupts (FreeRTOS 100 Hz on the ESP32, SysTick 1 kHz on the
STM32) are present in every configuration. No energy measurement yet (no power meter).

## Next steps
Energy per inference with a shunt/INA219, a sweep of the interference level (`BENCH_ISR_HZ`, `BENCH_ISR_COPY_BYTES`), real Wi-Fi traffic on the ESP32,
model placement in CCM RAM vs flash on the STM32, and a schedulability check for a periodic
sensor-processing task set.

## Reproduce
1. `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`
2. `.venv/bin/python host/make_headers.py host/kws_ref_model.tflite` → copy `model_data.h`, `input_data.h` into `firmware/esp32/main/` and `firmware/stm32/`
3. ESP32 (ESP-IDF v5.2.2): `cd firmware/esp32 && idf.py build flash`, then
   `.venv/bin/python host/log_serial.py --port /dev/ttyUSB0 --reset-esp --out data/raw/esp32_s1.txt` (one boot = E1, E2, E3)
4. STM32 (no CubeMX; ARM GCC + CMake + stlink tools): build, flash and log as in `firmware/stm32/README.md`
   (output over SWO with `st-trace`; one boot = S1, S2, S3 and the S2r<hz> sweep)
5. `.venv/bin/python host/analyze.py data/raw --out-dir results --deadline-ms 50`
