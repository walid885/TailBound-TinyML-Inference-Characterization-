| Tag | Configuration | Runs | Mean (ms) | p50 (ms) | p99 (ms) | Max (ms) | Max/mean | Jitter CV (%) | Misses @ 50 ms |
|---|---|---|---|---|---|---|---|---|---|
| E1 | ESP32 baseline (core 1) | 3000 | 22.369 | 22.368 | 22.381 | 22.381 | 1.001 | 0.04 | 0 |
| E2 | ESP32 + 10 kHz ISR, same core | 3000 | 23.829 | 23.828 | 23.851 | 23.852 | 1.001 | 0.04 | 0 |
| E3 | ESP32 + 10 kHz ISR, other core | 3000 | 22.397 | 22.396 | 22.410 | 22.410 | 1.001 | 0.04 | 0 |
| E2r1000 | ESP32 sweep: 1 kHz ISR, same core | 3000 | 22.569 | 22.569 | 22.588 | 22.590 | 1.001 | 0.04 | 0 |
| E2r2000 | ESP32 sweep: 2 kHz ISR, same core | 3000 | 22.703 | 22.703 | 22.719 | 22.719 | 1.001 | 0.04 | 0 |
| E2r5000 | ESP32 sweep: 5 kHz ISR, same core | 3000 | 23.103 | 23.100 | 23.140 | 23.140 | 1.002 | 0.08 | 0 |
| E2r10000 | ESP32 sweep: 10 kHz ISR, same core | 3000 | 23.827 | 23.824 | 23.852 | 23.856 | 1.001 | 0.05 | 0 |
| E2r20000 | ESP32 sweep: 20 kHz ISR, same core | 3000 | 25.388 | 25.400 | 25.413 | 25.413 | 1.001 | 0.09 | 0 |
| S1 | STM32 baseline (ART on) | 3000 | 62.292 | 62.292 | 62.293 | 62.294 | 1.000 | 0.00 | 3000 |
| S2 | STM32 + 10 kHz ISR | 3000 | 64.765 | 64.766 | 64.774 | 64.774 | 1.000 | 0.01 | 3000 |
| S3 | STM32 ART cache off | 3000 | 113.300 | 113.300 | 113.301 | 113.301 | 1.000 | 0.00 | 3000 |
| S2r1000 | STM32 sweep: 1 kHz ISR, same core | 3000 | 62.536 | 62.537 | 62.540 | 62.542 | 1.000 | 0.00 | 3000 |
| S2r2000 | STM32 sweep: 2 kHz ISR, same core | 3000 | 62.784 | 62.784 | 62.789 | 62.803 | 1.000 | 0.00 | 3000 |
| S2r5000 | STM32 sweep: 5 kHz ISR, same core | 3000 | 63.527 | 63.527 | 63.531 | 63.539 | 1.000 | 0.00 | 3000 |
| S2r10000 | STM32 sweep: 10 kHz ISR, same core | 3000 | 64.765 | 64.765 | 64.771 | 64.774 | 1.000 | 0.00 | 3000 |
| S2r20000 | STM32 sweep: 20 kHz ISR, same core | 3000 | 67.354 | 67.356 | 67.363 | 67.366 | 1.000 | 0.01 | 3000 |

### Firmware builds

| Board | Build | Logs | In main tables | E1/S1 mean (ms) | E2/S2 mean (ms) | E3/S3 mean (ms) |
|---|---|---|---|---|---|---|
| ESP32 | `elf 437589b1f` | esp32_s1.txt, esp32_s2.txt, esp32_s3.txt | no | 22.519 | 23.575 | 22.535 |
| ESP32 | `elf 01beb0994` | esp32_sweep_s1.txt, esp32_sweep_s2.txt, esp32_sweep_s3.txt | no | 22.319 | 23.421 | 22.340 |
| STM32 | `bin 974a60cf825f` | stm32_s1.txt, stm32_s2.txt, stm32_s3.txt | yes | 62.292 | 64.765 | 113.300 |
| ESP32 | `elf be6371303` | esp32_wordcopy_s1.txt, esp32_wordcopy_s2.txt, esp32_wordcopy_s3.txt | yes | 22.369 | 23.829 | 22.397 |

Builds are never pooled: the same inference code at a different code layout can run at a different speed.

### Interrupt-rate sweep, STM32F407 (interrupt on the inference core)

Baseline S1: mean 62.292 ms, observed max 62.294 ms. Line fit over the sweep: marginal cost per interrupt c = 3.745 µs, intercept 62.320 ms = baseline + 0.028 ms fixed offset (R² = 0.9999).

