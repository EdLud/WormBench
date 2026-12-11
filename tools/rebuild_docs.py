"""Transform raw Hydrogen-generated WormBench API docs into the 2002-wiki docs page.

Usage:
    python3 tools/rebuild_docs.py --input <raw_docs.html> [--output apps/docs.html]
"""

import argparse
import html as html_mod
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / "apps" / "docs.html"

parser = argparse.ArgumentParser(description="Rebuild WormBench API docs from raw Hydrogen output.")
parser.add_argument(
    "--input",
    type=Path,
    default=DEFAULT_OUTPUT,
    help="Path to raw Hydrogen-generated docs.html (defaults to apps/docs.html).",
)
parser.add_argument(
    "--output",
    type=Path,
    default=DEFAULT_OUTPUT,
    help="Output path for rebuilt docs.html (defaults to apps/docs.html).",
)
args = parser.parse_args()

DOCS_PATH = args.output
raw = args.input.read_text(encoding="utf-8")
if 'class="wiki-shell"' in raw:
    raise SystemExit(
        f"{args.input} is already rebuilt; pass --input <raw_hydrogen_docs.html>."
    )


# ---------------------------------------------------------------------------
# Syntax Highlighting (Lua 5.4 & TOML) with round-trip verification
# ---------------------------------------------------------------------------
LUA_KEYWORDS = {
    "and", "break", "do", "else", "elseif", "end", "for", "function",
    "goto", "if", "in", "local", "not", "or", "repeat", "return",
    "then", "until", "while",
}
LUA_LITERALS = {"true", "false", "nil"}
LUA_BUILTINS = {
    "wa", "ctx", "math", "table", "string", "tostring", "tonumber",
    "pairs", "ipairs", "next", "pcall", "xpcall", "require", "type",
    "select", "unpack", "assert", "error", "print",
}


def highlight_lua(code: str) -> str:
    n = len(code)
    i = 0
    out: list[str] = []

    def emit(cls: str | None, text: str) -> None:
        esc = html_mod.escape(text, quote=False)
        if cls:
            out.append(f'<span class="{cls}">{esc}</span>')
        else:
            out.append(esc)

    while i < n:
        ch = code[i]

        if ch == "-" and i + 1 < n and code[i + 1] == "-":
            long_m = re.match(r"--\[(=*)\[", code[i:])
            if long_m:
                eqs = long_m.group(1)
                close_tok = "]" + eqs + "]"
                end_idx = code.find(close_tok, i + len(long_m.group(0)))
                end_idx = n if end_idx == -1 else end_idx + len(close_tok)
                emit("hl-com", code[i:end_idx])
                i = end_idx
                continue
            nl = code.find("\n", i)
            end_idx = n if nl == -1 else nl
            emit("hl-com", code[i:end_idx])
            i = end_idx
            continue

        if ch == "[":
            long_s = re.match(r"\[(=*)\[", code[i:])
            if long_s:
                eqs = long_s.group(1)
                close_tok = "]" + eqs + "]"
                end_idx = code.find(close_tok, i + len(long_s.group(0)))
                end_idx = n if end_idx == -1 else end_idx + len(close_tok)
                emit("hl-str", code[i:end_idx])
                i = end_idx
                continue

        if ch in ('"', "'"):
            quote = ch
            j = i + 1
            while j < n:
                if code[j] == "\\" and j + 1 < n:
                    j += 2
                    continue
                if code[j] == quote:
                    j += 1
                    break
                if code[j] == "\n":
                    break
                j += 1
            emit("hl-str", code[i:j])
            i = j
            continue

        if ch.isdigit() or (ch == "." and i + 1 < n and code[i + 1].isdigit()):
            num_m = re.match(r"0[xX][0-9a-fA-F]+|\d+(?:\.\d+)?(?:[eE][+-]?\d+)?", code[i:])
            if num_m:
                emit("hl-num", num_m.group(0))
                i += len(num_m.group(0))
                continue

        if ch.isalpha() or ch == "_":
            id_m = re.match(r"[A-Za-z_][A-Za-z0-9_]*", code[i:])
            ident = id_m.group(0)
            end_idx = i + len(ident)
            k = end_idx
            while k < n and code[k] in (" ", "\t"):
                k += 1
            is_call = k < n and code[k] in ("(", "{")
            is_method = i > 0 and code[i - 1] == ":"

            if ident in LUA_KEYWORDS:
                emit("hl-kw", ident)
            elif ident in LUA_LITERALS:
                emit("hl-lit", ident)
            elif ident in LUA_BUILTINS and not is_method:
                emit("hl-builtin", ident)
            elif is_call or is_method:
                emit("hl-fn", ident)
            else:
                emit(None, ident)
            i = end_idx
            continue

        emit(None, ch)
        i += 1

    result = "".join(out)
    plain_back = html_mod.unescape(re.sub(r"<[^>]+>", "", result))
    assert plain_back == code, "Lua highlighter altered source text!"
    return result


def highlight_toml_value(val: str) -> str:
    n = len(val)
    i = 0
    out: list[str] = []

    def emit(cls: str | None, text: str) -> None:
        esc = html_mod.escape(text, quote=False)
        out.append(f'<span class="{cls}">{esc}</span>' if cls else esc)

    while i < n:
        ch = val[i]
        if ch == "#":
            emit("hl-com", val[i:])
            break
        if ch in ('"', "'"):
            q = ch
            j = i + 1
            while j < n:
                if val[j] == "\\" and j + 1 < n:
                    j += 2
                    continue
                if val[j] == q:
                    j += 1
                    break
                j += 1
            emit("hl-str", val[i:j])
            i = j
            continue
        if ch.isdigit() and (i == 0 or not val[i - 1].isalpha()):
            nm = re.match(r"\d+(?:\.\d+)?", val[i:])
            if nm:
                emit("hl-num", nm.group(0))
                i += len(nm.group(0))
                continue
        if ch.isalpha() or ch == "_":
            im = re.match(r"[A-Za-z_][A-Za-z0-9_]*", val[i:])
            ident = im.group(0)
            emit("hl-lit" if ident in ("true", "false") else None, ident)
            i += len(ident)
            continue
        emit(None, ch)
        i += 1
    return "".join(out)


def highlight_toml(code: str) -> str:
    lines = code.splitlines(keepends=True)
    out: list[str] = []
    for line in lines:
        m = re.match(r"^(\s*)(\[\[?[^\]]+\]\]?)(\s*(?:#.*)?\r?\n?)$", line)
        if m:
            indent, hdr, tail = m.groups()
            out.append(html_mod.escape(indent, quote=False))
            out.append(f'<span class="hl-kw">{html_mod.escape(hdr, quote=False)}</span>')
            if "#" in tail:
                pre_c, com = tail.split("#", 1)
                out.append(html_mod.escape(pre_c, quote=False))
                out.append(f'<span class="hl-com">#{html_mod.escape(com, quote=False)}</span>')
            else:
                out.append(html_mod.escape(tail, quote=False))
            continue

        if line.lstrip().startswith("#"):
            out.append(f'<span class="hl-com">{html_mod.escape(line, quote=False)}</span>')
            continue

        kv_m = re.match(r"^(\s*)([A-Za-z0-9_.-]+)(\s*=\s*)(.*)$", line, re.S)
        if kv_m:
            indent, key, eq, rest = kv_m.groups()
            out.append(html_mod.escape(indent, quote=False))
            out.append(f'<span class="hl-builtin">{html_mod.escape(key, quote=False)}</span>')
            out.append(html_mod.escape(eq, quote=False))
            out.append(highlight_toml_value(rest))
            continue

        out.append(html_mod.escape(line, quote=False))

    result = "".join(out)
    plain_back = html_mod.unescape(re.sub(r"<[^>]+>", "", result))
    assert plain_back == code, "TOML highlighter altered source text!"
    return result


def highlight_code_boxes(html_text: str) -> str:
    pattern = re.compile(
        r'(<div class="code-box">\s*<div class="code-bar">\s*<span>([^<]+)</span>.*?<pre><code>)(.*?)(</code></pre>\s*</div>)',
        re.S,
    )

    def repl(m: re.Match) -> str:
        prefix, lang, raw_inner, suffix = m.groups()
        if '<span class="hl-' in raw_inner:
            return m.group(0)
        code = html_mod.unescape(raw_inner)
        lang_l = lang.strip().lower()
        if lang_l == "lua":
            colored = highlight_lua(code)
        elif lang_l == "toml":
            colored = highlight_toml(code)
        else:
            colored = raw_inner
        return prefix + colored + suffix

    return pattern.sub(repl, html_text)


# ---------------------------------------------------------------------------
# Verified Execution Contexts (crates/lua-host/src/)
# ---------------------------------------------------------------------------
CTX_BADGES_HTML = {
    "setup": '<span class="ctx-badge ctx-setup" title="Runs once when the profile loads your component inside install(ctx).">Setup</span>',
    "simulation": '<span class="ctx-badge ctx-simulation" title="Deterministic match logic: wa.on.frame, wa.on.hurt, wa.on.missile_frame, actor on() handlers, etc.">Simulation</span>',
    "draw": '<span class="ctx-badge ctx-draw" title="Per-frame world-space rendering inside wa.on.draw. Read-only with respect to gameplay state.">Draw</span>',
    "hud": '<span class="ctx-badge ctx-hud" title="Per-frame screen-space rendering/input inside wa.on.hud. Read-only with respect to gameplay state.">HUD</span>',
    "presentation": '<span class="ctx-badge ctx-presentation" title="Client-local visual, camera, audio, or HUD state that never affects the lockstep simulation.">Presentation</span>',
    "any": '<span class="ctx-badge ctx-any" title="Pure utilities, math, logging, and asset key lookups safe in any callback or setup.">Anywhere</span>',
}


def render_ctx_badges(ctxs: list[str]) -> str:
    return "".join(CTX_BADGES_HTML[c] for c in ctxs if c in CTX_BADGES_HTML)


# Override function card contexts & optional notes verified against crates/lua-host/src/
FN_CONTEXT_OVERRIDES: dict[str, tuple[list[str], str | None]] = {
    # own_panel.rs:208-307 (hud_only)
    "fn-wa-panel-mouse": (["hud"], "Inside wa.on.hud only."),
    "fn-wa-panel-capture": (["hud"], "Inside wa.on.hud only."),
    "fn-wa-panel-select": (["hud"], "Inside wa.on.hud only."),
    "fn-wa-panel-stock": (["hud"], "Inside wa.on.hud only."),
    "fn-wa-panel-close": (["hud"], "Inside wa.on.hud only."),
    # own_panel.rs:217 (any callback)
    "fn-wa-panel-replace": (["any"], "Safe in setup or any callback."),
    # hud_draw.rs:161-266 (hud_only)
    "fn-wa-hud-line": (["hud"], "Inside wa.on.hud only."),
    "fn-wa-hud-sprite": (["hud"], "Inside wa.on.hud only."),
    "fn-wa-hud-rect": (["hud"], "Inside wa.on.hud only."),
    "fn-wa-hud-text": (["hud"], "Inside wa.on.hud only."),
    "fn-wa-hud-reserve": (["hud"], "Inside wa.on.hud only."),
    "fn-wa-hud-key": (["hud"], "Inside wa.on.hud only."),
    # dispatch::rendering() = wa.on.draw or wa.on.hud
    "fn-wa-hud-size": (["draw", "hud"], "Inside wa.on.draw or wa.on.hud."),
    "fn-wa-world-view": (["draw", "hud"], "Inside wa.on.draw or wa.on.hud, never simulation."),
    "fn-wa-world-is-local-alliance": (["draw", "hud"], "Inside wa.on.draw or wa.on.hud, never simulation."),
    "fn-wa-fog-visible": (["draw", "hud"], "Inside wa.on.draw or wa.on.hud, never simulation."),
    "fn-wa-fog-shade": (["draw", "hud"], "Inside wa.on.draw or wa.on.hud, never simulation."),
    # sim_context::require
    "fn-wa-hud-message-top": (["simulation"], "Simulation callbacks only (queued in sim, shown locally)."),
    "fn-wa-camera-look": (["simulation"], "Simulation callbacks only."),
    # local RNG, no phase gate
    "fn-wa-draw-random": (["presentation"], "Client-local RNG (no phase gate); never use in simulation."),
    # brush creation: setup or any callback; draw methods require wa.on.draw
    "fn-wa-draw-brush": (
        ["setup", "presentation"],
        "Create once at setup or any callback (0 per-frame allocations vs wa.draw.quad); b:box/boxes/quads run in wa.on.draw.",
    ),
    # diagnostics build only
    "fn-wa-perf-enable": (
        ["setup", "any"],
        "Only compiled in --features diagnostics builds; absent in public release builds.",
    ),
}

CLASS_CONTEXT_OVERRIDES: dict[str, list[str]] = {
    "class-lighthandle": ["presentation"],
    "class-windowhandle": ["presentation"],
    "class-hudtrayentry": ["presentation"],
    "class-hudutilityentry": ["presentation"],
    "class-trailhandle": ["presentation"],
    "class-kepthandle": ["presentation"],
    "class-ripplehandle": ["presentation"],
    "class-ambienthandle": ["presentation"],
    "class-loophandle": ["presentation"],
    "class-soundvoice": ["presentation"],
    "class-brushhandle": ["draw", "presentation"],
}

MEMBER_CONTEXT_OVERRIDES: dict[str, list[str]] = {
    "member-brushhandle-box": ["draw"],
    "member-brushhandle-boxes": ["draw"],
    "member-brushhandle-quads": ["draw"],
    "member-brushhandle-width": ["presentation"],
    "member-brushhandle-height": ["presentation"],
    "member-brushhandle-keep": ["presentation"],
    "member-wormentity-tint": ["draw"],
    "member-wormentity-body-scale": ["draw"],
    "member-wormentity-hide-hud": ["presentation"],
    "member-luaactor-gfx": ["presentation"],
    "member-luaactor-light": ["presentation"],
    "member-luaactor-visible": ["presentation"],
}


def apply_fn_context_overrides(card_html: str, fid: str) -> str:
    if fid not in FN_CONTEXT_OVERRIDES:
        return card_html
    ctxs, note = FN_CONTEXT_OVERRIDES[fid]
    ctx_attr = ",".join(ctxs)
    badges = render_ctx_badges(ctxs)
    if fid == "fn-wa-perf-enable":
        badges += '<span class="tag-diag" title="Only compiled under --features diagnostics">Diagnostics build only</span>'
    note_html = f'<span class="ctx-note">{html_mod.escape(note)}</span>' if note else ""

    card_html = re.sub(r'data-contexts="[^"]*"', f'data-contexts="{ctx_attr}"', card_html, count=1)
    card_html = re.sub(
        r'<div class="ctx-row">.*?</div>',
        f'<div class="ctx-row">{badges}{note_html}</div>',
        card_html,
        count=1,
        flags=re.S,
    )
    return card_html


def apply_class_context_overrides(classes_html: str) -> str:
    def update_class_section(m: re.Match) -> str:
        sec = m.group(0)
        cid = m.group(1)
        class_ctxs = CLASS_CONTEXT_OVERRIDES.get(cid)
        if class_ctxs:
            badges_html = render_ctx_badges(class_ctxs)
            sec = re.sub(
                r'(<div class="section-header">.*?<div class="ctx-row">).*?(</div>)',
                lambda hm: hm.group(1) + badges_html + hm.group(2),
                sec,
                count=1,
                flags=re.S,
            )

        def update_member(mm: re.Match) -> str:
            card = mm.group(0)
            mid = mm.group(1)
            m_ctxs = MEMBER_CONTEXT_OVERRIDES.get(mid) or class_ctxs
            if not m_ctxs:
                return card
            ctx_attr = ",".join(m_ctxs)
            badges_html = render_ctx_badges(m_ctxs)
            card = re.sub(r'data-contexts="[^"]*"', f'data-contexts="{ctx_attr}"', card, count=1)
            card = re.sub(r'<div class="ctx-row">.*?</div>', f'<div class="ctx-row">{badges_html}</div>', card, count=1, flags=re.S)
            return card

        return re.sub(
            r'<article class="api-card member-card" id="(member-[^"]+)"[^>]*>.*?</article>',
            update_member,
            sec,
            flags=re.S,
        )

    return re.sub(
        r'<section class="doc-section class-section" id="(class-[^"]+)">.*?</section>',
        update_class_section,
        classes_html,
        flags=re.S,
    )


