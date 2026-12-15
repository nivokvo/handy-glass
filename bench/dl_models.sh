set -x
for spec in \
 "handy-computer/parakeet-tdt-0.6b-v3-gguf parakeet-tdt-0.6b-v3-Q8_0.gguf" \
 "handy-computer/canary-1b-v2-gguf canary-1b-v2-Q5_K_M.gguf" \
 "handy-computer/gigaam-v3-e2e-rnnt-gguf gigaam-v3-e2e-rnnt-Q8_0.gguf" \
 "handy-computer/Fun-ASR-MLT-Nano-2512-gguf Fun-ASR-MLT-Nano-2512-Q8_0.gguf" \
 "handy-computer/Qwen3-ASR-1.7B-gguf Qwen3-ASR-1.7B-Q5_K_M.gguf" \
 "handy-computer/Voxtral-Mini-4B-Realtime-2602-gguf Voxtral-Mini-4B-Realtime-2602-Q5_K_M.gguf" ; do
  set -- $spec
  hf download "$1" "$2" 2>&1 | tail -1
done
echo DONE
