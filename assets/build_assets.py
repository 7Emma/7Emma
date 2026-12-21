#!/usr/bin/env python3
"""Génère les visuels SVG du profil GitHub, dans l'identité du portfolio.

    pip install fonttools brotli      # une seule fois (polices embarquées dans les SVG)
    python3 assets/build_assets.py

Identité reprise de emmanuelagbotoedo.com :
  fond #090909 · accent citron #d4ff24 · DM Sans / Syne · labels en monospace · cartes arrondies.

Sources (assets/src) : polices DM Sans & Syne, photo, couvertures des projets.
Tous les textes FR/EN sont en bas de ce fichier.
"""
import base64
import html as htmllib
import io
import os
import re
import shutil
from xml.sax.saxutils import escape

try:
    from fontTools import subset
    from fontTools.ttLib import TTFont
    from fontTools.varLib import instancer

    HAVE_FT = True
except Exception:  # fontTools absent : on retombe sur des polices système
    HAVE_FT = False

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "src")

# ───────────────────────── Palette (portfolio) ─────────────────────────
BG = "#090909"
SURF = "#0f0f0f"
SURF2 = "#0c0c0c"
LIME = "#d4ff24"
MUTED = "#94a3b8"
DIM = "#6b7280"
WHITE = "#ffffff"

SANS = "'DM Sans','Segoe UI',system-ui,-apple-system,'Helvetica Neue',Arial,sans-serif"
DISPLAY = "'Syne','DM Sans','Segoe UI',system-ui,sans-serif"
MONO = "'DM Mono',ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"

W = 850  # largeur de la colonne du README sur GitHub
SITE = "https://emmanuelagbotoedo.com"


# ───────────────────────── Polices : mesure + embarquement ─────────────────────────
class Fonts:
    FILES = {"DM Sans": "dmsans-latin.woff2", "Syne": "syne-latin.woff2"}

    def __init__(self):
        self._inst = {}
        self._raw = {}

    def _bytes(self, fam, wght):
        if (fam, wght) not in self._raw:
            buf = io.BytesIO()
            self._load(fam, wght).save(buf)
            self._raw[(fam, wght)] = buf.getvalue()
        return self._raw[(fam, wght)]

    def _load(self, fam, wght):
        key = (fam, wght)
        if key not in self._inst:
            f = TTFont(os.path.join(SRC, "fonts", self.FILES[fam]))
            if "fvar" in f:
                limits = {}
                for ax in f["fvar"].axes:
                    if ax.axisTag == "wght":
                        limits["wght"] = max(ax.minValue, min(ax.maxValue, wght))
                    else:
                        limits[ax.axisTag] = ax.defaultValue
                f = instancer.instantiateVariableFont(f, limits, inplace=False)
            self._inst[key] = f
        return self._inst[key]

    def width(self, fam, wght, size, text):
        if not HAVE_FT or fam not in self.FILES:
            return len(text) * size * 0.56
        f = self._load(fam, wght)
        cmap, hm, upem = f.getBestCmap(), f["hmtx"], f["head"].unitsPerEm
        total = 0
        for ch in text:
            g = cmap.get(ord(ch))
            total += hm[g][0] if g else upem * 0.55
        return total * size / upem

    def embed(self, usage):
        """@font-face en base64, limité aux caractères réellement utilisés."""
        if not HAVE_FT:
            return ""
        css = []
        for (fam, wght), chars in sorted(usage.items()):
            font = TTFont(io.BytesIO(self._bytes(fam, wght)))
            opts = subset.Options()
            opts.flavor = "woff2"
            opts.layout_features = ["kern", "liga", "calt", "ccmp", "locl"]
            opts.name_IDs = [1, 2]
            opts.hinting = False
            opts.notdef_outline = True
            sub = subset.Subsetter(opts)
            sub.populate(text="".join(sorted(chars)) + " ")
            sub.subset(font)
            font.flavor = "woff2"
            out = io.BytesIO()
            font.save(out)
            b64 = base64.b64encode(out.getvalue()).decode()
            css.append(
                f"@font-face{{font-family:'{fam}';font-weight:{wght};font-style:normal;"
                f"src:url(data:font/woff2;base64,{b64}) format('woff2');}}"
            )
        return "".join(css)


FONTS = Fonts()


def tw(text, size, weight=400, fam="DM Sans"):
    return FONTS.width(fam, weight, size, text)


def mono_w(text, size, ls=0.0):
    return len(text) * (size * 0.6 + ls)


def collect_usage(svg_text):
    use = {}
    for m in re.finditer(r"<text\b([^>]*)>(.*?)</text>", svg_text, re.S):
        attrs = m.group(1)
        fam = re.search(r"font-family=\"'?([^',\"]+)", attrs)
        if not fam or fam.group(1).strip() not in Fonts.FILES:
            continue
        wt = re.search(r'font-weight="(\d+)"', attrs)
        key = (fam.group(1).strip(), int(wt.group(1)) if wt else 400)
        use.setdefault(key, set()).update(htmllib.unescape(re.sub(r"<[^>]+>", "", m.group(2))))
    return use