# ---------------------------------------------------------------------------
# Deterministic Sorting Inside Each Existing Section
# ---------------------------------------------------------------------------
SECTION_FN_ORDER: dict[str, list[str]] = {
    "sec-hooks": [
        # Turn lifecycle order -> world/combat hooks -> client render hooks
        "fn-wa-on-turn-start",
        "fn-wa-on-turn-retreat",
        "fn-wa-on-turn-end",
        "fn-wa-on-turn-cleanup",
        "fn-wa-on-frame",
        "fn-wa-on-worm-message",
        "fn-wa-on-hurt",
        "fn-wa-on-death",
        "fn-wa-on-body-move",
        "fn-wa-on-skim",
        "fn-wa-on-contact",
        "fn-wa-on-missile-frame",
        "fn-wa-on-missile-contact",
        "fn-wa-on-weapon-grant",
        "fn-wa-on-oil-explode",
        "fn-wa-on-arrow-land",
        "fn-wa-on-draw",
        "fn-wa-on-hud",
    ],
    "sec-world": [
        # wa.world.* (alphabetical, get->set pairs glued, action specs together)
        "fn-wa-world-blast",
        "fn-wa-world-cavern",
        "fn-wa-world-collides",
        "fn-wa-world-electrical-nearby",
        "fn-wa-world-electrical-trace",
        "fn-wa-world-explode",
        "fn-wa-world-frame",
        "fn-wa-world-gravity",
        "fn-wa-world-set-gravity",
        "fn-wa-world-is-local-alliance",
        "fn-wa-world-keys",
        "fn-wa-world-networked",
        "fn-wa-world-placing",
        "fn-wa-world-pointer",
        "fn-wa-world-retreat",
        "fn-wa-world-set-retreat",
        "fn-wa-world-size",
        "fn-wa-world-sky",
        "fn-wa-world-speed",
        "fn-wa-world-set-speed",
        "fn-wa-world-trace",
        "fn-wa-world-turn-clock",
        "fn-wa-world-set-turn-clock",
        "fn-wa-world-view",
        "fn-wa-world-water",
        "fn-wa-world-wind",
        "fn-wa-world-set-wind",
        "fn-wa-world-worm-selecting",
        # wa.magnetism.*
        "fn-wa-magnetism-field",
        "fn-wa-magnetism-sample",
        # wa.keys.*
        "fn-wa-keys-watch",
        "fn-wa-keys-pressed",
        "fn-wa-keys-pressed-now",
    ],
    "sec-land": [
        "fn-wa-land-column",
        "fn-wa-land-cut",
        "fn-wa-land-solid",
        "fn-wa-land-stamp",
        "fn-wa-land-trace",
        "fn-wa-map-deal",
        "fn-wa-map-info",
        "fn-wa-map-object",
        "fn-wa-map-objects",
    ],
    "sec-weapons": [
        "fn-wa-weapons-click",
        "fn-wa-weapons-data",
        "fn-wa-weapons-fire",
        "fn-wa-weapons-fire-bullet",
        "fn-wa-weapons-hold-sheet",
        "fn-wa-weapons-launch",
        "fn-wa-weapons-notify-grant",
        "fn-wa-weapons-panel-icon",
        "fn-wa-weapons-replace",
        "fn-wa-weapons-retarget",
        "fn-wa-weapons-set-selectable",
        "fn-wa-weapons-visual",
        "fn-wa-missiles-all",
        "fn-wa-fire-repel",
        "fn-wa-fire-spawn",
    ],
    "sec-actors": [
        "fn-wa-actors-all",
        "fn-wa-actors-spawn",
        "fn-wa-cursor-spawn",
        "fn-wa-worms-all",
        "fn-wa-worms-nearest",
        "fn-wa-worms-spawn",
    ],
    "sec-objects": [
        "fn-wa-arrows-all",
        "fn-wa-arrows-spawn",
        "fn-wa-crates-all",
        "fn-wa-crates-spawn",
        "fn-wa-crates-odds",
        "fn-wa-crates-set-odds",
        "fn-wa-crates-shares",
        "fn-wa-crates-set-shares",
        "fn-wa-crates-set-drop",
        "fn-wa-graves-all",
        "fn-wa-mines-all",
        "fn-wa-mines-spawn",
        "fn-wa-oil-all",
        "fn-wa-oil-spawn",
    ],
    "sec-draw": [
        # brush pinned first (zero-allocation path vs quad)
        "fn-wa-draw-brush",
        "fn-wa-draw-quad",
        "fn-wa-draw-ribbon",
        "fn-wa-draw-trail",
        "fn-wa-draw-tiles",
        "fn-wa-draw-flakes",
        "fn-wa-draw-puffs",
        "fn-wa-draw-fraction",
        "fn-wa-draw-random",
        "fn-wa-camera-follow",
        "fn-wa-camera-look",
        "fn-wa-fog-defaults",
        "fn-wa-fog-enabled",
        "fn-wa-fog-enable",
        "fn-wa-fog-get",
        "fn-wa-fog-set",
        "fn-wa-fog-light",
        "fn-wa-fog-shade",
        "fn-wa-fog-visible",
        "fn-wa-view-disable-zoom",
        "fn-wa-view-ripple",
    ],
    "sec-hud": [
        "fn-wa-hud-fps-counter",
        "fn-wa-hud-key",
        "fn-wa-hud-line",
        "fn-wa-hud-message-top",
        "fn-wa-hud-rect",
        "fn-wa-hud-reserve",
        "fn-wa-hud-size",
        "fn-wa-hud-sprite",
        "fn-wa-hud-text",
        "fn-wa-hud-tray-add",
        "fn-wa-hud-utilities-add",
        "fn-wa-hud-window",
        "fn-wa-panel-capture",
        "fn-wa-panel-close",
        "fn-wa-panel-layout",
        "fn-wa-panel-set-layout",
        "fn-wa-panel-mouse",
        "fn-wa-panel-replace",
        "fn-wa-panel-select",
        "fn-wa-panel-stock",
    ],
    "sec-audio": [
        "fn-wa-assets-load",
        "fn-wa-music-set-pitch",
        "fn-wa-sound-ambient",
        "fn-wa-sound-loop",
        "fn-wa-sound-play",
        "fn-wa-sprites-key",
    ],
    "sec-core": [
        "fn-require",
        "fn-wa-log",
        "fn-wa-random",
        "fn-wa-sorted",
        "fn-wa-math-atan",
        "fn-wa-math-cos",
        "fn-wa-math-sin",
        "fn-wa-inventory-create",
        "fn-wa-teams-surrender",
        "fn-wa-teams-surrendered",
        "fn-wa-cpu-level",
        "fn-wa-cpu-hold",
        "fn-wa-cpu-held",
        "fn-wa-perf-enable",
    ],
}

# Bidirectional cross-links from function/member cards -> spec tables / classes / enums
SEE_ALSO_LINKS: dict[str, list[tuple[str, str]]] = {
    "fn-wa-weapons-launch": [("table-wa-weapons-launch", "Spec: Weapon launch")],
    "fn-wa-weapons-replace": [("table-wa-weapons-replace", "Spec: Weapon replace")],
    "fn-wa-weapons-data": [("table-wa-weapons-data", "Spec: Weapon data")],
    "fn-wa-weapons-fire-bullet": [("table-wa-weapons-fire-bullet", "Spec: Bullet fire")],
    "fn-wa-missiles-all": [("class-missileentity", "Class: MissileEntity")],
    "fn-wa-actors-spawn": [("table-wa-actors-spawn", "Spec: Actor spawn"), ("class-luaactor", "Class: LuaActor")],
    "fn-wa-actors-all": [("class-luaactor", "Class: LuaActor")],
    "fn-wa-cursor-spawn": [("class-luaactor", "Class: LuaActor")],
    "fn-wa-worms-all": [("class-wormentity", "Class: WormEntity")],
    "fn-wa-worms-nearest": [("class-wormentity", "Class: WormEntity")],
    "fn-wa-worms-spawn": [("class-wormentity", "Class: WormEntity")],
    "fn-wa-crates-all": [("class-worldhandle", "Class: WorldHandle"), ("enum-worldhandle-kind", "Enum: WorldHandle.kind")],
    "fn-wa-crates-spawn": [("class-worldhandle", "Class: WorldHandle")],
    "fn-wa-mines-all": [("class-worldhandle", "Class: WorldHandle")],
    "fn-wa-mines-spawn": [("class-worldhandle", "Class: WorldHandle")],
    "fn-wa-oil-all": [("class-worldhandle", "Class: WorldHandle")],
    "fn-wa-oil-spawn": [("class-worldhandle", "Class: WorldHandle")],
    "fn-wa-graves-all": [("class-worldhandle", "Class: WorldHandle")],
    "fn-wa-arrows-all": [("class-worldhandle", "Class: WorldHandle")],
    "fn-wa-arrows-spawn": [("class-worldhandle", "Class: WorldHandle")],
    "fn-wa-draw-brush": [("table-wa-draw-brush", "Spec: Brush"), ("class-brushhandle", "Class: BrushHandle")],
    "fn-wa-draw-trail": [("class-trailhandle", "Class: TrailHandle")],
    "fn-wa-draw-quad": [("enum-wa-depth", "Enum: wa.depth")],
    "fn-wa-draw-ribbon": [("enum-wa-depth", "Enum: wa.depth")],
    "fn-wa-fog-set": [("table-wa-fog-set", "Spec: Fog channels")],
    "fn-wa-fog-light": [("table-a-light", "Spec: Fog light"), ("class-lighthandle", "Class: LightHandle")],
    "fn-wa-view-ripple": [("class-ripplehandle", "Class: RippleHandle")],
    "fn-wa-hud-window": [("table-wa-hud-window", "Spec: HUD window"), ("class-windowhandle", "Class: WindowHandle")],
    "fn-wa-hud-tray-add": [("class-hudtrayentry", "Class: HudTrayEntry")],
    "fn-wa-hud-utilities-add": [("class-hudutilityentry", "Class: HudUtilityEntry")],
    "fn-wa-assets-load": [("table-wa-assets-load", "Spec: Component assets")],
    "fn-wa-sound-ambient": [("class-ambienthandle", "Class: AmbientHandle")],
    "fn-wa-sound-loop": [("class-loophandle", "Class: LoopHandle")],
    "fn-wa-sound-play": [("class-soundvoice", "Class: SoundVoice")],
    "fn-wa-inventory-create": [("class-inventorystore", "Class: InventoryStore")],
    "fn-wa-world-trace": [("table-wa-world-trace", "Spec: World sweep / overlap")],
    "fn-wa-world-collides": [("table-wa-world-trace", "Spec: World sweep / overlap")],
    "fn-wa-world-blast": [("table-wa-world-blast", "Spec: World blast & explosion")],
    "fn-wa-world-explode": [("table-wa-world-blast", "Spec: World blast & explosion")],
    "fn-wa-magnetism-field": [("table-wa-magnetism-field", "Spec: Magnetic field"), ("class-magneticfield", "Class: MagneticField")],
    "fn-wa-on-worm-message": [("enum-wa-msg", "Enum: wa.msg")],
    "fn-wa-sound-loop": [("table-wa-sound-loop", "Spec: Loop sound options")],
    "fn-wa-camera-look": [("table-wa-camera-look", "Spec: Camera look options")],
    "fn-wa-perf-enable": [("table-wa-perf-enable", "Spec: Profiler options")],
    "fn-wa-hud-message-top": [("table-wa-hud-message-top", "Spec: Top HUD message options")],
    "fn-wa-world-keys": [("fn-wa-keys-watch", "wa.keys.watch"), ("table-components-keys", "Spec: Action keys ([[components.keys]])")],
    "fn-wa-keys-watch": [("table-components-keys", "Spec: Action keys ([[components.keys]])"), ("modding-guide", "Guide: Remappable action keys"), ("fn-wa-world-keys", "wa.world.keys")],
    "fn-wa-keys-pressed": [("fn-wa-keys-watch", "wa.keys.watch"), ("table-components-keys", "Spec: Action keys ([[components.keys]])")],
    "fn-wa-keys-pressed-now": [("fn-wa-keys-watch", "wa.keys.watch"), ("table-components-keys", "Spec: Action keys ([[components.keys]])")],
    "member-wormentity-set-state": [("enum-wormentity-set-state", "Enum: WormEntity.set_state")],
    "member-luaactor-light": [("table-a-light", "Spec: Fog light")],
}

USED_BY_TARGET_MAP = {
    "wa.weapons.launch": "fn-wa-weapons-launch",
    "wa.weapons.replace": "fn-wa-weapons-replace",
    "wa.weapons.data": "fn-wa-weapons-data",
    "wa.actors.spawn": "fn-wa-actors-spawn",
    "a.light": "member-luaactor-light",
    "wa.fog.light": "fn-wa-fog-light",
    "wa.draw.brush": "fn-wa-draw-brush",
    "wa.fog.set": "fn-wa-fog-set",
    "wa.hud.window": "fn-wa-hud-window",
    "wa.weapons.fire_bullet": "fn-wa-weapons-fire-bullet",
    "wa.assets.load": "fn-wa-assets-load",
    "wa.world.trace": "fn-wa-world-trace",
    "wa.world.collides": "fn-wa-world-collides",
    "wa.world.blast": "fn-wa-world-blast",
    "wa.world.explode": "fn-wa-world-explode",
    "wa.magnetism.field": "fn-wa-magnetism-field",
    "wa.sound.loop": "fn-wa-sound-loop",
    "wa.camera.look": "fn-wa-camera-look",
    "wa.perf.enable": "fn-wa-perf-enable",
    "wa.hud.message_top": "fn-wa-hud-message-top",
    "wa.keys.watch": "fn-wa-keys-watch",
}


def inject_see_also(card_html: str, card_id: str) -> str:
    links = SEE_ALSO_LINKS.get(card_id)
    if not links:
        return card_html
    if 'class="meta-line see-also"' in card_html:
        return card_html
    link_html = " · ".join(f'<a href="#{tid}">{html_mod.escape(lbl)}</a>' for tid, lbl in links)
    block = f'<div class="meta-line see-also"><span class="meta-label">See also:</span> {link_html}</div>'
    # Insert right before closing </article>
    idx = card_html.rfind("</article>")
    assert idx != -1
    return card_html[:idx] + block + "\n  " + card_html[idx:]


def linkify_used_by(card_html: str) -> str:
    def repl(m: re.Match) -> str:
        prefix, body, suffix = m.groups()
        def sub_code(cm: re.Match) -> str:
            name = cm.group(1)
            tid = USED_BY_TARGET_MAP.get(name)
            return f'<a href="#{tid}"><code>{name}</code></a>' if tid else cm.group(0)
        return prefix + re.sub(r'<code>([^<]+)</code>', sub_code, body) + suffix

    return re.sub(
        r'(<div class="meta-line"><span class="meta-label">Used by:</span>)(.*?)(</div>)',
        repl,
        card_html,
        count=1,
        flags=re.S,
    )


# ---------------------------------------------------------------------------
# New Content Builders (wa.cpu, 3 Spec Tables, WormEntity.set_state Enum)
# ---------------------------------------------------------------------------
def build_wa_keys_cards() -> dict[str, str]:
    watch = """<article class="api-card" id="fn-wa-keys-watch" data-section="world" data-contexts="setup" data-search="wa.keys.watch registers keys outside stock wa controls for lockstep simulation reading during install. key list names virtual key hex remapkeys">
    <div class="card-head">
      <code class="sig">wa.keys.watch(key)</code>
      <a class="anchor-link" href="#fn-wa-keys-watch" title="Direct link">#</a>
    </div>
    <div class="ctx-row"><span class="ctx-badge ctx-setup" title="Runs once when the profile loads your component inside install(ctx).">Setup</span><span class="ctx-note">Top-level module load or install(ctx) only.</span></div>
    <p class="desc">Registers one key or a list of keys outside stock WA controls for lockstep-synchronized reading via <code>wa.keys.pressed</code> and <code>wa.keys.pressed_now</code>. Accepts letters, digits, <code>&quot;f1&quot;</code>..<code>&quot;f24&quot;</code>, <code>&quot;numpad0&quot;</code>..<code>&quot;numpad9&quot;</code>, <code>&quot;space&quot;</code>, <code>&quot;tab&quot;</code>, <code>&quot;enter&quot;</code>, arrows (<code>&quot;left&quot;</code>, etc.), <code>&quot;shift&quot;</code>, <code>&quot;lshift&quot;</code>, <code>&quot;ctrl&quot;</code>, <code>&quot;alt&quot;</code>, <code>&quot;mb3&quot;</code>..<code>&quot;mb5&quot;</code>, hex (<code>&quot;0x4B&quot;</code>), decimal (<code>&quot;#75&quot;</code>), or Windows virtual-key integers <code>0..255</code>. Refuses Esc, Print Screen, Windows keys, Sleep, and left/right mouse buttons. For player-remappable actions, prefer declaring <code>[[components.keys]]</code> in <code>mod.toml</code> and reading <code>ctx.key(name)</code>.</p>
    <table class="param-table">
        <thead><tr><th>Parameter</th><th>Type</th><th>Description</th></tr></thead>
        <tbody><tr>
        <td><code>key</code> <span class="tag-req">required</span></td>
        <td><code class="type-pill">string | int | (string|int)[]</code></td>
        <td>Key name, virtual-key code (<code>0..255</code>), or list of keys to watch.</td>
      </tr></tbody>
      </table><div class="return-row"><span class="meta-label">Returns:</span> <code class="type-pill">void</code></div>
    <div class="code-box">
    <div class="code-bar">
      <span>Lua</span>
      <div class="code-actions"><span class="code-src">crates/lua-host/src/api.rs</span><button type="button" class="copy-btn" data-copy>Copy</button></div>
    </div>
    <pre><code>wa.keys.watch({ &quot;f6&quot;, &quot;lshift&quot; })</code></pre>
  </div>
  </article>"""

    pressed = """<article class="api-card" id="fn-wa-keys-pressed" data-section="world" data-contexts="simulation" data-search="wa.keys.pressed returns true while the active turn player holds a watched key. synchronized lockstep remapkeys">
    <div class="card-head">
      <code class="sig">wa.keys.pressed(key)</code>
      <a class="anchor-link" href="#fn-wa-keys-pressed" title="Direct link">#</a>
    </div>
    <div class="ctx-row"><span class="ctx-badge ctx-simulation" title="Deterministic match logic: wa.on.frame, wa.on.hurt, wa.on.missile_frame, actor on() handlers, etc.">Simulation</span><span class="ctx-note">Lockstep-synchronized; same on every peer.</span></div>
    <p class="desc">Returns <code>true</code> while the player whose turn it is holds a watched key (same value on every peer and in replays). A key held when the turn starts counts only after it's released and pressed again. Reads as released while the chat box or Esc menu is open, when WA isn't the front window, or when physical keys are claimed by <code>wkRemapKeys.dll</code> (<code>RemapKeys.ini</code>). An unwatched key returns <code>false</code> and logs one warning.</p>
    <table class="param-table">
        <thead><tr><th>Parameter</th><th>Type</th><th>Description</th></tr></thead>
        <tbody><tr>
        <td><code>key</code> <span class="tag-req">required</span></td>
        <td><code class="type-pill">string | int</code></td>
        <td>Watched key name or virtual-key code (<code>0..255</code>).</td>
      </tr></tbody>
      </table><div class="return-row"><span class="meta-label">Returns:</span> <code class="type-pill">bool</code></div>
    <div class="code-box">
    <div class="code-bar">
      <span>Lua</span>
      <div class="code-actions"><span class="code-src">crates/lua-host/src/api.rs</span><button type="button" class="copy-btn" data-copy>Copy</button></div>
    </div>
    <pre><code>wa.on.frame(function()
  if wa.keys.pressed(&quot;lshift&quot;) then
    -- synchronized across all peers
  end
end)</code></pre>
  </div>
  </article>"""

    pressed_now = """<article class="api-card" id="fn-wa-keys-pressed-now" data-section="world" data-contexts="simulation" data-search="wa.keys.pressed_now returns true only on the frame a watched key went down for the active turn player. edge trigger">
    <div class="card-head">
      <code class="sig">wa.keys.pressed_now(key)</code>
      <a class="anchor-link" href="#fn-wa-keys-pressed-now" title="Direct link">#</a>
    </div>
    <div class="ctx-row"><span class="ctx-badge ctx-simulation" title="Deterministic match logic: wa.on.frame, wa.on.hurt, wa.on.missile_frame, actor on() handlers, etc.">Simulation</span><span class="ctx-note">Lockstep-synchronized; true on the press frame only.</span></div>
    <p class="desc">Returns <code>true</code> only on the single simulation frame a watched key went down for the active turn's player. Follows the same focus, chat/Esc suppression, turn-start release, and <code>RemapKeys.ini</code> rules as <code>wa.keys.pressed</code>.</p>
    <table class="param-table">
        <thead><tr><th>Parameter</th><th>Type</th><th>Description</th></tr></thead>
        <tbody><tr>
        <td><code>key</code> <span class="tag-req">required</span></td>
        <td><code class="type-pill">string | int</code></td>
        <td>Watched key name or virtual-key code (<code>0..255</code>).</td>
      </tr></tbody>
      </table><div class="return-row"><span class="meta-label">Returns:</span> <code class="type-pill">bool</code></div>
    <div class="code-box">
    <div class="code-bar">
      <span>Lua</span>
      <div class="code-actions"><span class="code-src">crates/lua-host/src/api.rs</span><button type="button" class="copy-btn" data-copy>Copy</button></div>
    </div>
    <pre><code>wa.on.frame(function()
  if wa.keys.pressed_now(&quot;f6&quot;) then
    wa.log(&quot;F6 pressed this frame&quot;)
  end
end)</code></pre>
  </div>
  </article>"""

    return {
        "fn-wa-keys-watch": watch,
        "fn-wa-keys-pressed": pressed,
        "fn-wa-keys-pressed-now": pressed_now,
    }


