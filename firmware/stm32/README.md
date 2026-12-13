# STM32F407G-DISC1 firmware (S1–S3 + interrupt-rate sweep)

Runtime: **TensorFlow Lite Micro + CMSIS-NN**, so the same interpreter and the same `.tflite` run on the ESP32
(where TFLM uses esp-nn). The comparison then changes the CPU and its vendor kernels, not the runtime.
The measurement set-up (runs, arena, interrupt load, sweep rates) comes from `../common/`, shared with the ESP32.

A hand-written CMake project on ST's **STM32Cube_FW_F4 V1.28.3**: no CubeMX, no `.ioc`. Everything needed to
build is in this folder, so it rebuilds with only ARM GCC and CMake.

| Path | What |
|---|---|
| `bench_stm32.c` | S1 baseline (ART on), S2 + 10 kHz TIM2 ISR, S3 ART off, S2r<hz> sweep |
| `infer_tflm.cc/.h` | TFLite Micro glue: same op list, arena, input and reference check as the ESP32 |
| `app/main.c` | clock (8 MHz HSE → PLL → 168 MHz, from ST's Discovery template), TIM2, printf → ITM/SWO |
| `app/stm32f4xx_it.c`, `app/stm32f4xx_hal_msp.c` | SysTick (HAL 1 kHz tick), TIM2 IRQ via the HAL driver, TIM2 clock/NVIC |
| `app/` (other files) | ST template: startup, `system_stm32f4xx.c`, `syscalls.c`, `sysmem.c`, HAL config, linker script |
| `drivers/` | ST HAL + CMSIS headers, vendored (see `drivers/VERSION.txt`) |
| `tflm/` | TFLite Micro + CMSIS-NN tree, vendored (see `tflm/VERSION.txt`; regenerate with `scripts/gen_tflm_stm32.sh`) |

Changes to vendored ST files: `app/stm32f4xx_hal_conf.h` has unused HAL modules (incl. UART) switched off;
`app/STM32F407VGTX_FLASH.ld` reserves an 8 KB stack and 4 KB heap (template: 1 KB / 512 B).
Model headers are read from `host/` (`make_headers.py` output), so both boards use the same files.

## Output path: SWO, not UART

On this board the ST-LINK's virtual COM port (`/dev/ttyACM0`) is not connected to USART2 (PA2/PA3). Checked:
the firmware ran (HAL tick advancing, `SystemCoreClock` = 168 MHz) but nothing arrived on the port.
So `printf` goes to the Cortex-M4's ITM (stimulus port 0) and leaves on the SWO pin (PB3), which the Discovery
board wires to the ST-LINK. `st-trace` (stlink tools) reads it over the same USB cable and resets the board on
connection. Printing still happens only after each block of measured runs, never inside one.

## Build, flash, log

```bash
export TB_ARM_GCC_BIN=/opt/st/stm32cubeide_1.16.1/plugins/com.st.stm32cube.ide.mcu.externaltools.gnu-tools-for-stm32.12.3.rel1.linux64_1.0.200.202406132123/tools/bin
cmake -S firmware/stm32 -B firmware/stm32/build -G Ninja      # toolchain file is picked automatically
cmake --build firmware/stm32/build
st-flash --reset write firmware/stm32/build/tailbound_stm32.bin 0x08000000
.venv/bin/python host/log_serial.py --st-trace --firmware firmware/stm32/build/tailbound_stm32.bin \
    --timeout 1500 --out data/raw/stm32_s1.txt --note "S1-S3 + rate sweep, run 1"
```

`TB_ARM_GCC_BIN` must point to ST's GCC: the `arm-none-eabi-gcc` first on PATH on the lab PC is Xilinx's.
