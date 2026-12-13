#!/usr/bin/env bash
# Regenerate firmware/stm32/tflm/ (TFLite Micro + CMSIS-NN for Cortex-M4F) from a pinned tflite-micro commit.
# Usage: ./scripts/gen_tflm_stm32.sh            (needs git, make, curl, python3; downloads ~100 MB)
set -euo pipefail
COMMIT=dfa2fe57c3cb6bb3460dac5e3d001176349ae8f1
REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEST="$REPO_ROOT/firmware/stm32/tflm"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

git -C "$WORK" init -q tflite-micro
git -C "$WORK/tflite-micro" fetch -q --depth 1 https://github.com/tensorflow/tflite-micro.git "$COMMIT"
git -C "$WORK/tflite-micro" checkout -q FETCH_HEAD
(cd "$WORK/tflite-micro" && python3 tensorflow/lite/micro/tools/project_generation/create_tflm_tree.py \
    --makefile_options="TARGET=cortex_m_generic OPTIMIZED_KERNEL_DIR=cmsis_nn TARGET_ARCH=cortex-m4+fp" \
    "$WORK/tree")

# keep our own files (CMakeLists.txt, VERSION.txt), replace the generated sources
find "$DEST" -mindepth 1 -maxdepth 1 ! -name CMakeLists.txt ! -name VERSION.txt -exec rm -r {} +
cp -r "$WORK/tree/." "$DEST/"
echo "regenerated $DEST from tflite-micro $COMMIT"