def build_wa_cpu_cards() -> dict[str, str]:
    level = """<article class="api-card" id="fn-wa-cpu-level" data-section="core" data-contexts="any" data-search="wa.cpu.level returns the computer ai level (1..5) picked for a computer team, or nil for a human team. team">
    <div class="card-head">
      <code class="sig">wa.cpu.level(team)</code>
      <a class="anchor-link" href="#fn-wa-cpu-level" title="Direct link">#</a>
    </div>
    <div class="ctx-row"><span class="ctx-badge ctx-any" title="Pure utilities, math, logging, and asset key lookups safe in any callback or setup.">Anywhere</span></div>
    <p class="desc">Returns the computer AI strength picked for a team (<code>1..5</code>), or <code>nil</code> for a human player team.</p>
    <table class="param-table">
        <thead><tr><th>Parameter</th><th>Type</th><th>Description</th></tr></thead>
        <tbody><tr>
        <td><code>team</code> <span class="tag-req">required</span></td>
        <td><code class="type-pill">int</code></td>
        <td>Team index <code>1..6</code> (<code>worm.team</code>)</td>
      </tr></tbody>
      </table><div class="return-row"><span class="meta-label">Returns:</span> <code class="type-pill">int | nil</code></div>
    <div class="code-box">
    <div class="code-bar">
      <span>Lua</span>
      <div class="code-actions"><span class="code-src">crates/lua-host/src/api.rs</span><button type="button" class="copy-btn" data-copy>Copy</button></div>
    </div>
    <pre><code>local lvl = wa.cpu.level(worm.team)
if lvl then
  wa.log("CPU team level " .. tostring(lvl))
end</code></pre>
  </div>
  </article>"""

    hold = """<article class="api-card" id="fn-wa-cpu-hold" data-section="core" data-contexts="simulation" data-search="wa.cpu.hold stops or resumes wa computer ai for the current turn. true stops it for the rest of the turn, skip lets it act until it would skip then stops dropping the skip, false lets it play on. resets each turn. simulation callbacks only. team mode">
    <div class="card-head">
      <code class="sig">wa.cpu.hold(team, mode)</code>
      <a class="anchor-link" href="#fn-wa-cpu-hold" title="Direct link">#</a>
    </div>
    <div class="ctx-row"><span class="ctx-badge ctx-simulation" title="Deterministic match logic: wa.on.frame, wa.on.hurt, wa.on.missile_frame, actor on() handlers, etc.">Simulation</span><span class="ctx-note">Simulation callbacks only.</span></div>
    <p class="desc">Controls WA's computer AI for the active turn: <code>true</code> stops the AI for the rest of the turn, <code>"skip"</code> lets it play until it would skip and stops it there (dropping the skip), and <code>false</code> (or <code>nil</code>) lets it play on. Every turn starts unheld.</p>
    <table class="param-table">
        <thead><tr><th>Parameter</th><th>Type</th><th>Description</th></tr></thead>
        <tbody><tr>
        <td><code>team</code> <span class="tag-req">required</span></td>
        <td><code class="type-pill">int</code></td>
        <td>Team index <code>1..6</code> (<code>worm.team</code>)</td>
      </tr><tr>
        <td><code>mode</code></td>
        <td><code class="type-pill">bool | "skip" | nil</code></td>
        <td><code>true</code> (hold), <code>"skip"</code> (hold before skip), or <code>false</code> / <code>nil</code> (release)</td>
      </tr></tbody>
      </table><div class="return-row"><span class="meta-label">Returns:</span> <code class="type-pill">void</code></div>
    <div class="code-box">
    <div class="code-bar">
      <span>Lua</span>
      <div class="code-actions"><span class="code-src">crates/lua-host/src/api.rs</span><button type="button" class="copy-btn" data-copy>Copy</button></div>
    </div>
    <pre><code>wa.on.turn_start(function(ev)
  if wa.cpu.level(ev.worm.team) then
    wa.cpu.hold(ev.worm.team, "skip")
  end
end)</code></pre>
  </div>
  </article>"""

    held = """<article class="api-card" id="fn-wa-cpu-held" data-section="core" data-contexts="any" data-search="wa.cpu.held returns true if wa computer ai for the team is currently held stopped.">
    <div class="card-head">
      <code class="sig">wa.cpu.held(team)</code>
      <a class="anchor-link" href="#fn-wa-cpu-held" title="Direct link">#</a>
    </div>
    <div class="ctx-row"><span class="ctx-badge ctx-any" title="Pure utilities, math, logging, and asset key lookups safe in any callback or setup.">Anywhere</span></div>
    <p class="desc">Returns <code>true</code> if WA's computer AI for <code>team</code> is currently held stopped (<code>mode == true</code>).</p>
    <table class="param-table">
        <thead><tr><th>Parameter</th><th>Type</th><th>Description</th></tr></thead>
        <tbody><tr>
        <td><code>team</code> <span class="tag-req">required</span></td>
        <td><code class="type-pill">int</code></td>
        <td>Team index <code>1..6</code> (<code>worm.team</code>)</td>
      </tr></tbody>
      </table><div class="return-row"><span class="meta-label">Returns:</span> <code class="type-pill">bool</code></div>
    <div class="code-box">
    <div class="code-bar">
      <span>Lua</span>
      <div class="code-actions"><span class="code-src">crates/lua-host/src/api.rs</span><button type="button" class="copy-btn" data-copy>Copy</button></div>
    </div>
    <pre><code>if wa.cpu.held(worm.team) then
  wa.log("AI held for team " .. tostring(worm.team))
end</code></pre>
  </div>
  </article>"""

    return {
        "fn-wa-cpu-level": level,
        "fn-wa-cpu-hold": hold,
        "fn-wa-cpu-held": held,
    }


NEW_SPEC_TABLES_RAW = [
    """<article class="api-card" id="table-wa-world-trace" data-contexts="simulation" data-search="wa.world.trace wa.world.collides world sweep overlap circle collision bitmap with grab ignore x0 y0 x1 y1 radius">
    <div class="card-head">
      <div>
        <code class="sig">World sweep / overlap</code>
        <span class="meta-muted">(wa.world.trace / collides)</span>
      </div>
      <a class="anchor-link" href="#table-wa-world-trace" title="Direct link">#</a>
    </div>
    <p class="desc">Collision query table passed to `wa.world.trace(spec)` (swept circle) and `wa.world.collides(spec)` (point circle overlap).</p>
    <div class="meta-line"><span class="meta-label">Used by:</span> <code>wa.world.trace</code>, <code>wa.world.collides</code></div>
    <div class="meta-line"><span class="meta-label">Source:</span> <code>crates/lua-host/src/dispatch.rs</code></div>
    <table class="param-table">
      <thead><tr><th>Key</th><th>Type</th><th>Description</th></tr></thead>
      <tbody>
        <tr><td><code>x0</code></td><td><code class="type-pill">px</code></td><td>Sweep start X (`wa.world.trace` only).</td></tr>
        <tr><td><code>y0</code></td><td><code class="type-pill">px</code></td><td>Sweep start Y (`wa.world.trace` only).</td></tr>
        <tr><td><code>x1</code></td><td><code class="type-pill">px</code></td><td>Sweep end X (`wa.world.trace` only).</td></tr>
        <tr><td><code>y1</code></td><td><code class="type-pill">px</code></td><td>Sweep end Y (`wa.world.trace` only).</td></tr>
        <tr><td><code>x</code></td><td><code class="type-pill">px</code></td><td>Circle centre X (`wa.world.collides` only).</td></tr>
        <tr><td><code>y</code></td><td><code class="type-pill">px</code></td><td>Circle centre Y (`wa.world.collides` only).</td></tr>
        <tr><td><code>radius</code> <span class="tag-req">required</span></td><td><code class="type-pill">px</code></td><td>Query circle radius in pixels.</td></tr>
        <tr><td><code>with</code></td><td><code class="type-pill">string[]</code></td><td>Target types to test. Defaults to `{ "terrain" }`.<div class="field-vals">Values: <code>terrain</code>, <code>worms</code>, <code>crates</code>, <code>oil</code>, <code>mines</code>, <code>graves</code>, <code>actors</code>, <code>missiles</code></div></td></tr>
        <tr><td><code>ignore</code></td><td><code class="type-pill">entity</code></td><td>Single worm, actor, or world handle skipped by the query.</td></tr>
        <tr><td><code>grab</code></td><td><code class="type-pill">string[]</code></td><td>Filters which Lua actor kinds match when `"actors"` is in `with`.<div class="field-vals">Values: <code>object</code>, <code>worm</code>, <code>projectile</code></div></td></tr>
      </tbody>
    </table>
  </article>""",
    """<article class="api-card" id="table-wa-world-blast" data-contexts="simulation" data-search="wa.world.blast wa.world.explode explosion crater damage radius push_pct terrain_radius owner kind id below">
    <div class="card-head">
      <div>
        <code class="sig">World blast &amp; explosion</code>
        <span class="meta-muted">(wa.world.blast / explode)</span>
      </div>
      <a class="anchor-link" href="#table-wa-world-blast" title="Direct link">#</a>
    </div>
    <p class="desc">Parameters for radial blast damage + crater cutting (`wa.world.blast`) and stock WA explosions (`wa.world.explode`).</p>
    <div class="meta-line"><span class="meta-label">Used by:</span> <code>wa.world.blast</code>, <code>wa.world.explode</code></div>
    <div class="meta-line"><span class="meta-label">Source:</span> <code>crates/lua-host/src/api.rs</code></div>
    <table class="param-table">
      <thead><tr><th>Key</th><th>Type</th><th>Description</th></tr></thead>
      <tbody>
        <tr><td><code>x</code> <span class="tag-req">required</span></td><td><code class="type-pill">px</code></td><td>Explosion centre X in pixels.</td></tr>
        <tr><td><code>y</code> <span class="tag-req">required</span></td><td><code class="type-pill">px</code></td><td>Explosion centre Y in pixels.</td></tr>
        <tr><td><code>owner</code></td><td><code class="type-pill">worm | actor | "none"</code></td><td>Attacker credited for hits (`"none"` for neutral). Defaults to the callback's worm or actor.</td></tr>
        <tr><td><code>damage</code></td><td><code class="type-pill">int</code></td><td>Peak blast damage (`0..10000`). Defaults to `90` in `blast` and `50` in `explode`.</td></tr>
        <tr><td><code>radius</code></td><td><code class="type-pill">px</code></td><td>Knockback &amp; damage falloff radius (`1..8192`, `blast` only). Default `184`.</td></tr>
        <tr><td><code>push_pct</code></td><td><code class="type-pill">int</code></td><td>Knockback scale in percent (`0..1000`, `blast` only). Default `60`.</td></tr>
        <tr><td><code>terrain_radius</code></td><td><code class="type-pill">px</code></td><td>Terrain crater cut radius (`0..200`, `blast` only). Default `90`.</td></tr>
        <tr><td><code>kind</code></td><td><code class="type-pill">string</code></td><td>Hit kind tag forwarded to `wa.on.hurt` (`blast` only).</td></tr>
        <tr><td><code>id</code></td><td><code class="type-pill">int</code></td><td>Stock explosion size/art ID (`0..10000`, `explode` only). Default `100`.</td></tr>
        <tr><td><code>below</code></td><td><code class="type-pill">bool</code></td><td>Shifts the stock explosion 1 px downward (`explode` only). Default `true`.</td></tr>
      </tbody>
    </table>
  </article>""",
    """<article class="api-card" id="table-wa-magnetism-field" data-contexts="simulation" data-search="wa.magnetism.field magnetic field source x y range strength max_force softening polarity enabled native">
    <div class="card-head">
      <div>
        <code class="sig">Magnetic field</code>
        <span class="meta-muted">(wa.magnetism.field)</span>
      </div>
      <a class="anchor-link" href="#table-wa-magnetism-field" title="Direct link">#</a>
    </div>
    <p class="desc">Spec table passed to `wa.magnetism.field(spec)`. Supply either `source` (follows an actor) or `x`/`y` (fixed point field). Max 256 active fields per match.</p>
    <div class="meta-line"><span class="meta-label">Used by:</span> <code>wa.magnetism.field</code></div>
    <div class="meta-line"><span class="meta-label">Source:</span> <code>crates/lua-host/src/magnetism.rs</code></div>
    <table class="param-table">
      <thead><tr><th>Key</th><th>Type</th><th>Description</th></tr></thead>
      <tbody>
        <tr><td><code>source</code></td><td><code class="type-pill">LuaActor</code></td><td>Live actor the field tracks (removed automatically when the actor dies; cannot be moved manually).</td></tr>
        <tr><td><code>x</code></td><td><code class="type-pill">px</code></td><td>World X for a point field (required when `source` is omitted; movable via `field:move(x, y)`).</td></tr>
        <tr><td><code>y</code></td><td><code class="type-pill">px</code></td><td>World Y for a point field (required when `source` is omitted).</td></tr>
        <tr><td><code>range</code></td><td><code class="type-pill">px</code></td><td>Effective radius in pixels. Default `170`.</td></tr>
        <tr><td><code>strength</code></td><td><code class="type-pill">number</code></td><td>Force constant (`strength / r^2` before clamping). Default `14000`.</td></tr>
        <tr><td><code>max_force</code></td><td><code class="type-pill">px/frame^2</code></td><td>Maximum acceleration cap applied by this field. Default `12`.</td></tr>
        <tr><td><code>softening</code></td><td><code class="type-pill">px</code></td><td>Minimum distance softening term to avoid singularity at the centre. Default `5`.</td></tr>
        <tr><td><code>polarity</code></td><td><code class="type-pill">enum</code></td><td>Force direction. Default `"repel"`.<div class="field-vals">Values: <code>repel</code>, <code>attract</code></div></td></tr>
        <tr><td><code>enabled</code></td><td><code class="type-pill">bool</code></td><td>Whether the field contributes to snapshots. Default `true`.</td></tr>
        <tr><td><code>native</code></td><td><code class="type-pill">bool</code></td><td>Whether WA native projectiles/mines respond to this field. Default `true`.</td></tr>
      </tbody>
    </table>
  </article>""",
    """<article class="api-card" id="table-wa-sound-loop" data-contexts="presentation" data-search="wa.sound.loop loop sound options volume pitch fade_ms">
    <div class="card-head">
      <div>
        <code class="sig">Loop sound options</code>
        <span class="meta-muted">(wa.sound.loop)</span>
      </div>
      <a class="anchor-link" href="#table-wa-sound-loop" title="Direct link">#</a>
    </div>
    <p class="desc">Optional third argument passed to `wa.sound.loop(target, path, opts)`. Client-local audio; doesn't affect the simulation.</p>
    <div class="meta-line"><span class="meta-label">Used by:</span> <code>wa.sound.loop</code></div>
    <div class="meta-line"><span class="meta-label">Source:</span> <code>crates/lua-host/src/ambient.rs</code></div>
    <table class="param-table">
      <thead><tr><th>Key</th><th>Type</th><th>Description</th></tr></thead>
      <tbody>
        <tr><td><code>volume</code></td><td><code class="type-pill">number</code></td><td>Playback volume (`0.0..1.0`). Default `1.0`.</td></tr>
        <tr><td><code>pitch</code></td><td><code class="type-pill">number</code></td><td>Pitch multiplier (`0.25..4.0`). Default `1.0`.</td></tr>
        <tr><td><code>fade_ms</code></td><td><code class="type-pill">number</code></td><td>Fade-in duration in milliseconds (`0..60000`). Default `0`.</td></tr>
      </tbody>
    </table>
  </article>""",
    """<article class="api-card" id="table-wa-camera-look" data-contexts="simulation" data-search="wa.camera.look camera look options priority fixed owner">
    <div class="card-head">
      <div>
        <code class="sig">Camera look options</code>
        <span class="meta-muted">(wa.camera.look)</span>
      </div>
      <a class="anchor-link" href="#table-wa-camera-look" title="Direct link">#</a>
    </div>
    <p class="desc">Optional third argument passed to `wa.camera.look(x, y, opts)`. Call each simulation frame you want to hold camera focus.</p>
    <div class="meta-line"><span class="meta-label">Used by:</span> <code>wa.camera.look</code></div>
    <div class="meta-line"><span class="meta-label">Source:</span> <code>crates/lua-host/src/camera.rs</code></div>
    <table class="param-table">
      <thead><tr><th>Key</th><th>Type</th><th>Description</th></tr></thead>
      <tbody>
        <tr><td><code>priority</code></td><td><code class="type-pill">int</code></td><td>Request priority (`0..13`). Default `5`.</td></tr>
        <tr><td><code>fixed</code></td><td><code class="type-pill">bool</code></td><td>If `true`, overrides priority with `-1` to lock the camera onto `(x, y)`. Default `false`.</td></tr>
        <tr><td><code>owner</code></td><td><code class="type-pill">worm | actor</code></td><td>Entity credited as the request owner for `wa.camera.follow` filtering.</td></tr>
      </tbody>
    </table>
  </article>""",
    """<article class="api-card" id="table-wa-perf-enable" data-contexts="setup,any" data-search="wa.perf.enable profiler options profile packs spikes natives every diagnostics">
    <div class="card-head">
      <div>
        <code class="sig">Profiler options</code>
        <span class="meta-muted">(wa.perf.enable)</span>
      </div>
      <a class="anchor-link" href="#table-wa-perf-enable" title="Direct link">#</a>
    </div>
    <p class="desc">Optional table passed to `wa.perf.enable(opts)` to configure diagnostic logging in `wkLua.log`. Only available in `--features diagnostics` builds.</p>
    <div class="meta-line"><span class="meta-label">Used by:</span> <code>wa.perf.enable</code></div>
    <div class="meta-line"><span class="meta-label">Source:</span> <code>crates/lua-host/src/api.rs</code></div>
    <table class="param-table">
      <thead><tr><th>Key</th><th>Type</th><th>Description</th></tr></thead>
      <tbody>
        <tr><td><code>profile</code></td><td><code class="type-pill">bool</code></td><td>Enables overall frame timing reports.</td></tr>
        <tr><td><code>packs</code></td><td><code class="type-pill">bool</code></td><td>Times each hook handler per mod and counts Lua allocations.</td></tr>
        <tr><td><code>spikes</code></td><td><code class="type-pill">bool</code></td><td>Samples slow Lua lines during frame spikes.</td></tr>
        <tr><td><code>natives</code></td><td><code class="type-pill">bool</code></td><td>Includes native engine call timings when profiling spikes.</td></tr>
        <tr><td><code>every</code></td><td><code class="type-pill">number</code></td><td>Reporting interval in seconds (`1..60`).</td></tr>
      </tbody>
    </table>
  </article>""",
    """<article class="api-card" id="table-wa-hud-message-top" data-contexts="simulation" data-search="wa.hud.message_top top hud message options to alliance coalition">
    <div class="card-head">
      <div>
        <code class="sig">Top HUD message options</code>
        <span class="meta-muted">(wa.hud.message_top)</span>
      </div>
      <a class="anchor-link" href="#table-wa-hud-message-top" title="Direct link">#</a>
    </div>
    <p class="desc">Optional audience table passed to `wa.hud.message_top(text, opts)`.</p>
    <div class="meta-line"><span class="meta-label">Used by:</span> <code>wa.hud.message_top</code></div>
    <div class="meta-line"><span class="meta-label">Source:</span> <code>crates/lua-host/src/api.rs</code></div>
    <table class="param-table">
      <thead><tr><th>Key</th><th>Type</th><th>Description</th></tr></thead>
      <tbody>
        <tr><td><code>to</code></td><td><code class="type-pill">enum</code></td><td>Target audience. Default `"all"`.<div class="field-vals">Values: <code>all</code>, <code>active</code>, <code>coalition</code></div></td></tr>
        <tr><td><code>alliance</code></td><td><code class="type-pill">int</code></td><td>Coalition colour index (`0..5`); only allowed when `to = "coalition"`.</td></tr>
      </tbody>
    </table>
  </article>""",
    """<article class="api-card" id="table-components-keys" data-contexts="setup,simulation,presentation" data-search="components.keys mod.toml action keys remappable key label description default ctx.key ctx.key_now ctx.key_label wormbench.toml">
    <div class="card-head">
      <div>
        <code class="sig">Action keys</code>
        <span class="meta-muted">([[components.keys]])</span>
      </div>
      <a class="anchor-link" href="#table-components-keys" title="Direct link">#</a>
    </div>
    <p class="desc">Declares remappable synchronized action keys in `mod.toml` (up to 256 action slots per match, allocated in install order). Inside `install(ctx)`, read `ctx.key(name)` and `ctx.key_now(name)` in simulation (`TAG_ACTION_BANK`, replay v8 `[acts]`), and format HUD prompts with `ctx.key_label(name)` (visual only; never branch simulation on it). Players remap locally in the loader's Keybinds page or `[keys."&lt;component_id&gt;"]` in `WormBench/wormbench.toml`. Physical keys claimed by `RemapKeys.ini` are suppressed; probe availability on older DLLs with `pcall(ctx.key_label, name)`.</p>
    <div class="meta-line"><span class="meta-label">Used by:</span> <code>mod.toml</code>, <code>wa.keys.watch</code>, <a href="#modding-guide">Modding Guide</a></div>
    <div class="meta-line"><span class="meta-label">Source:</span> <code>crates/weapons + crates/lua-host + engine/sync.rs</code></div>
    <table class="param-table">
      <thead><tr><th>Key</th><th>Type</th><th>Description</th></tr></thead>
      <tbody>
        <tr><td><code>key</code> <span class="tag-req">required</span></td><td><code class="type-pill">string</code></td><td>Action identifier (`a..z`, `0..9`, `_`), unique within the component. Passed to `ctx.key(name)`, `ctx.key_now(name)`, and `ctx.key_label(name)`.</td></tr>
        <tr><td><code>label</code> <span class="tag-req">required</span></td><td><code class="type-pill">string</code></td><td>Short display name shown on the loader's Keybinds page.</td></tr>
        <tr><td><code>description</code></td><td><code class="type-pill">string</code></td><td>Optional description shown on the loader's Keybinds page.</td></tr>
        <tr><td><code>default</code> <span class="tag-req">required</span></td><td><code class="type-pill">string | int</code></td><td>Default physical key name (e.g. `"shift"`, `"f6"`, `"space"`), hex (`"0x4B"`), decimal (`"#75"`), or virtual-key code `0..255`. Refuses Esc, Print Screen, Windows keys, Sleep, and left/right mouse buttons.</td></tr>
      </tbody>
    </table>
  </article>""",
]

