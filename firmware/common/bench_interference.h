/*
 * bench_interference.h - the interrupt workload, identical on both boards *at the machine level*.
 * Each board's timer interrupt (ESP32 GPTimer alarm, STM32 TIM2 update) calls bench_isr_work()
 * when g_isr_enabled is set: a copy of BENCH_ISR_COPY_BYTES between two RAM buffers plus one read,
 * a stand-in for driver work (e.g. copying a DMA/sensor buffer).
 *
 * Why not memcpy: memcpy comes from each board's C library (ESP32: ROM routine, word-wise;
 * STM32 newlib-nano: byte-wise loop), and a never-written source buffer was moved to flash by GCC on
 * the STM32. The explicit loop over volatile 32-bit words forces exactly BENCH_ISR_COPY_WORDS word
 * loads and stores from/to RAM on both CPUs: no library call, no merged or skipped accesses, no
 * buffer in flash. Check with objdump on both ELF files.
 *
 * Include this header from exactly one source file per board (it defines the buffers), and call
 * bench_interference_init() once before the first interrupt.
 */
#ifndef TAILBOUND_BENCH_INTERFERENCE_H
#define TAILBOUND_BENCH_INTERFERENCE_H

#include <stdint.h>
#include "bench_config.h"

#define BENCH_ISR_COPY_WORDS (BENCH_ISR_COPY_BYTES / 4)

static volatile uint32_t g_isr_src[BENCH_ISR_COPY_WORDS];   /* RAM (.bss), written at init */
static volatile uint32_t g_isr_dst[BENCH_ISR_COPY_WORDS];
static volatile uint32_t g_isr_sink;     /* keeps the copy observable */
static volatile uint32_t g_isr_count;    /* interrupts served; printed to verify the real rate */
static volatile int g_isr_enabled;

/* Fill the source with a non-zero pattern at run time, so it is ordinary writable RAM data. */
static inline void bench_interference_init(void)
{
    for (uint32_t i = 0; i < BENCH_ISR_COPY_WORDS; i++) g_isr_src[i] = 0x9E3779B9u * (i + 1u);
}

static inline void bench_isr_work(void)
{
    if (!g_isr_enabled) return;
    for (uint32_t i = 0; i < BENCH_ISR_COPY_WORDS; i++) g_isr_dst[i] = g_isr_src[i];
    g_isr_sink = g_isr_sink + g_isr_dst[7];   /* explicit read-modify-write: valid C and C++20 */
    g_isr_count = g_isr_count + 1;
}

#endif /* TAILBOUND_BENCH_INTERFERENCE_H */
