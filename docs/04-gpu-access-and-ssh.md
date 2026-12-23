# 04 — GPU access and SSH

## Groups for GPU access

Without this, Vulkan falls back to `llvmpipe` (software rendering on the CPU) and benchmarks come out absurdly slow with no obvious error.

```bash
sudo usermod -aG render,video llm
```

**It needs a new login.** `id` shows the groups of the current session, so until you log out and back in you keep seeing the old state. To check that the command worked without logging in again:

```bash
getent group render video
```

After logging in again:

```bash
vulkaninfo --summary | grep -Ei 'driverName|deviceName'
```

Expected: `Radeon 8060S Graphics (RADV STRIX_HALO)` / `radv`. `llvmpipe` shows up as a second device: it is the software fallback, and that is normal.

Write down the numeric GIDs, the container needs them ([05](05-runtime.md)):

```bash
getent group video render
```

## Vulkan driver

Use **RADV** and do not install AMDVLK: it can silently take over as the driver, and in published comparisons it is slower on prompt processing.

```bash
dpkg -l | grep -i amdvlk    # must print nothing
```

A quick way to tell them apart in the llama.cpp output: RADV reports `shared memory: 65536`, AMDVLK `32768`.

## SSH with keys only

**Mandatory order**: first check that the key works, then disable the password. Never the other way round.

From the client:

```bash
ssh-keygen -t ed25519 -f ~/.ssh/id_ed25519
ssh-copy-id -i ~/.ssh/id_ed25519.pub llm@192.0.2.50
ssh -o PreferredAuthentications=publickey -o PasswordAuthentication=no llm@192.0.2.50
```

Authorize a second key from another device as well, so that losing one client does not lock you out.

### sshd configuration

The installer leaves `/etc/ssh/sshd_config.d/50-cloud-init.conf` with `PasswordAuthentication yes`. In sshd **the first value read wins** and drop-ins are read in numeric order: a `60-*` file would not override it. Remove it and replace it with a lower-numbered file.

```bash
sudo rm -f /etc/ssh/sshd_config.d/50-cloud-init.conf

sudo tee /etc/ssh/sshd_config.d/01-hardening.conf > /dev/null <<'CONF'
PasswordAuthentication no
KbdInteractiveAuthentication no
PubkeyAuthentication yes
PermitRootLogin no
CONF

sudo chmod 0644 /etc/ssh/sshd_config.d/01-hardening.conf
sudo sshd -t && sudo systemctl restart ssh
```

`sshd -t` must print nothing. **Keep the current session open** and check from a second terminal before closing it.

```bash
sudo sshd -T | grep -Ei 'passwordauth|permitroot|pubkeyauth'
```

## A note on the security model

Key-only SSH moves all the security onto the private key of the client: give that key a passphrase. If you also enable passwordless `sudo` for convenience, anyone who gets to an unlocked laptop holding the key is root on this machine.