NEW_ENUM_SET_STATE = """<article class="api-card" id="enum-wormentity-set-state" data-contexts="simulation" data-search="wormentity.set_state valid state strings accepted by worm:set_state standing falling bungee tumbling teleporting">
    <div class="card-head">
      <code class="sig">WormEntity.set_state</code>
      <span class="count-pill">5 values</span>
    </div>
    <p class="desc">The 5 state names accepted by <code>worm:set_state(name)</code> (simulation callbacks only). Read-only inspection labels live in <a href="#enum-wormentity-state-label"><code>WormEntity.state_label</code></a>.</p>
    <table class="param-table">
      <thead><tr><th>Name</th><th>Value</th><th>Description</th></tr></thead>
      <tbody>
        <tr><td><code>standing</code></td><td><code>standing</code></td><td>Idle standing on terrain (WA 3.8.1 state 0x65).</td></tr>
        <tr><td><code>falling</code></td><td><code>falling</code></td><td>Airborne fall state (WA 3.8.1 state 0x7E).</td></tr>
        <tr><td><code>bungee</code></td><td><code>bungee</code></td><td>Bungee suspension state (WA 3.8.1 state 0x7C).</td></tr>
        <tr><td><code>tumbling</code></td><td><code>tumbling</code></td><td>Airborne tumbling state (WA 3.8.1 state 0x7F).</td></tr>
        <tr><td><code>teleporting</code></td><td><code>teleporting</code></td><td>Stock teleport vanishing animation (WA 3.8.1 state 0x6F).</td></tr>
      </tbody>
    </table>
  </article>"""


# ---------------------------------------------------------------------------
# Text & Subtable Helpers
# ---------------------------------------------------------------------------
def convert_inline_backticks(fragment: str) -> str:
    parts = re.split(r"(<[^>]+>)", fragment)
    in_code = 0
    in_pre = 0
    out = []
    for part in parts:
        if part.startswith("<"):
            lower = part.lower()
            if lower.startswith("<pre"):
                in_pre += 1
            elif lower.startswith("</pre"):
                in_pre = max(0, in_pre - 1)
            elif lower.startswith("<code"):
                in_code += 1
            elif lower.startswith("</code"):
                in_code = max(0, in_code - 1)
            out.append(part)
        else:
            if in_code == 0 and in_pre == 0 and "`" in part:
                part = re.sub(r"`([^`\n]+)`", r"<code>\1</code>", part)
            out.append(part)
    return "".join(out)


class TreeNode:
    def __init__(self, full_key: str, short_key: str):
        self.full_key = full_key
        self.short_key = short_key
        self.tags_html = ""
        self.type_html = '<code class="type-pill">table</code>'
        self.desc_html = ""
        self.has_row = False
        self.children: list["TreeNode"] = []
        self.child_map: dict[str, "TreeNode"] = {}

    def get_or_add(self, part: str, full_path: str) -> "TreeNode":
        if part not in self.child_map:
            node = TreeNode(full_path, part)
            self.child_map[part] = node
            self.children.append(node)
        return self.child_map[part]

    def total_descendants(self) -> int:
        count = 0
        for ch in self.children:
            count += (1 + ch.total_descendants()) if ch.children else 1
        return count

    def all_search_terms(self) -> str:
        terms = [self.full_key, self.short_key]
        plain_desc = re.sub(r"<[^>]+>", " ", self.desc_html)
        terms.append(plain_desc)
        for ch in self.children:
            terms.append(ch.all_search_terms())
        return " ".join(t for t in terms if t).lower()


def parse_spec_rows(tbody_html: str) -> list[dict]:
    rows = []
    for rm in re.finditer(r"<tr>(.*?)</tr>", tbody_html, re.S):
        row_inner = rm.group(1)
        if 'class="tag-gone"' in row_inner:
            continue
        tds = re.findall(r"<td>(.*?)</td>", row_inner, re.S)
        if len(tds) != 3:
            raise ValueError(f"Unexpected td count ({len(tds)}) in spec table row: {row_inner[:120]}")
        td0, td1, td2 = tds
        km = re.match(r"\s*<code>([^<]+)</code>\s*(.*)", td0, re.S)
        if not km:
            raise ValueError(f"Could not extract field key from td0: {td0[:120]}")
        key = html_mod.unescape(km.group(1).strip())
        tags = km.group(2).strip()
        desc = convert_inline_backticks(td2.strip())
        rows.append({"key": key, "tags": tags, "type_html": td1.strip(), "desc_html": desc})
    return rows


def render_leaf_row(node: TreeNode, use_short: bool = True) -> str:
    label = node.short_key if use_short else node.full_key
    tags = f" {node.tags_html}" if node.tags_html else ""
    search_val = html_mod.escape(
        (node.full_key + " " + re.sub(r"<[^>]+>", " ", node.desc_html)).lower(),
        quote=True,
    )
    return (
        f'<tr data-key="{html_mod.escape(node.full_key, quote=True)}" data-row-search="{search_val}">'
        f'<td><code title="{html_mod.escape(node.full_key, quote=True)}">{html_mod.escape(label)}</code>{tags}</td>'
        f"<td>{node.type_html}</td>"
        f"<td>{node.desc_html}</td>"
        f"</tr>"
    )


def render_subtable_node(node: TreeNode, depth: int = 0) -> str:
    leaf_children = [ch for ch in node.children if not ch.children]
    sub_children = [ch for ch in node.children if ch.children]
    total_cnt = node.total_descendants()
    tags = f" {node.tags_html}" if node.tags_html else ""
    desc_inline = re.sub(r"<[^>]+>", "", node.desc_html).strip()
    desc_snippet = f'<span class="subtable-desc">{node.desc_html}</span>' if desc_inline else ""
    search_attr = html_mod.escape(node.all_search_terms(), quote=True)
    full_esc = html_mod.escape(node.full_key, quote=True)

    parts = [
        f'<details class="subtable-group" data-subtable-path="{full_esc}" data-key="{full_esc}" data-subtable-search="{search_attr}">',
        "<summary>",
        f'<span class="subtable-summary-main">'
        f'<span class="subtable-arrow" aria-hidden="true">&#9656;</span>'
        f'<code class="subtable-name">{html_mod.escape(node.full_key)}</code>'
        f'<span class="subtable-braces"> = {{ ... }}</span>'
        f"{tags}"
        f'<span class="subtable-meta">{total_cnt} fields</span>'
        f"</span>",
        f"{desc_snippet}",
        "</summary>",
        '<div class="subtable-body">',
    ]
    if leaf_children:
        parts.append(
            '<table class="param-table subtable-leaf-table">'
            "<thead><tr><th>Key</th><th>Type</th><th>Description</th></tr></thead>"
            "<tbody>"
            + "".join(render_leaf_row(ch, use_short=True) for ch in leaf_children)
            + "</tbody></table>"
        )
    for sub in sub_children:
        parts.append(render_subtable_node(sub, depth + 1))
    parts.append("</div></details>")
    return "\n".join(parts)


def transform_spec_table_card(card_html: str) -> str:
    card_html = re.sub(
        r'(<p class="desc">)(.*?)(</p>)',
        lambda m: m.group(1) + convert_inline_backticks(m.group(2)) + m.group(3),
        card_html,
        flags=re.S,
    )
    # P1: Fix stale/vague Spec Table source citations
    card_html = card_html.replace(
        "<code>WormBench verb reference</code>",
        "<code>crates/lua-host/src/hud_window.rs</code>",
    )
    card_html = card_html.replace(
        "<code>0.9.11 release verb list (`spec/verbs 9.11 api 4.0.txt`)</code>",
        "<code>crates/lua-host/src/light.rs</code>",
    ) if 'id="table-a-light"' in card_html else card_html.replace(
        "<code>0.9.11 release verb list (`spec/verbs 9.11 api 4.0.txt`)</code>",
        "<code>crates/lua-host/src/api.rs</code>",
    )
    card_html = linkify_used_by(card_html)
    card_html = apply_wording_rules(card_html)

    id_m = re.search(r'id="(table-[^"]+)"', card_html)
    tid = id_m.group(1) if id_m else ""
    table_m = re.search(
        r'<table class="param-table">\s*<thead>.*?</thead>\s*<tbody>(.*?)</tbody>\s*</table>',
        card_html,
        re.S,
    )
    if not table_m:
        return card_html

    rows = parse_spec_rows(table_m.group(1))
    root = TreeNode("", "")
    for row in rows:
        parts = row["key"].split(".")
        cur = root
        for i, part in enumerate(parts):
            cur = cur.get_or_add(part, ".".join(parts[: i + 1]))
        cur.tags_html = row["tags"]
        cur.type_html = row["type_html"]
        cur.desc_html = row["desc_html"]
        cur.has_row = True

    top_leaves = [ch for ch in root.children if not ch.children]
    top_subs = [ch for ch in root.children if ch.children]

    all_terms = root.all_search_terms()
    card_html = re.sub(
        r'data-search="([^"]*)"',
        lambda m: f'data-search="{html_mod.escape((m.group(1) + " " + all_terms).strip(), quote=True)}"',
        card_html,
        count=1,
    )

    table_pattern = re.compile(
        r'<table class="param-table">\s*<thead>.*?</thead>\s*<tbody>.*?</tbody>\s*</table>',
        re.S,
    )

    if not top_subs:
        new_tbody = "".join(render_leaf_row(ch, use_short=False) for ch in top_leaves)
        replacement = (
            '<table class="param-table">'
            "<thead><tr><th>Key</th><th>Type</th><th>Description</th></tr></thead>"
            f"<tbody>{new_tbody}</tbody></table>"
        )
        return table_pattern.sub(lambda _: replacement, card_html, count=1)

    rendered_parts = [
        f'<div class="subtable-toolbar">'
        f'<span class="subtable-toolbar-info"><strong>{len(rows)}</strong> total keys · <strong>{len(top_subs)}</strong> top-level subtables (click any subtable to expand)</span>'
        f'<div class="subtable-toolbar-actions">'
        f'<button type="button" class="wiki-btn-sm" data-expand-table="{tid}">Expand all</button>'
        f'<button type="button" class="wiki-btn-sm" data-collapse-table="{tid}">Collapse all</button>'
        f"</div></div>"
    ]
    if top_leaves:
        rendered_parts.append(
            '<table class="param-table">'
            "<thead><tr><th>Key</th><th>Type</th><th>Description</th></tr></thead>"
            "<tbody>"
            + "".join(render_leaf_row(ch, use_short=False) for ch in top_leaves)
            + "</tbody></table>"
        )
    rendered_parts.append('<div class="subtables-wrap">')
    for sub in top_subs:
        rendered_parts.append(render_subtable_node(sub, 0))
    rendered_parts.append("</div>")

    replacement = "\n".join(rendered_parts)
    return table_pattern.sub(lambda _: replacement, card_html, count=1)


# ---------------------------------------------------------------------------
# P0 / P1 / P2 Fixes (API 5 IDs, Spawn Ranges, Source Citations, wording.md)
# ---------------------------------------------------------------------------
def apply_p0_p1_card_fixes(card_html: str, card_id: str) -> str:
    # P0: Fix API 2 bare weapon names in examples and descriptions
    if card_id == "fn-wa-weapons-replace":
        card_html = card_html.replace('copy_from = &quot;bazooka&quot;', 'copy_from = &quot;stock.bazooka&quot;')
    elif card_id == "fn-wa-weapons-retarget":
        card_html = card_html.replace('weapon = &quot;bazooka&quot;', 'weapon = &quot;stock.bazooka&quot;')
    elif card_id == "fn-wa-weapons-fire":
        card_html = card_html.replace('weapon = &quot;baseball_bat&quot;', 'weapon = &quot;stock.baseball_bat&quot;')
    elif card_id == "fn-wa-weapons-click":
        card_html = card_html.replace('weapon = &quot;sheep_strike&quot;', 'weapon = &quot;stock.sheep_strike&quot;')
    elif card_id == "fn-wa-weapons-notify-grant":
        card_html = card_html.replace('weapon = &quot;grenade&quot;', 'weapon = &quot;stock.grenade&quot;')
    elif card_id == "fn-wa-weapons-visual":
        card_html = card_html.replace('wa.weapons.visual(&quot;bazooka&quot;)', 'wa.weapons.visual(&quot;stock.bazooka&quot;)')
        card_html = card_html.replace("Returns presentation art for a weapon:", "Returns visual art for a weapon:")
    elif card_id == "fn-wa-inventory-create":
        card_html = card_html.replace(
            '{ &quot;bazooka&quot;, &quot;grenade&quot; }',
            '{ &quot;stock.bazooka&quot;, &quot;stock.grenade&quot; }',
        )
    elif card_id in ("member-inventorystore-get", "member-inventorystore-set"):
        card_html = card_html.replace('&quot;bazooka&quot;', '&quot;stock.bazooka&quot;')
    elif card_id == "member-inventorystore-remove":
        card_html = card_html.replace('&quot;grenade&quot;', '&quot;stock.grenade&quot;')
    elif card_id == "member-wormentity-weapon":
        card_html = card_html.replace('Stock weapon name, like &quot;bazooka&quot;', 'Equipped weapon ID, like <code>&quot;stock.bazooka&quot;</code> or <code>&quot;px.javelin&quot;</code>.')
    elif card_id == "member-missileentity-weapon":
        card_html = card_html.replace('Firing weapon ID, like &quot;bazooka&quot;', 'Firing weapon ID, like <code>&quot;stock.bazooka&quot;</code> or <code>&quot;px.javelin&quot;</code>.')

    # P1: wa.worms.spawn ranges (team 1..6, health 1..1000) & wa.draw.random description
    if card_id == "fn-wa-worms-spawn":
        card_html = card_html.replace(
            "{ team, x, y, name, health }",
            "{ team (1..6), x, y, name = &quot;Worm&quot;, health = 100 (1..1000) }",
        )
    elif card_id == "fn-wa-draw-random":
        card_html = re.sub(
            r'(<p class="desc">).*?(</p>)',
            r'\1Returns a client-local random float in <code>[0.0, 1.0)</code> for visual effects from any callback. Doesn&#39;t advance the lockstep RNG.\2',
            card_html,
            count=1,
            flags=re.S,
        )

    return card_html


