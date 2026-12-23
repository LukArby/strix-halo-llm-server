# 06 — Benchmarks

All numbers were measured on the machine described in [01](01-hardware-bios.md), Vulkan/RADV backend. They are here so that you can tell whether an update is an improvement or a regression: repeat with the same parameters before changing the image.

## December 2026 — upstream llama.cpp, through the router

Generation / prompt processing in tokens per second, with the presets in `compose/config/models.ini`.

| Preset | Model | Generation | Prompt processing | Date, build |
|---|---|---|---|---|
| `qwen4-35b` | Qwen4-35B-A3B Q8_0, MTP depth 2 | 58 | 1094 | 2026-12-19, b13449 |
| `mistral5-nano` | NemoChonk Nano 95B (6.7B active), MXFP4 + MTP, preview | 20-21 | 363 | 2026-12-19, b13449 |
| `qwen3-coder-next` | Qwen3-Coder-Next 80B (3B active) Q5_K_M | 52 | 1028 | 2026-12-08 |
| `mimo-9b` | MiMo V2.6 Distill Qwen 9B Q8_0 | 25 | 1427 | December 2026 |

## September 2026 — Strix Halo fork, `llama-bench`

Build `dff60048 (10677)`, `-r 3`. Raw output in [`bench/`](../bench/).

### GPT-OSS 120B MXFP4 — 59.02 GiB, 116.83 B params

| Depth | pp512 (t/s) | tg128 (t/s) |
|---|---|---|
| 0 | 882.02 ± 0.53 | 55.56 ± 0.04 |
| 4k | 793.54 ± 3.95 | 52.84 ± 0.25 |
| 16k | 633.97 ± 7.87 | 47.18 ± 0.04 |
| 32k | 474.37 ± 5.10 | 41.02 ± 0.12 |

From 0 to 32k: prompt processing −46%, generation −26%.

### Qwen3.6-35B-A3B Q4_K_M — 19.01 GiB, 34.66 B params

| Depth | pp512 (t/s) | tg128 (t/s) |
|---|---|---|
| 0 | 1631.66 ± 5.60 | 62.49 ± 0.05 |
| 4k | 1456.47 ± 9.84 | 61.32 ± 0.05 |
| 16k | 1096.87 ± 4.61 | 57.07 ± 0.05 |
| 32k | 818.27 ± 3.35 | 51.79 ± 0.03 |
| 64k | 564.23 ± 4.33 | 44.54 ± 0.07 |

### Against a discrete 8 GB GPU

Same model (Qwen3.6-35B Q4_K_M) on a mini PC with an RTX 4060 8 GB:

| Metric | RTX 4060 8 GB | Strix Halo | Delta |
|---|---|---|---|
| pp512 | 330-377 | 1631.66 | 4.4× |
| tg128 | 47 | 62.49 | +33% |
| Largest context | 4096 | 65536 tested | 16× |

The advantage in generation does not come from memory bandwidth (the GDDR6 of the 4060 is much faster) but from the fact that 8 GB of VRAM could not hold a 19 GiB model: the other machine offloaded part of it to the CPU, and *that* was the bottleneck.

## What the numbers say

- A model three times larger costs a steady 7-10 t/s, not a collapse: the expected behavior of MoE models, where the number of active parameters is what weighs.
- The 11 GiB spill into GTT brings no measurable penalty, neither at zero context nor as depth grows.
- Through a reverse proxy, generation measured 54.3 t/s against 55.56 direct: the proxy adds no measurable cost.

## How to repeat

`llama-bench` is not part of the `server` image: use the `full-vulkan` image of the same build.

```bash
docker run --rm --device /dev/dri --group-add 44 --group-add 991 \
  -v $HOME/.cache/huggingface:/models -e HF_HOME=/models \
  --entrypoint /app/llama-bench \
  ghcr.io/ggml-org/llama.cpp:full-vulkan-b<build> \
  -hf <org>/<repo>:<quant> \
  -p 512 -n 128 -d 0,4096,16384,32768 -r 3 -o md --progress
```

Stop the server first (`docker compose stop`): two processes do not fit in GPU memory together. Use `tmux` for long runs: a 59 GiB model takes 15-40 minutes just to download.
