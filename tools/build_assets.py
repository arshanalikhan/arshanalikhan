"""Draw the images for the profile README.

    python tools/build_assets.py

Needs fontTools and Pillow. Text is drawn as outlines of Bahnschrift, the DIN lettering font that ships
with Windows, so it looks the same on every device. Edit the data below and run it again.
"""
import base64
from functools import lru_cache
from pathlib import Path
from xml.dom import minidom
from xml.sax.saxutils import escape

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = Path(__file__).resolve().parent.parent
ASSETS, SHOTS = ROOT / "assets", ROOT / "tools" / "shots"
FONT = Path(r"C:\Windows\Fonts\bahnschrift.ttf")

# A blueprint: white line on Prussian blue, marked up in yellow pencil
SHEET, DEEP = "#12396B", "#0D2C55"
LINE, SOFT, FAINT, MARK = "#F1F6FF", "#BBD2F0", "#6E95C8", "#FFD24A"

NAME = "Arshan Ali Khan"
STATEMENT = ["Civil engineering first,", "then code, then AI.", "I build from the ground up."]

# Bottom to top, with a shorter line for phones. The first one is the foundation.
STOREYS = [
    ("2019", "Civil engineering, AMU", "Civil engineering"),
    ("2024", "IIT Madras and AKTU", "IIT Madras and AKTU"),
    ("2025", "Arshan OS, from bare metal", "Arshan OS, bare metal"),
    ("2026", "SafeStruct AI, patent filed", "SafeStruct AI patent"),
    ("Now", "AI/ML intern, IIT Roorkee", "Intern at IIT Roorkee"),
]
ROOF = ("Next", "ready for another floor", "ready for another floor")

DEGREES = [("BS, 2024 to 2028", "Data Science, IIT Madras"), ("B.Tech, 2024 to 2027", "Computer Science, AKTU")]
COUNTS = [("Patent filed", "1", 106), ("Publications", "24", 122), ("Google Cloud badges", "149", 162)]  # label, value, width

# (what was measured, what changed, before %, after %, before label, after label)
RESULTS = [
    ("Fields read correctly, 61-page scanned bill", "Prompt redesigned, model run fully locally", 65.4, 99.1, "65.4%", "99.1%"),
    ("Fields read correctly, unseen pages of the hardest bill", "Qwen3-VL-4B fine-tuned with LoRA", 36.4, 71.2, "36.4%", "71.2%"),
    ("Products scored within 0.05 of the hand-checked value", "Ten causes of extraction error fixed", 56, 92, "56%", "92%"),
    ("Faces found in low-resolution thermal video", "Input upscaled 3x, no retraining", 0, 100, "0 of 138", "138 of 138"),
]

# (file, title, sentence, built with, what a click does)
CARDS = [
    ("safestruct-ai", "SafeStruct AI", "Measures cracks from a photo, then checks them against the building code. Offline.", "YOLOv8, Sentence-BERT, FAISS", "See how it works"),
    ("arshan-os", "Arshan OS", "A 32-bit graphical OS written from bare metal: no Linux, no GRUB, no C library.", "C, x86 Assembly", "Read the source"),
    ("glassdock", "GlassDock", "A glass taskbar for Windows 11 with live network speed, in as little as 9 MB of memory.", "Rust, Python", "Get it"),
    ("pixboard", "Pixboard", "A design editor that runs entirely in your browser. No account, no server.", "JavaScript", "Open it"),
    ("learning-tracker", "AI Learning Tracker Pro", "Lists the concepts from your Gemini chats, using a model that runs on your device.", "PyTorch, ONNX Runtime", "Add to Chrome"),
    ("net-meter", "Net Meter", "An ad-free speed and data meter for Android that needs no internet permission.", "Java, Android SDK", "Get the app"),
]


# ---------------------------------------------------------------- lettering

