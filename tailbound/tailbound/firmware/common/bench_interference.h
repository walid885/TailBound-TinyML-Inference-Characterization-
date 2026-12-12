/*
 * bench_interference.h - the interrupt workload, identical on both boards.
 * Each board's timer interrupt (ESP32 GPTimer alarm, STM32 TIM2 update) calls bench_isr_work()
 * when g_isr_enabled is set: a 256-byte memcpy plus one read, a stand-in for driver work
 * (e.g. copying a DMA/sensor buffer).
 * Include this header from exactly one source file per board (it defines the buffers).
 */
#ifndef TAILBOUND_BENCH_INTERFERENCE_H
#define TAILBOUND_BENCH_INTERFERENCE_H

#include <stdint.h>
#include <string.h>
#include "bench_config.h"

static uint8_t g_isr_src[BENCH_ISR_COPY_BYTES];
static uint8_t g_isr_dst[BENCH_ISR_COPY_BYTES];
static volatile uint32_t g_isr_sink;     /* keeps the copy from being optimised away */
static volatile uint32_t g_isr_count;    /* interrupts served; printed to verify the real rate */
static volatile int g_isr_enabled;

static inline void bench_isr_work(void)
{
    if (!g_isr_enabled) return;
    memcpy(g_isr_dst, g_isr_src, sizeof g_isr_dst);
    g_isr_sink = g_isr_sink + g_isr_dst[7];   /* explicit read-modify-write: valid C and C++20 */
    g_isr_count = g_isr_count + 1;
}

#endif /* TAILBOUND_BENCH_INTERFERENCE_H */
