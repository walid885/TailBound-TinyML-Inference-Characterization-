# ../../common holds the set-up shared with the STM32 (run counts, interrupt workload).
idf_component_register(SRCS "main.cc"
                       INCLUDE_DIRS "." "../../common")
target_compile_options(${COMPONENT_LIB} PRIVATE -Wall -Wextra -Werror)
