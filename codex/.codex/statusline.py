"""Codex status line provider (newline-delimited MCP over stdio).

Mirrors the Claude Code status line in claude/.claude/statusline.sh:
  model effort   dir branch   context   5h limit   weekly limit
Model and effort use WoW item rarity colors; context and limits use
traffic-light colors. Icons are Hack Nerd Font glyphs.

Codex reads the footer about once a second with a 1 s time limit; an error
or timeout stops polling until the provider is reselected in /statusline.
"""

import json
import os
import re
import subprocess
import sys
import time

SERVER = "pabu-statusline"
URI = f"ui://{SERVER}/footer"
TOOL = {
    "name": "statusline",
    "title": "Pabu status line",
    "description": "Model, effort, git branch, context and usage limits.",
    "inputSchema": {"type": "object", "properties": {}},
    "_meta": {"openai/ui": {"entrypoints": [{"type": "statusline", "resourceUri": URI}]}},
}

# ---- tweakables ----------------------------------------------------------
CTX_WARN, CTX_CRIT = 100_000, 150_000   # context tokens: yellow / red from
LIM_WARN, LIM_CRIT = 75, 90             # limit %: yellow / red from
MAIN_BRANCHES = {"main", "master"}      # green; any other branch is amber

# Model rarity: the newest version is legendary, each older minor version of
# the same major steps down once; older majors are common. "mini"/"nano"
# variants step down once more. The newest version is read from Codex's model
# list (models_cache.json); FALLBACK_LATEST is used when that is unavailable.
FALLBACK_LATEST = (6, 2)

# Same scale as the Claude status line
EFFORT_TIER = {"max": 4, "xhigh": 3, "high": 2, "medium": 1, "low": 0}

# WoW item quality colors
RARITY = {4: "#ff8000", 3: "#a335ee", 2: "#0070dd", 1: "#1eff00", 0: "#ffffff"}
POOR = "#9d9d9d"
# Terminal palette (ANSI), like the Claude status line's \033[32m/33m/31m
GREEN, YELLOW, RED = "green", "yellow", "red"
WHITE, AMBER, DIM = "#ffffff", "#ffaf00", "#808080"

# Hack Nerd Font icons
I_MODEL = "\U000F06A9"   # md-robot
I_EFFORT = "\U000F04C5"  # md-speedometer
I_DIR = "\U000F0256"     # md-folder_outline
I_BRANCH = ""      # dev-git_branch
I_CTX = "\U000F09D1"     # md-brain
I_WARN = ""        # fa-warning
I_5H = "\U000F051F"      # md-timer_sand
I_WEEK = "\U000F0A33"    # md-calendar_week
# --------------------------------------------------------------------------

# Debugging: `touch ~/.codex/statusline-debug` makes every read save the raw
# snapshot to ~/.codex/statusline-state.json; delete the flag to stop.
CODEX_DIR = os.environ.get("CODEX_HOME") or os.path.expanduser("~/.codex")
DEBUG_FLAG = os.path.join(CODEX_DIR, "statusline-debug")
DEBUG_DUMP = os.path.join(CODEX_DIR, "statusline-state.json")

_branch_cache = {}  # cwd -> (expires_at, branch)


def version(model_id):
    m = re.search(r"gpt-(\d+)(?:\.(\d+))?", model_id or "")
    return (int(m.group(1)), int(m.group(2) or 0)) if m else None


def latest_version():
    try:
        with open(os.path.join(CODEX_DIR, "models_cache.json")) as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return FALLBACK_LATEST
    slugs = []

    def walk(node):
        if isinstance(node, dict):
            if isinstance(node.get("slug"), str):
                slugs.append(node["slug"])
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(data)
    versions = [v for v in map(version, slugs) if v]
    return max(versions) if versions else FALLBACK_LATEST


LATEST_VERSION = latest_version()


def text(s, color=None, bold=False):
    props = {}
    if color:
        props["color"] = color
    if bold:
        props["weight"] = "bold"
    return {"type": "text", "props": props, "children": [s]}


def group(*children):
    return {"type": "row", "props": {"gap": 1}, "children": list(children)}


def rarity(tier):
    return RARITY.get(tier, POOR)


def model_tier(model_id):
    v = version(model_id)
    if not v:
        return 0
    major, minor = v
    if major != LATEST_VERSION[0]:
        return 0 if major < LATEST_VERSION[0] else 4
    tier = 4 - max(0, LATEST_VERSION[1] - minor)
    if re.search(r"mini|nano", model_id):
        tier -= 1
    return max(tier, 0)


def traffic(value, warn, crit):
    return RED if value >= crit else YELLOW if value >= warn else GREEN


def countdown(resets_at):
    s = max(0, int(resets_at - time.time()))
    d, h, m = s // 86400, s % 86400 // 3600, s % 3600 // 60
    if d:
        return f"{d}d{h}h"
    return f"{h}h{m:02d}m" if h else f"{m}m"


def git_branch(cwd):
    now = time.monotonic()
    hit = _branch_cache.get(cwd)
    if hit and hit[0] > now:
        return hit[1]
    try:
        out = subprocess.run(
            ["git", "-C", cwd, "branch", "--show-current"],
            capture_output=True, text=True, timeout=0.3,
        )
        branch = out.stdout.strip() if out.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        branch = ""
    _branch_cache[cwd] = (now + 5, branch)
    return branch


