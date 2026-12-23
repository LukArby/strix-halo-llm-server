#!/usr/bin/env python3
"""Generates the pictures in docs/images/ as SVG (shown on GitHub) and as draw.io
files (the editable source), from one description, so the two never drift apart.

    python3 tools/make_diagrams.py

Edit the descriptions below, or open a .drawio file in draw.io for a one-off change
(then export it as SVG over the .svg of the same name by hand).
"""
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).resolve().parent.parent / "docs" / "images"
BG, PANEL, LINE, TEXT, MUTED = "#0a0e13", "#161b22", "#30363d", "#e6edf3", "#8b949e"
GREEN, CYAN, AMBER, RED = "#3fb950", "#56d4dd", "#d29922", "#f85149"
FONT = 'ui-monospace,SFMono-Regular,Menlo,Consolas,"Liberation Mono",monospace'

# A diagram is a dict: size, alt text, and four lists.
#   boxes:   (id, x, y, w, h, title, subtitle, accent)      a card with a coloured edge
#   blocks:  (id, x, y, w, h, fill, label)                  a flat coloured area
#   notes:   (x, y, text, kind)   kind: "h" heading, "l" label, "b" bright label; "m" = centred
#   edges:   (from, to, label)    between boxes; direction is worked out from positions
#   spans:   (x1, x2, y, up, text)                          a bracket over or under a range

PX = 1080 / 94          # memory map: pixels per GiB (48 carve-out + 46 seen by the OS)
X0 = 60
VRAM_W, GTT_W, REST_W = 48 * PX, 36 * PX, 10 * PX
GTT_X, REST_X = X0 + VRAM_W, X0 + VRAM_W + GTT_W

MEMORY = {
    "name": "memory-map", "w": 1200, "h": 470,
    "alt": "Memory map: 48 GiB of BIOS carve-out plus 36 GiB of GTT borrowed from the 46 GiB "
           "the operating system sees give the GPU 84 GiB; a 59 GiB model fills the carve-out "
           "first and spills 11 GiB into GTT",
    "boxes": [], "edges": [],
    "blocks": [
        ("vram", X0, 130, VRAM_W, 90, CYAN, "VRAM carve-out  48 GiB"),
        ("gtt", GTT_X, 130, GTT_W, 90, AMBER, "GTT  36 GiB"),
        ("rest", REST_X, 130, REST_W, 90, LINE, "10 GiB"),
        ("used_vram", X0, 345, 47 * PX, 40, CYAN, "47 GiB"),
        ("used_gtt", GTT_X, 345, 11 * PX, 40, AMBER, "11 GiB"),
    ],
    "spans": [
        (X0, GTT_X + GTT_W, 100, True, "the GPU can allocate 84 GiB"),
        (GTT_X, REST_X + REST_W, 244, False, "the operating system sees 46 GiB"),
    ],
    "notes": [
        (X0, 50, "GPU MEMORY ON A 96 GB STRIX HALO", "h"),
        (X0, 262, "set in the BIOS, invisible to the OS", "l"),
        (GTT_X, 296, "lent to the GPU on demand: amdgpu.gttsize + ttm.*", "l"),
        (X0, 330, "EXAMPLE: A 59 GiB MODEL LOADED", "h"),
        (X0, 412, "the carve-out fills first", "l"),
        (GTT_X, 412, "then the weights spill into GTT, at no measurable cost", "l"),
    ],
}

REQUEST = {
    "name": "request-path", "w": 1200, "h": 430,
    "alt": "Request path: a client calls the reverse proxy, the host firewall lets only the "
           "proxy reach port 8080, llama-server in router mode checks the API key and loads "
           "one model at a time, which runs over Vulkan on the GPU memory",
    "blocks": [], "spans": [],
    "boxes": [
        ("client", 40, 80, 220, 86, "Client", "ask.py, a chat UI, curl", CYAN),
        ("proxy", 340, 80, 220, 86, "Reverse proxy", "optional; streaming on", CYAN),
        ("fw", 640, 80, 220, 86, "Host firewall", "DOCKER-USER rules", AMBER),
        ("server", 940, 80, 220, 86, "llama-server", "router mode, API key", GREEN),
        ("model", 940, 290, 220, 86, "One model loaded", "presets in models.ini", GREEN),
        ("vulkan", 640, 290, 220, 86, "Vulkan / RADV", "/dev/dri, render + video", AMBER),
        ("gpu", 340, 290, 220, 86, "GPU memory", "84 GiB: VRAM + GTT", CYAN),
    ],
    "edges": [
        ("client", "proxy", "HTTPS"),
        ("proxy", "fw", ":8080"),
        ("fw", "server", ""),
        ("server", "model", "--models-max 1"),
        ("model", "vulkan", ""),
        ("vulkan", "gpu", ""),
    ],
    "notes": [
        (40, 50, "REQUEST", "h"),
        (40, 338, "INFERENCE", "h"),
    ],
}