# ───────────────────────── Primitives SVG ─────────────────────────
def q(s):
    return escape(s, {'"': "&quot;"})


def svg(w, h, defs, body, title):
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{q(title)}">\n'
        f"<title>{escape(title)}</title>\n<defs>{defs}</defs>\n{body}\n</svg>\n"
    )


def write(rel, content):
    css = FONTS.embed(collect_usage(content))
    if css:
        content = content.replace("<defs>", f"<defs><style>{css}</style>", 1)
    path = os.path.join(HERE, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


def data_uri(rel, mime):
    with open(os.path.join(SRC, rel), "rb") as f:
        return f"data:{mime};base64,{base64.b64encode(f.read()).decode()}"


def T(x, y, s, size=14, weight=400, fill=WHITE, fam=SANS, anchor=None, ls=None, italic=False, opacity=None):
    a = [f'x="{x:.1f}"', f'y="{y:.1f}"', f'font-family="{fam}"', f'font-size="{size}"', f'font-weight="{weight}"', f'fill="{fill}"']
    if anchor:
        a.append(f'text-anchor="{anchor}"')
    if ls:
        a.append(f'letter-spacing="{ls}"')
    if italic:
        a.append('font-style="italic"')
    if opacity is not None:
        a.append(f'fill-opacity="{opacity}"')
    return f'<text {" ".join(a)}>{escape(s)}</text>'


def arrow(x, y, s=9, color=LIME, sw=1.8):
    return (
        f'<path d="M{x},{y + s} L{x + s},{y} M{x + 1},{y} L{x + s},{y} L{x + s},{y + s - 1}" fill="none" '
        f'stroke="{color}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round"/>'
    )


def logo_mark(x, y, s=34, bg=LIME, fg=BG):
    """Le « E » du logo du portfolio : carré arrondi citron + glyphe sombre."""
    ew, eh = s * 0.46, s * 0.28
    ex, ey = x + (s - ew) / 2, y + (s - eh) / 2
    return (
        f'<rect x="{x}" y="{y}" width="{s}" height="{s}" rx="{s * 0.30:.1f}" fill="{bg}"/>'
        f'<rect x="{ex:.1f}" y="{ey:.1f}" width="{ew:.1f}" height="{eh:.1f}" fill="{fg}"/>'
        f'<rect x="{ex + ew * 0.25:.1f}" y="{ey + eh * 0.38:.1f}" width="{ew * 0.62:.1f}" height="{eh * 0.22:.1f}" fill="{bg}"/>'
    )


def pulse_dot(cx, cy, r=3.2, color=LIME):
    return (
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{color}"/>'
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{color}" fill-opacity=".5">'
        f'<animate attributeName="r" values="{r};{r * 2.6:.1f};{r}" dur="2.6s" repeatCount="indefinite"/>'
        f'<animate attributeName="fill-opacity" values=".5;0;.5" dur="2.6s" repeatCount="indefinite"/></circle>'
    )


def wrap(text, size, weight, maxw):
    lines, cur = [], ""
    for word in text.split():
        trial = (cur + " " + word).strip()
        if tw(trial, size, weight) <= maxw or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    lines.append(cur)
    return lines


def wrap_balanced(text, size, weight, maxw):
    """Même nombre de lignes, mais réparties au plus équilibré (pas de mot orphelin)."""
    n = len(wrap(text, size, weight, maxw))
    if n == 1:
        return [text]
    lo, hi = maxw * 0.45, maxw
    for _ in range(16):
        mid = (lo + hi) / 2
        if len(wrap(text, size, weight, mid)) <= n:
            hi = mid
        else:
            lo = mid
    return wrap(text, size, weight, hi)


BORDER = f'stroke="{WHITE}" stroke-opacity=".09"'


# ───────────────────────────── Bannière ─────────────────────────────
def hero(t):
    H = 392
    px, py, pw, ph = 548, 46, 250, 300  # carte photo
    scale = pw / 400
    img_h = 478 * scale
    img_y = py + ph - img_h
    shape_x, shape_h, r = px + pw * 0.38, ph * 0.40, 40
    shape = (
        f"M{shape_x:.1f},{py} H{px + pw} V{py + shape_h:.1f} H{shape_x + r:.1f} "
        f"A{r},{r} 0 0 1 {shape_x:.1f},{py + shape_h - r:.1f} Z"
    )

    defs = f"""
<clipPath id="panel"><rect width="{W}" height="{H}" rx="26"/></clipPath>
<clipPath id="card"><rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="30"/></clipPath>
<clipPath id="shape"><path d="{shape}"/></clipPath>
<radialGradient id="g1" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="{LIME}" stop-opacity=".16"/><stop offset="1" stop-color="{LIME}" stop-opacity="0"/></radialGradient>
<radialGradient id="g2" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="{LIME}" stop-opacity=".07"/><stop offset="1" stop-color="{LIME}" stop-opacity="0"/></radialGradient>"""

    # titre : taille automatique pour tenir dans la colonne de gauche
    size = 36
    while size > 26 and max(tw(l, size, 700) for l in t["headline"]) > 452:
        size -= 1
    lh = size * 1.18
    y0 = 172
    head = ""
    for i, line in enumerate(t["headline"]):
        fill = LIME if i == t["hl_line"] else WHITE
        head += T(40, y0 + i * lh, line, size, 700, fill)
    y_sub = y0 + (len(t["headline"]) - 1) * lh + 40

    status_w = mono_w(t["status"], 10, 1.4) + 44
    status = (
        f'<rect x="40" y="96" width="{status_w:.0f}" height="26" rx="13" fill="{LIME}" fill-opacity=".09" stroke="{LIME}" stroke-opacity=".35"/>'
        f"{pulse_dot(55, 109, 3)}" + T(66, 112.6, t["status"], 10, 500, LIME, MONO, ls=1.4)
    )

    stats = ""
    for i, (num, label) in enumerate(t["stats"]):
        x = 40 + i * 150
        stats += T(x, 338, num, 28, 800, WHITE) + T(x, 358, label, 12, 400, MUTED)
        if i:
            stats += f'<rect x="{x - 20}" y="316" width="1" height="42" fill="{WHITE}" fill-opacity=".1"/>'

    def float_pill(x, y, label, text, dot=False):
        wl = mono_w(label, 8.5, 1.4)
        wt = tw(text, 13, 600) + (14 if dot else 0)
        w = max(wl, wt) + 32
        s = f'<rect x="{x:.0f}" y="{y}" width="{w:.0f}" height="46" rx="14" fill="{SURF2}" stroke="{WHITE}" stroke-opacity=".13"/>'
        s += T(x + 16, y + 19, label, 8.5, 400, MUTED, MONO, ls=1.4)
        if dot:
            s += pulse_dot(x + 19, y + 32, 2.6)
        s += T(x + 16 + (14 if dot else 0), y + 37, text, 13, 600, WHITE)
        return s, w

    p1, _ = float_pill(px - 44, py + 20, t["float1"][0], t["float1"][1], dot=True)
    p2w = max(mono_w(t["float2"][0], 8.5, 1.4), tw(t["float2"][1], 13, 600)) + 32
    p2, _ = float_pill(W - 26 - p2w, py + ph - 72, t["float2"][0], t["float2"][1])

    body = f"""
<g clip-path="url(#panel)">
  <rect width="{W}" height="{H}" fill="{BG}"/>
  <ellipse cx="60" cy="{H + 20}" rx="420" ry="260" fill="url(#g1)"/>
  <ellipse cx="{W - 40}" cy="30" rx="300" ry="200" fill="url(#g2)"/>
</g>
<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="25.5" fill="none" {BORDER}/>
{logo_mark(40, 38, 34)}
{T(84, 61, "Emmanuel", 18, 800, WHITE, DISPLAY)}
{status}
{head}
{T(40, y_sub, t["sub"], 16, 400, MUTED, italic=True)}
{stats}
<g clip-path="url(#card)">
  <rect x="{px}" y="{py}" width="{pw}" height="{ph}" fill="{SURF}"/>
  <path d="{shape}" fill="{LIME}"/>
  <image href="{data_uri('photo/gray.png', 'image/png')}" x="{px}" y="{img_y:.1f}" width="{pw}" height="{img_h:.1f}"/>
  <image href="{data_uri('photo/head-lime.png', 'image/png')}" x="{px}" y="{img_y:.1f}" width="{pw}" height="{215 * scale:.1f}" clip-path="url(#shape)"/>
</g>
<rect x="{px + .5}" y="{py + .5}" width="{pw - 1}" height="{ph - 1}" rx="29.5" fill="none" {BORDER}/>
{p1}
{p2}"""
    return svg(W, H, defs, body, t["alt"])


# ───────────────────────── En-têtes de section ─────────────────────────
def header(eyebrow, parts, sub, dark):
    size = 30
    col = WHITE if dark else BG
    subcol = MUTED if dark else "#4b5563"
    ew = mono_w(eyebrow, 10.5, 1.8) + 26
    body = f'<rect x="0" y="4" width="{ew:.0f}" height="24" rx="12" fill="{LIME}"/>' + T(13, 20.4, eyebrow, 10.5, 500, BG, MONO, ls=1.8)
    x, y = 0, 76
    for text, hl in parts:
        w = tw(text, size, 700)
        if hl:
            x += 11  # respiration entre le mot normal et le surlignage
            body += f'<rect x="{x - 7:.1f}" y="{y - size * 0.84:.1f}" width="{w + 14:.1f}" height="{size * 1.1:.1f}" rx="9" fill="{LIME}"/>'
            body += T(x, y, text, size, 700, BG)
        else:
            body += T(x, y, text, size, 700, col)
        x += w
    H = 96
    if sub:
        body += T(0, 108, sub, 14, 400, subcol)
        H = 124
    title = " ".join(p[0] for p in parts).replace("  ", " ")
    return svg(W, H, "", body, f"{eyebrow} — {title.strip()}")


# ───────────────────────────── Services ─────────────────────────────
def service_tile(i, title, desc):
    w, h = 270, 178
    lt = wrap_balanced(title, 16, 700, w - 52)[:2]
    y = 70
    body = f"""
<g clip-path="url(#clip)"><rect width="{w}" height="{h}" fill="{SURF2}"/><ellipse cx="{w - 20}" cy="8" rx="120" ry="70" fill="url(#g)"/></g>
<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="19.5" fill="none" {BORDER}/>
{T(24, 36, f"{i:02d}", 12, 500, LIME, MONO, ls=1)}
{T(54, 36, "SERVICE", 9, 400, DIM, MONO, ls=2)}"""
    for line in lt:
        body += T(24, y, line, 16, 700, WHITE)
        y += 20
    y += 6
    for line in wrap(desc, 12.5, 400, w - 48)[:3]:
        body += T(24, y, line, 12.5, 400, MUTED)
        y += 18
    body += arrow(w - 36, h - 36, 9, LIME)
    defs = (f'<clipPath id="clip"><rect width="{w}" height="{h}" rx="20"/></clipPath>'
            f'<radialGradient id="g" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="{LIME}" stop-opacity=".10"/><stop offset="1" stop-color="{LIME}" stop-opacity="0"/></radialGradient>')
    return svg(w, h, defs, body, f"{title} — {desc}")


# ─────────────────────────────── Stack ───────────────────────────────
def stack(t):
    pad = 28
    x_max = W - pad
    parts = []

    def layout(items, h, measure, draw, y):
        x = pad
        for it in items:
            w = measure(it)
            if x + w > x_max:
                x = pad
                y += h + 8
            parts.append(draw(it, x, y, w, h))
            x += w + 8
        return y + h

    def m_main(it):
        return 14 + 14 + tw(it[0], 13, 600) + 12 + 1 + 11 + mono_w(it[1], 10.5) + 18

    def d_main(it, x, yy, w, h):
        name, role = it
        nw = tw(name, 13, 600)
        s = f'<rect x="{x:.0f}" y="{yy}" width="{w:.0f}" height="{h}" rx="{h / 2}" fill="{SURF}" {BORDER}/>'
        s += f'<circle cx="{x + 17:.0f}" cy="{yy + h / 2}" r="3" fill="{LIME}"/>'
        s += T(x + 29, yy + 22, name, 13, 600, WHITE)
        s += f'<rect x="{x + 29 + nw + 12:.0f}" y="{yy + 11}" width="1" height="14" fill="{WHITE}" fill-opacity=".14"/>'
        s += T(x + 29 + nw + 23, yy + 21.5, role, 10.5, 400, MUTED, MONO)
        return s

    def m_alt(name):
        return tw(name, 12, 500) + 28

    def d_alt(name, x, yy, w, h):
        return (
            f'<rect x="{x:.0f}" y="{yy}" width="{w:.0f}" height="{h}" rx="{h / 2}" fill="none" stroke="{WHITE}" stroke-opacity=".12"/>'
            + T(x + w / 2, yy + 18.5, name, 12, 500, MUTED, anchor="middle")
        )

    y = 30
    parts.append(T(pad, y, t["main_label"], 10, 500, LIME, MONO, ls=2))
    y = layout(t["main"], 36, m_main, d_main, y + 14)
    y += 26
    parts.append(f'<rect x="{pad}" y="{y - 12}" width="{W - 2 * pad}" height="1" fill="{WHITE}" fill-opacity=".08"/>')
    parts.append(T(pad, y + 14, t["alt_label"], 10, 500, DIM, MONO, ls=2))
    y = layout(t["alt"], 28, m_alt, d_alt, y + 28)
    H = y + 28
    body = (
        f'<g clip-path="url(#clip)"><rect width="{W}" height="{H:.0f}" fill="{SURF2}"/><ellipse cx="{W - 60}" cy="0" rx="260" ry="120" fill="url(#g)"/></g>'
        f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1:.0f}" rx="23.5" fill="none" {BORDER}/>' + "".join(parts)
    )
    defs = (f'<clipPath id="clip"><rect width="{W}" height="{H:.0f}" rx="24"/></clipPath>'
            f'<radialGradient id="g" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="{LIME}" stop-opacity=".08"/><stop offset="1" stop-color="{LIME}" stop-opacity="0"/></radialGradient>')
    alt = "; ".join(f"{n} ({r})" for n, r in t["main"]) + "; " + ", ".join(t["alt"])
    return svg(W, int(H), defs, body, alt)