def apply_wording_rules(fragment: str) -> str:
    """Apply docs/agent/wording.md rules to HTML prose without touching <pre><code> blocks."""
    # Fix non-contractions & stale phrases outside <pre>...</pre>
    chunks = re.split(r'(<pre>.*?</pre>)', fragment, flags=re.S)
    out = []
    for chunk in chunks:
        if chunk.startswith("<pre>"):
            out.append(chunk)
            continue

        # 1. Remove historical "Post-1.0 DLL builds only..." sentences
        chunk = re.sub(r'\s*Post-1\.0 DLL builds only[;:][^.<]*(?:<[^>]+>[^.<]*)*\.', '', chunk)
        chunk = re.sub(r'\s*post-1\.0 dll builds only[;:][^.<]*\.', '', chunk)

        # 2. Replace generic "says what" / "gives" / "and the rest"
        chunk = chunk.replace("says what hides ", "controls what hides ")
        chunk = chunk.replace("gives the room back", "releases the reserved space")
        chunk = chunk.replace("dead target gives a handle that does nothing", "dead target returns a handle that does nothing")
        chunk = chunk.replace("and the rest of the HUD", "and other HUD elements")
        chunk = chunk.replace("and the rest of the hud", "and other hud elements")

        # 3. Drop "WA's own" / "WA own"
        chunk = chunk.replace("WA&#39;s own ", "stock ")
        chunk = chunk.replace("WA's own ", "stock ")

        # 4. Contextual replacement of repetitive "Presentation only"
        chunk = chunk.replace("Presentation only; physics and collisions still run.", "Visual only; physics and collisions still run.")
        chunk = chunk.replace("presentation only; physics and collisions still run.", "visual only; physics and collisions still run.")
        chunk = chunk.replace("Presentation only; safe in any callback.", "Visual only; doesn't affect the simulation (safe in any callback).")
        chunk = chunk.replace("presentation only; safe in any callback.", "visual only; doesn't affect the simulation (safe in any callback).")
        chunk = chunk.replace("Presentation only; any callback.", "Visual only; doesn't affect the simulation (safe in any callback).")
        chunk = chunk.replace("presentation only; any callback.", "visual only; doesn't affect the simulation (safe in any callback).")
        chunk = chunk.replace("Presentation only. ", "Visual only; doesn't affect the simulation. ")
        chunk = chunk.replace("Presentation only.", "Visual only; doesn't affect the simulation.")
        chunk = chunk.replace("presentation only.", "visual only; doesn't affect the simulation.")
        chunk = chunk.replace("Presentation only;", "Client-local;")
        chunk = chunk.replace("presentation only;", "client-local;")
        chunk = chunk.replace("Presentation only:", "Client-local:")
        chunk = chunk.replace("presentation only:", "client-local:")
        chunk = chunk.replace("Presentation only,", "Visual only;")
        chunk = chunk.replace("presentation only,", "visual only;")
        chunk = chunk.replace("Presentation only ", "Client-local ")
        chunk = chunk.replace("presentation only ", "client-local ")

        # 5. Contractions everywhere in prose
        chunk = re.sub(r'\bDo not\b', "Don't", chunk)
        chunk = re.sub(r'\bdo not\b', "don't", chunk)
        chunk = re.sub(r'\bDoes not\b', "Doesn't", chunk)
        chunk = re.sub(r'\bdoes not\b', "doesn't", chunk)
        chunk = re.sub(r'\bIs not\b', "Isn't", chunk)
        chunk = re.sub(r'\bis not\b', "isn't", chunk)
        chunk = re.sub(r'\bCannot\b', "Can't", chunk)
        chunk = re.sub(r'\bcannot\b', "can't", chunk)
        chunk = re.sub(r'\bWill not\b', "Won't", chunk)
        chunk = re.sub(r'\bwill not\b', "won't", chunk)

        out.append(chunk)
    return "".join(out)


def clean_prose_backticks(section_html: str) -> str:
    section_html = re.sub(
        r'(<p class="(?:desc|section-desc)">)(.*?)(</p>)',
        lambda m: m.group(1) + convert_inline_backticks(m.group(2)) + m.group(3),
        section_html,
        flags=re.S,
    )
    section_html = re.sub(
        r'(<tr>\s*<td>.*?</td>\s*<td>.*?</td>\s*<td>)(.*?)(</td>\s*</tr>)',
        lambda m: m.group(1) + convert_inline_backticks(m.group(2)) + m.group(3),
        section_html,
        flags=re.S,
    )
    return section_html


# ---------------------------------------------------------------------------
# Extract Sections & Apply Updates
# ---------------------------------------------------------------------------
main_m = re.search(r'<main class="main">(.*?)</main>', raw, re.S)
assert main_m, "Could not find main"
main_inner = main_m.group(1)

contexts_idx = main_inner.find('<section class="doc-section" id="contexts">')
classes_idx = main_inner.find('<section class="doc-section" id="classes">')
tables_idx = main_inner.find('<section class="doc-section" id="tables">')
enums_idx = main_inner.find('<section class="doc-section" id="enums">')
assert min(contexts_idx, classes_idx, tables_idx, enums_idx) != -1

# 1. Process the 10 API function sections (keep exact section labels & order; sort inside)
fn_and_ctx_raw = clean_prose_backticks(main_inner[contexts_idx:classes_idx])
raw_sec_blocks = re.findall(
    r'(<section class="doc-section" id="([^"]+)">.*?</section>)',
    fn_and_ctx_raw,
    re.S,
)
assert len(raw_sec_blocks) == 11, f"Expected contexts + 10 fn sections, got {len(raw_sec_blocks)}"

# Replace #contexts with updated 6-phase guide (Draw vs HUD separated!)
contexts_html = """<section class="doc-section doc-view" id="contexts" data-view-id="contexts" data-view-title="Execution Contexts">
        <div class="section-header">
          <h2>Where Can Code Run? (Execution Contexts)</h2>
          <p class="section-desc">
            Worms Armageddon is lockstep-deterministic. Every API call belongs to an execution phase —
            <code>wa.on.draw</code> (world-space) and <code>wa.on.hud</code> (screen-space) have separate engine gates.
          </p>
        </div>
        <div class="ctx-guide-grid">
          <div class="ctx-guide-card">
            <div class="ctx-guide-head"><span class="ctx-badge ctx-setup">Setup</span><strong>Setup — install(ctx)</strong></div>
            <p>Runs once when the profile loads your component inside <code>install(ctx)</code>.</p>
            <div class="ctx-guide-meta"><strong>Runs in:</strong> Top-level load or <code>install(ctx)</code></div>
            <div class="ctx-guide-meta"><strong>Watch out:</strong> Do not register hooks or replace weapons mid-frame inside simulation, draw, or HUD callbacks.</div>
          </div>
          <div class="ctx-guide-card">
            <div class="ctx-guide-head"><span class="ctx-badge ctx-simulation">Simulation</span><strong>Simulation Callbacks</strong></div>
            <p>Deterministic match logic: <code>wa.on.frame</code>, <code>wa.on.hurt</code>, <code>wa.on.missile_frame</code>, actor <code>on()</code> handlers, etc.</p>
            <div class="ctx-guide-meta"><strong>Runs in:</strong> Simulation hooks and actor/cursor/weapon callbacks</div>
            <div class="ctx-guide-meta"><strong>Watch out:</strong> Never call from <code>wa.on.draw</code> or <code>wa.on.hud</code> — mutating game state during render breaks determinism.</div>
          </div>
          <div class="ctx-guide-card">
            <div class="ctx-guide-head"><span class="ctx-badge ctx-draw">Draw</span><strong>Draw Only (World Space)</strong></div>
            <p>Per-frame GPU drawing in world pixels inside <code>wa.on.draw</code>. Read-only with respect to gameplay state.</p>
            <div class="ctx-guide-meta"><strong>Runs in:</strong> <code>wa.on.draw</code> (plus shared draw/HUD readers marked Draw + HUD)</div>
            <div class="ctx-guide-meta"><strong>Watch out:</strong> Draw-only verbs error inside <code>wa.on.hud</code>, simulation ticks, and <code>install(ctx)</code>.</div>
          </div>
          <div class="ctx-guide-card">
            <div class="ctx-guide-head"><span class="ctx-badge ctx-hud">HUD</span><strong>HUD Only (Screen Space)</strong></div>
            <p>Per-frame screen-space overlays, panel mouse queries, and key checks inside <code>wa.on.hud</code>.</p>
            <div class="ctx-guide-meta"><strong>Runs in:</strong> <code>wa.on.hud</code> (plus shared draw/HUD readers marked Draw + HUD)</div>
            <div class="ctx-guide-meta"><strong>Watch out:</strong> HUD-only verbs (like <code>wa.hud.line</code>, <code>wa.panel.mouse</code>) error inside <code>wa.on.draw</code>.</div>
          </div>
          <div class="ctx-guide-card">
            <div class="ctx-guide-head"><span class="ctx-badge ctx-presentation">Presentation</span><strong>Presentation (Client-Local)</strong></div>
            <p>Visual, camera, audio, or persistent HUD state that never affects simulation and cannot be read back to desync peers.</p>
            <div class="ctx-guide-meta"><strong>Runs in:</strong> Any callback (local client only; never synced)</div>
            <div class="ctx-guide-meta"><strong>Watch out:</strong> Do not branch simulation logic on local presentation state like zoom or screen size.</div>
          </div>
          <div class="ctx-guide-card">
            <div class="ctx-guide-head"><span class="ctx-badge ctx-any">Anywhere</span><strong>Anywhere</strong></div>
            <p>Pure utilities, math, logging, CPU/team queries, and asset lookups safe in any callback or setup.</p>
            <div class="ctx-guide-meta"><strong>Runs in:</strong> <code>install(ctx)</code>, simulation callbacks, <code>wa.on.draw</code>, <code>wa.on.hud</code></div>
            <div class="ctx-guide-meta"><strong>Watch out:</strong> None — safe in every execution phase.</div>
          </div>
        </div>
      </section>"""

cpu_cards = build_wa_cpu_cards()
keys_cards = build_wa_keys_cards()

TURN_LIFECYCLE_HTML = """<div class="lifecycle-box">
          <div class="lifecycle-title">One Turn Lifecycle (Execution Order)</div>
          <div class="lifecycle-flow">
            <a class="lc-node" href="#fn-wa-on-turn-start"><code>turn_start</code></a>
            <span class="lc-arrow">&rarr;</span>
            <span class="lc-group">
              <span class="lc-group-label">Per simulation frame:</span>
              <a class="lc-node" href="#fn-wa-on-frame"><code>frame</code></a>
              <a class="lc-node" href="#fn-wa-on-worm-message"><code>worm_message</code></a>
              <a class="lc-node" href="#fn-wa-on-missile-frame"><code>missile_frame</code></a>
              <a class="lc-node" href="#fn-wa-on-contact"><code>contact</code></a>
              <a class="lc-node" href="#fn-wa-on-hurt"><code>hurt</code></a>
              <a class="lc-node" href="#fn-wa-on-death"><code>death</code></a>
            </span>
            <span class="lc-arrow">&rarr;</span>
            <a class="lc-node" href="#fn-wa-on-turn-retreat"><code>turn_retreat</code></a>
            <span class="lc-arrow">&rarr;</span>
            <a class="lc-node" href="#fn-wa-on-turn-end"><code>turn_end</code></a>
            <span class="lc-arrow">&rarr;</span>
            <a class="lc-node" href="#fn-wa-on-turn-cleanup"><code>turn_cleanup</code></a>
          </div>
          <div class="lifecycle-render">
            <strong>Client render loop (read-only, every rendered frame):</strong>
            <a class="lc-node" href="#fn-wa-on-draw"><code>wa.on.draw</code> (world space)</a>
            &rarr;
            <a class="lc-node" href="#fn-wa-on-hud"><code>wa.on.hud</code> (screen space)</a>
          </div>
        </div>"""

sorted_fn_sections: list[tuple[str, str, str, list[tuple[str, str, str]]]] = []
total_fn_count = 0

for sec_html, sid in raw_sec_blocks[1:]:
    h2_m = re.search(r'<h2>(.*?)\s*<span class="count-pill">[^<]*</span></h2>', sec_html)
    stitle_html = h2_m.group(1) if h2_m else sid
    stitle_plain = re.sub(r"<[^>]+>", "", stitle_html).strip()
    sdesc_m = re.search(r'<p class="section-desc">(.*?)</p>', sec_html, re.S)
    sdesc = sdesc_m.group(1).strip() if sdesc_m else ""

    # Parse all cards in this section
    cards_by_id: dict[str, str] = {}
    for cm in re.finditer(r'<article class="api-card" id="(fn-[^"]+)"[^>]*>.*?</article>', sec_html, re.S):
        fid = cm.group(1)
        card = apply_fn_context_overrides(cm.group(0), fid)
        card = apply_p0_p1_card_fixes(card, fid)
        card = apply_wording_rules(card)
        card = inject_see_also(card, fid)
        cards_by_id[fid] = card

    if sid == "sec-world":
        for fid, c_html in keys_cards.items():
            c_html = apply_wording_rules(c_html)
            cards_by_id[fid] = inject_see_also(c_html, fid)
    elif sid == "sec-core":
        for fid, c_html in cpu_cards.items():
            c_html = apply_wording_rules(c_html)
            cards_by_id[fid] = inject_see_also(c_html, fid)

    # Sort according to SECTION_FN_ORDER, preserving any unlisted cards alphabetically
    order_list = SECTION_FN_ORDER.get(sid, [])
    rank_map = {fid: idx for idx, fid in enumerate(order_list)}
    sorted_ids = sorted(cards_by_id.keys(), key=lambda fid: (rank_map.get(fid, 10_000), fid))

    sorted_cards_html: list[str] = []
    nav_leaves: list[tuple[str, str, str]] = []  # (fid, label, contexts)
    for fid in sorted_ids:
        c_html = cards_by_id[fid]
        sorted_cards_html.append(c_html)
        sig_m = re.search(r'<code class="sig">([^<]+)</code>', c_html)
        sig_text = sig_m.group(1) if sig_m else fid
        # Compact sidebar label: fn_name()
        fn_name = sig_text.split("(", 1)[0].strip()
        leaf_label = f"{fn_name}()" if "(" in sig_text else fn_name
        ctx_m = re.search(r'data-contexts="([^"]*)"', c_html)
        ctxs = ctx_m.group(1) if ctx_m else "any"
        nav_leaves.append((fid, leaf_label, ctxs))

    total_fn_count += len(sorted_cards_html)
    extra_top = TURN_LIFECYCLE_HTML if sid == "sec-hooks" else ""

    sec_view_html = apply_wording_rules(f"""<section class="doc-section doc-view" id="{sid}" data-view-id="{sid}" data-view-title="{html_mod.escape(stitle_plain, quote=True)}">
        <div class="section-header">
          <h2>{stitle_html} <span class="count-pill">{len(sorted_cards_html)}</span></h2>
          <p class="section-desc">{sdesc}</p>
        </div>
        {extra_top}
        <div class="cards-grid">{chr(10).join(sorted_cards_html)}</div>
      </section>""")
    sorted_fn_sections.append((sec_view_html, sid, stitle_html, nav_leaves))


# 2. Classes header + 17 individual class sections
classes_raw = apply_class_context_overrides(clean_prose_backticks(main_inner[classes_idx:tables_idx]))
class_blocks = re.findall(
    r'(<section class="doc-section class-section" id="(class-[^"]+)">.*?</section>)',
    classes_raw,
    re.S,
)
assert len(class_blocks) == 17, f"Expected 17 classes, got {len(class_blocks)}"

class_index_rows = []
class_views: list[tuple[str, str, str]] = []
class_nav_leaves: list[tuple[str, str, str]] = []

for c_html, cid in class_blocks:
    # Fix P0/P1/P2 on member cards & add See also links
    def fix_member(mm: re.Match) -> str:
        m_html = apply_p0_p1_card_fixes(mm.group(0), mm.group(1))
        m_html = apply_wording_rules(m_html)
        return inject_see_also(m_html, mm.group(1))

    c_html = re.sub(
        r'<article class="api-card member-card" id="(member-[^"]+)"[^>]*>.*?</article>',
        fix_member,
        c_html,
        flags=re.S,
    )
    c_html = apply_wording_rules(c_html)
    title_m = re.search(r'<h2><code>([^<]+)</code>\s*<span class="count-pill">([^<]+)</span></h2>', c_html)
    cname = title_m.group(1) if title_m else cid
    ccount = title_m.group(2) if title_m else ""
    cnt_num = re.search(r'(\d+)', ccount).group(1) if re.search(r'(\d+)', ccount) else ""
    desc_m = re.search(r'<p class="section-desc">(.*?)</p>', c_html, re.S)
    cdesc = desc_m.group(1).strip() if desc_m else ""
    ctx_row_m = re.search(r'<div class="ctx-row">.*?</div>', c_html, re.S)
    cbadges = ctx_row_m.group(0) if ctx_row_m else ""
    class_ctxs = ",".join(CLASS_CONTEXT_OVERRIDES.get(cid, ["simulation"]))

    class_index_rows.append(
        f'<tr>'
        f'<td><a href="#{cid}"><code>{cname}</code></a></td>'
        f'<td>{ccount}</td>'
        f'<td>{cbadges}</td>'
        f'<td>{cdesc}</td>'
        f'</tr>'
    )
    class_nav_leaves.append((cid, f"{cname} ({cnt_num})" if cnt_num else cname, class_ctxs))

    c_html_view = c_html.replace(
        '<section class="doc-section class-section"',
        f'<section class="doc-section class-section doc-view" data-view-id="{cid}" data-view-title="{html_mod.escape(cname, quote=True)}"',
        1,
    )
    breadcrumb = '<div class="view-breadcrumb"><a href="#classes">&larr; All Classes &amp; Handles</a></div>\n'
    c_html_view = c_html_view.replace('<div class="section-header">', breadcrumb + '<div class="section-header">', 1)
    class_views.append((c_html_view, cid, cname))

classes_index_html = f"""<section class="doc-section doc-view" id="classes" data-view-id="classes" data-view-title="Classes &amp; Handles">
        <div class="section-header">
          <h2>Classes &amp; Handles <span class="count-pill">{len(class_blocks)} classes</span></h2>
          <p class="section-desc">Object handles returned by spawns, queries, and event payloads. Select any class below to view its properties and methods.</p>
        </div>
        <table class="param-table">
          <thead><tr><th>Class / Handle</th><th>Members</th><th>Context</th><th>Description</th></tr></thead>
          <tbody>{"".join(class_index_rows)}</tbody>
        </table>
      </section>"""


# 3. Spec Tables: 10 existing + 3 new (13 total)
tables_raw = main_inner[tables_idx:enums_idx]
orig_table_cards = [
    m.group(1)
    for m in re.finditer(r'(<article class="api-card" id="(table-[^"]+)"[^>]*>.*?</article>)', tables_raw, re.S)
]
assert len(orig_table_cards) == 10
all_raw_table_cards = orig_table_cards + NEW_SPEC_TABLES_RAW

table_index_rows = []
table_views: list[tuple[str, str, str]] = []
table_nav_leaves: list[tuple[str, str, str]] = []

for t_card_raw in all_raw_table_cards:
    tid = re.search(r'id="(table-[^"]+)"', t_card_raw).group(1)
    t_card = transform_spec_table_card(t_card_raw)
    sig_m = re.search(r'<code class="sig">([^<]+)</code>\s*(?:<span class="meta-muted">([^<]+)</span>)?', t_card)
    t_title = sig_m.group(1) if sig_m else tid
    t_sub = sig_m.group(2) if (sig_m and sig_m.group(2)) else ""
    t_sub_clean = t_sub.strip("() ") or tid.replace("table-", "").replace("-", ".")
    desc_m = re.search(r'<p class="desc">(.*?)</p>', t_card, re.S)
    t_desc = desc_m.group(1).strip() if desc_m else ""
    key_cnt = len(re.findall(r'data-key="[^"]+"', t_card))
    sub_cnt = len(re.findall(r'class="subtable-group"', t_card))
    sub_label = f"{sub_cnt} subtables" if sub_cnt else "flat"
    ctx_m = re.search(r'data-contexts="([^"]*)"', t_card)
    t_ctxs = ctx_m.group(1) if ctx_m else "any"

    table_index_rows.append(
        f'<tr>'
        f'<td><a href="#{tid}"><strong>{t_title}</strong></a> <code>{t_sub}</code></td>'
        f'<td>{key_cnt} keys ({sub_label})</td>'
        f'<td>{t_desc}</td>'
        f'</tr>'
    )
    table_nav_leaves.append((tid, t_sub_clean, t_ctxs))

    label_full = f"{t_title} {t_sub}".strip()
    t_view_html = f"""<section class="doc-section doc-view table-view" id="view-{tid}" data-view-id="{tid}" data-view-title="{html_mod.escape(label_full, quote=True)}">
        <div class="view-breadcrumb"><a href="#tables">&larr; All Spec Tables</a></div>
        <div class="section-header">
          <h2>{t_title} <code>{t_sub}</code> <span class="count-pill">{key_cnt} keys</span></h2>
          <p class="section-desc">{t_desc}</p>
        </div>
        <div class="cards-grid">{t_card}</div>
      </section>"""
    table_views.append((t_view_html, tid, label_full))