@lru_cache(maxsize=None)
def face(weight):
    font = instancer.instantiateVariableFont(TTFont(FONT), {"wght": weight, "wdth": 100})
    pairs, classes = {}, []
    gpos = font["GPOS"].table
    wanted = {i for f in gpos.FeatureList.FeatureRecord if f.FeatureTag == "kern" for i in f.Feature.LookupListIndex}
    for i in sorted(wanted):
        for sub in gpos.LookupList.Lookup[i].SubTable:
            sub = getattr(sub, "ExtSubTable", sub)
            if sub.LookupType != 2:
                continue
            if sub.Format == 1:
                for left, group in zip(sub.Coverage.glyphs, sub.PairSet):
                    for rec in group.PairValueRecord:
                        pairs.setdefault((left, rec.SecondGlyph), getattr(rec.Value1, "XAdvance", 0) or 0)
            else:
                classes.append((set(sub.Coverage.glyphs), sub.ClassDef1.classDefs, sub.ClassDef2.classDefs, sub.Class1Record))
    return font.getGlyphSet(), font.getBestCmap(), font["hmtx"], font["head"].unitsPerEm, pairs, classes


def kern(weight, left, right):
    *_, pairs, classes = face(weight)
    if (left, right) in pairs:
        return pairs[left, right]
    for cover, c1, c2, records in classes:
        if left in cover:
            value = records[c1.get(left, 0)].Class2Record[c2.get(right, 0)].Value1
            if value is not None and getattr(value, "XAdvance", 0):
                return value.XAdvance
    return 0


def advances(s, size, weight):
    glyphs, cmap, metrics, upem, *_ = face(weight)
    x, last, out = 0, None, []
    for ch in s:
        g = cmap[ord(ch)]
        x += kern(weight, last, g) if last else 0
        out.append((g, x))
        x += metrics[g][0]
        last = g
    return out, x * size / upem


def width(s, size, weight=400):
    return advances(s, size, weight)[1]


def text(x, y, s, size, color=LINE, weight=400, anchor="start", cls="", fit=None):
    placed, w = advances(s, size, weight)
    assert fit is None or w <= fit, f"{s!r} is {w:.0f} wide, only {fit:.0f} available"
    glyphs, _, _, upem, *_ = face(weight)
    x -= {"start": 0, "middle": w / 2, "end": w}[anchor]
    k, pen = size / upem, SVGPathPen(glyphs, ntos=lambda v: f"{v:.1f}".removesuffix(".0"))
    for g, gx in placed:
        glyphs[g].draw(TransformPen(pen, (k, 0, 0, -k, x + gx * k, y)))
    return f'<path{f" class={chr(34)}{cls}{chr(34)}" if cls else ""} fill="{color}" d="{pen.getCommands()}"/>'


def wrap(s, limit, size, weight=400):
    lines = [""]
    for word in s.split():
        trial = f"{lines[-1]} {word}".strip()
        if width(trial, size, weight) <= limit:
            lines[-1] = trial
        else:
            lines.append(word)
    return lines


def balance(s, limit, size, weight=400):
    """Wrap without leaving one short word on the last line."""
    lines = wrap(s, limit, size, weight)
    while len(tighter := wrap(s, limit - 4, size, weight)) == len(lines):
        limit, lines = limit - 4, tighter
    return lines


# ---------------------------------------------------------------- drawing

def n(v):
    return f"{v:.1f}".removesuffix(".0")


def path(d, stroke=LINE, w=1.4, fill="none", extra="", cls=""):
    c = f' class="{cls}"' if cls else ""
    return (f'<path{c} d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{w}" stroke-linecap="round" '
            f'stroke-linejoin="round" {extra}/>')


def rect(x, y, w, h):
    return f"M{n(x)} {n(y)}h{n(w)}v{n(h)}h{n(-w)}z"


def sheet(w, h, body, title, css="", grid=None):
    """A blue sheet with a pale 20 px grid, down to the height given by `grid`."""
    grid = h if grid is None else grid
    out = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">'
           f"<title>{escape(title)}</title>" + (f"<style>{css}</style>" if css else "")
           + f'<defs><clipPath id="s"><rect width="{w}" height="{h}" rx="8"/></clipPath>'
           f'<pattern id="g" width="20" height="20" patternUnits="userSpaceOnUse"><path d="M20 0H0V20" fill="none" '
           f'stroke="{LINE}" stroke-opacity=".07"/></pattern></defs>'
           f'<g clip-path="url(#s)"><rect width="{w}" height="{h}" fill="{SHEET}"/><rect width="{w}" height="{grid}" fill="url(#g)"/>'
           f"{body}</g></svg>\n")
    minidom.parseString(out)
    return out