# ───────────────────────── Cartes projet ─────────────────────────
CW, CH, COVER = 420, 336, 176


def card(idx, p, lang, t):
    desc = p[lang]
    lines = wrap(desc, 13.5, 400, CW - 48)
    assert len(lines) <= 3, f'{p["id"]}: description trop longue ({len(lines)} lignes)'

    cover_path = os.path.join(SRC, "covers", f'{p["id"]}.jpg')
    if os.path.exists(cover_path):
        cover = f'<image href="{data_uri(f"covers/{p["id"]}.jpg", "image/jpeg")}" x="0" y="0" width="{CW}" height="{COVER}" preserveAspectRatio="xMidYMid slice"/>'
    else:  # repli : aplat citron/noir avec le nom du projet
        cover = (
            f'<rect width="{CW}" height="{COVER}" fill="url(#fb)"/>'
            + T(CW / 2, COVER / 2 + 8, p.get("domain", p["title"]), 30, 800, BG, DISPLAY, anchor="middle", opacity=".92")
        )

    # pastilles sur la couverture
    tag = f"{idx:02d} · {p['tag']}"
    tag_w = mono_w(tag, 10, 1.2) + 26
    status = t["live"] if p.get("status") == "live" else t["launched"]
    st_w = mono_w(status, 10, 1.2) + 40
    chips = (
        f'<rect x="20" y="18" width="{tag_w:.0f}" height="26" rx="13" fill="{BG}" fill-opacity=".78" stroke="{WHITE}" stroke-opacity=".14"/>'
        + T(33, 35.2, tag, 10, 500, LIME, MONO, ls=1.2)
        + f'<rect x="{CW - 20 - st_w:.0f}" y="18" width="{st_w:.0f}" height="26" rx="13" fill="{BG}" fill-opacity=".78" stroke="{WHITE}" stroke-opacity=".14"/>'
        + pulse_dot(CW - 20 - st_w + 16, 31, 3)
        + T(CW - 20 - st_w + 28, 35.2, status, 10, 500, WHITE, MONO, ls=1.2)
    )

    # techs : une seule rangée, "+n" si ça déborde
    techs = p["tech"]
    max_w = CW - 24 - 24 - 40
    shown, x = [], 0
    for i, name in enumerate(techs):
        w = mono_w(name, 9.5) + 16
        rest = len(techs) - i - 1
        reserve = (mono_w(f"+{rest}", 9.5) + 16 + 5) if rest else 0
        if x + w + reserve > max_w and shown:
            shown.append(f"+{len(techs) - i}")
            break
        shown.append(name)
        x += w + 5
    pills, x = "", 24
    for name in shown:
        w = mono_w(name, 9.5) + 16
        pills += f'<rect x="{x:.0f}" y="{CH - 52}" width="{w:.0f}" height="24" rx="12" fill="none" stroke="{WHITE}" stroke-opacity=".13"/>'
        pills += T(x + w / 2, CH - 36.4, name, 9.5, 400, MUTED, MONO, anchor="middle")
        x += w + 5

    body = f"""
<clipPath id="c"><rect width="{CW}" height="{CH}" rx="22"/></clipPath>
<g clip-path="url(#c)">
  <rect width="{CW}" height="{CH}" fill="{SURF2}"/>
  {cover}
  <rect y="{COVER - 90}" width="{CW}" height="94" fill="url(#fade)"/>
  <rect width="{CW}" height="{COVER}" fill="{BG}" fill-opacity=".12"/>
</g>
<rect x=".5" y=".5" width="{CW - 1}" height="{CH - 1}" rx="21.5" fill="none" {BORDER}/>
{chips}
{T(24, COVER + 30, p["title"], 24, 700, WHITE)}"""
    ly = COVER + 56
    for line in lines:
        body += T(24, ly, line, 13.5, 400, MUTED)
        ly += 19.5
    body += pills
    cx, cy = CW - 24 - 18, CH - 40
    body += f'<circle cx="{cx}" cy="{cy}" r="18" fill="{LIME}"/>' + arrow(cx - 5, cy - 5, 10, BG, 2)
    defs = (
        f'<linearGradient id="fade" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{SURF2}" stop-opacity="0"/><stop offset=".94" stop-color="{SURF2}"/><stop offset="1" stop-color="{SURF2}"/></linearGradient>'
        f'<linearGradient id="fb" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{LIME}"/><stop offset="1" stop-color="#9fcf10"/></linearGradient>'
    )
    return svg(CW, CH, defs, body, f'{p["title"]} — {desc} ({", ".join(techs)})')