Constant-cost check: the implied cost per interrupt ranges from 3.758 to 3.919 µs across rates - roughly constant, as the model assumes.

| Rate (kHz) | Runs | Interrupts / inference | Mean (ms) | Overhead vs baseline (%) | Cost per interrupt (µs) | Model mean (ms) | Observed max (ms) | Model bound (ms) | Bound ≥ observed max |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 3000 | 62.5 | 62.536 | 0.39 | 3.908 | 62.554 | 62.542 | 62.540 | NO |
| 2 | 3000 | 125.6 | 62.784 | 0.79 | 3.919 | 62.790 | 62.803 | 62.787 | NO |
| 5 | 3000 | 317.6 | 63.527 | 1.98 | 3.888 | 63.510 | 63.539 | 63.540 | yes |
| 10 | 3000 | 647.6 | 64.765 | 3.97 | 3.818 | 64.746 | 64.774 | 64.837 | yes |
| 20 | 3000 | 1347.1 | 67.354 | 8.13 | 3.758 | 67.365 | 67.366 | 67.592 | yes |

Consistency: S2 (10 kHz, earlier in the same boot) mean 64.765 ms vs S2r10000 mean 64.765 ms.

Model bound: R = C0 + ceil(R·f)·c with C0 = S1 observed max and c = largest per-rate cost (3.919 µs). Derived from these measurements: not a WCET.

### Interrupt-rate sweep, ESP32 (interrupt on the inference core)

Baseline E1: mean 22.369 ms, observed max 22.381 ms. Line fit over the sweep: marginal cost per interrupt c = 5.812 µs, intercept 22.437 ms = baseline + 0.069 ms fixed offset (R² = 1.0000).

Constant-cost check: the implied cost per interrupt ranges from 5.946 to 8.895 µs across rates - not constant: the simple model R = C0 + ceil(R·f)·c with one fixed c does not hold for this board.

| Rate (kHz) | Runs | Interrupts / inference | Mean (ms) | Overhead vs baseline (%) | Cost per interrupt (µs) | Model mean (ms) | Observed max (ms) | Model bound (ms) | Bound ≥ observed max |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 3000 | 22.6 | 22.569 | 0.90 | 8.895 | 22.568 | 22.590 | 22.586 | NO |
| 2 | 3000 | 45.4 | 22.703 | 1.49 | 7.356 | 22.701 | 22.719 | 22.791 | yes |
| 5 | 3000 | 115.5 | 23.103 | 3.28 | 6.356 | 23.109 | 23.140 | 23.431 | yes |
| 10 | 3000 | 238.3 | 23.827 | 6.52 | 6.120 | 23.822 | 23.856 | 24.570 | yes |
| 20 | 3000 | 507.8 | 25.388 | 13.50 | 5.946 | 25.389 | 25.413 | 27.229 | yes |

Consistency: E2 (10 kHz, earlier in the same boot) mean 23.829 ms vs E2r10000 mean 23.827 ms.

Model bound: R = C0 + ceil(R·f)·c with C0 = E1 observed max and c = largest per-rate cost (8.895 µs). Derived from these measurements: not a WCET.

### Cross-board comparison (same model, runtime, input and interrupt load)

| | STM32F407 | ESP32 |
|---|---|---|
| Core, clock | Cortex-M4F, 168 MHz | Xtensa LX6 (core 1 of 2), 240 MHz |
| Baseline mean latency (ms) | 62.292 | 22.369 |
| Baseline observed max (ms) | 62.294 | 22.381 |
| Baseline max/mean | 1.0000 | 1.0006 |
| Cycles per inference (mean, millions) | 10.465 | 5.368 |
| MACs per cycle (2.657 M MACs per inference) | 0.254 | 0.495 |
| 10 kHz ISR on the inference core: mean overhead (%) | 3.97 | 6.53 |
| Sweep: marginal cost per interrupt (µs) | 3.745 | 5.812 |
| Sweep: marginal cost per interrupt (cycles) | 629 | 1395 |
| Sweep: fixed offset with the ISR active (ms) | 0.028 | 0.069 |
| Sweep: implied cost per interrupt, min-max over rates (µs) | 3.76–3.92 | 5.95–8.90 |
| Sweep: 20 kHz mean overhead (%) | 8.13 | 13.50 |
| Step 3 (board-specific): mean change vs baseline (%) | +81.89 (ART flash cache off) | +0.13 (ISR moved to the other core) |

Latency ratio ESP32/STM32 at baseline: 0.359; cycles ratio: 0.513.
