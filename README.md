<p align="center">
<img src="assets/banner.svg" alt="strix-halo-llm-server: a local LLM server on an AMD Strix Halo mini PC, from BIOS to an OpenAI-compatible endpoint" width="100%">
</p>

<p align="center">
<a href="https://github.com/LukArby/strix-halo-llm-server/actions/workflows/ci.yml"><img src="https://github.com/LukArby/strix-halo-llm-server/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
<img src="https://img.shields.io/badge/license-MIT-3fb950" alt="MIT license">
<img src="https://img.shields.io/badge/APU-Ryzen%20AI%20Max%2B%20395-d29922" alt="Ryzen AI Max+ 395">
<img src="https://img.shields.io/badge/runtime-llama.cpp%20Vulkan-58a6ff" alt="llama.cpp Vulkan">
</p>

A rebuild procedure for a **local LLM server on an AMD Strix Halo mini PC** (Ryzen AI Max+ 395, 96 GB): BIOS settings, Ubuntu Server, GPU memory tuning, llama.cpp over Vulkan in router mode, and the firewall around it. It ends with an OpenAI-compatible endpoint that serves 35B to 120B MoE models at 50-60 tokens per second.

It is written as "if the machine dies, start again from here": every step has its command, its expected output and the trap that cost time the first time.

## What you get

| | |
|---|---|
| GPU memory | **84 GiB** allocatable: 48 from the BIOS carve-out plus 36 of GTT from kernel parameters |
| Runtime | upstream llama.cpp container, Vulkan/RADV, image pinned by digest |
| Models | router mode: several presets on one endpoint, one loaded at a time |
| API | OpenAI-compatible, API key required for inference |
| Speed | Qwen4-35B Q8: 58 t/s generation, 1094 t/s prompt processing |

## Reading order

1. [Hardware and BIOS](docs/01-hardware-bios.md), including an acceptance test for a used unit
2. [Installing Ubuntu Server](docs/02-install-ubuntu.md)
3. [GPU memory tuning](docs/03-gpu-memory-tuning.md): from 70.8 to 84 GiB
4. [GPU access and SSH](docs/04-gpu-access-and-ssh.md)
5. [Runtime: llama.cpp over Vulkan](docs/05-runtime.md), router mode and its traps
6. [Benchmarks](docs/06-benchmarks.md)
7. [Behind a reverse proxy](docs/07-reverse-proxy.md): the two settings an LLM backend needs
8. [Firewall with Docker: the traps](docs/08-docker-firewall.md)

## Quick start (machine already installed and tuned)

```bash
git clone https://github.com/LukArby/strix-halo-llm-server.git
cd strix-halo-llm-server/compose
cp .env.example .env          # set LLAMA_API_KEY, HF_CACHE_DIR and the two GIDs
docker compose up -d
curl -s http://127.0.0.1:8080/health
```

Then a real request, because in router mode `/health` is green before the model has finished loading:

```bash
set -a; . ./.env; set +a
curl -s http://127.0.0.1:8080/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $LLAMA_API_KEY" \
  -d '{"model":"qwen4-35b","messages":[{"role":"user","content":"Reply with: ok"}],"max_tokens":200}'
```

The presets are in [`compose/config/models.ini`](compose/config/models.ini). One of them, `mistral5-nano`, points at files inside the Hugging Face cache: replace `<snapshot>` as the comment says, or delete the section.

## Five things that are easy to get wrong

- **The 48G frame buffer is the BIOS ceiling, not the machine's.** The rest comes from `amdgpu.gttsize` and the two `ttm` parameters ([03](docs/03-gpu-memory-tuning.md)).
- **`crashkernel=off` on the command line does not remove kdump.** A drop-in sourced later puts it back; remove the package ([03](docs/03-gpu-memory-tuning.md)).
- **Without the `render` and `video` groups Vulkan silently falls back to the CPU.** No error, just absurd benchmarks ([04](docs/04-gpu-access-and-ssh.md)).
- **GTT memory is invisible to the OOM killer.** The inference process looks small and something else gets killed, unless you raise its `oom_score_adj` ([05](docs/05-runtime.md)).
- **A `DOCKER-USER` rule on `--dport` filters the container's internal port,** not the published one, and blocks other containers too ([08](docs/08-docker-firewall.md)).

## `ask.py`

A small standard-library client for the endpoint: attach files, a reference document, a manual page, a URL or search results, and ask.

```bash
export LLAMA_API_KEY=...        # LLM_ENDPOINT and LLM_MODEL are optional
journalctl -u nginx -n 50 | bin/ask.py --diagnose "what went wrong?"
bin/ask.py --review -f my-runbook.md -r vendor-docs.md "is the runbook aligned with the docs?"
```

It repeats the question before and after the material, because with long contexts a question placed only at the end gets diluted. `bin/ask.py --help` lists every option.

## Scope and limits

- Tested on one machine: a GMKtec EVO-X2 with 96 GB, BIOS 1.09, Ubuntu Server 26.04.1, kernel 7.0. Other Strix Halo boards have different BIOS menus and memory sizes.
- The benchmark numbers are measurements from that machine, with the build and date next to each. Yours will differ with firmware, kernel, Mesa and llama.cpp versions.
- The model list reflects what ran here in December 2026. Treat it as a working example of the preset file, not as a recommendation.
- Not affiliated with AMD, GMKtec or the llama.cpp project.

## Validating the repository

```bash
python3 -m unittest discover -s tests
python3 tests/check_repo.py
```

## License

[MIT](LICENSE).