def limit_windows(account):
    """Yield (icon, window) for the 5h and weekly windows of the main limit."""
    snaps = account.get("rate_limits") or []
    snap = next((s for s in snaps if s.get("limit_id") == "codex"), snaps[0] if snaps else None)
    if not snap:
        return
    for key in ("primary_limit", "secondary_limit"):
        w = snap.get(key)
        if not w or w.get("used_percent") is None:
            continue
        minutes = w.get("window_minutes") or 0
        yield (I_WEEK if minutes >= 24 * 60 else I_5H), w


def render(state):
    thread = state.get("thread") or {}
    model = thread.get("model") or {}
    items = []

    mt = model_tier(model.get("id") or model.get("display_name"))
    items.append(text(f"{I_MODEL} {model.get('display_name') or 'Codex'}", rarity(mt), mt >= 4))
    effort = model.get("reasoning_level")
    if effort:
        et = EFFORT_TIER.get(effort, -1)
        items[-1] = group(items[-1], text(f"{I_EFFORT} {effort}", rarity(et), et >= 4))

    cwd = (thread.get("workspace") or {}).get("cwd")
    if cwd:
        loc = [text(f"{I_DIR} {cwd.rstrip('/').rsplit('/', 1)[-1] or '/'}", WHITE)]
        branch = git_branch(cwd)
        if branch:
            loc.append(text(f"{I_BRANCH} {branch}", GREEN if branch in MAIN_BRANCHES else AMBER))
        items.append(group(*loc))

    ctx = (thread.get("usage") or {}).get("context") or {}
    tokens = ctx.get("used_tokens")
    pct, size = ctx.get("used_percentage"), ctx.get("context_window_size")
    if not tokens and pct is not None and size:
        tokens = round(pct * size / 100)
    if tokens:
        c = traffic(tokens, CTX_WARN, CTX_CRIT)
        label = f"{I_CTX} {round(tokens / 1000)}k"
        if tokens >= CTX_CRIT:
            label = f"{I_WARN} {label}"
        items.append(text(label, c, tokens >= CTX_CRIT))
    elif pct is not None:  # only a percentage: color it like the limits
        items.append(text(f"{I_CTX} {int(pct)}%", traffic(pct, LIM_WARN, LIM_CRIT)))

    for icon, w in limit_windows(state.get("account") or {}):
        pct = w["used_percent"]
        parts = [text(f"{icon} {int(pct)}%", traffic(pct, LIM_WARN, LIM_CRIT))]
        if w.get("resets_at"):
            parts.append(text(countdown(w["resets_at"]), DIM))
        items.append(group(*parts))

    return {"type": "row", "props": {"gap": 3, "wrap": "wrap"}, "children": items}


def respond(method, params):
    if method == "initialize":
        return {
            "protocolVersion": "2025-06-18",
            "capabilities": {"tools": {}, "resources": {}},
            "serverInfo": {"name": SERVER, "version": "1.0"},
        }
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": [TOOL]}
    if method == "tools/call":
        if params.get("name") != TOOL["name"]:
            raise ValueError("Unknown tool name")
        return {"content": [{"type": "text", "text": f"The statusline resource is {URI}."}]}
    if method == "resources/list":
        return {"resources": [{"name": "footer", "uri": URI, "mimeType": "application/json"}]}
    if method == "resources/templates/list":
        return {"resourceTemplates": []}
    if method == "resources/read":
        if params.get("uri") != URI:
            raise ValueError("Unknown resource URI")
        state = params.get("_meta", {}).get("com.openai/codex-statusline-state", {})
        if os.path.exists(DEBUG_FLAG):
            try:
                with open(DEBUG_DUMP, "w") as fh:
                    json.dump(state, fh, indent=2)
            except OSError:
                pass
        try:
            tree = render(state)
        except Exception as exc:  # never stop the footer over a rendering bug
            tree = text(f"statusline error: {type(exc).__name__}", RED)
        return {
            "contents": [{"uri": URI, "mimeType": "application/json",
                          "text": json.dumps(tree, ensure_ascii=False)}]
        }
    raise KeyError(method)


def main():
    for line in sys.stdin.buffer:
        reply = {"jsonrpc": "2.0", "id": None}
        try:
            request = json.loads(line)
            if not isinstance(request, dict) or not isinstance(request.get("method"), str):
                reply["error"] = {"code": -32600, "message": "Invalid request"}
            elif "id" not in request:
                continue
            else:
                reply["id"] = request["id"]
                reply["result"] = respond(request["method"], request.get("params", {}))
        except json.JSONDecodeError:
            reply["error"] = {"code": -32700, "message": "Parse error"}
        except KeyError:
            reply["error"] = {"code": -32601, "message": "Method not found"}
        except (TypeError, ValueError, AttributeError):
            reply["error"] = {"code": -32602, "message": "Invalid parameters"}
        print(json.dumps(reply), flush=True)


if __name__ == "__main__":
    main()
