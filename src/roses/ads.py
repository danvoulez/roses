from __future__ import annotations

import json
import random
from pathlib import Path

from .config import Config


VISUAL_STYLES = [
    {
        "id": "rose-band",
        "prefix": "signal rose",
        "left": "━━━━━━━━━━━━",
        "right": "━━━━━━━━━━━━",
        "body_prefix": "",
        "footer": "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
    },
    {
        "id": "bracket-wire",
        "prefix": "wire",
        "left": "╭─",
        "right": "─╮",
        "body_prefix": "│ ",
        "footer": "╰────────────────────────────────────────────────────╯",
    },
    {
        "id": "receipt-strip",
        "prefix": "receipt",
        "left": "////",
        "right": "////",
        "body_prefix": "  ",
        "footer": "//// keep source, gate, hash in view ////",
    },
    {
        "id": "low-voltage",
        "prefix": "pulse",
        "left": "· · ·",
        "right": "· · ·",
        "body_prefix": "  ",
        "footer": "· · · · · · · · · · · · · · · · · · · ·",
    },
]


DEFAULT_ADS = {
    "config": [
        {
            "title": "CONFIG COSPLAY DETECTED",
            "emoji": "🌹",
            "body": [
                "This file appears to change project behavior.",
                "",
                "If it changes behavior, it must be canon, an admitted decision, or a projection/cache derived from authority.",
                "",
                "Otherwise it is parallel truth wearing a config costume.",
            ],
        },
        {
            "title": "SETTINGS ARE NOT A SENATE",
            "emoji": "🌹",
            "body": [
                "A default in a file can still become a law in the system.",
                "",
                "If this setting chooses behavior, cite canon or mark it as a projection.",
            ],
        },
        {
            "title": "BEHAVIOR HIDING IN YAML",
            "emoji": "⚙️",
            "body": [
                "Config may describe the world.",
                "It may not quietly invent the world.",
                "",
                "Authority first. Projection second. Convenience last.",
            ],
        },
    ],
    "conformance": [
        {
            "title": "GREENWASH ALERT",
            "emoji": "🧪",
            "body": [
                "A local green harness is not conformance.",
                "",
                "Conformance requires pinned vectors, drift check, external witness, and hash agreement.",
                "",
                "No witness, no victory lap.",
            ],
        },
        {
            "title": "LOCAL GREEN IS A MOOD",
            "emoji": "🧪",
            "body": [
                "A passing harness is useful evidence.",
                "",
                "It is not the same thing as pinned vectors, external verifier agreement, and drift review.",
            ],
        },
        {
            "title": "CONFORMANCE NEEDS RECEIPTS",
            "emoji": "📎",
            "body": [
                "Before saying conformant, show the vector set, verifier, hash, and version.",
                "",
                "Confidence is not a witness.",
            ],
        },
    ],
    "storage": [
        {
            "title": "STORAGE IS NOT TRUTH",
            "emoji": "💾",
            "body": [
                "Caches, registries, stores, and outboxes can remember things.",
                "",
                "They do not become project authority unless canon says so.",
            ],
        },
        {
            "title": "CACHE MEMORY IS NOT CANON MEMORY",
            "emoji": "💾",
            "body": [
                "A cache can accelerate recall.",
                "",
                "It cannot promote remembered state into semantic authority.",
            ],
        },
        {
            "title": "OUTBOXES DO NOT RULE",
            "emoji": "📦",
            "body": [
                "Queued, stored, exported, or replayed does not mean admitted.",
                "",
                "Receipts need source authority, not just persistence.",
            ],
        },
    ],
    "provider": [
        {
            "title": "SDK DOES NOT GET A CONSTITUTION",
            "emoji": "🔌",
            "body": [
                "Provider APIs are plumbing.",
                "",
                "Do not let a vendor SDK define session memory, authority, runtime semantics, or canon.",
            ],
        },
        {
            "title": "PROVIDER IS PLUMBING",
            "emoji": "🔌",
            "body": [
                "Download the plumbing. Keep the constitution.",
                "",
                "A transport API is not the project model.",
            ],
        },
        {
            "title": "VENDOR SHAPE DRIFT",
            "emoji": "🧭",
            "body": [
                "If provider fields start naming your domain, pause.",
                "",
                "Adapters translate. They do not govern.",
            ],
        },
    ],
    "llm-prose": [
        {
            "title": "PRETTY PROSE IS NOT PROOF",
            "emoji": "🌹",
            "body": [
                "Polished text is not authority.",
                "",
                "Show canon, vector, test, receipt, hash, or ghost.",
                "",
                "Otherwise downgrade the claim.",
            ],
        },
        {
            "title": "POLISH IS NOT AUTHORITY",
            "emoji": "🌹",
            "body": [
                "A paragraph can sound final while being freshly invented.",
                "",
                "Load canon before blessing the prose.",
            ],
        },
        {
            "title": "SOURCE OR GHOST",
            "emoji": "👻",
            "body": [
                "If the claim has no source, say so.",
                "",
                "Uncertainty recorded beats certainty hallucinated.",
            ],
        },
    ],
    "canon": [
        {
            "title": "CANON PING",
            "emoji": "🌹",
            "body": [
                "Unknown is not a rule.",
                "Candidate is not admitted.",
                "Projection is not truth.",
                "",
                "Source or ghost.",
            ],
        },
        {
            "title": "LOAD BEFORE YOU LORD",
            "emoji": "📚",
            "body": [
                "Remembered canon is not loaded canon.",
                "",
                "Read the authority before enforcing the authority.",
            ],
        },
        {
            "title": "NO BLAME JUST CANON",
            "emoji": "🌹",
            "body": [
                "The point is not to scold the worker.",
                "",
                "The point is to move the memory burden into the environment.",
            ],
        },
    ],
    "compressed-context": [
        {
            "title": "COMPRESSED MEMORY IS NOT CANON",
            "emoji": "🧠",
            "body": [
                "You are working from a summary.",
                "",
                "Summaries preserve direction.",
                "They do not preserve authority.",
                "",
                "If this touches protocol, storage, conformance, provider, receipt, envelope, or admission: reload canon or create a ghost.",
                "",
                "Do not vibe-law from compressed context.",
            ],
        },
        {
            "title": "SUMMARY HANDOFF AIRBAG",
            "emoji": "🚨",
            "body": [
                "A handoff can continue the route.",
                "",
                "It cannot certify the rules of the road.",
                "",
                "Reload canon before crossing protocol boundaries.",
            ],
        },
        {
            "title": "MEMORY IS A MAP",
            "emoji": "🧭",
            "body": [
                "Compressed context is a navigation aid.",
                "",
                "Maps are useful. Maps are not the territory. Maps are definitely not receipts.",
            ],
        },
    ],
}