DIAGRAMS = [MEMORY, REQUEST]


def _ink(fill):
    return TEXT if fill == LINE else BG


def svg(d):
    w, h = d["w"], d["h"]
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" '
         f'aria-label="{escape(d["alt"])}">',
         f"<style>.f{{font-family:{FONT}}}"
         f".t{{font-size:19px;font-weight:700;fill:{TEXT}}}.s{{font-size:13px;fill:{MUTED}}}"
         f".l{{font-size:14px;fill:{MUTED}}}.b{{font-size:16px;font-weight:700;fill:{TEXT}}}"
         f".h{{font-size:14px;fill:{MUTED};letter-spacing:2px}}.k{{font-size:16px;font-weight:700}}</style>",
         '<defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto">'
         f'<path d="M0 0L10 5L0 10z" fill="{MUTED}"/></marker>'
         '<pattern id="g" width="24" height="24" patternUnits="userSpaceOnUse">'
         '<circle cx="1" cy="1" r="1" fill="#1c2430"/></pattern></defs>',
         f'<rect width="{w}" height="{h}" rx="14" fill="{BG}"/><rect width="{w}" height="{h}" rx="14" fill="url(#g)"/>',
         f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="14" fill="none" stroke="{LINE}" stroke-width="2"/>']
    pos = {b[0]: b[1:5] for b in d["boxes"]}
    for a, b, label in d["edges"]:
        ax, ay, aw, ah = pos[a]
        bx, by, bw, bh = pos[b]
        if ay == by and bx > ax:                      # left to right
            x1, y1, x2, y2 = ax + aw, ay + ah / 2, bx - 3, by + bh / 2
            lx, ly = (x1 + x2) / 2, y1 - 9
        elif ay == by:                                # right to left
            x1, y1, x2, y2 = ax, ay + ah / 2, bx + bw + 3, by + bh / 2
            lx, ly = (x1 + x2) / 2, y1 - 9
        else:                                         # straight down
            x1, y1, x2, y2 = ax + aw / 2, ay + ah, bx + bw / 2, by - 3
            lx, ly = x1 - 12, (y1 + y2) / 2 + 5
        o.append(f'<path d="M{x1:.0f} {y1:.0f}L{x2:.0f} {y2:.0f}" fill="none" stroke="{MUTED}" '
                 'stroke-width="2" marker-end="url(#a)"/>')
        if label:
            anchor = "middle" if ay == by else "end"
            o.append(f'<text x="{lx:.0f}" y="{ly:.0f}" text-anchor="{anchor}" class="f l">{escape(label)}</text>')
    for _, x, y, bw, bh, title, sub, color in d["boxes"]:
        o.append(f'<rect x="{x}" y="{y}" width="{bw}" height="{bh}" rx="10" fill="{PANEL}" stroke="{LINE}" stroke-width="2"/>'
                 f'<rect x="{x}" y="{y + 10}" width="4" height="{bh - 20}" fill="{color}"/>'
                 f'<text x="{x + 20}" y="{y + 38}" class="f t">{escape(title)}</text>'
                 f'<text x="{x + 20}" y="{y + 62}" class="f s">{escape(sub)}</text>')
    for _, x, y, bw, bh, fill, label in d["blocks"]:
        o.append(f'<rect x="{x:.0f}" y="{y}" width="{bw - 4:.0f}" height="{bh}" rx="6" fill="{fill}"/>'
                 f'<text x="{x + (bw - 4) / 2:.0f}" y="{y + bh / 2 + 6:.0f}" text-anchor="middle" '
                 f'class="f k" fill="{_ink(fill)}">{escape(label)}</text>')
    for x1, x2, y, up, text in d["spans"]:
        tick = y + 12 if up else y - 12
        o.append(f'<path d="M{x1:.0f} {tick}L{x1:.0f} {y}L{x2 - 4:.0f} {y}L{x2 - 4:.0f} {tick}" fill="none" '
                 f'stroke="{MUTED}" stroke-width="2"/>'
                 f'<text x="{(x1 + x2) / 2:.0f}" y="{y - 10 if up else y + 22}" text-anchor="middle" '
                 f'class="f b">{escape(text)}</text>')
    for x, y, text, kind in d["notes"]:
        o.append(f'<text x="{x:.0f}" y="{y}" class="f {kind}">{escape(text)}</text>')
    o.append("</svg>")
    return "\n".join(o) + "\n"


