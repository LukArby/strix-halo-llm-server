# 03 — GPU memory tuning

Goal: raise GTT above its default and get back the RAM reserved by kdump.

## Result

| Pool | GiB | Comes from |
|---|---|---|
| VRAM (UMA carve-out) | 48 | BIOS setting |
| GTT (dynamic) | 36 | kernel parameters |
| **Total the GPU can allocate** | **84** | verified: 86016 MiB |

The operating system sees 46 GiB: the 48 of the carve-out are invisible to it.

![Memory map: 48 GiB of carve-out plus 36 GiB of GTT give the GPU 84 GiB; a 59 GiB model fills the carve-out first, then spills into GTT](images/memory-map.svg)

## Starting point

With the BIOS carve-out alone:

| Pool | Value |
|---|---|
| VRAM | 48.0 GiB |
| GTT | 22.8 GiB (default: half of the visible RAM) |
| Total | 70.8 GiB |

## Kernel parameters

```bash
sudo cp /etc/default/grub /etc/default/grub.bak
sudo nano /etc/default/grub
```

Resulting file:

```
GRUB_DEFAULT=0
GRUB_TIMEOUT_STYLE=menu
GRUB_TIMEOUT=5
GRUB_DISTRIBUTOR=`( . /etc/os-release && echo ${NAME} )`
GRUB_CMDLINE_LINUX_DEFAULT="amdgpu.gttsize=36864 ttm.pages_limit=9437184 ttm.page_pool_size=9437184"
GRUB_CMDLINE_LINUX=""
```

| Parameter | Value | Meaning |
|---|---|---|
| `amdgpu.gttsize` | 36864 | 36 GiB in MB |
| `ttm.pages_limit` | 9437184 | 36 GiB in 4 KB pages |
| `ttm.page_pool_size` | 9437184 | keeps the pool from capping the limit |

The GRUB menu stays visible for 5 seconds as a safety net: with `hidden` and a timeout of 0 there is no practical way to step in if the boot fails.

```bash
sudo update-grub
sudo reboot
```

**Verified**: `amdgpu.gttsize` is honored on kernel 7.0.

## Removing kdump

`crashkernel` reserved 2 GiB permanently (rule `64G-128G:2048M`). An inference box does not need it.

Adding `crashkernel=off` to the command line **is not enough**: `/etc/default/grub.d/kdump-tools.cfg` is sourced after the main file and puts its own value back, and the last one wins.

```bash
sudo apt remove --purge kdump-tools -y
sudo update-grub
sudo reboot
```

## Check

```bash
cat /proc/cmdline
free -h
for f in /sys/class/drm/card*/device/mem_info_{vram,gtt}_{total,used}; do
  printf '%-22s %s GiB\n' "$(basename "$f")" "$(( $(cat "$f") / 1073741824 ))"
done
```

Expected:

| Item | Value |
|---|---|
| VRAM total | 51539607552 B = 48.0 GiB |
| GTT total | 38654705664 B = 36.0 GiB |
| `free -h` | 46 GiB |

**Mind the path**: DRM enumeration is not stable across reboots. The same GPU has been `card1` and then `card0`. In scripts always use the glob `/sys/class/drm/card*/device/`, never a fixed number.

## How the weights are spread

With a 59 GiB model loaded (GPT-OSS 120B):

| Pool | Used |
|---|---|
| VRAM | 47 GiB |
| GTT | 11 GiB |

`amdgpu` fills the carve-out first, then spills into GTT. The spill is transparent and has no measurable performance cost (see [06](06-benchmarks.md)).
