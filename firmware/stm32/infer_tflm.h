/* infer_tflm.h - C interface to the TFLite Micro interpreter (infer_tflm.cc), used by bench_stm32.c. */
#ifndef TAILBOUND_INFER_TFLM_H
#define TAILBOUND_INFER_TFLM_H

#ifdef __cplusplus
extern "C" {
#endif

int inference_init(void);                 /* build interpreter, allocate tensors, load the fixed input; 0 = ok */
void load_input(void);                    /* copy the fixed input into the input tensor (Invoke may overwrite it) */
int run_inference(void);                  /* one Invoke(); 0 = ok */
int output_matches_reference(void);       /* 1 if the output tensor equals g_expected from the host */
void print_output(void);                  /* print output and expected vectors as '#' lines */
unsigned inference_arena_used_bytes(void);
const char *inference_model_sha256(void);   /* sha256 of the embedded .tflite, from make_headers.py */

#ifdef __cplusplus
}
#endif

#endif /* TAILBOUND_INFER_TFLM_H */
