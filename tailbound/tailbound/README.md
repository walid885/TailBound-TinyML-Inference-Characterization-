# TailBound
## How predictable is TinyML inference?
### Tail latency of an int8 keyword-spotting CNN on Cortex-M4 and ESP32 under memory and wireless interference

**Question.** Edge AI is usually reported as *average* latency. Real-time systems need a *bound*.
How far does the worst case drift from the average on real microcontrollers, what causes it
(memory hierarchy, interrupts, a shared radio stack), and which simple measures bring it back?

## Hardware
| Board | Role | Core | Clock |
|---|---|---|---|
| STM32F4-Discovery (STM32F407VG) | inference target | Cortex-M4F, 1 MB flash, 192 KB RAM, ART flash accelerator | 168 MHz |
| ESP32 | inference target | Xtensa LX6, 2 cores, integrated Wi-Fi | 240 MHz |
| ESP8266 | interference source | soft-AP + UDP broadcast flood | 80 MHz |

## Model
MLPerf Tiny keyword-spotting reference model (DS-CNN, int8), the same `.tflite` on both boards.
STM32: X-CUBE-AI. ESP32: esp-tflite-micro (with ESP-NN kernels).
Correctness: each board's output on a fixed input is compared with the host TFLite output (`host/make_headers.py`).

## Method
1000 measured runs per configuration after 20 warm-up runs, cycle-accurate (DWT `CYCCNT` on the
Cortex-M4, `esp_cpu_get_cycle_count()` on the ESP32). Results are printed only after measuring,
so serial traffic is never inside a measured run.

| Tag | Configuration | Isolates the effect of |
|---|---|---|
| S1 | STM32, ART accelerator on, no interrupts | baseline |
| S2 | STM32, ART accelerator off | flash wait states / memory hierarchy |
| S3 | STM32, ART on + 10 kHz ISR (256 B copy) | interrupt interference |
| E1 | ESP32, no Wi-Fi, inference on core 0 | baseline |
| E2 | ESP32, ESP8266 UDP flood, inference on core 0 (shares core with Wi-Fi stack) | wireless/network interference |
| E3 | ESP32, ESP8266 UDP flood, inference pinned to core 1 | core isolation as mitigation |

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
- Sharing a core with the Wi-Fi stack raised the worst case by X%; pinning inference to the other core
  brought max/mean from A back to B.
-->

## Why it matters beyond microcontrollers
The same mechanisms (contention on shared memory, interrupts and co-running system services) decide
whether larger models on edge SoCs and NPUs meet deadlines. Measuring the distribution, not the mean,
and isolating the causes is the first step to deadline-compliant edge inference.

## Limitations
Measured worst case, not a proven WCET bound. One model, one input (inference time on these
kernels does not depend on input values). No energy measurement yet (no power meter).

## Next steps
Energy per inference with a shunt/INA219, a sweep of the interference level (`FLOOD_DELAY_MS`),
model placement in CCM RAM vs flash on the STM32, and a schedulability check for a periodic
sensor-processing task set.

## Reproduce
1. `pip install tensorflow numpy matplotlib`
2. `python host/make_headers.py host/kws_ref_model.tflite` → copy `model_data.h`, `input_data.h` into `firmware/esp32/main/` and the STM32 project
3. STM32: see the header comment in `firmware/stm32/bench_stm32.c`
4. ESP8266: flash `firmware/esp8266/flood/flood.ino`
5. ESP32: set `BENCH_MODE` 1/2/3 in `firmware/esp32/main/main.cc`, `idf.py build flash monitor | tee ../../data/raw/esp32_E<n>.txt`
6. `cd results && python ../host/analyze.py ../data/raw/*.txt --deadline-ms 50`
