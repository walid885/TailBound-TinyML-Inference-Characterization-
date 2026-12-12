// infer_tflm.cc - TFLite Micro + CMSIS-NN glue for the STM32F407, mirroring the ESP32's main.cc:
// same model, same op list, same arena size, same fixed input and host reference output.
#include <cstdarg>
#include <cstdio>
#include <cstring>

#include "tensorflow/lite/micro/micro_interpreter.h"
#include "tensorflow/lite/micro/micro_mutable_op_resolver.h"
#include "tensorflow/lite/micro/schema/schema_generated.h"

#include "bench_config.h"
#include "infer_tflm.h"
#include "model_data.h"
#include "input_data.h"

alignas(16) static uint8_t tensor_arena[BENCH_ARENA_BYTES];
static tflite::MicroInterpreter *s_interp;

// TFLM error messages (e.g. from AllocateTensors) go to the same printf/USART2 as the results.
extern "C" void DebugLog(const char *format, va_list args) { vprintf(format, args); }
extern "C" int DebugVsnprintf(char *buffer, size_t buf_size, const char *format, va_list vlist)
{
    return vsnprintf(buffer, buf_size, format, vlist);
}

extern "C" int inference_init(void)
{
    const tflite::Model *model = tflite::GetModel(g_model);
    if (model->version() != TFLITE_SCHEMA_VERSION) return -1;

    // Ops of the MLPerf Tiny KWS DS-CNN, as printed by host/make_headers.py.
    static tflite::MicroMutableOpResolver<6> resolver;
    if (resolver.AddConv2D() != kTfLiteOk || resolver.AddDepthwiseConv2D() != kTfLiteOk ||
        resolver.AddAveragePool2D() != kTfLiteOk || resolver.AddReshape() != kTfLiteOk ||
        resolver.AddFullyConnected() != kTfLiteOk || resolver.AddSoftmax() != kTfLiteOk) {
        return -2;
    }
    static tflite::MicroInterpreter interp(model, resolver, tensor_arena, sizeof tensor_arena);
    if (interp.AllocateTensors() != kTfLiteOk) return -3;

    TfLiteTensor *in = interp.input(0);
    if (in->bytes != g_input_len) return -4;
    s_interp = &interp;
    load_input();
    return 0;
}

// TFLM may reuse the input tensor's memory for intermediate tensors, so the input is not preserved
// by Invoke(). bench_stm32.c restores it before every inference, outside the timed region.
extern "C" void load_input(void)
{
    memcpy(s_interp->input(0)->data.int8, g_input, g_input_len);
}

extern "C" int run_inference(void)
{
    return s_interp->Invoke() == kTfLiteOk ? 0 : -1;
}

extern "C" int output_matches_reference(void)
{
    TfLiteTensor *out = s_interp->output(0);
    return out->bytes == g_expected_len && memcmp(out->data.int8, g_expected, g_expected_len) == 0;
}

extern "C" unsigned inference_arena_used_bytes(void)
{
    return static_cast<unsigned>(s_interp->arena_used_bytes());
}

extern "C" const char *inference_model_sha256(void)
{
    return g_model_sha256;
}

extern "C" void print_output(void)
{
    const TfLiteTensor *out = s_interp->output(0);
    printf("# output:  ");
    for (size_t i = 0; i < out->bytes; i++) printf(" %d", out->data.int8[i]);
    printf("\r\n# expected:");
    for (unsigned i = 0; i < g_expected_len; i++) printf(" %d", g_expected[i]);
    printf("\r\n");
}
