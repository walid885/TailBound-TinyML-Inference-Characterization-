# TailBound - STM32F407G-DISC1 benchmark (S1-S3 + interrupt-rate sweep).
# Hand-written CMake project on ST's STM32Cube_FW_F4 V1.28.3 (vendored in drivers/ and app/).
#
#   cmake -S firmware/stm32 -B firmware/stm32/build -G Ninja \
#         -DCMAKE_TOOLCHAIN_FILE=firmware/stm32/cmake/arm-none-eabi.cmake
#   cmake --build firmware/stm32/build
#   st-flash --reset write firmware/stm32/build/tailbound_stm32.bin 0x08000000
cmake_minimum_required(VERSION 3.22)
if(NOT CMAKE_TOOLCHAIN_FILE)
    set(CMAKE_TOOLCHAIN_FILE ${CMAKE_CURRENT_SOURCE_DIR}/cmake/arm-none-eabi.cmake)
endif()
project(tailbound_stm32 C CXX ASM)
set(CMAKE_C_STANDARD 11)
set(CMAKE_CXX_STANDARD 17)
if(NOT CMAKE_BUILD_TYPE)
    set(CMAKE_BUILD_TYPE Release)
endif()
# One fixed optimisation level for every build type: build flags are a measurement constant (rule 4).
set(CMAKE_C_FLAGS_RELEASE "")
set(CMAKE_CXX_FLAGS_RELEASE "")

add_subdirectory(tflm)                      # TFLite Micro + CMSIS-NN, -O2 (tflm/CMakeLists.txt)

set(DRV ${CMAKE_CURRENT_SOURCE_DIR}/drivers)
file(GLOB HAL_SOURCES ${DRV}/STM32F4xx_HAL_Driver/Src/*.c)

add_library(stm32hal STATIC ${HAL_SOURCES})
target_compile_definitions(stm32hal PUBLIC USE_HAL_DRIVER STM32F407xx)
target_include_directories(stm32hal SYSTEM PUBLIC
    ${CMAKE_CURRENT_SOURCE_DIR}/app                       # stm32f4xx_hal_conf.h
    ${DRV}/STM32F4xx_HAL_Driver/Inc
    ${DRV}/CMSIS/Device/ST/STM32F4xx/Include
    ${DRV}/CMSIS/Include)
target_compile_options(stm32hal PRIVATE -O2 -ffunction-sections -fdata-sections -w)   # vendor code

add_executable(tailbound_stm32
    app/main.c
    app/stm32f4xx_it.c
    app/stm32f4xx_hal_msp.c
    app/system_stm32f4xx.c
    app/syscalls.c
    app/sysmem.c
    app/startup_stm32f407vgtx.s
    bench_stm32.c
    infer_tflm.cc)
set_target_properties(tailbound_stm32 PROPERTIES SUFFIX ".elf")
target_include_directories(tailbound_stm32 PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR}
    ${CMAKE_CURRENT_SOURCE_DIR}/app
    ${CMAKE_CURRENT_SOURCE_DIR}/../common                 # set-up shared with the ESP32
    ${CMAKE_CURRENT_SOURCE_DIR}/../../host)               # model_data.h, input_data.h (make_headers.py)
target_compile_options(tailbound_stm32 PRIVATE
    -O2 -ffunction-sections -fdata-sections
    $<$<NOT:$<COMPILE_LANGUAGE:ASM>>:-Wall -Wextra -Werror>
    $<$<COMPILE_LANGUAGE:CXX>:-fno-rtti -fno-exceptions -fno-threadsafe-statics -fno-use-cxa-atexit>)
# vendor template files: keep them unmodified, silence their warnings only
set_source_files_properties(app/syscalls.c app/sysmem.c app/system_stm32f4xx.c
    PROPERTIES COMPILE_OPTIONS "-Wno-error;-w")
target_link_libraries(tailbound_stm32 PRIVATE tflm stm32hal)
target_link_options(tailbound_stm32 PRIVATE
    -T${CMAKE_CURRENT_SOURCE_DIR}/app/STM32F407VGTX_FLASH.ld
    -Wl,--gc-sections -Wl,-Map=$<TARGET_FILE_DIR:tailbound_stm32>/tailbound_stm32.map
    -Wl,--print-memory-usage -Wl,--no-warn-rwx-segments)

add_custom_command(TARGET tailbound_stm32 POST_BUILD
    COMMAND ${CMAKE_OBJCOPY} -O binary $<TARGET_FILE:tailbound_stm32>
            $<TARGET_FILE_DIR:tailbound_stm32>/tailbound_stm32.bin
    COMMAND ${CMAKE_SIZE} $<TARGET_FILE:tailbound_stm32>
    COMMENT "objcopy -> tailbound_stm32.bin")