# ───────────────────────── Dépôts en cours ─────────────────────────
def repo_pill(name, tech):
    h = 40
    nw = tw(name, 13, 600)
    sw = mono_w(tech, 10.5)
    w = 18 + 14 + nw + 12 + 1 + 11 + sw + 20
    body = (
        f'<rect x=".5" y=".5" width="{w - 1:.0f}" height="{h - 1}" rx="20" fill="{SURF2}" {BORDER}/>'
        + pulse_dot(20, 20, 3)
        + T(33, 25, name, 13, 600, WHITE)
        + f'<rect x="{33 + nw + 12:.0f}" y="13" width="1" height="14" fill="{WHITE}" fill-opacity=".14"/>'
        + T(33 + nw + 23, 24.5, tech, 10.5, 400, MUTED, MONO)
    )
    return svg(int(w), h, "", body, f"{name} — {tech}")


def ghost_pill(label):
    h = 40
    w = tw(label, 13, 600) + 56
    body = (
        f'<rect x=".5" y=".5" width="{w - 1:.0f}" height="{h - 1}" rx="20" fill="none" stroke="{LIME}" stroke-opacity=".5"/>'
        + T(20, 25, label, 13, 600, LIME)
        + arrow(w - 30, 15, 8, LIME, 1.8)
    )
    return svg(int(w), h, "", body, label)


