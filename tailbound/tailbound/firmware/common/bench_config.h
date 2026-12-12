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
 */
#ifndef TAILBOUND_BENCH_CONFIG_H
#define TAILBOUND_BENCH_CONFIG_H

#define BENCH_N_RUNS          1000          /* measured inferences per configuration */
#define BENCH_N_WARMUP        20            /* unmeasured inferences before each configuration */
#define BENCH_ARENA_BYTES     (64 * 1024)   /* TFLM tensor arena, same on both boards */

#define BENCH_ISR_HZ          10000         /* interference interrupt rate (period 100 us) */
#define BENCH_ISR_COPY_BYTES  256           /* work done in each interrupt: one memcpy of this size */

#endif /* TAILBOUND_BENCH_CONFIG_H */
