/*
 * main.c - STM32F407G-DISC1: clock, USART2 (printf), TIM2 (interference timer), then the benchmark.
 *
 * Clock: 8 MHz HSE crystal -> PLL (M 8, N 336, P 2) -> SYSCLK 168 MHz, AHB /1, APB1 /4 (42 MHz,
 * TIM2 clock 84 MHz), APB2 /2, 5 flash wait states. Taken from ST's STM32F4-Discovery template
 * (STM32Cube_FW_F4 V1.28.3, Projects/STM32F4-Discovery/Templates/Src/main.c).
 * Output: printf -> ITM stimulus port 0 -> SWO pin (PB3), which the Discovery board wires to its
 * ST-LINK; read on the PC with st-trace (host/log_serial.py --st-trace). The board's USART2 pins
 * are not connected to the ST-LINK virtual COM port, so no UART is used.
 * TIM2: base timer with update interrupt; bench_stm32.c programs its rate at run time.
 * The HAL tick stays on SysTick (1 kHz), as in any HAL application.
 */
#include "main.h"
#include <stdio.h>

TIM_HandleTypeDef htim2;

static void SystemClock_Config(void);
static void MX_TIM2_Init(void);

int main(void)
{
    HAL_Init();
    SystemClock_Config();
    MX_TIM2_Init();
    setvbuf(stdout, NULL, _IONBF, 0);          /* unbuffered: no stdio buffer allocation */

    bench_all();

    for (;;) {
        __WFI();
    }
}

/* printf -> ITM port 0 / SWO (only used outside measured runs). Overrides the weak _write in
 * syscalls.c. ITM_SendChar waits for the ITM FIFO; without a trace probe attached ITM is disabled and
 * the characters are dropped immediately. */
int _write(int file, char *ptr, int len)
{
    (void)file;
    for (int i = 0; i < len; i++) ITM_SendChar((uint32_t)ptr[i]);
    return len;
}

static void SystemClock_Config(void)
{
    RCC_OscInitTypeDef osc = {0};
    RCC_ClkInitTypeDef clk = {0};

    __HAL_RCC_PWR_CLK_ENABLE();
    __HAL_PWR_VOLTAGESCALING_CONFIG(PWR_REGULATOR_VOLTAGE_SCALE1);

    osc.OscillatorType = RCC_OSCILLATORTYPE_HSE;
    osc.HSEState = RCC_HSE_ON;
    osc.PLL.PLLState = RCC_PLL_ON;
    osc.PLL.PLLSource = RCC_PLLSOURCE_HSE;
    osc.PLL.PLLM = 8;
    osc.PLL.PLLN = 336;
    osc.PLL.PLLP = RCC_PLLP_DIV2;
    osc.PLL.PLLQ = 7;
    if (HAL_RCC_OscConfig(&osc) != HAL_OK) Error_Handler();

    clk.ClockType = RCC_CLOCKTYPE_SYSCLK | RCC_CLOCKTYPE_HCLK | RCC_CLOCKTYPE_PCLK1 | RCC_CLOCKTYPE_PCLK2;
    clk.SYSCLKSource = RCC_SYSCLKSOURCE_PLLCLK;
    clk.AHBCLKDivider = RCC_SYSCLK_DIV1;
    clk.APB1CLKDivider = RCC_HCLK_DIV4;
    clk.APB2CLKDivider = RCC_HCLK_DIV2;
    if (HAL_RCC_ClockConfig(&clk, FLASH_LATENCY_5) != HAL_OK) Error_Handler();
    /* ART accelerator (prefetch, I-cache, D-cache) is set per configuration by bench_stm32.c */
}

static void MX_TIM2_Init(void)
{
    /* 84 MHz / 84 / 100 = 10 kHz; bench_stm32.c reprograms prescaler and period per configuration */
    htim2.Instance = TIM2;
    htim2.Init.Prescaler = 83;
    htim2.Init.CounterMode = TIM_COUNTERMODE_UP;
    htim2.Init.Period = 99;
    htim2.Init.ClockDivision = TIM_CLOCKDIVISION_DIV1;
    htim2.Init.AutoReloadPreload = TIM_AUTORELOAD_PRELOAD_DISABLE;
    if (HAL_TIM_Base_Init(&htim2) != HAL_OK) Error_Handler();
}

/* Unrecoverable error: interrupts off, orange LED (PD13) would need GPIO init - keep it minimal. */
void Error_Handler(void)
{
    __disable_irq();
    for (;;) {
    }
}
