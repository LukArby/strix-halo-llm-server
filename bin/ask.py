#!/usr/bin/env python3
"""
ask - query a local OpenAI-compatible model about files, command output or text.

Written to avoid a new script for every question: hand it what you have
plus the question, and it answers. Standard library only.

Examples:

  # troubleshooting: give it the evidence you collected
  ask.py --diagnose -f /tmp/evidence.txt "why does the service not start?"

  # review a document against an official source
  ask.py --review -f my-runbook.md -r ~/docs/vendor/deployment.md \\
         "is the runbook aligned with the docs? what is missing or wrong?"

  # a question about local documentation
  ask.py -f ~/docs/product/*.md "how is the component configured for HA?"

  # from a pipe
  journalctl -u nginx -n 50 | ask.py "what went wrong?"

Configuration (environment):
  LLM_ENDPOINT    chat completions URL
                  (default http://127.0.0.1:8080/v1/chat/completions)
  LLM_MODEL       model name (default qwen4-35b)
  LLAMA_API_KEY   bearer token, if the server requires one
  SEARXNG_URL     SearXNG instance used by --search
                  (default http://127.0.0.1:8888)
"""

import argparse
import glob as globmod
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

DEFAULT_ENDPOINT = "http://127.0.0.1:8080/v1/chat/completions"
DEFAULT_MODEL = "qwen4-35b"
DEFAULT_SEARXNG = "http://127.0.0.1:8888"

MAX_CHARS = 200000        # ~50k tokens, inside a 64k context
MAX_PER_SOURCE = 25000    # a single page must not eat the whole context

PRESETS = {
    "diagnose": """You are an experienced sysadmin. You are given the evidence
collected on a machine that has a problem: logs, command output,
configuration files.

Find the CAUSE, not the symptoms.

Answer like this:

## Cause
One or two lines: what is broken and why.

## What I base this on
The lines of the evidence that prove it, quoted verbatim.

## How to verify
One command that confirms the diagnosis before touching anything.

## How to fix
The concrete commands, in order.

If the evidence is not enough to conclude, say so and name the command to
run to get the missing piece. Do not invent: "more is needed" is better
than a plausible cause that is not proven.""",

    "review": """You are a technical reviewer. You compare a document written
by a professional with an official reference source.

You look for, in this order:
1. ERRORS: commands, paths, ports, parameters that the source states differently.
2. OMISSIONS: things the source declares necessary and the document does not
   mention, with a concrete consequence.
3. OUTDATED INFORMATION: references to deprecated or removed things.
4. USEFUL ADDITIONS: content of the source that would enrich the document,
   if relevant.

Do NOT report:
- differences of style, format or organization
- values that are legitimately different (IPs, host names, sizes, file names)
- the fact that the document is shorter than the source
- generic advice not grounded in the source

Every finding quotes VERBATIM the sentence of the source that justifies it.
Without a quote, do not write the finding. When in doubt, stay silent.

Format, at most 6 findings from the most serious:

### [HIGH|MEDIUM|LOW] <title>
**In the document**: what it says
**In the source**: the sentence copied verbatim
**Why it matters**: the practical consequence
**Fix**: what to change

If the document is correct, write only: No findings.""",

    "summarize": """Summarize the material you are given.

Get to the point: what happened, what changed, what needs attention.
Leave out the surroundings.

If the material contains errors, anomalies or things out of place,
put them at the top.

Do not add conclusions of your own beyond what is written.""",
}

DEFAULT_SYSTEM = ("Answer in a technical and concrete way. Rely only on the "
                  "material provided. If it is not enough to answer, say so "
                  "instead of inventing.")

# Sites that answer 403 to automated downloads: not worth trying,
# and search results are full of them.
SKIP_DOMAINS = (
    "stackoverflow.com", "serverfault.com", "stackexchange.com",
    "askubuntu.com", "reddit.com", "quora.com", "medium.com",
    "linkedin.com", "facebook.com", "x.com", "twitter.com",
)


def log(msg):
    print(msg, file=sys.stderr, flush=True)


def api_key():
    return os.environ.get("LLAMA_API_KEY", "").strip()


def headers():
    h = {"Content-Type": "application/json"}
    k = api_key()
    if k:
        h["Authorization"] = f"Bearer {k}"
    return h


