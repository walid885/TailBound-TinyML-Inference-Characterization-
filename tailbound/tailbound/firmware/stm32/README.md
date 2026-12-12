# STM32F407G-DISC1 project (S1–S3)

Runtime: **TensorFlow Lite Micro + CMSIS-NN**, so the same interpreter and the same `.tflite` run on the ESP32
(where TFLM uses esp-nn). The comparison then changes the CPU and its vendor kernels, not the runtime.
The measurement set-up (runs, arena, 10 kHz / 256-byte interrupt load) comes from `../common/`, shared with the ESP32.

Files here (ours): `bench_stm32.c` (S1 baseline, S2 + 10 kHz TIM2 ISR, S3 ART off), `infer_tflm.cc/.h` (TFLM glue).
The TFLM source tree is vendored in `tflm/` (see `tflm/VERSION.txt`; regenerate with `scripts/gen_tflm_stm32.sh`).

## 1. Generate the CubeMX project (done by hand, once)

STM32CubeMX (standalone, 6.11 or newer – the version inside CubeIDE cannot emit CMake).
Firmware package: STM32Cube_FW_F4 **V1.28.3** (already in `~/STM32Cube/Repository`).

1. **File → New Project → Board Selector → `STM32F407G-DISC1`** → Start Project.
   "Initialize all peripherals with their default mode?" → **No** (no USB, audio or MEMS: nothing else running).
2. **Pinout & Configuration**
   - System Core → RCC → High Speed Clock (HSE): **Crystal/Ceramic Resonator**
   - System Core → SYS → Debug: **Serial Wire**
   - Connectivity → **USART2** → Mode **Asynchronous**, 115200 8N1 (pins PA2 = TX, PA3 = RX)
   - Timers → **TIM2** → Clock Source **Internal Clock**; Parameter Settings: Prescaler **83**, Counter Period **99**;
     NVIC Settings: **TIM2 global interrupt** enabled  (84 MHz / 84 / 100 = 10 kHz; `bench_stm32.c`
     reprograms the rate at run time for S2 and the S2r<hz> sweep)
   - System Core → SYS → Timebase Source: keep **SysTick** (a TIM timebase would clash with the TIM2 callback)
3. **Clock Configuration**: input 8 MHz, PLL Source **HSE**, System Clock Mux **PLLCLK**, HCLK **168 MHz**
   (CubeMX solves PLLM 8 / PLLN 336 / PLLP 2; APB1 /4 = 42 MHz, APB2 /2 = 84 MHz).
4. **Project Manager**
   - Project Name: **`stm32`**, Project Location: **`<repo>/firmware`**  → generates straight into this folder
   - Toolchain / IDE: **CMake**
   - Code Generator: "Copy only the necessary library files"
5. **GENERATE CODE**. Then tell Claude. From here on the `.ioc` is changed only in CubeMX, never by hand.

## 2. What Claude wires in afterwards (only inside `USER CODE BEGIN/END` and the top-level CMakeLists.txt)

- `add_subdirectory(tflm)` + `target_link_libraries(... tflm)`; C++ enabled for the TFLM glue.
- `bench_stm32.c`, `infer_tflm.cc`, the include path `../common`, the model headers from `host/`,
  `printf` retargeted to USART2, `bench_all()` called after the `MX_..._Init()` calls.

## 3. Build and flash (CLI)

```bash
export PATH="$TB_ARM_GCC_BIN:$PATH"      # ST GCC 12.3 – NOT the Xilinx arm-none-eabi-gcc that is on PATH by default
cd firmware/stm32
cmake --preset Release && cmake --build --preset Release
st-flash --reset write build/Release/stm32.bin 0x08000000
```

## Serial output

The STM32F407G-DISC1 has an ST-LINK/V2-A. Whether USART2 reaches the PC via the ST-LINK virtual COM port
(`/dev/ttyACM*`) depends on the board revision and its wiring; the fallback is a 3.3 V USB-UART adapter on PA2 (TX) / GND.
Checked once the board is plugged in.