tables_index_html = f"""<section class="doc-section doc-view" id="tables" data-view-id="tables" data-view-title="Spec Tables">
        <div class="section-header">
          <h2>Spec Tables <span class="count-pill">{len(all_raw_table_cards)} tables</span></h2>
          <p class="section-desc">Structured Lua tables passed to spawns, weapon launches, world queries, and weapon overrides. Select a table to browse its fields or collapsible subtables.</p>
        </div>
        <table class="param-table">
          <thead><tr><th>Spec Table</th><th>Size</th><th>Description</th></tr></thead>
          <tbody>{"".join(table_index_rows)}</tbody>
        </table>
      </section>"""


# 4. Enumerations: 4 existing + WormEntity.set_state (5 total)
enums_raw = clean_prose_backticks(main_inner[enums_idx:])
# Link WormEntity.state_label description directly to #enum-wormentity-set-state
enums_raw = enums_raw.replace(
    "which only accepts the 5 settable states.",
    'which only accepts the 5 states in <a href="#enum-wormentity-set-state"><code>WormEntity.set_state</code></a>.',
)
enums_raw = enums_raw.replace(
    "</div>\n      </section>",
    "\n" + NEW_ENUM_SET_STATE + "</div>\n      </section>",
)
enums_html = enums_raw.replace(
    '<section class="doc-section" id="enums">',
    '<section class="doc-section doc-view" id="enums" data-view-id="enums" data-view-title="Enumerations">',
    1,
)
enums_html = re.sub(
    r'<h2>Enumerations</h2>',
    '<h2>Enumerations <span class="count-pill">5</span></h2>',
    enums_html,
    count=1,
)

enum_nav_leaves: list[tuple[str, str, str]] = []
for em in re.finditer(r'<article class="api-card" id="(enum-[^"]+)"[^>]*data-contexts="([^"]*)"[^>]*>.*?<code class="sig">([^<]+)</code>', enums_html, re.S):
    enum_nav_leaves.append((em.group(1), em.group(3), em.group(2) or "any"))


# 5. Compute true namespaces count (excluding enum names like wa.msg / wa.depth and require)
namespaces = set()
for _, _, _, leaves in sorted_fn_sections:
    for _, leaf_label, _ in leaves:
        name = leaf_label.rstrip("()")
        if name.startswith("wa."):
            parts = name.split(".")
            namespaces.add(".".join(parts[:2]) if len(parts) <= 2 else ".".join(parts[:-1]))
ns_count = len(namespaces)


# 6. Auto-generate Sidebar directly from the sorted sections/views (zero drift!)
def render_nav_group(sec_id: str, title_html: str, leaves: list[tuple[str, str, str]]) -> str:
    leaf_links = "".join(
        f'<a class="nav-leaf" href="#{lid}" data-nav-item="{html_mod.escape(lbl.rstrip("()").lower(), quote=True)}" data-nav-contexts="{ctxs}">{html_mod.escape(lbl)}</a>'
        for lid, lbl, ctxs in leaves
    )
    return f"""<details class="nav-group" data-nav-group>
        <summary><a class="nav-group-link" href="#{sec_id}">{title_html}</a><span class="nav-group-meta"><span class="nav-count">{len(leaves)}</span><span class="nav-chevron" aria-hidden="true">&#9656;</span></span></summary>
        <div class="nav-leaves">{leaf_links}</div>
      </details>"""


sidebar_groups_fn = "\n".join(
    render_nav_group(sid, stitle_html, leaves)
    for _, sid, stitle_html, leaves in sorted_fn_sections
)
sidebar_groups_types = "\n".join([
    render_nav_group("classes", "Classes &amp; Handles", class_nav_leaves),
    render_nav_group("tables", "Spec Tables", table_nav_leaves),
    render_nav_group("enums", "Enumerations", enum_nav_leaves),
])

sidebar_inner = f"""<div class="nav-heading">Wiki &amp; Guide</div>
      <a class="nav-link-top" href="./index.html">&larr; Main Page &amp; Install</a>
      <a class="nav-link-top" href="#overview">Overview &amp; Directory</a>
      <a class="nav-link-top" href="#modding-guide">Standard Modding Guide</a>
      <a class="nav-link-top" href="#contexts">Execution Contexts</a>

      <div class="nav-heading">API Functions</div>
      {sidebar_groups_fn}

      <div class="nav-heading">Types &amp; Schemas</div>
      {sidebar_groups_types}"""


# 7. Overview + Modding Guide Views
dir_rows = []
for sec_html, sid, stitle_html, leaves in sorted_fn_sections:
    sdesc_m = re.search(r'<p class="section-desc">(.*?)</p>', sec_html, re.S)
    sdesc = sdesc_m.group(1).strip() if sdesc_m else ""
    dir_rows.append(f'<tr><td><a href="#{sid}"><strong>{stitle_html}</strong></a></td><td>{len(leaves)}</td><td>{sdesc}</td></tr>')

stats_html = (
    f'<div class="stats-row">'
    f'<span class="stat-chip">{total_fn_count} Functions</span>'
    f'<span class="stat-chip">{ns_count} Namespaces</span>'
    f'<span class="stat-chip">{len(class_views)} Classes</span>'
    f'<span class="stat-chip">{len(table_views)} Spec Tables</span>'
    f'<span class="stat-chip">{len(enum_nav_leaves)} Enums</span>'
    f'</div>'
)

overview_html = f"""<section class="doc-section doc-view" id="overview" data-view-id="overview" data-view-title="Overview &amp; Directory">
        <div class="hero">
          <h1>WormBench Modding &amp; Lua Reference</h1>
          <p>
            WormBench runs Lua 5.x mods loaded via <code>mod.toml</code> (<code>format_version = 2</code>, <code>api_version = 5</code>)
            and enabled by a profile. Each selected component exposes <code>install(ctx)</code>, registers hooks on <code>wa.on.*</code>,
            and interacts with the match through the <code>wa.*</code> namespaces below.
          </p>
          {stats_html}
        </div>

        <div class="section-header">
          <h2>API Reference Directory</h2>
          <p class="section-desc">Pick any section below or from the left sidebar to read one page at a time, or use the search box / context filter above to scan across everything.</p>
        </div>

        <div class="dir-quick-links">
          <a class="wiki-btn" href="#modding-guide">Standard Modding Guide &raquo;</a>
          <a class="wiki-btn" href="#contexts">Execution Contexts &raquo;</a>
          <a class="wiki-btn" href="#classes">Classes &amp; Handles ({len(class_views)}) &raquo;</a>
          <a class="wiki-btn" href="#tables">Spec Tables ({len(table_views)}) &raquo;</a>
          <a class="wiki-btn" href="#enums">Enumerations ({len(enum_nav_leaves)}) &raquo;</a>
        </div>

        <table class="param-table">
          <thead><tr><th>Lua API Category</th><th>Functions</th><th>Description</th></tr></thead>
          <tbody>{"".join(dir_rows)}</tbody>
        </table>
      </section>"""

modding_guide_html = """<section class="doc-section doc-view" id="modding-guide" data-view-id="modding-guide" data-view-title="Standard Modding Guide">
        <div class="section-header">
          <h2>Standard Modding Guide <span class="count-pill">Bundle Format 2 / API 5</span></h2>
          <p class="section-desc">
            Mods are plain folders in <code>WormBench/Mods/</code> next to <code>WA.exe</code> — no compiler required.
            A mod is a <strong>bundle</strong> whose <code>mod.toml</code> declares weapon components and add-on (<code>feature</code>) components.
          </p>
        </div>

        <div class="guide-grid">
          <div class="guide-box">
            <h3>1. Bundle Folder Layout</h3>
            <pre><code>WormBench/Mods/my_pack/
├── mod.toml              -- manifest (format_version = 2, api_version = 5)
├── weapons/
│   └── moon_grenade.lua  -- component entry script
├── sprites/
│   └── moon_grenade.png  -- optional sprites (also for panel_icon)
├── sounds/               -- optional WAV files
└── profiles/             -- optional bundled profiles (*.toml)</code></pre>
            <p class="guide-note">
              Nothing in a mod runs until a profile selects its components. Shared Lua modules in the same folder
              are loaded via <code>require("lib/shared")</code> (forward slashes, no <code>.lua</code> extension).
            </p>
          </div>

          <div class="guide-box">
            <h3>2. Weapon IDs &amp; Lockstep Rules</h3>
            <ul>
              <li><strong>Never hardcode weapon slot numbers:</strong> Lua names weapons by component ID (<code>guide.moon_grenade</code>, <code>px.javelin</code>) or <code>stock.&lt;name&gt;</code> (e.g. <code>stock.bazooka</code>).</li>
              <li><strong>Deterministic simulation &amp; math:</strong> <code>math.random</code> and <code>math.randomseed</code> are stripped — always use <code>wa.random()</code> for RNG, and never branch simulation on wall clocks or local camera/zoom state. Standard Lua trig/float math (<code>math.sin</code>, <code>math.cos</code>, <code>math.atan</code>, etc.) is safe inside <code>wa.on.draw</code> / <code>wa.on.hud</code> and is also backed by pinned deterministic <code>libm</code> in simulation.</li>
              <li><strong>Separate draw/HUD from simulation:</strong> Only mutate world/worms/actors in simulation callbacks (<code>wa.on.frame</code>, <code>on_explode</code>, etc.). Keep <code>wa.on.draw</code> and <code>wa.on.hud</code> strictly read-only.</li>
              <li><strong>Logs:</strong> Runtime output from <code>wa.log(...)</code> and errors are written to <code>wkLua.log</code> next to <code>WA.exe</code>.</li>
            </ul>
          </div>
        </div>

        <div class="guide-grid">
          <div class="guide-box">
            <h3>3. Minimal <code>mod.toml</code></h3>
            <div class="code-box">
              <div class="code-bar">
                <span>TOML</span>
                <div class="code-actions"><span class="code-src">mods/examples/starting_guide/mod.toml</span><button type="button" class="copy-btn" data-copy>Copy</button></div>
              </div>
              <pre><code>id = "example.starting_guide"
name = "Starting guide"
version = "0.1.0"
author = "WormBench"
api_version = 5
format_version = 2

[[components]]
id = "guide.moon_grenade"
type = "weapon" # or "feature" for an add-on
name = "Moon Grenade"
description = "Low-gravity Grenade that digs three craters below its blast."
entry = "weapons/moon_grenade.lua"
icon = "sprites/moon_grenade.png"
default_position = { row = "F2", column = 6 }</code></pre>
            </div>
          </div>

          <div class="guide-box">
            <h3>4. Minimal Weapon Component (Lua)</h3>
            <div class="code-box">
              <div class="code-bar">
                <span>Lua</span>
                <div class="code-actions"><span class="code-src">mods/examples/starting_guide/weapons/moon_grenade.lua</span><button type="button" class="copy-btn" data-copy>Copy</button></div>
              </div>
              <pre><code>return {
  defaults = { ammo = { round_start = 3 } },
  install = function(ctx)
    wa.weapons.replace{
      copy_from = "stock.grenade",
      panel_icon = "sprites/moon_grenade.png",
      missile = { gravity_pct = 35, explosion = { power = 20 } },
      on_explode = function(ev)
        wa.land.cut{ x = ev.x, y = ev.y + 40, shape = "circle", radius = 16 }
      end,
    }
  end,
}</code></pre>
            </div>
          </div>
        </div>

        <div class="guide-grid">
          <div class="guide-box">
            <h3>5. Remappable Action Keys (<code>[[components.keys]]</code>)</h3>
            <p class="guide-note" style="margin: 0 0 8px;">
              Declare synchronized actions in <code>mod.toml</code> instead of hardcoding physical keys. What a key <em>does</em> travels in lockstep (<code>TAG_ACTION_BANK</code>), while each player can remap their local binding in the loader's Keybinds page or in <code>WormBench/wormbench.toml</code> (<code>[keys."&lt;component_id&gt;"]</code>).
            </p>
            <div class="code-box">
              <div class="code-bar">
                <span>TOML</span>
                <div class="code-actions"><span class="code-src">mod.toml + wormbench.toml</span><button type="button" class="copy-btn" data-copy>Copy</button></div>
              </div>
              <pre><code># In mod.toml
[[components.keys]]
key = "dash"
label = "Dash"
description = "Boost the turn's worm forward."
default = "shift"

# Optional client-side override in WormBench/wormbench.toml
[keys."px.helicopter"]
dash = 0x4B</code></pre>
            </div>
          </div>

          <div class="guide-box">
            <h3>6. Reading Action Keys in Lua (<code>ctx.key*</code>)</h3>
            <p class="guide-note" style="margin: 0 0 8px;">
              Read <code>ctx.key(name)</code> and <code>ctx.key_now(name)</code> in simulation. Use <code>ctx.key_label(name)</code> only for HUD text (visual only — never branch simulation on it). On older DLLs without action keys, probe with <code>pcall(ctx.key_label, name)</code>. See <a href="#table-components-keys">Action keys spec</a> and <a href="#fn-wa-keys-watch"><code>wa.keys.watch</code></a>.
            </p>
            <div class="code-box">
              <div class="code-bar">
                <span>Lua</span>
                <div class="code-actions"><span class="code-src">component install(ctx)</span><button type="button" class="copy-btn" data-copy>Copy</button></div>
              </div>
              <pre><code>install = function(ctx)
  local has_action_keys = pcall(ctx.key_label, "dash")

  wa.on.frame(function()
    if has_action_keys and ctx.key_now("dash") then
      -- runs identically on all peers regardless of local keybinds
    end
  end)

  wa.on.hud(function()
    if has_action_keys then
      wa.hud.line("Dash: [" .. ctx.key_label("dash") .. "]")
    end
  end)
end</code></pre>
            </div>
          </div>
        </div>
      </section>"""


contexts_html = apply_wording_rules(contexts_html)
modding_guide_html = apply_wording_rules(modding_guide_html)
enums_html = apply_wording_rules(enums_html)

# 8. Assemble Ordered Views + Pagers + Highlight Code Boxes
ordered_views: list[tuple[str, str, str]] = [
    (overview_html, "overview", "Overview & Directory"),
    (modding_guide_html, "modding-guide", "Standard Modding Guide"),
    (contexts_html, "contexts", "Execution Contexts"),
]
for sec_html, sid, stitle_html, _ in sorted_fn_sections:
    stitle_plain = re.sub(r"<[^>]+>", "", stitle_html).strip()
    ordered_views.append((sec_html, sid, stitle_plain))
ordered_views.append((classes_index_html, "classes", "Classes & Handles"))
ordered_views.extend(class_views)
ordered_views.append((tables_index_html, "tables", "Spec Tables"))
ordered_views.extend(table_views)
ordered_views.append((enums_html, "enums", "Enumerations"))

views_with_pagers: list[str] = []
total_views = len(ordered_views)
for idx, (v_html, vid, vtitle) in enumerate(ordered_views):
    prev_link = (
        f'<a class="wiki-btn" href="#{ordered_views[idx - 1][1]}">&laquo; {ordered_views[idx - 1][2]}</a>'
        if idx > 0
        else "<span></span>"
    )
    next_link = (
        f'<a class="wiki-btn" href="#{ordered_views[idx + 1][1]}">{ordered_views[idx + 1][2]} &raquo;</a>'
        if idx + 1 < total_views
        else "<span></span>"
    )
    pager = f'<nav class="view-pager" aria-label="Section pagination">{prev_link}<a class="pager-home" href="#overview">Directory</a>{next_link}</nav>'
    last_close = v_html.rfind("</section>")
    assert last_close != -1
    views_with_pagers.append(v_html[:last_close] + pager + v_html[last_close:])

all_views_html = highlight_code_boxes("\n".join(views_with_pagers))