# ───────────────────────────── Contact ─────────────────────────────
def cta(t):
    H = 190
    defs = f"""<clipPath id="clip"><rect width="{W}" height="{H}" rx="26"/></clipPath>"""
    rings = "".join(
        f'<circle cx="716" cy="95" r="{r}" fill="none" stroke="{BG}" stroke-opacity="{o}" stroke-width="1.2"/>'
        for r, o in ((62, .22), (100, .14), (140, .08))
    )
    body = f"""
<g clip-path="url(#clip)">
  <rect width="{W}" height="{H}" fill="{LIME}"/>
  {rings}
</g>
<rect x="660" y="39" width="112" height="112" rx="56" fill="{BG}"/>
{arrow(693, 72, 46, LIME, 6)}
{T(44, 58, "CONTACT", 11, 500, BG, MONO, ls=3, opacity=".6")}
{T(44, 108, t["title"], 40, 800, BG)}
{T(44, 142, t["sub"], 15, 500, BG, opacity=".72")}"""
    return svg(W, H, defs, body, f'{t["title"]} — {t["sub"]}')


def button(label, primary):
    h = 46
    w = tw(label, 14.5, 700) + 26 + 40
    if primary:
        bg, st, fg, ar = LIME, LIME, BG, BG
        shape = f'<rect x=".5" y=".5" width="{w - 1:.0f}" height="{h - 1}" rx="23" fill="{bg}"/>'
    else:
        fg, ar = WHITE, LIME
        shape = f'<rect x=".5" y=".5" width="{w - 1:.0f}" height="{h - 1}" rx="23" fill="{BG}" stroke="{WHITE}" stroke-opacity=".18"/>'
    body = shape + T(26, 28.5, label, 14.5, 700, fg) + arrow(w - 34, 18, 9, ar)
    return svg(int(w), h, "", body, label)


