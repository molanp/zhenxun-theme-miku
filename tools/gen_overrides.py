"""
Generate miku/assets/css/_recolor.css from the zhenxun default theme.

Scans every page/component stylesheet of the default theme, finds declarations
whose value uses a "pink family" (day) or "purple night" color, and emits an
override with the color remapped to Miku's palette. Selectors get an `html`
prefix so they win over the page's own rule by specificity (theme.css is
injected before page styles).

Because default pages share generic selectors (.page, .card, ...), an override
is only emitted globally when it can't leak: every stylesheet that declares the
same (selector, property) must agree on the original value, and the selector
must not appear without that property elsewhere. Anything else is reported and
needs a hand-written, scoped rule in miku.css.

Usage:
    python tools/gen_overrides.py <zhenxun_bot>/resources/themes/default [--report]
"""

from __future__ import annotations

import colorsys
from collections import defaultdict
from pathlib import Path
import re
import sys

# ---------------------------------------------------------------- colors ---

# Semantic reds/oranges/greens/blues are kept as-is. Only remap these families.
KEEP = {
    "#ffebee", "#e53935", "#ff8a80", "#3d1f26", "#ff6e6e", "#c62828",
    "#e57373", "#f56c6c", "#ff4757", "#f5222d", "#a8071a", "#fff1f0", "#ffccc7",
}
DAY_HUE = 176  # Miku teal (#39C5BB ~ 175deg)
INK_HUE = 188  # slightly cooler for low-saturation inks/greys
NIGHT_HUE = 198  # deep sea blue for night surfaces

COLOR_RE = re.compile(
    r"#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b|rgba?\(\s*[\d.]+\s*,\s*[\d.]+\s*,\s*[\d.]+\s*(?:,\s*[\d.%]+\s*)?\)"
)


def _parse(c: str) -> tuple[float, float, float, str | None]:
    if c.startswith("#"):
        h = c[1:]
        if len(h) == 3:
            h = "".join(x * 2 for x in h)
        r, g, b = (int(h[i : i + 2], 16) / 255 for i in (0, 2, 4))
        a = None if len(h) == 6 else str(round(int(h[6:8], 16) / 255, 3))
        return r, g, b, a
    nums = re.findall(r"[\d.]+%?", c)
    r, g, b = (float(x) / 255 for x in nums[:3])
    return r, g, b, (nums[3] if len(nums) > 3 else None)


def _fmt(r: float, g: float, b: float, a: str | None) -> str:
    R, G, B = (max(0, min(255, round(x * 255))) for x in (r, g, b))
    if a is None:
        return f"#{R:02x}{G:02x}{B:02x}"
    return f"rgba({R}, {G}, {B}, {a})"


def remap(c: str) -> str:
    low = c.lower().replace(" ", "")
    if low in KEEP:
        return c
    r, g, b, a = _parse(c)
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    deg = h * 360
    if s < 0.06:
        return c  # neutral grey/white/black
    if 290 <= deg <= 352 or (deg >= 352 and s < 0.5 and l > 0.85):
        # pink family -> teal. Teal reads brighter than pink at equal L,
        # and fully saturated teal looks neon, so tone both down a bit.
        if s >= 0.3:
            nh, ns = DAY_HUE, s * (0.7 if l > 0.85 else 0.62)
            nl = l if l > 0.85 else l - 0.06
        else:
            nh, ns, nl = INK_HUE, s * 1.2, l
        r, g, b = colorsys.hls_to_rgb(nh / 360, max(0, min(1, nl)), min(1, ns))
        return _fmt(r, g, b, a)
    if 245 <= deg < 290 and s < 0.35:
        # purple-ish night surfaces / muted text -> deep sea blue
        r, g, b = colorsys.hls_to_rgb(NIGHT_HUE / 360, l, s)
        return _fmt(r, g, b, a)
    return c


def remap_value(v: str) -> str:
    return COLOR_RE.sub(lambda m: remap(m.group(0)), v)


# ------------------------------------------------------------------- css ---

JINJA_RE = re.compile(r"\{\{.*?\}\}|\{%.*?%\}|\{#.*?#\}", re.S)
COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
STYLE_TAG_RE = re.compile(r"<style[^>]*>(.*?)</style>", re.S | re.I)


def _blocks(css: str):
    """Yield (prelude, body) for top-level blocks, brace-aware."""
    i, n = 0, len(css)
    while i < n:
        j = css.find("{", i)
        if j < 0:
            return
        prelude = css[i:j].strip()
        depth, k = 1, j + 1
        while k < n and depth:
            depth += {"{": 1, "}": -1}.get(css[k], 0)
            k += 1
        yield prelude, css[j + 1 : k - 1]
        i = k


def _decls(body: str):
    depth, cur, out = 0, "", []
    for ch in body:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == ";" and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    out.append(cur)
    for d in out:
        if ":" in d:
            p, v = d.split(":", 1)
            p = p.strip()
            if p and not p.startswith(("@", "{")):
                yield p.lower(), " ".join(v.split())


def rules(css: str, media: str = ""):
    """Flatten into (media, selector, prop, value)."""
    css = COMMENT_RE.sub("", JINJA_RE.sub("", css))
    for prelude, body in _blocks(css):
        if prelude.startswith("@media") or prelude.startswith("@supports") or prelude.startswith("@layer"):
            inner = prelude if not prelude.startswith("@layer") else ""
            yield from rules(body, inner or media)
        elif prelude.startswith("@"):
            continue  # keyframes, font-face, ...
        else:
            for sel in prelude.split(","):
                sel = " ".join(sel.split())
                if sel:
                    for p, v in _decls(body):
                        yield media, sel, p, v