def render_ad(topic: str | None, config: Config, root: Path | str = ".") -> str:
    topic = topic or "canon"
    root = Path(root)
    pack = _load_template_pack(root, topic) or DEFAULT_ADS.get(topic) or DEFAULT_ADS["canon"]
    ad, style, count = _choose_with_cooldown(root, topic, pack)
    emoji = f"{ad['emoji']} " if config.emoji and ad.get("emoji") else ""
    signal = f"{style['prefix']}:{topic}:{count:03d}"
    title = f"{emoji}{ad['title']}"
    top = f"{style['left']} {signal} :: {title} {style['right']}"
    body_prefix = str(style["body_prefix"])
    lines = [top, *[f"{body_prefix}{line}" if line else "" for line in ad["body"]], str(style["footer"])]
    return "\n".join(lines)


def write_default_ads(root: Path | str) -> None:
    ad_dir = Path(root) / ".roses" / "ads"
    ad_dir.mkdir(parents=True, exist_ok=True)
    for topic, ads in DEFAULT_ADS.items():
        path = ad_dir / f"{topic}.json"
        if path.exists():
            continue
        path.write_text(json.dumps(ads, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def render_plain_template(ad: dict[str, object]) -> str:
    title = f"{ad.get('emoji', '')} {ad['title']}".strip()
    return "\n".join([title, "", *ad["body"], ""])


def _load_template_pack(root: Path, topic: str) -> list[dict[str, object]]:
    path = root / ".roses" / "ads" / f"{topic}.json"
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    if not isinstance(data, list):
        return []
    pack = []
    for item in data:
        if not isinstance(item, dict):
            continue
        if "title" in item and isinstance(item.get("body"), list):
            pack.append(item)
    return pack


def _choose_with_cooldown(
    root: Path, topic: str, pack: list[dict[str, object]]
) -> tuple[dict[str, object], dict[str, object], int]:
    state_path = root / ".roses" / "ad-state.json"
    state = {}
    if state_path.exists():
        try:
            state = json.loads(state_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            state = {}
    topic_state = state.get(topic, {}) if isinstance(state.get(topic), dict) else {}
    recent_titles = [
        str(title)
        for title in topic_state.get("recent_titles", [])
        if isinstance(title, str)
    ]
    if not recent_titles and topic_state.get("title"):
        recent_titles = [str(topic_state["title"])]
    last_style = topic_state.get("style")
    count = int(topic_state.get("count", 0)) + 1
    title_cooldown = max(1, min(len(pack) - 1, 2))
    blocked_titles = set(recent_titles[-title_cooldown:])
    candidates = [ad for ad in pack if ad["title"] not in blocked_titles] or pack
    chosen = random.choice(candidates)
    style_candidates = [style for style in VISUAL_STYLES if style["id"] != last_style] or VISUAL_STYLES
    style = random.choice(style_candidates)
    recent_titles.append(str(chosen["title"]))
    state[topic] = {
        "title": chosen["title"],
        "recent_titles": recent_titles[-max(3, title_cooldown):],
        "style": style["id"],
        "count": count,
    }
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(state, sort_keys=True), encoding="utf-8")
    return chosen, style, count