def footer(text):
    H = 46
    defs = f'<linearGradient id="f" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{LIME}" stop-opacity="0"/><stop offset=".5" stop-color="{LIME}" stop-opacity=".7"/><stop offset="1" stop-color="{LIME}" stop-opacity="0"/></linearGradient>'
    body = f'<rect x="0" y="8" width="{W}" height="1.5" fill="url(#f)"/>' + T(W / 2, 34, text, 10.5, 400, DIM, MONO, anchor="middle", ls=2.4)
    return svg(W, H, defs, body, text)


def lang_toggle(active):
    w, h = 96, 36
    fr_on = active == "fr"
    body = f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="18" fill="{SURF2}" {BORDER}/>'
    body += f'<rect x="{4 if fr_on else 49}" y="4" width="43" height="28" rx="14" fill="{LIME}"/>'
    body += T(25.5, 22.4, "FR", 12, 700, BG if fr_on else MUTED, anchor="middle")
    body += T(70.5, 22.4, "EN", 12, 700, MUTED if fr_on else BG, anchor="middle")
    return svg(w, h, "", body, "Français / English")


# ═══════════════════════════════ Données ═══════════════════════════════
MAIN_STACK = [
    ("Next.js 15", "Framework"),
    ("React Native", "Mobile iOS & Android"),
    ("TypeScript", "Core Language"),
    ("Node.js", "Backend Runtime"),
    ("PostgreSQL", "Database"),
    ("Tailwind CSS", "Styling & UI"),
    ("Prisma ORM", "Data Layer"),
    ("Docker", "DevOps & Containers"),
    ("Figma", "UI/UX Design"),
    ("GraphQL & REST", "API Architecture"),
    ("Cloud", "Deployment"),
    ("SEO & Core Web Vitals", "Optimization"),
]
ALT_STACK = [
    "React", "Flutter", "Dart", "Expo", "Redux", "Express", "tRPC", "Drizzle", "Python", "Django", "FastAPI",
    "Java", "Spring", "MongoDB", "MySQL", "SQLite", "Firebase", "Supabase", "Stripe", "RevenueCat",
    "Vercel", "Netlify", "Git", "GitHub", "GitLab", "WordPress",
]

