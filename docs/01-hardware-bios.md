# 01 — Hardware and BIOS

## The machine

| Item | Value |
|---|---|
| Model | GMKtec EVO-X2 (NucBox_EVO-X2) |
| CPU/APU | Ryzen AI Max+ 395 (Strix Halo, gfx1151) |
| iGPU | Radeon 8060S, PCI `1002:1586` |
| RAM | 96 GB LPDDR5X-8000, about 52.6 GB/s of bandwidth |
| SSD | 1 TB NVMe (a second M.2 slot is free) |
| Bought | used, September 2026 |

## Firmware versions

| Item | Value |
|---|---|
| BIOS | EVO-X2 1.09 (build 2025-09-13) |
| EC firmware | 1.08 |
| Aptio AMI | 2.22.1295 |

The system serial number reads `Default string`: that is normal on these mini PCs, not a sign of tampering.

## Settings to apply

| Path | Value | Why |
|---|---|---|
| Power Mode Select | `Performance Mode` | full sustained power |
| Advanced → GFX Configuration → iGPU Configuration | `UMA_SPECIFIED` | lets you fix the frame buffer |
| ↳ UMA Frame buffer Size | `48G` | the largest selectable value (options: 1/2/4/8/16/32/48G) |
| Auto Power On | `Power On` | comes back by itself after a blackout |
| Wake On LAN | `Enabled` | already the default |
| USB Boot | `Enabled` | already the default |

Secure Boot is left at the factory value.

## A note on the frame buffer

48G is the BIOS ceiling, not the machine's: on Linux `amdgpu` goes beyond the carve-out by using GTT, which is configured with kernel parameters (see [03](03-gpu-memory-tuning.md)). The weights of a 59 GiB model are spread automatically, about 47 GiB in VRAM and the rest in GTT, with no measurable performance penalty.

## Acceptance test for a used unit

Run on Windows before installing Linux, to check the second-hand hardware:

| Area | Tool | Result |
|---|---|---|
| CPU + RAM | OCCT 30 min Extreme/Large/Variable | 0 errors, max 96.0 °C (limit 100) |
| RAM | MemTest86 v11.7, 4 passes | PASS, 0 errors, 5h28 |
| iGPU | FurMark 2.10.2 Vulkan, 10 min | 135 FPS avg, 2,624 MHz, 119 W, no artifacts |
| VRM | OCCT monitoring | VDDCR_VDD max 74.5 °C |
| WHEA / TDR | Event Viewer | clean logs |
| CMOS battery | 22 min unplugged | correct time at the next boot |

**A false alarm worth knowing**: OCCT's *3D Adaptive* module crashes on Strix Halo. It is a bug in the tool, not a hardware fault: during the crashes the GPU sat at 200 MHz (it was testing nothing), while FurMark held it at 2,624 MHz for 10 minutes without a single artifact. In the same way, OCCT lists 32 cores by duplicating the 16 real ones, with Core24-31 reporting 1-5 °C: ignore them.

## SSD state on delivery

`Good 99%`, Percentage Used 1%, Available Spare 100%, 0 Media Errors, but with 2,575 power-on hours, 17.8 TB written and 67 unsafe shutdowns: the profile of an always-on machine. Write these numbers down on day one, so you can judge wear later.
