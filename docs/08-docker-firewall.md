# 08 — Firewall with Docker: the traps

This applies to any Docker host, not only to this one. The goal: port 8080 of the container reachable from the reverse proxy only (`192.0.2.49` in the examples).

## Why `ufw` alone is not enough

Docker writes its own rules in the `nat`/`DOCKER` chains and evaluates them before ufw's, so a `ufw deny` on 8080 has no effect and the port stays open to the whole LAN. Use the `DOCKER-USER` chain, which Docker consults before its own.

## Trap 1 — DOCKER-USER sees the INTERNAL ports

`DOCKER-USER` is traversed **after** DNAT, so a `--dport 8080` rule does not filter the *published* port 8080: it filters everything that, after translation, reaches port 8080 of any container, whatever the outside port was.

In practice: a chat UI published on `3080` but listening on `8080` inside its container was being blocked by the rule written for llama-server.

**Fix**: match the original, pre-DNAT port with conntrack.

```bash
# WRONG
sudo iptables -I DOCKER-USER -p tcp --dport 8080 -j DROP

# RIGHT
sudo iptables -I DOCKER-USER -p tcp -m conntrack --ctorigdstport 8080 -j DROP
```

## Trap 2 — the ESTABLISHED rule must come first

With `--ctorigdstport` the match becomes **symmetric**: it also catches the reply packets, which belong to the same connection and so have the same original port. Without a rule that lets established traffic through, the request gets in but the reply is dropped.

```bash
sudo iptables -I DOCKER-USER 1 -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT
```

This one is easy to fall into twice: new rules inserted with `-I` (which puts them on top) jump over the ESTABLISHED rule.

**Every time you add a rule, check that ESTABLISHED is still on line 1.**

Typical symptom: it works from `localhost` (which does not go through FORWARD) but not from the network.

## Rules for this server

Insert in this order; each `-I` without a position goes on top, so the last command ends up on line 1.

```bash
sudo iptables -I DOCKER-USER -p tcp -m conntrack --ctorigdstport 8080 -j DROP
sudo iptables -I DOCKER-USER -s 192.0.2.49 -p tcp -m conntrack --ctorigdstport 8080 -j ACCEPT
sudo iptables -I DOCKER-USER 1 -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT

sudo apt install -y iptables-persistent
sudo netfilter-persistent save
```

Expected state (`sudo iptables -L DOCKER-USER -n --line-numbers`):

| # | Rule | Purpose |
|---|---|---|
| 1 | ACCEPT ESTABLISHED,RELATED | return traffic, **always first** |
| 2 | ACCEPT 192.0.2.49 → 8080 | llama-server from the proxy only |
| 3 | DROP → 8080 | everyone else |

## Check

```bash
# from the proxy host: must answer
curl -m 10 -s http://192.0.2.50:8080/health

# from any other host on the LAN: must fail
curl -m 5 -s http://192.0.2.50:8080/health || echo "BLOCKED - correct"

# the rules must survive a reboot
sudo systemctl is-enabled netfilter-persistent
```

## A note on ufw

If `ufw` was installed and later removed, its chains stay in iptables as empty shells. They filter nothing: with `INPUT` on policy `ACCEPT`, all the control goes through `DOCKER-USER`. That also explains a missing `ufw` binary next to `ufw-*` chains in `iptables -L`.