SERVICES = [
    ("sites-web-professionnels",
     ("Sites Web Professionnels & Vitrines", "Sites vitrines ultra-rapides, responsives et orientés conversion."),
     ("Professional Websites & Showcases", "Ultra-fast, responsive, conversion-oriented showcase websites.")),
    ("applications-web-saas",
     ("Applications Web & Plateformes SaaS", "Applications métier, dashboards, authentification sécurisée, architectures cloud."),
     ("Web Applications & SaaS Platforms", "Business apps, dashboards, secure authentication, scalable cloud architectures.")),
    ("applications-mobiles",
     ("Applications Mobiles iOS & Android", "Flutter et React Native, synchronisation API, publication sur les stores."),
     ("iOS & Android Mobile Apps", "Flutter and React Native, API sync and store publication.")),
    ("automatisation-ia",
     ("Automatisation & Intelligence Artificielle", "Bots WhatsApp et Telegram, intégrations d'outils, assistants IA."),
     ("Automation & Artificial Intelligence", "WhatsApp and Telegram bots, tool integrations, AI assistants.")),
    ("seo-technique-visibilite-geo",
     ("SEO Technique & Visibilité IA (GEO)", "Core Web Vitals, données structurées Schema.org, moteurs IA."),
     ("Technical SEO & AI Visibility (GEO)", "Core Web Vitals, Schema.org structured data, AI search engines.")),
    ("maintenance-deploiement-cloud",
     ("Maintenance, Déploiement & Cloud", "CI/CD, surveillance d'erreurs, sauvegardes, maintenance mensuelle."),
     ("Maintenance, Deployment & Cloud", "CI/CD, error monitoring, backups, monthly maintenance.")),
]

PROJECTS = [
    dict(id="sportslingo", title="Sportslingo", tag="MOBILE",
         tech=["React Native", "Node.js", "Stripe", "RevenueCat", "Tailwind"],
         fr="Apprentissage du sport et de l'anglais sportif sur Web, iOS et Android, avec paiements Stripe et RevenueCat.",
         en="Sports and sports-English learning on Web, iOS and Android, with Stripe and RevenueCat payments."),
    dict(id="zoonova", title="Zoonova", tag="WEB",
         tech=["React", "Django", "Stripe", "MySQL"],
         fr="Boutique e-commerce de livres jeunesse : interface client, espace admin et paiement Stripe.",
         en="E-commerce store for children's books: customer interface, admin area and Stripe payments."),
    dict(id="immobuild", title="ImmoBuild", tag="WEB",
         tech=["React", "Vite", "TypeScript", "Tailwind CSS"],
         fr="Plateforme d'une entreprise de BTP à Montréal : vitrine d'ingénierie, simulateur de devis de chantier, SEO local.",
         en="Platform for a Montréal construction firm: engineering showcase, site-quote simulator, local SEO."),
    dict(id="codetowin", title="CodeToWin", tag="WEB",
         tech=["React", "TypeScript", "REST API", "OAuth 2.0", "JWT"],
         fr="Plateforme de hackathons tech africains reliant développeurs, organisateurs et sponsors.",
         en="African tech hackathon platform connecting developers, organisers and sponsors."),
    dict(id="cars4all", title="Cars4All", tag="WEB",
         tech=["React", "Next.js", "Tailwind CSS"],
         fr="Plateforme automobile au Bénin : vente, conseil, transit portuaire, dédouanement et livraison.",
         en="Car platform in Benin: sales, advice, port transit, customs clearance and delivery."),
    dict(id="gobuy", title="GoBuy", tag="WEB",
         tech=["React", "Vite", "Tailwind CSS"],
         fr="Landing page d'une marketplace panafricaine multi-vendeurs et de son application mobile.",
         en="Landing page for a pan-African multi-vendor marketplace and its mobile app."),
    dict(id="cobarumo", title="COBARUMO", tag="WEB",
         tech=["React", "Next.js", "Tailwind CSS"],
         fr="Site vitrine d'une entreprise de bâtiment, voirie et infrastructures.",
         en="Showcase site for a building, roads and infrastructure company."),
    dict(id="formly", title="Formly", tag="WEB", status="live", domain="formly-app.fr",
         tech=["Next.js", "API"],
         fr="Plateforme de formation en ligne sur mesure : parcours selon le profil, gamification, formateurs experts.",
         en="Tailor-made online learning platform: profile-based paths, gamification, expert trainers."),
]

REPOS = [("ocdlive", "OCD Live", "Next.js"), ("immo", "Immo Canada", "Flutter"),
         ("unisave-mobile", "UniSave", "Flutter"), ("manoutech", "Manoutech", "Next.js")]