def html_to_text(raw_html: str) -> str:
    """Extracts the readable text from an HTML page."""
    import html as htmlmod
    t = re.sub(r"<(script|style|nav|footer|svg|header).*?</\1>", " ",
               raw_html, flags=re.S | re.I)
    # code blocks and headings stay recognizable
    t = re.sub(r"<pre[^>]*>(.*?)</pre>",
               lambda m: "\n```\n" + re.sub(r"<[^>]+>", "", m.group(1)) + "\n```\n",
               t, flags=re.S | re.I)
    for level in range(1, 5):
        t = re.sub(rf"<h{level}[^>]*>(.*?)</h{level}>",
                   lambda m, level=level: "\n\n" + "#" * level + " " +
                   re.sub(r"<[^>]+>", "", m.group(1)).strip() + "\n",
                   t, flags=re.S | re.I)
    t = re.sub(r"</(p|li|div|tr|h[1-6])>", "\n", t, flags=re.I)
    t = re.sub(r"<li[^>]*>", "- ", t, flags=re.I)
    t = re.sub(r"<[^>]+>", " ", t)
    t = htmlmod.unescape(t)
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r" *\n *", "\n", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def fetch_url(url: str, timeout: int = 30) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "ask.py/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read().decode("utf-8", errors="replace")
        ctype = r.headers.get("Content-Type", "")
    if "html" in ctype.lower() or raw.lstrip()[:100].lower().startswith(("<!doctype", "<html")):
        return html_to_text(raw)
    return raw