def boost(sel: str) -> str:
    if sel.startswith(":root"):
        return ":root" + sel
    if sel == "html" or sel.startswith(("html ", "html.", "html:")):
        return ":root" + sel[4:]
    return "html " + sel


# ------------------------------------------------------------------ main ---


def collect(default_dir: Path):
    """{source: [(media, sel, prop, value)]}"""
    out: dict[str, list] = {}
    for f in sorted(default_dir.glob("pages/**/*")) + sorted(default_dir.glob("components/**/*")):
        if f.suffix == ".css":
            text = f.read_text("utf-8")
        elif f.suffix == ".html":
            text = "\n".join(STYLE_TAG_RE.findall(f.read_text("utf-8")))
            # inline <style> in templates mostly sits in {% if night %} branches
            # (html/body bg); those are handled by hand in miku.css.
            continue
        else:
            continue
        rel = f.relative_to(default_dir).as_posix()
        out[rel] = list(rules(text))
    return out


def main():
    default_dir = Path(sys.argv[1])
    report = "--report" in sys.argv
    sources = collect(default_dir)

    # index: (media, sel, prop) -> {source: value}
    index: dict[tuple, dict[str, str]] = defaultdict(dict)
    sel_sources: dict[tuple, set] = defaultdict(set)
    for src, items in sources.items():
        for media, sel, prop, val in items:
            index[(media, sel, prop)][src] = val
            sel_sources[(media, sel)].add(src)

    emit: dict[tuple, str] = {}
    problems = []
    # selectors per source that consume var(--x): (media, sel) list
    uses: dict[tuple[str, str], list] = defaultdict(list)
    for src, items in sources.items():
        for media, sel, prop, val in items:
            for var in re.findall(r"var\(\s*(--[\w-]+)", val):
                uses[(src, var)].append((media, sel))
    all_sels: dict[tuple, set] = defaultdict(set)
    for src, items in sources.items():
        for media, sel, _, _ in items:
            all_sels[(media, sel)].add(src)

    for (media, sel, prop), by_src in index.items():
        changed = {s: remap_value(v) for s, v in by_src.items() if remap_value(v) != v}
        if not changed:
            continue
        values = set(by_src.values())
        # Defining an extra custom property where a page doesn't use it is
        # harmless, so only regular properties can leak.
        missing = set() if prop.startswith("--") else sel_sources[(media, sel)] - set(by_src)
        if len(values) > 1 and prop.startswith("--"):
            # Scope per page: set the token on the selectors that consume it,
            # when those selectors are unique to that page. Night variants are
            # nested under the night root (".page.night" -> ".night <use>").
            night = ".night" in sel
            unresolved = {}
            for src, val in changed.items():
                sites = [
                    (m, s)
                    for m, s in uses.get((src, prop), [])
                    if all_sels[(m, s)] == {src} and (".night" in s) == False
                ]
                if not sites:
                    unresolved[src] = by_src[src]
                    continue
                for m, s in sites:
                    scoped = f".night {s}" if night else s
                    key = (m or media, scoped, prop)
                    emit[key] = val
                    if not night:
                        # A token pinned on the use-site would shadow the
                        # page's night value on the ancestor; pin that too.
                        nv = index.get((media, sel + ".night", prop), {}).get(src)
                        if nv is not None:
                            emit.setdefault((m or media, f".night {s}", prop), remap_value(nv))
            if unresolved:
                problems.append((media, sel, prop, unresolved, []))
            continue
        if len(values) > 1 or missing:
            problems.append((media, sel, prop, by_src, sorted(missing)))
            continue
        emit[(media, sel, prop)] = next(iter(changed.values()))

    if report:
        for media, sel, prop, by_src, missing in problems:
            print(f"CONFLICT {media} {sel} {{{prop}}}")
            for s, v in by_src.items():
                print(f"    {s}: {v}")
            if missing:
                print(f"    (selector without this prop in: {', '.join(missing)})")
        print(f"\n{len(emit)} safe overrides, {len(problems)} conflicts")
        return

    # group by media + selector, keep first-seen order
    grouped: dict[tuple, list] = defaultdict(list)
    for (media, sel, prop), val in emit.items():
        grouped[(media, sel)].append((prop, val))
    lines = [
        "/* Generated by tools/gen_overrides.py from the zhenxun default theme. */",
        "/* Do not edit by hand; tweak miku.css instead. */",
    ]
    for media in dict.fromkeys(m for m, _ in grouped):
        block = []
        for (m, sel), decls in grouped.items():
            if m != media:
                continue
            body = " ".join(f"{p}: {v};" for p, v in decls)
            block.append(f"{boost(sel)} {{ {body} }}")
        if media:
            lines.append(f"{media} {{")
            lines.extend("  " + b for b in block)
            lines.append("}")
        else:
            lines.extend(block)
    out = Path(__file__).resolve().parent.parent / "miku" / "assets" / "css" / "_recolor.css"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", "utf-8")
    print(f"wrote {out} ({len(emit)} overrides, {len(problems)} conflicts skipped)")


if __name__ == "__main__":
    main()
