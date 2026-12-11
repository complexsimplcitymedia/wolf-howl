#!/usr/bin/env python3
"""
Wolf Howl — AI Readback Watcher (desktop/wolf-say-daemon.py)
Watches local Antigravity and Claude Code transcripts and automatically reads
every new assistant reply aloud through wolf-say -> your phone.
"""
import json
import re
import shutil
import subprocess
import time
from pathlib import Path

MUTE_FILE = Path.home() / ".wolf-say-mute"
STATE_FILE = Path("/tmp/wolf_howl_last_step.json")
WOLF_SAY = shutil.which("wolf-say") or str(Path.home() / ".local" / "bin" / "wolf-say")
MAX_CHARS = 850
POLL_SEC = 0.8


def clean_for_speech(text: str) -> str:
    text = re.sub(r"```[\s\S]*?```", " code snippet omitted. ", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"(?:/[A-Za-z0-9._-]+){2,}", "", text)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"[*_~#>|]", " ", text)
    text = re.sub(r"^\s*[-+•]\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > MAX_CHARS:
        cut = text[:MAX_CHARS]
        m = re.search(r"[.!?][^.!?]*$", cut)
        text = cut[: m.end()].strip() if m and m.end() > 200 else cut.strip()
    return text


def recent_transcripts():
    out = []
    now = time.time()

    claude_dir = Path.home() / ".claude" / "projects"
    if claude_dir.exists():
        for p in claude_dir.rglob("*.jsonl"):
            try:
                st = p.stat()
                if now - st.st_mtime < 3600:
                    out.append((st.st_mtime, "claude", p))
            except OSError:
                pass

    for root in (
        Path.home() / ".gemini" / "antigravity-cli" / "brain",
        Path.home() / ".gemini" / "antigravity" / "brain",
        Path.home() / ".gemini" / "antigravity-ide" / "brain",
    ):
        if not root.exists():
            continue
        for conv in root.iterdir():
            if not conv.is_dir():
                continue
            target = conv / ".system_generated" / "logs" / "transcript_full.jsonl"
            if not target.exists():
                target = conv / ".system_generated" / "logs" / "transcript.jsonl"
            if target.exists():
                try:
                    st = target.stat()
                    if now - st.st_mtime < 3600:
                        out.append((st.st_mtime, "agy", target))
                except OSError:
                    pass

    out.sort(reverse=True)
    return out[:6]


def latest_message(kind: str, path: Path):
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except Exception:
        return None, None

    for idx in range(len(lines) - 1, max(-1, len(lines) - 45), -1):
        line = lines[idx].strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except Exception:
            continue

        if kind == "agy":
            if row.get("type") == "PLANNER_RESPONSE" and not row.get("tool_calls"):
                content = str(row.get("content") or "").strip()
                if content:
                    step = row.get("step_index", idx)
                    return f"agy:{path.parent.parent.parent.name}:{step}", content
        elif kind == "claude":
            if row.get("type") == "assistant":
                msg = row.get("message") or {}
                blocks = msg.get("content") if isinstance(msg, dict) else None
                if isinstance(blocks, list):
                    texts = [b.get("text", "") for b in blocks if isinstance(b, dict) and b.get("type") == "text"]
                    has_tool = any(isinstance(b, dict) and b.get("type") == "tool_use" for b in blocks)
                    joined = " ".join(t.strip() for t in texts if t.strip()).strip()
                    if joined and not has_tool:
                        uid = row.get("uuid", idx)
                        return f"claude:{uid}", joined
    return None, None


def get_last_key() -> str:
    try:
        return json.loads(STATE_FILE.read_text()).get("key", "")
    except Exception:
        return ""


def set_last_key(key: str) -> None:
    try:
        STATE_FILE.write_text(json.dumps({"key": key}))
    except Exception:
        pass


def main() -> None:
    seen: dict[str, str] = {}
    for _, kind, path in recent_transcripts():
        key, _ = latest_message(kind, path)
        if key:
            seen[str(path)] = key

    print("[wolf-say-daemon] watching Antigravity and Claude Code transcripts", flush=True)
    while True:
        try:
            if not MUTE_FILE.exists():
                for _, kind, path in recent_transcripts():
                    key, content = latest_message(kind, path)
                    if not key or not content:
                        continue
                    prev = seen.get(str(path))
                    if prev is None:
                        seen[str(path)] = key
                        continue
                    if key != prev:
                        seen[str(path)] = key
                        if get_last_key() == key:
                            continue
                        set_last_key(key)
                        spoken = clean_for_speech(content)
                        if spoken:
                            subprocess.Popen(
                                [WOLF_SAY, spoken],
                                stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL,
                                start_new_session=True,
                            )
        except Exception as exc:
            print(f"[wolf-say-daemon] error: {exc}", flush=True)
        time.sleep(POLL_SEC)


if __name__ == "__main__":
    main()