def furniture(i, x, y, w, h, side):
    """The line drawing inside one bay, shrunk to suit a narrow one: (x, y) is its top left corner."""
    cx, cy, floor = x + w / 2, y + h / 2, y + h
    k = min(1, w / 52)
    if k < 1:
        ky, oy = (1, 0) if (i, side) == (3, 0) else (k, floor if i == 1 else cy)
        inner = furniture(i, cx - 26, y, 52, h, side)
        return f'<g transform="translate({n(cx)} {n(oy)}) scale({k:.2f} {ky:.2f}) translate({n(-cx)} {n(-oy)})">{inner}</g>'
    if i == 1:  # two degrees, two front doors
        return path(rect(cx - 10, floor - 34, 20, 34)) + path(f"M{n(cx + 5)} {n(floor - 16)}v3", w=2)
    if i == 2 and side == 0:  # a window of the OS, with its pointer
        a, b = cx - 21, cy - 15
        return (path(rect(a, b, 42, 30)) + path(rect(a, b, 42, 8), fill=LINE)
                + path(f"M{n(a + 25)} {n(b + 14)}l0 11 3-2.6 2.2 4 1.8-1-2.1-3.9 3.7-.4z", w=1, fill=LINE))
    if i == 2:  # bare metal: a chip
        pins = "".join(f"M{n(cx + d)} {n(cy - 11)}v-6M{n(cx + d)} {n(cy + 11)}v6M{n(cx - 11)} {n(cy + d)}h-6M{n(cx + 11)} {n(cy + d)}h6"
                       for d in (-6, 0, 6))
        return path(rect(cx - 11, cy - 11, 22, 22)) + path(pins) + path(rect(cx - 5, cy - 5, 10, 10), w=1)
    if i == 3 and side == 0:  # a crack, ringed by the inspector
        return (path(f"M{n(cx - 9)} {n(y)}l5 9-3 7 9 9-3 8 8 9-2 {n(h - 42)}", w=1.6)
                + path(f"M{n(cx + 15)} {n(cy - 9)}c-7-9-27-8-31 3-4 11 6 21 18 20 12-1 20-12 14-21-2-3-5-5-9-6", MARK, 1.8))
    if i == 3:  # the clause it is checked against
        a, b = cx - 14, cy - 18
        return (path(rect(a, b, 28, 36)) + path("".join(f"M{n(a + 6)} {n(b + d)}h{e}" for d, e in ((8, 16), (14, 12), (20, 16))), w=1.2)
                + path(f"M{n(a + 14)} {n(b + 29)}l3.5 3.5 7-8", MARK, 2))
    if i == 4 and side == 0:  # a scanned bill being read line by line
        a, b = cx - 15, cy - 19
        rows = "".join(f"M{n(a + 5)} {n(b + d)}h11M{n(a + 20)} {n(b + d)}h5" for d in (8, 14, 26, 32))
        return path(rect(a, b, 30, 38)) + path(rows, w=1.2) + path(f"M{n(a - 6)} {n(b + 20)}h42", MARK, 2)
    dots = [(-17, -10), (-17, 10), (0, -15), (0, 0), (0, 15), (17, 0)]  # a small network
    links = "".join(f"M{n(cx + a[0])} {n(cy + a[1])}L{n(cx + b[0])} {n(cy + b[1])}"
                    for p, q in ((dots[:2], dots[2:5]), (dots[2:5], dots[5:])) for a in p for b in q)
    return path(links, FAINT, 1.1) + "".join(
        f'<circle cx="{n(cx + a)}" cy="{n(cy + b)}" r="3.2" fill="{SHEET}" stroke="{LINE}" stroke-width="1.4"/>' for a, b in dots)


