/* main.h - STM32F407G-DISC1 benchmark application (hand-written CMake project, no CubeMX). */
#ifndef TAILBOUND_MAIN_H
#define TAILBOUND_MAIN_H

#include "stm32f4xx_hal.h"

#ifdef __cplusplus
extern "C" {
#endif

void Error_Handler(void);
void bench_all(void);              /* bench_stm32.c */

#ifdef __cplusplus
}
#endif

#endif /* TAILBOUND_MAIN_H */
