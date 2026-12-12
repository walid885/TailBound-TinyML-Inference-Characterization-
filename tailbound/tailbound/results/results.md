| Tag | Configuration | Runs | Mean (ms) | p50 (ms) | p99 (ms) | Max (ms) | Max/mean | Jitter CV (%) | Misses @ 50 ms |
|---|---|---|---|---|---|---|---|---|---|
| E1 | ESP32 baseline (core 1) | 3000 | 22.319 | 22.318 | 22.325 | 22.349 | 1.001 | 0.01 | 0 |
| E2 | ESP32 + 10 kHz ISR, same core | 3000 | 23.421 | 23.421 | 23.449 | 23.455 | 1.001 | 0.06 | 0 |
| E3 | ESP32 + 10 kHz ISR, other core | 3000 | 22.340 | 22.340 | 22.357 | 22.375 | 1.002 | 0.05 | 0 |
| E2r1000 | ESP32 sweep: 1 kHz ISR, same core | 3000 | 22.508 | 22.512 | 22.543 | 22.546 | 1.002 | 0.06 | 0 |
| E2r2000 | ESP32 sweep: 2 kHz ISR, same core | 3000 | 22.607 | 22.608 | 22.637 | 22.649 | 1.002 | 0.05 | 0 |
| E2r5000 | ESP32 sweep: 5 kHz ISR, same core | 3000 | 22.911 | 22.912 | 22.938 | 22.944 | 1.001 | 0.06 | 0 |
| E2r10000 | ESP32 sweep: 10 kHz ISR, same core | 3000 | 23.422 | 23.423 | 23.447 | 23.454 | 1.001 | 0.05 | 0 |
| E2r20000 | ESP32 sweep: 20 kHz ISR, same core | 3000 | 24.519 | 24.520 | 24.546 | 24.558 | 1.002 | 0.06 | 0 |

### Firmware builds

| Board | Build | Logs | In main tables | E1/S1 mean (ms) | E2/S2 mean (ms) | E3/S3 mean (ms) |
|---|---|---|---|---|---|---|
| ESP32 | `elf 437589b1f` | esp32_s1.txt, esp32_s2.txt, esp32_s3.txt | no | 22.519 | 23.575 | 22.535 |
| ESP32 | `elf 01beb0994` | esp32_sweep_s1.txt, esp32_sweep_s2.txt, esp32_sweep_s3.txt | yes | 22.319 | 23.421 | 22.340 |

Builds are never pooled: the same inference code at a different code layout can run at a different speed.

### Interrupt-rate sweep, ESP32 (interrupt on the inference core)

Baseline E1: mean 22.319 ms, observed max 22.349 ms. Line fit over the sweep: marginal cost per interrupt c = 4.296 µs, intercept 22.414 ms = baseline + 0.096 ms fixed offset (R² = 1.0000).

Constant-cost check: the implied cost per interrupt ranges from 4.488 to 8.400 µs across rates - not constant: the simple model R = C0 + ceil(R·f)·c with one fixed c does not hold for this board.

| Rate (kHz) | Runs | Interrupts / inference | Mean (ms) | Overhead vs baseline (%) | Cost per interrupt (µs) | Model mean (ms) | Observed max (ms) | Model bound (ms) | Bound ≥ observed max |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 3000 | 22.5 | 22.508 | 0.85 | 8.400 | 22.511 | 22.546 | 22.543 | NO |
| 2 | 3000 | 45.2 | 22.607 | 1.29 | 6.378 | 22.608 | 22.649 | 22.736 | yes |
| 5 | 3000 | 114.6 | 22.911 | 2.66 | 5.173 | 22.906 | 22.944 | 23.332 | yes |
| 10 | 3000 | 234.2 | 23.422 | 4.94 | 4.710 | 23.420 | 23.454 | 24.399 | yes |
| 20 | 3000 | 490.4 | 24.519 | 9.86 | 4.488 | 24.521 | 24.558 | 26.869 | yes |

Consistency: E2 (10 kHz, earlier in the same boot) mean 23.421 ms vs E2r10000 mean 23.422 ms.

Model bound: R = C0 + ceil(R·f)·c with C0 = E1 observed max and c = largest per-rate cost (8.400 µs). Derived from these measurements: not a WCET.