def building(x, ground, w, storey, label_x, right, phone=False):
    """A section through a frame building that doubles as a timeline, foundation first."""
    col, beam, bay = 9, 9, (w - 27) / 2
    concrete = f'fill="{LINE}" fill-opacity=".16"'
    parts = []

    def label(y, head, long, short, color=LINE):
        line = short if phone else long
        flag = f"M{n(label_x - 13)} {n(y - 7)}h8l-4 7z"
        return (path(f"M{n(label_x - 17)} {n(y)}H{n(right)}", FAINT, 1) + path(flag, color, 1.2)
                + text(label_x, y - 25, head, 17, color, 600) + text(label_x, y - 8, line, 14.5, SOFT, fit=right - label_x + 1))

    # Ground, earth and footings
    earth = "".join(f"M{n(a)} {n(ground + 9)}l9-9M{n(a + 5)} {n(ground + 9)}l9-9M{n(a + 10)} {n(ground + 9)}l9-9"
                    for a in [x - 30 + k * 30 for k in range(int((w + 54) // 30))])
    footings = "".join(f"M{n(c - 4.5)} {n(ground)}v22l-9 10h-5v14h37v-14h-5l-9-10v-22" for c in (x + 4.5, x + w / 2, x + w - 4.5))
    depth = ground + 46
    parts.append(path(f"M{n(x - 32)} {n(ground)}H{n(x + w + 24)}", w=1.8, cls="d", extra='pathLength="1"')
                 + path(earth, FAINT, 1, cls="f")
                 + f'<path class="f" d="{footings}" {concrete}/>' + path(footings, cls="d", extra='pathLength="1"')
                 + f'<g class="f">{label(depth, *STOREYS[0])}</g>')

    for i in range(1, len(STOREYS)):
        top, floor = ground - i * storey, ground - (i - 1) * storey
        frame = rect(x, top, w, storey)
        bays = [(x + col, top + beam), (x + 2 * col + bay, top + beam)]
        holes = "".join(rect(a, b, bay, storey - beam) for a, b in bays)
        parts.append(f'<path class="f" d="{frame}{holes}" fill-rule="evenodd" {concrete}/>'
                     + path(frame + holes, cls="d", extra='pathLength="1"')
                     + '<g class="f">' + "".join(furniture(i, a, b, bay, storey - beam, k) for k, (a, b) in enumerate(bays))
                     + label(floor, *STOREYS[i]) + "</g>")

    # Bars left standing on the roof, the way a house is left when another floor is planned
    roof = ground - (len(STOREYS) - 1) * storey
    bars = "".join(f"M{n(c + d)} {n(roof)}v{-l}" for c in (x + 4.5, x + w / 2, x + w - 4.5) for d, l in ((-3, 17), (0, 20), (3, 16)))
    parts.append(path(bars, MARK, 1.5, cls="d", extra='pathLength="1"') + f'<g class="f">{label(roof, *ROOF, MARK)}</g>')
    return "".join(f'<g class="b" style="--t:{.15 + .42 * i:.2f}s">{p}</g>' for i, p in enumerate(parts))


# The building goes up once, from the foundation. Everything is visible if animation is off.
RISE = ("@media (prefers-reduced-motion:no-preference){"
        ".d{stroke-dasharray:1;animation:d .8s cubic-bezier(.4,0,.2,1) both;animation-delay:var(--t)}"
        ".f{animation:f .5s ease-out both;animation-delay:calc(var(--t) + .45s)}}"
        "@keyframes d{from{stroke-dashoffset:1}to{stroke-dashoffset:0}}@keyframes f{from{opacity:0}to{opacity:1}}")


def cell(x, y, w, h, head, value, size):
    return (path(rect(x, y, w, h), FAINT, 1) + text(x + 11, y + 18, head, 13, SOFT, fit=w - 16)
            + text(x + 11, y + h - 11, value, size, LINE, 600, fit=w - 16))


def header(phone=False):
    if phone:
        w, h = 340, 588
        body = (text(20, 56, NAME, 39, LINE, 600, fit=304)
                + "".join(text(20, 92 + 25 * i, s, 20, SOFT) for i, s in enumerate(STATEMENT))
                + building(38, 434, 100, 59, 176, 330, phone=True)
                + "".join(cell(20 + 100 * i, 514, 100, 52, a.replace("Google Cloud", "Cloud"), b, 21) for i, (a, b, _) in enumerate(COUNTS)))
    else:
        w, h = 846, 404
        body = (text(35, 92, NAME, 54, LINE, 600, fit=400)
                + "".join(text(37, 139 + 29 * i, s, 23, SOFT) for i, s in enumerate(STATEMENT))
                + "".join(cell(37 + 195 * i, 262, 195, 52, a, b, 15.5) for i, (a, b) in enumerate(DEGREES))
                + "".join(cell(37 + sum(c[2] for c in COUNTS[:i]), 314, cw, 54, a, b, 22) for i, (a, b, cw) in enumerate(COUNTS))
                + building(466, 322, 140, 62, 639, 831))
    return sheet(w, h, body, f"{NAME}. {' '.join(STATEMENT)}", RISE)


def results(phone=False):
    """Before and after on one 0 to 100 scale."""
    if phone:
        w, x0, x1, top, row = 340, 26, 262, 66, 122
    else:
        w, x0, x1, top, row = 846, 450, 744, 62, 76
    h = top + row * len(RESULTS) + (26 if phone else 34)
    at = lambda v: x0 + (x1 - x0) * v / 100
    base = top + row * len(RESULTS) - (14 if phone else 6)
    spans = [(top + row * i + 66, top + row * i + 102) for i in range(len(RESULTS))] if phone else [(top - 8, base)]
    grid = "".join(f"M{n(at(v))} {n(a)}V{n(b)}" for v in (0, 25, 50, 75, 100) for a, b in spans)
    body = path(grid, FAINT, 1, extra='stroke-opacity=".45"')
    body += "".join(text(at(v), base + 20, f"{v}%" if v in (0, 100) else str(v), 13.5, SOFT, anchor="middle") for v in (0, 25, 50, 75, 100))
    if not phone:
        body += text(32, 34, "What was measured, and what I changed", 15, SOFT)
    kx = 26 if phone else x0
    body += (f'<circle cx="{kx + 6}" cy="29" r="5" fill="{SHEET}" stroke="{SOFT}" stroke-width="2"/>' + text(kx + 18, 34, "Before", 15, SOFT)
             + f'<circle cx="{kx + 92}" cy="29" r="6" fill="{MARK}"/>' + text(kx + 104, 34, "After", 15, SOFT))
    for i, (what, how, a, b, la, lb) in enumerate(RESULTS):
        y0 = top + row * i
        if phone:
            heads = balance(what, 296, 16.5, 600)
            body += "".join(text(26, y0 + 12 + 19 * k, s, 16.5, LINE, 600) for k, s in enumerate(heads))
            body += text(26, y0 + 12 + 19 * len(heads), how, 14.5, SOFT, fit=300)
            y = y0 + 84
        else:
            heads = balance(what, 350, 17, 600)
            block = 20 * len(heads) + 18
            t = y0 + (row - block) / 2 + 10
            body += "".join(text(32, t + 20 * k, s, 17, LINE, 600) for k, s in enumerate(heads))
            body += text(32, t + 20 * len(heads) - 1, how, 14.5, SOFT, fit=350)
            y = y0 + row / 2 - 2
        body += (path(f"M{n(at(a))} {n(y)}H{n(at(b))}", MARK, 3, extra='stroke-opacity=".55"')
                 + f'<circle cx="{n(at(a))}" cy="{n(y)}" r="6" fill="{SHEET}" stroke="{SOFT}" stroke-width="2"/>'
                 + f'<circle cx="{n(at(b))}" cy="{n(y)}" r="9" fill="{SHEET}"/><circle cx="{n(at(b))}" cy="{n(y)}" r="7" fill="{MARK}"/>')
        if phone and a < 20:
            body += text(at(a) - 6, y + 23, la, 15, SOFT)
        else:
            body += text(at(a) - 12, y + 5, la, 15, SOFT, anchor="end")
        if phone and b > 95 and len(lb) > 6:
            body += text(at(b) + 9, y + 23, lb, 15, LINE, 600, anchor="end")
        else:
            body += f'<path d="{rect(at(b) + 11, y - 9, width(lb, 16.5, 600) + 6, 18)}" fill="{SHEET}"/>'
            body += text(at(b) + 14, y + 5.5, lb, 16.5, LINE, 600, fit=w - at(b) - 16)
    return sheet(w, h, body, "Measured results, before and after: "
                 + "; ".join(f"{what}, {la} to {lb}" for what, _, _, _, la, lb in RESULTS))


def crack_drawing(w, h):
    """SafeStruct AI has no public screenshot, so its card shows the check it makes."""
    beam = rect(-4, 50, w + 8, 96)
    crack = "M150 146l-8-15 10-14-12-16 9-13-8-13 6-25"
    grit = ((30, 78), (66, 112), (98, 70), (84, 132), (206, 74), (232, 118), (262, 86), (290, 130), (318, 72), (344, 108), (372, 84), (396, 124), (20, 126))
    speckle = "".join(f"M{a} {b}h1.5" for a, b in grit)
    steel = "".join(f"M-4 {y}H{w + 4}" for y in (61, 135))
    return (f'<path d="{beam}" fill="{LINE}" fill-opacity=".13"/>' + path(beam, w=1.6) + path(speckle, FAINT, 2)
            + path(steel, FAINT, 1.2, extra='stroke-dasharray="9 5"') + path(crack, w=2.4)
            + path("M172 70c-14-23-66-18-73 13-7 30 19 50 46 45 31-5 47-32 27-56-5-6-11-9-19-10", MARK, 2.4)
            + path("M182 108l34 58h14", MARK, 1.6)
            + text(238, 172, "How wide, in mm?", 16.5, MARK, 600, fit=w - 250)
            + text(238, 194, "Does IS 456 allow it?", 16.5, MARK, 600, fit=w - 250))


def card(slug, title, line, built, action):
    w, h, pic = 415, 372, 233
    if slug == "safestruct-ai":
        art = f'<g>{crack_drawing(w, pic)}</g>'
    else:
        jpg = base64.b64encode((SHOTS / f"{slug}.jpg").read_bytes()).decode()
        art = f'<image width="{w}" height="{pic}" preserveAspectRatio="xMidYMin slice" href="data:image/jpeg;base64,{jpg}"/>'
    lines = wrap(line, w - 40, 16.5)
    assert len(lines) <= 2, (title, lines)
    body = (art + f'<path d="M0 {pic}H{w}" stroke="{FAINT}"/>'
            + text(20, pic + 35, title, 22, LINE, 600)
            + "".join(text(20, pic + 62 + 22 * i, s, 16.5, SOFT) for i, s in enumerate(lines))
            + text(20, h - 17, built, 14.5, SOFT, fit=w - 60 - width(action, 15, 600))
            + text(w - 20, h - 17, action, 15, MARK, 600, anchor="end")
            + f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="7.5" fill="none" stroke="{FAINT}" stroke-opacity=".7"/>')
    return sheet(w, h, body, f"{title}. {line} Built with {built}.", grid=pic if slug == "safestruct-ai" else 0)


def button(label):
    w = round(width(label, 16, 600) + 34)
    return sheet(w, 38, text(w / 2, 24.6, label, 16, LINE, 600, anchor="middle")
                 + f'<rect x=".5" y=".5" width="{w - 1}" height="37" rx="7.5" fill="none" stroke="{FAINT}"/>', label, grid=0)


def main():
    out = {"header.svg": header(), "header-phone.svg": header(phone=True), "results.svg": results(), "results-phone.svg": results(phone=True)}
    out |= {f"card-{c[0]}.svg": card(*c) for c in CARDS}
    out |= {f"button-{b.lower()}.svg": button(b) for b in ("LinkedIn", "Email", "Portfolio")}
    ASSETS.mkdir(exist_ok=True)
    for name, content in out.items():
        (ASSETS / name).write_text(content, encoding="utf-8", newline="\n")
        print(f"{name:32}{len(content) / 1024:7.0f} KB")


if __name__ == "__main__":
    main()