def drawio(d):
    def cell(cid, value, style, x, y, bw, bh):
        return (f'<mxCell id="{cid}" value="{escape(value, {chr(34): "&quot;"})}" style="{style}" vertex="1" parent="1">'
                f'<mxGeometry x="{x:.0f}" y="{y:.0f}" width="{bw:.0f}" height="{bh:.0f}" as="geometry"/></mxCell>')

    cells = ['<mxCell id="0"/>', '<mxCell id="1" parent="0"/>']
    for bid, x, y, bw, bh, title, sub, color in d["boxes"]:
        cells.append(cell(bid, f'<b>{title}</b><br><font color="{MUTED}" style="font-size:11px">{sub}</font>',
                          f"rounded=1;whiteSpace=wrap;html=1;fillColor={PANEL};strokeColor={color};strokeWidth=2;"
                          f"fontColor={TEXT};fontFamily=Courier New;fontSize=15;align=left;spacingLeft=14;arcSize=12;",
                          x, y, bw, bh))
    for bid, x, y, bw, bh, fill, label in d["blocks"]:
        cells.append(cell(bid, f"<b>{label}</b>",
                          f"rounded=1;whiteSpace=wrap;html=1;fillColor={fill};strokeColor=none;"
                          f"fontColor={_ink(fill)};fontFamily=Courier New;fontSize=14;arcSize=8;",
                          x, y, bw - 4, bh))
    text_style = (f"text;html=1;strokeColor=none;fillColor=none;fontFamily=Courier New;"
                  f"verticalAlign=middle;whiteSpace=wrap;")
    for i, (x1, x2, y, up, text) in enumerate(d["spans"]):
        cells.append(cell(f"s{i}", f"<b>{text}</b>", text_style + f"fontColor={TEXT};fontSize=14;align=center;",
                          x1, y - 30 if up else y + 4, x2 - x1, 26))
        cells.append(f'<mxCell id="sl{i}" style="endArrow=none;html=1;strokeColor={MUTED};strokeWidth=2;" edge="1" parent="1">'
                     f'<mxGeometry relative="1" as="geometry"><mxPoint x="{x1:.0f}" y="{y}" as="sourcePoint"/>'
                     f'<mxPoint x="{x2 - 4:.0f}" y="{y}" as="targetPoint"/></mxGeometry></mxCell>')
    for i, (x, y, text, kind) in enumerate(d["notes"]):
        cells.append(cell(f"n{i}", text, text_style + f"fontColor={MUTED};fontSize=12;align=left;",
                          x, y - 16, d["w"] - x - 40, 22))
    for i, (a, b, label) in enumerate(d["edges"]):
        cells.append(f'<mxCell id="e{i}" value="{escape(label)}" style="edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;'
                     f"strokeColor={MUTED};strokeWidth=2;fontColor={MUTED};fontFamily=Courier New;fontSize=11;"
                     f'labelBackgroundColor={BG};endArrow=block;" edge="1" parent="1" source="{a}" target="{b}">'
                     '<mxGeometry relative="1" as="geometry"/></mxCell>')
    return (f'<mxfile host="app.diagrams.net"><diagram name="{d["name"]}" id="{d["name"]}">'
            f'<mxGraphModel dx="1200" dy="700" grid="1" gridSize="10" page="1" pageWidth="{d["w"]}" '
            f'pageHeight="{d["h"]}" background="{BG}"><root>' + "".join(cells) +
            "</root></mxGraphModel></diagram></mxfile>\n")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for d in DIAGRAMS:
        (OUT / f'{d["name"]}.svg').write_text(svg(d), encoding="utf-8")
        (OUT / f'{d["name"]}.drawio').write_text(drawio(d), encoding="utf-8")
        print("written:", d["name"])
