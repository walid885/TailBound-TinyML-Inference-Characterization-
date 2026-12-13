/* stm32f4xx_it.c - interrupt and fault handlers. */
#include "main.h"

extern TIM_HandleTypeDef htim2;

void NMI_Handler(void)        { for (;;) {} }
void HardFault_Handler(void)  { for (;;) {} }
void MemManage_Handler(void)  { for (;;) {} }
void BusFault_Handler(void)   { for (;;) {} }
void UsageFault_Handler(void) { for (;;) {} }
void SVC_Handler(void)        {}
void DebugMon_Handler(void)   {}
void PendSV_Handler(void)     {}

void SysTick_Handler(void)
{
    HAL_IncTick();                       /* HAL time base, 1 kHz, present in every configuration */
}

/* Interference timer: HAL driver path -> HAL_TIM_PeriodElapsedCallback() in bench_stm32.c */
void TIM2_IRQHandler(void)
{
    HAL_TIM_IRQHandler(&htim2);
}
