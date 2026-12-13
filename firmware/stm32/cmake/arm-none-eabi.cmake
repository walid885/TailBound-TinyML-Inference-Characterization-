# Toolchain: GNU Arm Embedded for the STM32F407 (Cortex-M4F, hard float).
# Uses $TB_ARM_GCC_BIN if set (on this machine: ST's GCC 12.3 bundled with STM32CubeIDE - the
# arm-none-eabi-gcc first on PATH is Xilinx's and must not be used), otherwise arm-none-eabi-* on PATH.
set(CMAKE_SYSTEM_NAME Generic)
set(CMAKE_SYSTEM_PROCESSOR arm)
set(CMAKE_TRY_COMPILE_TARGET_TYPE STATIC_LIBRARY)

if(DEFINED ENV{TB_ARM_GCC_BIN})
    set(_tc "$ENV{TB_ARM_GCC_BIN}/")
else()
    set(_tc "")
endif()
set(CMAKE_C_COMPILER   "${_tc}arm-none-eabi-gcc")
set(CMAKE_CXX_COMPILER "${_tc}arm-none-eabi-g++")
set(CMAKE_ASM_COMPILER "${_tc}arm-none-eabi-gcc")
set(CMAKE_OBJCOPY      "${_tc}arm-none-eabi-objcopy")
set(CMAKE_SIZE         "${_tc}arm-none-eabi-size")

set(TB_CPU_FLAGS "-mcpu=cortex-m4 -mfpu=fpv4-sp-d16 -mfloat-abi=hard -mthumb")
set(CMAKE_C_FLAGS_INIT   "${TB_CPU_FLAGS}")
set(CMAKE_CXX_FLAGS_INIT "${TB_CPU_FLAGS}")
set(CMAKE_ASM_FLAGS_INIT "${TB_CPU_FLAGS} -x assembler-with-cpp")
set(CMAKE_EXE_LINKER_FLAGS_INIT "${TB_CPU_FLAGS} --specs=nano.specs")