I18N = {
    "fr": {
        "hero": dict(
            alt="Emmanuel AGBOTOEDO — Développeur Web & Mobile freelance. Je conçois et développe des produits digitaux rapides et élégants. Expert Next.js & React Native. 3+ ans d'expérience, 20+ projets livrés, 100% respect des délais.",
            status="DISPONIBLE POUR DE NOUVEAUX PROJETS",
            headline=["Je conçois et développe", "des produits digitaux", "rapides et élégants."], hl_line=2,
            sub="→ Expert Next.js & React Native",
            stats=[("3+", "Ans d'expérience"), ("20+", "Projets livrés"), ("100%", "Respect des délais")],
            float1=("DISPONIBILITÉ", "100% Remote · Worldwide"),
            float2=("STACK PRINCIPALE", "React · React Native · Node"),
        ),
        "headers": {
            "about": ("À PROPOS", [("Des solutions ", 0), ("sur mesure", 1)], None),
            "services": ("SERVICES", [("Ce que je fais ", 0), ("très bien", 1)], None),
            "stack": ("STACK", [("Technologies ", 0), ("& outils", 1)], None),
            "projects": ("PROJETS", [("Quelques ", 0), ("réalisations", 1)],
                         "Des projets orientés résultat, pensés pour la performance et l'expérience utilisateur."),
        },
        "stack": dict(main_label="STACK PRINCIPALE", alt_label="ÉGALEMENT UTILISÉ", main=MAIN_STACK, alt=ALT_STACK),
        "live": "EN LIGNE", "launched": "LANCÉ · 2026",
        "cta": dict(title="Discutons de votre projet", sub="Freelance · 100% Remote · Worldwide"),
        "buttons": dict(contact="Contactez-moi", quote="Demander un devis", portfolio="Portfolio"),
        "all_repos": "Tous mes dépôts",
        "footer": "© 2026 · EMMANUEL AGBOTOEDO · FULL STACK · UI/UX · SEO",
    },
    "en": {
        "hero": dict(
            alt="Emmanuel AGBOTOEDO — Freelance Web & Mobile developer. I design and develop digital products that are fast and elegant. Next.js & React Native expert. 3+ years of experience, 20+ projects delivered, 100% on-time delivery.",
            status="AVAILABLE FOR NEW PROJECTS",
            headline=["I design and develop", "digital products that are", "fast and elegant."], hl_line=2,
            sub="→ Next.js & React Native expert",
            stats=[("3+", "Years of experience"), ("20+", "Projects delivered"), ("100%", "On-time delivery")],
            float1=("AVAILABILITY", "100% Remote · Worldwide"),
            float2=("MAIN STACK", "React · React Native · Node"),
        ),
        "headers": {
            "about": ("ABOUT", [("Custom ", 0), ("solutions", 1)], None),
            "services": ("SERVICES", [("What I do ", 0), ("very well", 1)], None),
            "stack": ("STACK", [("Technologies ", 0), ("& tools", 1)], None),
            "projects": ("WORK", [("Selected ", 0), ("projects", 1)],
                         "Result-driven projects, built for performance and long-term user experience."),
        },
        "stack": dict(main_label="MAIN STACK", alt_label="ALSO USED", main=MAIN_STACK, alt=ALT_STACK),
        "live": "LIVE", "launched": "LAUNCHED · 2026",
        "cta": dict(title="Let's discuss your project", sub="Freelance · 100% Remote · Worldwide"),
        "buttons": dict(contact="Contact me", quote="Request a quote", portfolio="Portfolio"),
        "all_repos": "All repositories",
        "footer": "© 2026 · EMMANUEL AGBOTOEDO · FULL STACK · UI/UX · SEO",
    },
}


def main():
    for d in ("fr", "en", "shared"):
        shutil.rmtree(os.path.join(HERE, d), ignore_errors=True)
    if not HAVE_FT:
        print("⚠ fontTools absent : polices non embarquées (pip install fonttools brotli).")

    for lang, t in I18N.items():
        d = f"{lang}/"
        write(d + "hero.svg", hero(t["hero"]))
        for key, (eyebrow, parts, sub) in t["headers"].items():
            write(d + f"h-{key}-light.svg", header(eyebrow, parts, sub, dark=False))
            write(d + f"h-{key}-dark.svg", header(eyebrow, parts, sub, dark=True))
        li = 1 if lang == "fr" else 2
        for i, svc in enumerate(SERVICES, 1):
            title, desc = svc[li]
            write(d + f"svc-{svc[0]}.svg", service_tile(i, title, desc))
        write(d + "stack.svg", stack(t["stack"]))
        for i, p in enumerate(PROJECTS, 1):
            write(d + f"card-{p['id']}.svg", card(i, p, lang, t))
        for rid, name, tech in REPOS:
            write(d + f"repo-{rid}.svg", repo_pill(name, tech))
        write(d + "repo-all.svg", ghost_pill(t["all_repos"]))
        write(d + "cta.svg", cta(t["cta"]))
        write(d + "btn-contact.svg", button(t["buttons"]["contact"], True))
        write(d + "btn-quote.svg", button(t["buttons"]["quote"], False))
        write(d + "btn-portfolio.svg", button(t["buttons"]["portfolio"], False))
        write(d + "btn-linkedin.svg", button("LinkedIn", False))
        write(d + "footer.svg", footer(t["footer"]))
    write("shared/lang-fr.svg", lang_toggle("fr"))
    write("shared/lang-en.svg", lang_toggle("en"))
    print("SVG générés dans", HERE)


if __name__ == "__main__":
    main()
