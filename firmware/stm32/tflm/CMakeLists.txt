# TFLite Micro + CMSIS-NN as a static library for the STM32F407 (Cortex-M4F, hard float).
# Use from the CubeMX top-level CMakeLists.txt:
#     add_subdirectory(tflm)
#     target_link_libraries(${CMAKE_PROJECT_NAME} tflm)
# CPU flags (-mcpu=cortex-m4 -mfpu=fpv4-sp-d16 -mfloat-abi=hard) come from the CubeMX toolchain file,
# so the library and the application are always compiled for the same core.
cmake_minimum_required(VERSION 3.22)

file(GLOB_RECURSE TFLM_SOURCES CONFIGURE_DEPENDS
    ${CMAKE_CURRENT_SOURCE_DIR}/tensorflow/*.cc
    ${CMAKE_CURRENT_SOURCE_DIR}/tensorflow/*.c
    ${CMAKE_CURRENT_SOURCE_DIR}/signal/*.cc
    ${CMAKE_CURRENT_SOURCE_DIR}/third_party/cmsis_nn/Source/*.c
    ${CMAKE_CURRENT_SOURCE_DIR}/third_party/kissfft/*.c)

add_library(tflm STATIC ${TFLM_SOURCES})

target_include_directories(tflm SYSTEM PUBLIC
    ${CMAKE_CURRENT_SOURCE_DIR}
    ${CMAKE_CURRENT_SOURCE_DIR}/third_party/flatbuffers/include
    ${CMAKE_CURRENT_SOURCE_DIR}/third_party/gemmlowp
    ${CMAKE_CURRENT_SOURCE_DIR}/third_party/ruy
    ${CMAKE_CURRENT_SOURCE_DIR}/third_party/kissfft
    ${CMAKE_CURRENT_SOURCE_DIR}/third_party/cmsis_nn
    ${CMAKE_CURRENT_SOURCE_DIR}/third_party/cmsis_nn/Include)
# TFLM's partial CMSIS core copy: for the library's own sources only, so it never shadows the
# complete CMSIS core headers the application gets from the STM32Cube package.
target_include_directories(tflm SYSTEM PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/third_party/cmsis/CMSIS/Core/Include)

# Same defines as tflite-micro's Makefile (default BUILD_TYPE) for
# TARGET=cortex_m_generic TARGET_ARCH=cortex-m4+fp OPTIMIZED_KERNEL_DIR=cmsis_nn, commit in VERSION.txt.
# PUBLIC: the application includes the same headers (kernels/*.h switch on CMSIS_NN).
target_compile_definitions(tflm PUBLIC
    CMSIS_NN
    TF_LITE_MCU_DEBUG_LOG
    TFLM_REMOVE_VIRTUAL_DELETE
    TF_LITE_DISABLE_X86_NEON
    FLATBUFFERS_LOCALE_INDEPENDENT=0
    FLATBUFFERS_PREFER_PRINTF=1
    ARM_NN_ENABLE_F16=0
    ARM_NN_ENABLE_F32=0
    CPU_M4=1)

# PROJECT_GENERATION: the generated tree's stub timer. TFLM must not touch the DWT cycle counter,
# which belongs to bench_stm32.c, and the tree has no ARM device header for the real timer.
target_compile_definitions(tflm PRIVATE PROJECT_GENERATION)

# Upstream builds kernels and CMSIS-NN with -O2. We use -O2 for the whole library, fixed for every
# CMake configuration, because the runtime is a measurement constant (rule 4).
target_compile_options(tflm PRIVATE
    -O2
    $<$<COMPILE_LANGUAGE:CXX>:-fno-rtti -fno-exceptions -fno-threadsafe-statics -fno-use-cxa-atexit>
    -fno-unwind-tables -fno-asynchronous-unwind-tables -ffunction-sections -fdata-sections
    -fmessage-length=0 -fsigned-char -fomit-frame-pointer
    -w)   # third-party code: its warnings are not ours to fix; our own sources keep -Wall -Wextra
