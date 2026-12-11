#!/usr/bin/env python3
"""
Wolf Howl — Antigravity Stop Hook (desktop/wolf-say-hook.py)
Optional hook for ~/.gemini/config/hooks.json; triggers wolf-say immediately
when Antigravity finishes a turn, non-blocking (<20ms).
"""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

MUTE_FILE = Path.home() / ".wolf-say-mute"
STATE_FILE = Path("/tmp/wolf_howl_last_step.json")
WOLF_SAY = shutil.which("wolf-say") or str(Path.home() / ".local" / "bin" / "wolf-say")
MAX_CHARS = 850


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


def latest_reply(transcript_path: str):
    p = Path(transcript_path)
    if not p.exists():
        return None, None
    full_p = p.with_name("transcript_full.jsonl")
    target = full_p if full_p.exists() else p
    try:
        lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
    except Exception:
        return None, None
    for line in reversed(lines):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except Exception:
            continue
        if row.get("type") == "PLANNER_RESPONSE" and not row.get("tool_calls"):
            content = str(row.get("content") or "").strip()
            if content:
                return row.get("step_index"), content
    return None, None


def main() -> int:
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except Exception:
        payload = {}

    if not MUTE_FILE.exists() and payload.get("terminationReason") in (None, "", "NO_TOOL_CALL"):
        tpath = payload.get("transcriptPath") or ""
        conv_id = payload.get("conversationId") or ""
        step_idx, content = latest_reply(tpath)
        if content:
            try:
                last = json.loads(STATE_FILE.read_text())
            except Exception:
                last = {}
            key = f"agy:{conv_id}:{step_idx}"
            if last.get("key") != key:
                try:
                    STATE_FILE.write_text(json.dumps({"key": key}))
                except Exception:
                    pass
                spoken = clean_for_speech(content)
                if spoken and os.path.exists(WOLF_SAY):
                    subprocess.Popen(
                        [WOLF_SAY, spoken],
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        start_new_session=True,
                    )

    sys.stdout.write("{}\n")
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