def search_and_fetch(query: str, count: int, searxng: str, timeout: int = 30) -> str:
    """Queries SearXNG and downloads the first result pages."""
    url = f"{searxng}/search?q={urllib.parse.quote(query)}&format=json"
    req = urllib.request.Request(url, headers={"User-Agent": "ask.py/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            results = json.load(r).get("results", [])
    except Exception as e:
        log(f"search failed ({e}) - is SearXNG reachable at {searxng}?")
        return ""

    parts = []
    for res in results:
        if len(parts) >= count:
            break
        u = res.get("url")
        if not u:
            continue
        if any(d in u for d in SKIP_DOMAINS):
            log(f"  skipping {u.split('/')[2]} (blocks downloads)")
            continue
        log(f"  fetching {u}")
        try:
            text = fetch_url(u, timeout)
        except Exception as e:
            log(f"    not downloadable ({e})")
            continue
        if len(text) < 300:
            log("    empty or protected page, skipping")
            continue
        if len(text) > MAX_PER_SOURCE:
            text = text[:MAX_PER_SOURCE] + "\n[...page truncated...]"
            log(f"    {MAX_PER_SOURCE} characters (truncated)")
        else:
            log(f"    {len(text)} characters")
        parts.append(f"--- source: {u} ---\n{text}")
    return "\n\n".join(parts)


def read_files(paths) -> str:
    parts = []
    for p in paths:
        expanded = globmod.glob(p) if any(c in p for c in "*?[") else [p]
        if not expanded:
            log(f"warning: no file matches '{p}'")
        for e in sorted(expanded):
            f = Path(e)
            if not f.is_file():
                continue
            try:
                text = f.read_text(encoding="utf-8", errors="replace")
            except Exception as err:
                log(f"warning: {f} not readable ({err})")
                continue
            parts.append(f"--- {f} ---\n{text}")
            log(f"  attached {f} ({len(text)} chars)")
    return "\n\n".join(parts)


def main():
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("question", nargs="*", help="the question to ask")
    ap.add_argument("-f", "--file", action="append", default=[],
                    help="file to attach (repeatable, globs allowed)")
    ap.add_argument("-r", "--ref", action="append", default=[],
                    help="reference file / official source")
    ap.add_argument("-u", "--url", action="append", default=[],
                    help="documentation URL to download and attach (repeatable)")
    ap.add_argument("-s", "--search",
                    help="search on SearXNG and attach the first pages found")
    ap.add_argument("--count", type=int, default=2,
                    help="pages to download with --search (default 2)")
    ap.add_argument("--searxng", default=os.environ.get("SEARXNG_URL", DEFAULT_SEARXNG),
                    help="SearXNG endpoint (env SEARXNG_URL)")
    ap.add_argument("--man", action="append", default=[],
                    help="manual page to attach, e.g. --man sshd_config")
    ap.add_argument("-m", "--model", default=os.environ.get("LLM_MODEL", DEFAULT_MODEL),
                    help="model name (env LLM_MODEL)")
    ap.add_argument("--endpoint", default=os.environ.get("LLM_ENDPOINT", DEFAULT_ENDPOINT),
                    help="chat completions URL (env LLM_ENDPOINT)")
    ap.add_argument("-o", "--out", help="write the answer to a file")
    ap.add_argument("--diagnose", action="store_true", help="preset: find the cause of a fault")
    ap.add_argument("--review", action="store_true", help="preset: compare a document with a source")
    ap.add_argument("--summarize", action="store_true", help="preset: condense a lot of text")
    ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--temperature", type=float, default=0.2)
    ap.add_argument("--max-tokens", type=int, default=3000)
    args = ap.parse_args()

    if args.diagnose:
        system = PRESETS["diagnose"]
    elif args.review:
        system = PRESETS["review"]
    elif args.summarize:
        system = PRESETS["summarize"]
    else:
        system = DEFAULT_SYSTEM

    blocks = []
    if args.file:
        log("attaching files...")
        content = read_files(args.file)
        if content:
            blocks.append(f"=== MATERIAL ===\n{content}")
    if args.ref:
        log("attaching references...")
        ref = read_files(args.ref)
        if ref:
            blocks.append(f"=== REFERENCE SOURCE ===\n{ref}")

    if args.man:
        import subprocess
        for page in args.man:
            try:
                out = subprocess.run(["man", page], capture_output=True,
                                     text=True, timeout=20,
                                     env={"PATH": "/usr/bin:/bin", "MANWIDTH": "120"})
                text = re.sub(r".\x08", "", out.stdout)
                if len(text) > 200:
                    blocks.append(f"=== MANUAL {page} ===\n{text}")
                    log(f"  man {page} ({len(text)} chars)")
                else:
                    log(f"  man {page}: not found")
            except Exception as e:
                log(f"  man {page}: error ({e})")

    if args.url:
        log("downloading URLs...")
        parts = []
        for u in args.url:
            log(f"  {u}")
            try:
                text = fetch_url(u)
                log(f"    {len(text)} characters")
                parts.append(f"--- source: {u} ---\n{text}")
            except Exception as e:
                log(f"    error: {e}")
        if parts:
            blocks.append("=== DOWNLOADED DOCUMENTATION ===\n" + "\n\n".join(parts))

    if args.search:
        log(f"searching: {args.search}")
        found = search_and_fetch(args.search, args.count, args.searxng)
        if found:
            blocks.append("=== SEARCH RESULTS ===\n" + found)
        else:
            # without a source the model invents: better to stop
            sys.exit("\nThe search produced no usable page.\n"
                     "Without a source the answer would be invented: rephrase the\n"
                     "query, or pass the documentation with --man, -u or -r.")

    if not sys.stdin.isatty():
        piped = sys.stdin.read().strip()
        if piped:
            blocks.append(f"=== FROM STDIN ===\n{piped}")
            log(f"  from stdin ({len(piped)} chars)")

    question = " ".join(args.question).strip()
    if question:
        # first and last: with long contexts a question placed only at the
        # end gets diluted and the model answers beside the point
        blocks.insert(0, f"=== QUESTION ===\n{question}")
        blocks.append(f"=== QUESTION (repeated) ===\n{question}")

    if not blocks:
        sys.exit("Nothing to ask: pass a file with -f, a question, or text on stdin.")

    user = "\n\n".join(blocks)
    if len(user) > MAX_CHARS:
        log(f"warning: {len(user)} characters, truncated to {MAX_CHARS}")
        tail = f"\n\n[...truncated...]\n\n=== QUESTION (repeated) ===\n{question}" if question else "\n\n[...truncated...]"
        user = user[:MAX_CHARS] + tail

    log(f"\n{len(user)} characters to the model ({args.model})...\n")

    payload = {
        "model": args.model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": args.temperature,
        "max_tokens": args.max_tokens,
    }
    req = urllib.request.Request(
        args.endpoint, data=json.dumps(payload).encode(), headers=headers())

    try:
        with urllib.request.urlopen(req, timeout=args.timeout) as r:
            data = json.load(r)
    except Exception as e:
        sys.exit(f"Error from the model: {e}")

    answer = data["choices"][0]["message"]["content"].strip()

    if args.out:
        Path(args.out).expanduser().write_text(answer + "\n")
        log(f"Answer written to {args.out}")
    else:
        print(answer)

    usage = data.get("usage") or {}
    if usage:
        log(f"\n[{usage.get('prompt_tokens', '?')} tokens in, "
            f"{usage.get('completion_tokens', '?')} out]")


if __name__ == "__main__":
    main()
