/*
 * bench_config.h - the measurement set-up shared by the ESP32 and the STM32 firmware.
 * Both boards include this file, so run counts, arena size and the interference load are identical.
 *
 * Experiment matrix (one factor changes per step):
 *
 *   step                        ESP32 (2 cores)                          STM32F407 (1 core)
 *   1  baseline                 E1  inference core 1, no timer ISR       S1  ART on,  no timer ISR
 *   2  interrupt interference   E2  + 10 kHz ISR on core 1 (same core)   S2  + 10 kHz ISR (TIM2)
 *   3  board-specific factor    E3  10 kHz ISR moved to core 0           S3  ART off, no timer ISR
 *                                   (core isolation as mitigation)           (flash cache / memory hierarchy)
 *
 * Steps 1 and 2 are the same experiment on both boards; step 3 uses what each architecture offers.
 *
 * Step 4, interrupt-rate sweep (same on both boards): the step-2 set-up (interrupt on the inference
 * core) repeated at every rate in BENCH_SWEEP_HZ, tags E2r<hz> / S2r<hz>. Tests whether the cost grows
 * linearly with the number of interrupts per inference (response-time analysis:
 * R = C0 + ceil(R * f) * c_isr). The 10 kHz point repeats E2/S2 as a consistency check.
 */
#ifndef TAILBOUND_BENCH_CONFIG_H
#define TAILBOUND_BENCH_CONFIG_H

#define BENCH_N_RUNS          1000          /* measured inferences per configuration */
#define BENCH_N_WARMUP        20            /* unmeasured inferences before each configuration */
#define BENCH_ARENA_BYTES     (64 * 1024)   /* TFLM tensor arena, same on both boards */

#define BENCH_ISR_HZ          10000         /* interference interrupt rate (period 100 us) */
#define BENCH_ISR_COPY_BYTES  256           /* work in each interrupt: copy this many bytes as 32-bit
                                               words between RAM buffers (bench_interference.h) */

/* Step 4: interrupt rates of the sweep (Hz). Each must divide 1 MHz (both timers tick at 1 MHz). */
#define BENCH_SWEEP_HZ        {1000, 2000, 5000, 10000, 20000}

#endif /* TAILBOUND_BENCH_CONFIG_H */