# ---------------------------------------------------------------------------
# Final HTML Assembly
# ---------------------------------------------------------------------------
final_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>WormBench Wiki — Modding Guide &amp; Lua API Reference (API 5)</title>
  <script>
    (function () {{
      if (localStorage.getItem('wb_docs_theme') === 'light') {{
        document.documentElement.classList.add('wiki-light');
      }}
    }})();
  </script>
  <style>
    :root {{
      --bg-outer: #081124;
      --bg-page: #0f1d3a;
      --bg-card: #122245;
      --bg-inset: #162950;
      --bg-alt: #132347;
      --bg-code: #091327;
      --bg-tab: #122449;
      --border: #2c4980;
      --border-strong: #466bb3;
      --text: #e2eaf6;
      --muted: #9eb4d6;
      --heading: #f5c418;
      --accent: #f25c19;
      --link: #7ec0ff;
      --link-visited: #b7a0f5;
      --link-hover: #f5c418;
      --btn-bg: #18305e;
      --btn-hover: #21407a;
      --input-bg: #0a152c;
      --hl-bg: rgba(245, 196, 24, 0.16);
      --hl-border: #f5c418;

      --hl-com: #6f8ab5;
      --hl-str: #8ce99a;
      --hl-kw: #ff8b5c;
      --hl-lit: #f5c418;
      --hl-num: #ffd479;
      --hl-builtin: #74c0fc;
      --hl-fn: #e599f7;
    }}
    html.wiki-light {{
      --bg-outer: #d6e4f0;
      --bg-page: #fbf8f1;
      --bg-card: #ffffff;
      --bg-inset: #ece5d5;
      --bg-alt: #f4efe4;
      --bg-code: #f3eee2;
      --bg-tab: #e4ebf2;
      --border: #9fb0c0;
      --border-strong: #7e92a6;
      --text: #1c1814;
      --muted: #544d44;
      --heading: #c83b00;
      --accent: #7a3f11;
      --link: #0645ad;
      --link-visited: #5a3696;
      --link-hover: #c83b00;
      --btn-bg: #e7dfd0;
      --btn-hover: #dcd1bd;
      --input-bg: #ffffff;
      --hl-bg: rgba(245, 196, 24, 0.25);
      --hl-border: #c83b00;

      --hl-com: #6b655c;
      --hl-str: #1c6b32;
      --hl-kw: #b02a00;
      --hl-lit: #7a3f11;
      --hl-num: #9c4a00;
      --hl-builtin: #0645ad;
      --hl-fn: #6d28d9;
    }}

    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background: var(--bg-outer);
      color: var(--text);
      font-family: Verdana, Tahoma, "Segoe UI", Arial, sans-serif;
      font-size: 13px;
      line-height: 1.5;
    }}
    code, pre {{
      font-family: Consolas, "Lucida Console", "Courier New", monospace;
    }}
    code {{
      font-size: 12px;
      background: var(--bg-code);
      border: 1px solid var(--border);
      padding: 0 3px;
    }}
    pre code {{
      background: none;
      border: none;
      padding: 0;
    }}
    a {{ color: var(--link); text-decoration: none; }}
    a:hover {{ color: var(--link-hover); text-decoration: underline; }}

    .hl-com {{ color: var(--hl-com); font-style: italic; }}
    .hl-str {{ color: var(--hl-str); }}
    .hl-kw {{ color: var(--hl-kw); font-weight: 700; }}
    .hl-lit {{ color: var(--hl-lit); font-weight: 700; }}
    .hl-num {{ color: var(--hl-num); }}
    .hl-builtin {{ color: var(--hl-builtin); }}
    .hl-fn {{ color: var(--hl-fn); }}

    .wiki-shell {{
      max-width: 1480px;
      margin: 10px auto 28px;
      padding: 0 10px;
    }}

    .site-banner {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      padding: 9px 14px;
      background: var(--bg-page);
      border: 1px solid var(--border-strong);
      border-bottom: none;
    }}
    .banner-left {{
      display: flex;
      align-items: center;
      gap: 12px;
      flex-wrap: wrap;
    }}
    .logo-img {{ height: 46px; width: auto; display: block; }}
    .banner-title {{
      font-size: 15px;
      font-weight: 700;
      color: var(--heading);
      display: flex;
      align-items: center;
      gap: 8px;
    }}
    .api-tag {{
      font-size: 11px;
      padding: 1px 6px;
      border: 1px solid var(--accent);
      background: var(--bg-inset);
      color: var(--heading);
      font-family: Consolas, monospace;
    }}
    .banner-sub {{ font-size: 11.5px; color: var(--muted); }}
    .banner-controls {{ display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }}
    .wiki-btn, .wiki-btn-sm {{
      padding: 4px 9px;
      background: var(--btn-bg);
      color: var(--text);
      border: 1px solid var(--border-strong);
      border-radius: 2px;
      font-family: inherit;
      font-size: 11.5px;
      cursor: pointer;
      text-decoration: none;
      display: inline-block;
    }}
    .wiki-btn-sm {{ padding: 2px 7px; font-size: 11px; }}
    .wiki-btn:hover, .wiki-btn-sm:hover {{
      background: var(--btn-hover);
      color: var(--heading);
      text-decoration: none;
    }}

    .wiki-tabs {{
      display: flex;
      flex-wrap: wrap;
      align-items: flex-end;
      justify-content: space-between;
      gap: 8px;
      padding: 0 10px;
      background: var(--bg-inset);
      border: 1px solid var(--border-strong);
      border-bottom: none;
    }}
    .tab-list {{ display: flex; flex-wrap: wrap; gap: 3px; }}
    .wiki-tab {{
      display: inline-block;
      padding: 5px 11px;
      margin-top: 4px;
      background: var(--bg-tab);
      border: 1px solid var(--border);
      border-bottom: none;
      font-size: 12px;
      color: var(--link);
    }}
    .wiki-tab:hover {{ color: var(--link-hover); text-decoration: underline; }}
    .wiki-tab.active {{
      background: var(--bg-page);
      color: var(--heading);
      font-weight: 700;
      border-color: var(--border-strong);
      margin-bottom: -1px;
      padding-bottom: 6px;
      position: relative;
      z-index: 2;
    }}

    .wiki-toolbar {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      padding: 8px 14px;
      background: var(--bg-alt);
      border: 1px solid var(--border-strong);
      border-bottom: none;
    }}
    .search-wrap {{ display: flex; align-items: center; gap: 6px; flex: 1 1 260px; max-width: 420px; }}
    .search-input {{
      width: 100%;
      padding: 4px 8px;
      border: 1px solid var(--border-strong);
      border-radius: 0;
      background: var(--input-bg);
      color: var(--text);
      font-family: inherit;
      font-size: 12.5px;
    }}
    .filter-pills {{ display: flex; flex-wrap: wrap; align-items: center; gap: 4px; }}
    .filter-label {{ font-size: 11px; color: var(--muted); margin-right: 2px; font-weight: 700; }}
    .filter-pill {{
      padding: 3px 8px;
      border: 1px solid var(--border-strong);
      border-radius: 2px;
      background: var(--btn-bg);
      color: var(--muted);
      font-family: inherit;
      font-size: 11.5px;
      cursor: pointer;
    }}
    .filter-pill:hover {{ color: var(--text); background: var(--btn-hover); }}
    .filter-pill.active {{
      background: var(--heading);
      color: #0b1426;
      border-color: var(--heading);
      font-weight: 700;
    }}
    html.wiki-light .filter-pill.active {{
      background: var(--heading);
      color: #ffffff;
      border-color: var(--heading);
    }}

    .layout {{
      display: grid;
      grid-template-columns: 278px minmax(0, 1fr);
      border: 1px solid var(--border-strong);
      background: var(--bg-page);
    }}
    .sidebar {{
      padding: 10px 10px 28px;
      border-right: 1px solid var(--border-strong);
      background: var(--bg-alt);
      position: sticky;
      top: 0;
      max-height: 100vh;
      overflow-y: auto;
    }}
    .nav-heading {{
      font-size: 10.5px;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: var(--heading);
      margin: 12px 4px 5px;
      padding-bottom: 2px;
      border-bottom: 1px solid var(--border);
      font-weight: 700;
    }}
    .nav-link-top {{ display: block; padding: 3px 6px; font-size: 12px; color: var(--link); }}
    .nav-link-top:hover {{ background: var(--bg-inset); text-decoration: underline; }}
    .nav-link-top.nav-active {{
      background: var(--bg-inset);
      color: var(--heading);
      font-weight: 700;
      border-left: 2px solid var(--heading);
    }}
    .nav-group {{ margin-bottom: 3px; }}
    .nav-group summary {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 4px;
      padding: 4px 6px;
      cursor: pointer;
      font-size: 12px;
      font-weight: 700;
      color: var(--text);
      background: var(--bg-inset);
      border: 1px solid var(--border);
      list-style: none;
    }}
    .nav-group summary::-webkit-details-marker {{ display: none; }}
    .nav-group.nav-group-active > summary {{ border-color: var(--heading); }}
    .nav-group-link {{
      color: var(--text);
      flex: 1;
      min-width: 0;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }}
    .nav-group-link:hover, .nav-group.nav-group-active > summary .nav-group-link {{ color: var(--heading); }}
    .nav-group-meta {{ display: inline-flex; align-items: center; gap: 4px; flex-shrink: 0; }}
    .nav-chevron {{
      font-size: 10px;
      color: var(--muted);
      display: inline-block;
      transition: transform 0.1s ease;
    }}
    .nav-group[open] > summary .nav-chevron {{ transform: rotate(90deg); }}
    .nav-count {{ font-size: 10.5px; color: var(--muted); font-weight: 400; }}
    .nav-leaves {{
      padding: 3px 0 4px 8px;
      border-left: 1px solid var(--border);
      margin: 2px 0 4px 6px;
    }}
    .nav-leaf {{
      display: block;
      padding: 2px 5px;
      font-size: 11.5px;
      color: var(--link);
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
      font-family: Consolas, monospace;
    }}
    .nav-leaf:hover {{ background: var(--bg-inset); color: var(--link-hover); text-decoration: underline; }}
    .nav-leaf.nav-dimmed {{ opacity: 0.48; }}
    .nav-leaf.nav-dimmed:hover {{ opacity: 1; }}
    .nav-leaf.nav-active {{
      background: var(--bg-inset);
      color: var(--heading);
      font-weight: 700;
      border-left: 2px solid var(--heading);
    }}

    .main {{ padding: 18px 24px 40px; min-width: 0; }}
    .jump-notice, .results-banner {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      padding: 6px 10px;
      margin-bottom: 12px;
      background: var(--bg-inset);
      border: 1px solid var(--hl-border);
      border-left: 4px solid var(--hl-border);
      font-size: 12px;
    }}
    .results-banner {{ border-color: var(--border-strong); border-left-color: var(--link); }}

    .hero {{
      padding: 12px 16px;
      border: 1px solid var(--border);
      background: var(--bg-alt);
      margin-bottom: 18px;
    }}
    .hero h1 {{
      margin: 0 0 6px;
      padding-bottom: 4px;
      font-size: 21px;
      font-family: Georgia, "Times New Roman", serif;
      color: var(--heading);
      border-bottom: 1px solid var(--border-strong);
    }}
    .hero p {{ margin: 0 0 10px; color: var(--text); max-width: 82ch; }}
    .stats-row {{ display: flex; flex-wrap: wrap; gap: 6px; font-size: 11.5px; }}
    .stat-chip {{
      padding: 2px 8px;
      border: 1px solid var(--border);
      background: var(--bg-inset);
      color: var(--text);
    }}
    .dir-quick-links {{ display: flex; flex-wrap: wrap; gap: 6px; margin: 10px 0 12px; }}

    .guide-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
      gap: 12px;
      margin-bottom: 12px;
    }}
    .guide-box {{
      border: 1px solid var(--border);
      background: var(--bg-alt);
      padding: 10px 12px;
    }}
    .guide-box h3 {{
      margin: 0 0 6px;
      padding-bottom: 3px;
      border-bottom: 1px solid var(--border);
      font-size: 13.5px;
      color: var(--heading);
    }}
    .guide-box ul {{ margin: 4px 0; padding-left: 18px; }}
    .guide-box li {{ margin: 4px 0; font-size: 12.5px; }}
    .guide-note {{ margin: 8px 0 0; font-size: 12px; color: var(--muted); }}

    /* One Turn Lifecycle Box */
    .lifecycle-box {{
      margin: 0 0 14px;
      padding: 10px 12px;
      border: 1px solid var(--border-strong);
      background: var(--bg-alt);
      font-size: 12px;
    }}
    .lifecycle-title {{
      font-weight: 700;
      color: var(--heading);
      margin-bottom: 6px;
    }}
    .lifecycle-flow {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 6px;
      margin-bottom: 8px;
    }}
    .lc-group {{
      display: inline-flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 4px;
      padding: 4px 7px;
      border: 1px dashed var(--border-strong);
      background: var(--bg-page);
    }}
    .lc-group-label {{ font-size: 11px; color: var(--muted); margin-right: 3px; }}
    .lc-node code {{ padding: 1px 5px; }}
    .lc-node:hover code {{ border-color: var(--heading); color: var(--heading); }}
    .lc-arrow {{ color: var(--heading); font-weight: 700; }}
    .lifecycle-render {{
      padding-top: 6px;
      border-top: 1px solid var(--border);
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 6px;
      color: var(--muted);
    }}

    .ctx-guide-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
      gap: 10px;
      margin-top: 10px;
    }}
    .ctx-guide-card {{
      padding: 10px 12px;
      border: 1px solid var(--border);
      background: var(--bg-alt);
      font-size: 12.5px;
    }}
    .ctx-guide-head {{ display: flex; align-items: center; gap: 6px; margin-bottom: 5px; }}
    .ctx-guide-card p {{ margin: 0 0 6px; color: var(--muted); font-size: 12px; }}
    .ctx-guide-meta {{ font-size: 11.5px; margin-top: 3px; }}

    .doc-section {{ margin-top: 0; scroll-margin-top: 14px; }}
    .doc-section + .doc-section {{ margin-top: 24px; }}
    .view-hidden {{ display: none !important; }}
    .view-breadcrumb {{ margin-bottom: 8px; font-size: 12px; }}
    .section-header {{ margin-bottom: 14px; }}
    .section-header h2 {{
      margin: 0 0 8px;
      padding-bottom: 5px;
      border-bottom: 2px solid var(--border-strong);
      font-size: 20px;
      font-family: Georgia, "Times New Roman", serif;
      color: var(--heading);
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
    }}
    .section-desc {{
      margin: 0 0 10px;
      padding: 8px 12px;
      background: var(--bg-alt);
      border: 1px solid var(--border);
      border-left: 3px solid var(--accent);
      color: var(--text);
      font-size: 13px;
    }}
    .count-pill {{
      font-family: Verdana, sans-serif;
      font-size: 11px;
      padding: 1px 7px;
      border: 1px solid var(--border-strong);
      background: var(--bg-inset);
      color: var(--text);
      font-weight: 400;
    }}

    .view-pager {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      margin-top: 22px;
      padding-top: 12px;
      border-top: 1px solid var(--border-strong);
      font-size: 12px;
    }}
    .pager-home {{ color: var(--muted); font-size: 11.5px; }}

    .cards-grid {{ display: flex; flex-direction: column; gap: 10px; }}
    .api-card {{
      padding: 12px 14px;
      border: 1px solid var(--border);
      background: var(--bg-card);
      scroll-margin-top: 14px;
    }}
    .api-card.jump-highlight, .subtable-group.jump-highlight > summary {{
      background: var(--hl-bg) !important;
      outline: 2px solid var(--hl-border);
    }}
    .card-head {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      margin-bottom: 6px;
      padding-bottom: 4px;
      border-bottom: 1px solid var(--border);
    }}
    .sig {{
      font-size: 13.5px;
      font-weight: 700;
      color: var(--heading);
      background: none;
      border: none;
      padding: 0;
      word-break: break-word;
    }}
    .anchor-link {{ color: var(--muted); font-size: 12px; font-family: Consolas, monospace; }}
    .member-title {{ display: flex; align-items: center; gap: 7px; flex-wrap: wrap; }}
    .kind-pill {{
      font-size: 10px;
      text-transform: uppercase;
      padding: 1px 5px;
      border: 1px solid var(--border);
      background: var(--bg-inset);
      color: var(--muted);
    }}

    .ctx-row {{ display: flex; flex-wrap: wrap; align-items: center; gap: 5px; margin-bottom: 6px; }}
    .ctx-badge {{
      font-size: 10.5px;
      font-weight: 700;
      padding: 1px 6px;
      border: 1px solid transparent;
    }}
    .ctx-setup {{ background: #1f1942; color: #c4b5fd; border-color: #6d56b8; }}
    .ctx-simulation {{ background: #0d2d25; color: #6ee7b7; border-color: #2f855a; }}
    .ctx-draw {{ background: #0d2740; color: #7dd3fc; border-color: #2b6cb0; }}
    .ctx-hud {{ background: #162e3d; color: #5eead4; border-color: #0d9488; }}
    .ctx-presentation {{ background: #2e260d; color: #fde047; border-color: #b7890c; }}
    .ctx-any {{ background: #1a2844; color: #cbd5e1; border-color: #4a6491; }}
    .tag-diag {{
      font-size: 10.5px;
      font-weight: 700;
      padding: 1px 6px;
      border: 1px solid #f25c19;
      background: #2f150c;
      color: #ff9c73;
    }}
    html.wiki-light .ctx-setup {{ background: #ede9fe; color: #5b21b6; border-color: #a78bfa; }}
    html.wiki-light .ctx-simulation {{ background: #d1fae5; color: #065f46; border-color: #34d399; }}
    html.wiki-light .ctx-draw {{ background: #e0f2fe; color: #075985; border-color: #38bdf8; }}
    html.wiki-light .ctx-hud {{ background: #ccfbf1; color: #115e59; border-color: #2dd4bf; }}
    html.wiki-light .ctx-presentation {{ background: #fef3c7; color: #92400e; border-color: #f59e0b; }}
    html.wiki-light .ctx-any {{ background: #e2e8f0; color: #334155; border-color: #94a3b8; }}
    html.wiki-light .tag-diag {{ background: #ffedd5; color: #9a3412; border-color: #ea580c; }}
    .ctx-note {{ font-size: 11.5px; color: var(--muted); }}

    .desc {{ margin: 0 0 8px; font-size: 12.5px; }}
    .meta-line {{ font-size: 12px; margin-bottom: 4px; color: var(--muted); }}
    .meta-line.see-also {{ margin-top: 8px; padding-top: 6px; border-top: 1px dashed var(--border); }}
    .meta-label {{ font-weight: 700; color: var(--text); }}
    .meta-muted {{ font-size: 11.5px; color: var(--muted); margin-left: 6px; }}

    .param-table {{
      width: 100%;
      border-collapse: collapse;
      margin: 8px 0;
      font-size: 12px;
      border: 1px solid var(--border);
    }}
    .param-table th, .param-table td {{
      text-align: left;
      padding: 5px 7px;
      border: 1px solid var(--border);
      vertical-align: top;
    }}
    .param-table th {{
      font-size: 11px;
      text-transform: uppercase;
      background: var(--bg-inset);
      color: var(--heading);
    }}
    .param-table tbody tr:nth-child(even) td {{ background: var(--bg-alt); }}
    .type-pill {{
      font-size: 11px;
      padding: 1px 4px;
      background: var(--bg-code);
      border: 1px solid var(--border);
      white-space: nowrap;
    }}
    .tag-opt, .tag-req, .tag-gone, .tag-def {{
      font-size: 10px;
      padding: 0 4px;
      border: 1px solid var(--border);
      margin-left: 4px;
    }}
    .tag-opt {{ background: var(--bg-inset); color: var(--muted); }}
    .tag-req {{ background: #3c1419; color: #fda4af; border-color: #be123c; }}
    html.wiki-light .tag-req {{ background: #ffe4e6; color: #be123c; border-color: #fda4af; }}
    .field-vals {{ font-size: 11.5px; color: var(--muted); margin-top: 3px; }}
    .return-row {{ font-size: 12px; margin: 6px 0; }}

    .subtable-toolbar {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      padding: 5px 8px;
      margin: 8px 0 6px;
      background: var(--bg-inset);
      border: 1px solid var(--border);
      font-size: 11.5px;
      color: var(--muted);
    }}
    .subtable-toolbar-actions {{ display: flex; gap: 5px; }}
    .subtables-wrap {{ display: flex; flex-direction: column; gap: 4px; margin-top: 6px; }}
    .subtable-group {{ border: 1px solid var(--border); background: var(--bg-alt); scroll-margin-top: 14px; }}
    .subtable-group > summary {{
      display: flex;
      flex-wrap: wrap;
      align-items: baseline;
      justify-content: space-between;
      gap: 8px;
      padding: 5px 9px;
      cursor: pointer;
      list-style: none;
      background: var(--bg-inset);
      font-size: 12px;
    }}
    .subtable-group > summary::-webkit-details-marker {{ display: none; }}
    .subtable-group > summary:hover {{ background: var(--btn-hover); }}
    .subtable-group[open] > summary {{ border-bottom: 1px solid var(--border); }}
    .subtable-summary-main {{ display: inline-flex; align-items: center; flex-wrap: wrap; gap: 4px; }}
    .subtable-arrow {{ display: inline-block; width: 12px; font-size: 11px; color: var(--heading); transition: transform 0.1s ease; }}
    .subtable-group[open] > summary .subtable-arrow {{ transform: rotate(90deg); }}
    .subtable-name {{
      font-weight: 700;
      color: var(--heading);
      background: var(--bg-code);
      border: 1px solid var(--border);
      padding: 0 5px;
    }}
    .subtable-braces {{ font-family: Consolas, monospace; font-size: 11.5px; color: var(--muted); }}
    .subtable-meta {{ font-size: 11px; color: var(--muted); margin-left: 4px; }}
    .subtable-desc {{ font-size: 11.5px; color: var(--muted); flex: 1 1 240px; text-align: right; }}
    .subtable-body {{ padding: 6px 8px 8px 14px; border-left: 3px solid var(--border-strong); background: var(--bg-card); }}
    .subtable-body > .subtable-group {{ margin-top: 5px; }}
    .subtable-leaf-table {{ margin: 2px 0 4px; }}

    .code-box {{ margin-top: 8px; border: 1px solid var(--border); background: var(--bg-code); }}
    .code-bar {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 3px 8px;
      font-size: 11px;
      color: var(--muted);
      background: var(--bg-inset);
      border-bottom: 1px solid var(--border);
    }}
    .code-actions {{ display: flex; align-items: center; gap: 8px; }}
    .code-src {{ font-family: Consolas, monospace; font-size: 10.5px; opacity: 0.9; }}
    .copy-btn {{
      padding: 1px 7px;
      border: 1px solid var(--border-strong);
      background: var(--btn-bg);
      color: var(--text);
      font-family: inherit;
      font-size: 10.5px;
      cursor: pointer;
    }}
    .copy-btn:hover {{ background: var(--btn-hover); color: var(--heading); }}
    .code-box pre {{ margin: 0; padding: 8px 10px; overflow-x: auto; font-size: 12px; line-height: 1.45; }}

    .hidden {{ display: none !important; }}

    @media (min-width: 921px) {{
      html, body {{
        height: 100%;
        overflow: hidden;
      }}
      .wiki-shell {{
        height: 100vh;
        margin: 0 auto;
        padding: 8px 10px 10px;
        display: flex;
        flex-direction: column;
        overflow: hidden;
      }}
      .site-banner, .wiki-tabs, .wiki-toolbar {{
        flex: 0 0 auto;
      }}
      .layout {{
        flex: 1 1 auto;
        min-height: 0;
        overflow: hidden;
      }}
      .sidebar {{
        position: static;
        max-height: none;
        height: 100%;
        overflow-y: auto;
      }}
      .main {{
        height: 100%;
        overflow-y: auto;
      }}
    }}

    @media (max-width: 920px) {{
      .layout {{ grid-template-columns: 1fr; }}
      .sidebar {{
        position: static;
        max-height: none;
        border-right: none;
        border-bottom: 1px solid var(--border-strong);
      }}
      .main {{ padding: 14px 12px 36px; }}
      .subtable-desc {{ text-align: left; }}
    }}
  </style>
</head>
<body>
  <div class="wiki-shell">
    <header class="site-banner">
      <div class="banner-left">
        <a href="./index.html" title="WormBench Main Page">
          <img class="logo-img" src="https://edlud.github.io/WormBench/logo.png" alt="WormBench Logo" onerror="this.style.display='none'" />
        </a>
        <div>
          <div class="banner-title">WormBench Lua &amp; Modding Wiki <span class="api-tag">API 5</span></div>
          <div class="banner-sub">Worms Armageddon 3.8.1 Scripting Reference &amp; Standard Modding Guide</div>
        </div>
      </div>
      <div class="banner-controls">
        <button id="themeBtn" type="button" class="wiki-btn">Switch to 2002 Wiki Light</button>
        <a class="wiki-btn" href="./index.html">&larr; Install &amp; Main Page</a>
      </div>
    </header>

    <nav class="wiki-tabs" aria-label="Wiki navigation">
      <div class="tab-list">
        <a class="wiki-tab" href="./index.html">Main Page</a>
        <a class="wiki-tab" href="./index.html#install">Install Guide</a>
        <a class="wiki-tab" href="#modding-guide" data-tab-view="modding-guide">Modding Guide</a>
        <a class="wiki-tab active" href="#overview" data-tab-view="overview">Lua API Reference</a>
        <a class="wiki-tab" href="https://reddazxfi.github.io/WormBench-Sol/" target="_blank" rel="noopener">Weapon Studio</a>
      </div>
    </nav>

    <div class="wiki-toolbar">
      <div class="search-wrap">
        <input id="searchBox" class="search-input" type="search" placeholder="Search functions, classes, subtable keys... (press /)" />
      </div>
      <div class="filter-pills">
        <span class="filter-label">Context:</span>
        <button type="button" class="filter-pill active" data-filter="all">All Contexts</button>
        <button type="button" class="filter-pill" data-filter="setup">Setup</button>
        <button type="button" class="filter-pill" data-filter="simulation">Simulation</button>
        <button type="button" class="filter-pill" data-filter="draw">Draw</button>
        <button type="button" class="filter-pill" data-filter="hud">HUD</button>
        <button type="button" class="filter-pill" data-filter="presentation">Presentation</button>
        <button type="button" class="filter-pill" data-filter="any">Anywhere</button>
      </div>
    </div>

    <div class="layout">
      <aside class="sidebar" id="sidebar">
        {sidebar_inner}
      </aside>

      <main class="main" id="mainContent">
        <div id="jumpNotice" class="jump-notice hidden" role="status">
          <span id="jumpNoticeText"></span>
          <button type="button" class="wiki-btn-sm" id="jumpNoticeClose">Dismiss</button>
        </div>

        <div id="resultsBanner" class="results-banner hidden" role="status">
          <span id="resultsBannerText"></span>
          <button type="button" class="wiki-btn-sm" id="clearResultsBtn">Clear &amp; return to page view</button>
        </div>

        {all_views_html}
      </main>
    </div>
  </div>

  <script>
    (function () {{
      var root = document.documentElement;
      var themeBtn = document.getElementById('themeBtn');
      function syncThemeLabel() {{
        themeBtn.textContent = root.classList.contains('wiki-light')
          ? 'Switch to WA Navy'
          : 'Switch to 2002 Wiki Light';
      }}
      syncThemeLabel();
      themeBtn.addEventListener('click', function () {{
        root.classList.toggle('wiki-light');
        localStorage.setItem('wb_docs_theme', root.classList.contains('wiki-light') ? 'light' : 'navy');
        syncThemeLabel();
      }});

      var searchBox = document.getElementById('searchBox');
      var mainContent = document.getElementById('mainContent');
      var jumpNotice = document.getElementById('jumpNotice');
      var jumpNoticeText = document.getElementById('jumpNoticeText');
      var jumpNoticeClose = document.getElementById('jumpNoticeClose');
      var resultsBanner = document.getElementById('resultsBanner');
      var resultsBannerText = document.getElementById('resultsBannerText');
      var clearResultsBtn = document.getElementById('clearResultsBtn');

      var activeFilter = 'all';
      var currentViewId = 'overview';
      var activeHighlightTimer = null;

      function scrollContentToTop() {{
        if (window.innerWidth > 920 && mainContent) {{
          mainContent.scrollTop = 0;
        }} else {{
          window.scrollTo({{ top: 0, behavior: 'auto' }});
        }}
      }}

      jumpNoticeClose.addEventListener('click', function () {{
        jumpNotice.classList.add('hidden');
      }});

      function showNotice(msg) {{
        jumpNoticeText.textContent = msg;
        jumpNotice.classList.remove('hidden');
      }}

      function clearAllHighlights() {{
        if (activeHighlightTimer) {{
          clearTimeout(activeHighlightTimer);
          activeHighlightTimer = null;
        }}
        document.querySelectorAll('.jump-highlight').forEach(function (el) {{
          el.classList.remove('jump-highlight');
        }});
      }}

      function setFilterButton(filterVal) {{
        activeFilter = filterVal || 'all';
        document.querySelectorAll('[data-filter]').forEach(function (b) {{
          b.classList.toggle('active', (b.getAttribute('data-filter') || 'all') === activeFilter);
        }});
      }}

      function filterSubtablesInCard(card, q) {{
        var subtables = card.querySelectorAll('.subtable-group');
        if (!subtables.length) return;

        if (!q) {{
          card.querySelectorAll('tr[data-row-search]').forEach(function (tr) {{
            tr.classList.remove('hidden');
          }});
          subtables.forEach(function (st) {{
            st.classList.remove('hidden');
            st.open = false;
          }});
          return;
        }}

        card.querySelectorAll('tr[data-row-search]').forEach(function (tr) {{
          var rowText = tr.getAttribute('data-row-search') || '';
          tr.classList.toggle('hidden', !rowText.includes(q));
        }});

        subtables.forEach(function (st) {{
          var stSearch = st.getAttribute('data-subtable-search') || '';
          var matches = stSearch.includes(q);
          st.classList.toggle('hidden', !matches);
          st.open = matches;
        }});
      }}

      function syncTabsAndSidebar() {{
        var moddingTab = document.querySelector('[data-tab-view="modding-guide"]');
        var refTab = document.querySelector('[data-tab-view="overview"]');
        if (moddingTab && refTab) {{
          var isModGuide = (currentViewId === 'modding-guide' && activeFilter === 'all' && !searchBox.value.trim());
          moddingTab.classList.toggle('active', isModGuide);
          refTab.classList.toggle('active', !isModGuide);
        }}

        document.querySelectorAll('.nav-link-top.nav-active').forEach(function (n) {{
          n.classList.remove('nav-active');
        }});
        var topLink = document.querySelector('.nav-link-top[href="#' + CSS.escape(currentViewId) + '"]');
        if (topLink) topLink.classList.add('nav-active');

        document.querySelectorAll('.nav-group.nav-group-active').forEach(function (g) {{
          g.classList.remove('nav-group-active');
        }});
        var grpLink = document.querySelector('.nav-group-link[href="#' + CSS.escape(currentViewId) + '"]');
        if (grpLink) {{
          var grp = grpLink.closest('.nav-group');
          if (grp) grp.classList.add('nav-group-active');
        }}
      }}

      function applyViewAndFilters() {{
        var q = searchBox.value.trim().toLowerCase();
        var isResultsMode = Boolean(q || activeFilter !== 'all');
        var visibleCardCount = 0;

        document.querySelectorAll('.api-card').forEach(function (card) {{
          var text = card.getAttribute('data-search') || '';
          var ctxs = (card.getAttribute('data-contexts') || '').split(',').filter(Boolean);
          var matchText = !q || text.includes(q);
          var matchCtx = activeFilter === 'all' || ctxs.includes(activeFilter);
          var visible = matchText && matchCtx;
          card.classList.toggle('hidden', !visible);
          if (visible) {{
            visibleCardCount += 1;
            filterSubtablesInCard(card, q);
          }}
        }});

        document.querySelectorAll('.doc-view').forEach(function (view) {{
          var vid = view.getAttribute('data-view-id');
          if (!isResultsMode) {{
            view.classList.toggle('view-hidden', vid !== currentViewId);
            var pager = view.querySelector('.view-pager');
            if (pager) pager.classList.remove('hidden');
            return;
          }}

          var cards = view.querySelectorAll('.api-card');
          var anyVisible = cards.length > 0 && Array.from(cards).some(function (c) {{
            return !c.classList.contains('hidden');
          }});
          view.classList.toggle('view-hidden', !anyVisible);
          var pager2 = view.querySelector('.view-pager');
          if (pager2) pager2.classList.add('hidden');
        }});

        if (isResultsMode) {{
          var parts = [];
          if (activeFilter !== 'all') parts.push('context: ' + activeFilter);
          if (q) parts.push('search: "' + searchBox.value.trim() + '"');
          resultsBannerText.textContent =
            'Showing ' + visibleCardCount + ' matching ' +
            (visibleCardCount === 1 ? 'entry' : 'entries') +
            ' across all sections (' + parts.join(', ') + ').';
          resultsBanner.classList.remove('hidden');
        }} else {{
          resultsBanner.classList.add('hidden');
        }}

        document.querySelectorAll('[data-nav-group]').forEach(function (grp) {{
          if (q) grp.open = true;
          var anyMatch = false;
          grp.querySelectorAll('[data-nav-item]').forEach(function (leaf) {{
            var name = (leaf.getAttribute('data-nav-item') || '').toLowerCase();
            var leafText = (leaf.textContent || '').toLowerCase();
            var leafCtxs = (leaf.getAttribute('data-nav-contexts') || 'any').split(',').filter(Boolean);
            var matchesSearch = !q || name.includes(q) || leafText.includes(q);
            var matchesCtx = activeFilter === 'all' || leafCtxs.includes(activeFilter);
            leaf.classList.toggle('hidden', !matchesSearch);
            leaf.classList.toggle('nav-dimmed', !matchesCtx);
            if (matchesSearch) anyMatch = true;
          }});
          if (q) grp.classList.toggle('hidden', !anyMatch);
          else grp.classList.remove('hidden');
        }});

        syncTabsAndSidebar();
      }}

      clearResultsBtn.addEventListener('click', function () {{
        setFilterButton('all');
        searchBox.value = '';
        applyViewAndFilters();
        scrollContentToTop();
      }});

      function isTargetBlockedByFilters(target) {{
        if (!target) return false;
        if (target.classList.contains('hidden') || target.closest('.hidden')) return true;
        var inResultsMode = Boolean(searchBox.value.trim() || activeFilter !== 'all');
        if (inResultsMode && target.classList.contains('doc-view') && !target.querySelector('.api-card')) {{
          return true;
        }}
        return false;
      }}

      function openAncestorDetails(el) {{
        var p = el.parentElement;
        while (p) {{
          if (p.tagName === 'DETAILS') {{
            p.open = true;
          }}
          p = p.parentElement;
        }}
        if (el.tagName === 'DETAILS') {{
          el.open = true;
        }}
      }}

      function jumpToId(id, updateHash) {{
        if (!id) return false;
        var target = document.getElementById(id);
        if (!target) return false;

        clearAllHighlights();

        var prevViewId = currentViewId;
        var wasResultsMode = Boolean(searchBox.value.trim() || activeFilter !== 'all');
        var actions = [];

        if (isTargetBlockedByFilters(target)) {{
          if (activeFilter !== 'all') {{
            setFilterButton('all');
            actions.push('switched Context filter to All Contexts');
            applyViewAndFilters();
          }}
          if (isTargetBlockedByFilters(target) && searchBox.value.trim() !== '') {{
            searchBox.value = '';
            actions.push('cleared search filter');
            applyViewAndFilters();
          }}
        }}

        var targetView = target.closest('.doc-view');
        if (targetView) {{
          currentViewId = targetView.getAttribute('data-view-id') || currentViewId;
        }}
        applyViewAndFilters();

        openAncestorDetails(target);

        document.querySelectorAll('.nav-leaf.nav-active').forEach(function (n) {{
          n.classList.remove('nav-active');
        }});
        var matchingLeaf = document.querySelector('.nav-leaf[href="#' + CSS.escape(id) + '"]');
        if (matchingLeaf) {{
          matchingLeaf.classList.add('nav-active');
          var navGrp = matchingLeaf.closest('details[data-nav-group]');
          if (navGrp) navGrp.open = true;
        }}

        if (actions.length) {{
          var label = (target.querySelector('.sig, h2, h1') || target).textContent.trim();
          if (label.length > 60) label = id;
          showNotice('Navigated to ' + label + ' (' + actions.join(' & ') + ').');
        }}

        if (updateHash) {{
          history.pushState(null, '', '#' + id);
        }}

        var isSameView = (prevViewId === currentViewId) && !wasResultsMode;
        if (target === targetView) {{
          scrollContentToTop();
        }} else {{
          var containerTop = (window.innerWidth > 920 && mainContent) ? mainContent.getBoundingClientRect().top : 0;
          var dist = Math.abs(target.getBoundingClientRect().top - containerTop);
          var behavior = (isSameView && dist <= 1200) ? 'smooth' : 'auto';
          target.scrollIntoView({{ behavior: behavior, block: 'start' }});
        }}

        if (target !== targetView) {{
          void target.offsetWidth;
          target.classList.add('jump-highlight');
          activeHighlightTimer = setTimeout(function () {{
            target.classList.remove('jump-highlight');
            activeHighlightTimer = null;
          }}, 2200);
        }}
        return true;
      }}

      document.addEventListener('click', function (e) {{
        var link = e.target.closest('a[href^="#"]');
        if (link) {{
          var rawHref = link.getAttribute('href') || '';
          if (rawHref.length > 1) {{
            var targetId = decodeURIComponent(rawHref.slice(1));
            if (document.getElementById(targetId)) {{
              e.preventDefault();
              if (link.classList.contains('nav-group-link')) {{
                var grp = link.closest('details[data-nav-group]');
                if (grp) grp.open = true;
              }}
              jumpToId(targetId, true);
              return;
            }}
          }}
        }}

        var expandBtn = e.target.closest('[data-expand-table]');
        if (expandBtn) {{
          var card = document.getElementById(expandBtn.getAttribute('data-expand-table'));
          if (card) {{
            card.querySelectorAll('.subtable-group').forEach(function (d) {{
              if (!d.classList.contains('hidden')) d.open = true;
            }});
          }}
          return;
        }}

        var collapseBtn = e.target.closest('[data-collapse-table]');
        if (collapseBtn) {{
          var card2 = document.getElementById(collapseBtn.getAttribute('data-collapse-table'));
          if (card2) {{
            card2.querySelectorAll('.subtable-group').forEach(function (d) {{ d.open = false; }});
          }}
          return;
        }}

        var copyBtn = e.target.closest('[data-copy]');
        if (copyBtn) {{
          var pre = copyBtn.closest('.code-box')?.querySelector('pre');
          if (!pre) return;
          navigator.clipboard.writeText(pre.textContent || '').then(function () {{
            var prev = copyBtn.textContent;
            copyBtn.textContent = 'Copied!';
            setTimeout(function () {{ copyBtn.textContent = prev; }}, 1400);
          }});
        }}
      }});

      searchBox.addEventListener('input', applyViewAndFilters);
      document.querySelectorAll('[data-filter]').forEach(function (btn) {{
        btn.addEventListener('click', function () {{
          setFilterButton(btn.getAttribute('data-filter') || 'all');
          applyViewAndFilters();
        }});
      }});

      document.addEventListener('keydown', function (e) {{
        if (e.key === '/' && document.activeElement !== searchBox) {{
          e.preventDefault();
          searchBox.focus();
        }} else if (e.key === 'Escape' && document.activeElement === searchBox) {{
          searchBox.value = '';
          applyViewAndFilters();
          searchBox.blur();
        }}
      }});

      window.addEventListener('hashchange', function () {{
        if (location.hash.length > 1) {{
          jumpToId(decodeURIComponent(location.hash.slice(1)), false);
        }} else {{
          jumpToId('overview', false);
        }}
      }});

      if (location.hash.length > 1) {{
        jumpToId(decodeURIComponent(location.hash.slice(1)), false);
      }} else {{
        applyViewAndFilters();
      }}
    }})();
  </script>
</body>
</html>
"""

DOCS_PATH.write_text(final_html, encoding="utf-8")
print(
    f"Successfully rebuilt {DOCS_PATH}: {total_fn_count} fns, {ns_count} namespaces, "
    f"{len(class_views)} classes, {len(table_views)} tables, {len(enum_nav_leaves)} enums, {total_views} views"
)
