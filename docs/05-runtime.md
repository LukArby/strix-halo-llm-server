# 05 — Runtime: llama.cpp over Vulkan

## Which build

llama.cpp is in practice the only runtime that really uses more than 80 GB of unified memory on Strix Halo. This setup runs the **upstream** container image, Vulkan backend:

```
ghcr.io/ggml-org/llama.cpp:server-vulkan-b<build>
```

The `server-vulkan-b<build>` tags are immutable; the Compose file pins one by digest.

### Why not Ollama

Ollama would give model management out of the box, but with its own runtime and defaults. Router mode (described below, with the presets in `compose/config/models.ini`) gives the same convenience with full control over the llama.cpp flags.

### History: the Strix Halo fork

From September to early December 2026 this machine ran the community fork `Nathanw1014/strix-halo-llamacpp`, which carried Flash Attention and MoE prefill fixes for gfx1151 and bundled a newer Mesa RADV. The September benchmarks in [06](06-benchmarks.md) were taken on that fork (build `dff60048`).

The move to upstream happened on 2026-12-08, for two reasons: the fork had published no build since 2026-10-25, and it could not load the newer Qwen4 models. Measured on the same machine, upstream against the fork:

| Metric | Result |
|---|---|
| Generation | the same |
| Prompt processing, Qwen models | 7-17% slower |
| Prompt processing, GPT-OSS 120B | 39% faster |

One more data point: the fork build `vulkan-dev-20261025-629d2f7` drove the host out of memory through GTT allocations and was rolled back the next day. That episode is the reason for `oom_score_adj` in the Compose file (see below).

## Check that the container sees the GPU

```bash
docker run --rm --device /dev/dri \
  --group-add 44 --group-add 991 \
  ghcr.io/ggml-org/llama.cpp:server-vulkan-b13449 \
  --list-devices
```

44 = `video`, 991 = `render` on this host; use the values from `getent group video render`. **They must be numeric GIDs**: the groups with those names do not exist inside the image, and `--group-add render` fails with `unable to find group render`.

Expected: `Vulkan0: Radeon 8060S Graphics (RADV STRIX_HALO) (86016 MiB, ... free)`.

## Deploy

```bash
cd compose
cp .env.example .env
# set LLAMA_API_KEY (openssl rand -hex 32), HF_CACHE_DIR and the two GIDs
docker compose config --quiet
docker compose up -d
docker compose logs --tail=100 llama-server
```

Then:

```bash
curl -s http://127.0.0.1:8080/health
curl -s http://127.0.0.1:8080/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $LLAMA_API_KEY" \
  -d '{"model":"qwen4-35b","messages":[{"role":"user","content":"Reply with: ok"}],"max_tokens":200}'
```

In router mode `/health` can be green while a model is still loading: always finish the check with a short inference.

## Things the Compose file does on purpose

| Setting | Why |
|---|---|
| `restart: on-failure:3` | a crash loop stops by itself instead of hammering memory forever |
| `oom_score_adj: 1000` | GPU memory taken from system RAM (GTT) counts neither in RSS nor in the cgroup, so to the OOM killer the process looks small and other processes die first. With 1000 it is always the first victim, and when it dies the GPU buffers are freed. `mem_limit` would not help, for the same reason |
| `env_file` with `required: true` | without the key the container does not start, instead of starting open |
| `HF_HOME=/models` | without it the router does not see the host cache and downloads the models again inside the container, losing them on every recreate |
| numeric `group_add` | the group names do not exist inside the image |
| bind on `127.0.0.1` by default | publish on `0.0.0.0` only together with the firewall rules in [08](08-docker-firewall.md) |

## Router mode

`llama-server` runs in **router mode**: one endpoint exposes several models, loaded and unloaded on request. It is enabled by **not passing any model** on the command line and declaring them in a preset file instead (`compose/config/models.ini`, mounted read-only on `/config`).

The large models do not fit together, hence `--models-max 1`: every switch pays a full unload-and-reload, between 10 and 50 seconds depending on the model.

### Traps

**Use only the preset names.** The router also lists the models it discovers in the Hugging Face cache, with their full `org/repo:quant` name. Those entries load the same weights but with defaults, not with the configuration written in the preset (a smaller context, for example).

**Aliases drop the section silently.** Preset keys must be the main long name of the flag as shown by `llama-server --help`. With an alias (`model-draft`, for example) the section is discarded without an error.

**Check that an option exists in your build before using it.** An option documented upstream but missing from the build you run sends the server into a crash loop with `option '...' not recognized in preset`.

```bash
docker run --rm <image> --help 2>&1 | grep -i <option>
```

**Snapshot paths change.** A preset that points at a file inside the Hugging Face cache contains the snapshot hash. If the model is downloaded again the hash changes and the line must be updated:

```bash
ls -d ~/.cache/huggingface/hub/models--<org>--<repo>/snapshots/*/
```

For a model split in several shards, point at the first one: llama.cpp loads the rest by itself.

### Downloading models

Download with `hf` before declaring a model in the preset:

```bash
pip install -U "huggingface_hub[cli]"
export HF_HOME=$HOME/.cache/huggingface
hf download bartowski/Qwen_Qwen3-Coder-Next-GGUF --include "*Q5_K_M*"
```

57 GB take about 8 minutes on a gigabit line.

## Choosing models

On this machine **MoE against dense** matters more than absolute size: the bandwidth of unified memory (about 52.6 GB/s) is the bottleneck, and a MoE model activates only a fraction of its parameters per token. A dense 120B model fits in memory but is slow.
