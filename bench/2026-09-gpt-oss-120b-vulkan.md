| model                          |       size |     params | backend    | ngl |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | --------------: | -------------------: |
| gpt-oss 120B MXFP4 MoE         |  59.02 GiB |   116.83 B | Vulkan     |  -1 |           pp512 |        882.02 ± 0.53 |
| gpt-oss 120B MXFP4 MoE         |  59.02 GiB |   116.83 B | Vulkan     |  -1 |           tg128 |         55.56 ± 0.04 |
| gpt-oss 120B MXFP4 MoE         |  59.02 GiB |   116.83 B | Vulkan     |  -1 |   pp512 @ d4096 |        793.54 ± 3.95 |
| gpt-oss 120B MXFP4 MoE         |  59.02 GiB |   116.83 B | Vulkan     |  -1 |   tg128 @ d4096 |         52.84 ± 0.25 |
| gpt-oss 120B MXFP4 MoE         |  59.02 GiB |   116.83 B | Vulkan     |  -1 |  pp512 @ d16384 |        633.97 ± 7.87 |
| gpt-oss 120B MXFP4 MoE         |  59.02 GiB |   116.83 B | Vulkan     |  -1 |  tg128 @ d16384 |         47.18 ± 0.04 |
| gpt-oss 120B MXFP4 MoE         |  59.02 GiB |   116.83 B | Vulkan     |  -1 |  pp512 @ d32768 |        474.37 ± 5.10 |
| gpt-oss 120B MXFP4 MoE         |  59.02 GiB |   116.83 B | Vulkan     |  -1 |  tg128 @ d32768 |         41.02 ± 0.12 |

build: dff60048 (10677)
