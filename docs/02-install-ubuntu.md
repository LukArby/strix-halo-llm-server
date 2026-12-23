# 02 — Installing Ubuntu Server

## Release

Ubuntu Server **26.04.1 LTS**, kernel 7.0. ISO: `ubuntu-26.04.1-live-server-amd64.iso` from <https://releases.ubuntu.com/>.

USB stick written in ISO mode, GPT scheme, UEFI target (not CSM).

## Installer choices

| Screen | Value |
|---|---|
| Type | Ubuntu Server (not minimized) |
| Third-party drivers | **not** selected (AMD does not need them) |
| Ubuntu Pro | Skip |
| OpenSSH server | **installed** |
| Featured snaps | none |

## Network

Wired interface `eno1` (Realtek RTL8125 2.5GbE), IPv4 set to **Manual** with a static address outside the DHCP pool of your router. The examples in this guide use:

```
Subnet:   192.0.2.0/24
Address:  192.0.2.50
Gateway:  192.0.2.1
```

The Wi-Fi card (MediaTek MT7925, Wi-Fi 7) is detected but not used.

## Storage

`Use an entire disk` on the NVMe drive, **LVM unchecked**, no LUKS.

Result: a single ext4 `/` of about 930 GB plus a 1 GB `/boot/efi`.

**Why no LVM**: with LVM the installer gives about 100 GB to the root volume and leaves the rest of the volume group unused. On a machine that has to hold tens of GB of models, that is exactly what you do not want.

## Profile

Pick a hostname and a dedicated non-root user. This guide uses host `strix` and user `llm`.

## If you ever go back to Windows

The unit shipped with Windows 11 **Pro**. The OEM key is in the UEFI firmware (MSDM table) and activates by itself, but the edition you install must match.
