#!/usr/bin/env python3
"""History extractor for the ahga-detect-patterns skill.

Adapter for one history format: the session transcripts that Claude Code writes as JSON Lines
files under ~/.claude/projects/<project>/<session>.jsonl. It reads them, keeps the user's
requests and the actions taken, and prints the repeated ones as JSON in the format described
in ../SKILL.md ("History extract").

Standard library only. It reads local files and sends nothing over the network.
Its output contains extracts of private sessions: keep it local.

Usage:
  python3 extract_claude_code_history.py [--days 30] [--project TEXT] [--min-count 3]
      [--min-sessions 2] [--decisions ~/.ahga/patterns/decisions.json] [--projects-dir DIR]
"""

import argparse
import collections
import datetime
import hashlib
import json
import os
import re
import shlex
import sys
import unicodedata

FORMAT_VERSION = 1
MAX_EXAMPLES = 3
EXAMPLE_LENGTH = 200
REQUEST_TOKENS = 30
SIMILARITY = 0.5
NGRAM_SIZES = (3, 4, 5)
MAX_ITEMS = 25

# Programs whose first argument names the real action (git commit, pnpm test, ...).
PROGRAMS_WITH_SUBCOMMAND = {
    "git", "gh", "pnpm", "npm", "npx", "yarn", "bun", "docker", "kubectl", "flux", "sops",
    "helm", "cargo", "go", "make", "uv", "pip", "pip3", "brew", "terraform", "claude",
}
# Shell steps that only prepare the real command.
SETUP_PROGRAMS = {"cd", "export", "set", "source", ".", "true", ":"}
# Shell words that open or close a block, and the keywords that come before a command.
SHELL_BLOCKS = {"for", "while", "until", "if", "elif", "case", "done", "fi", "esac", "}", ")"}
SHELL_KEYWORDS = {"do", "then", "else", "{", "(", "!", "time"}
# Programs used to look around or edit files: too common to mean anything on their own.
EXPLORATION_PROGRAMS = {
    "cat", "sed", "grep", "rg", "head", "tail", "ls", "find", "echo", "printf", "wc", "awk", "sort",
    "uniq", "cut", "tr", "diff", "mkdir", "touch", "cp", "mv", "rm", "python", "python3", "node",
    "jq", "xargs", "test", "stat", "file", "which", "pwd", "date", "sleep", "tee",
}
MAX_REQUESTS = 300
# Tools that only keep the assistant's own bookkeeping, not the user's work.
IGNORED_TOOLS = re.compile(r"(^ToolSearch$|^TodoWrite$|ccd_turn__|ccd_view__|ccd_sidebar__)")
# Text the assistant's runtime injects into user turns.
INJECTED_PREFIXES = (
    "Base directory for this skill:",
    "[Request interrupted",
    "This session is being continued",
    "Caveat:",
)


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--projects-dir", default=os.path.expanduser("~/.claude/projects"))
    parser.add_argument("--days", type=int, default=30, help="look back this many days")
    parser.add_argument("--project", default="", help="keep sessions whose folder contains this text")
    parser.add_argument("--min-count", type=int, default=3, help="minimum occurrences")
    parser.add_argument("--min-sessions", type=int, default=2, help="minimum distinct sessions")
    parser.add_argument("--decisions", default=os.path.expanduser("~/.ahga/patterns/decisions.json"))
    return parser.parse_args()


def signature(kind, key):
    return hashlib.sha1(f"{kind}:{key}".encode()).hexdigest()[:10]


def without_accents(text):
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def anonymize(text, home=os.path.expanduser("~")):
    return text.replace(home, "~")


def shorten(text, length=EXAMPLE_LENGTH):
    text = " ".join(anonymize(text).split())
    return text if len(text) <= length else text[: length - 1] + "…"


def request_tokens(text):
    text = without_accents(text.lower())
    text = re.sub(r"https?://\S+", " ", text)
    text = re.sub(r"\d+", " ", text)
    return [t for t in re.findall(r"[a-z][a-z._-]+", text)][:REQUEST_TOKENS]


def user_text(entry):
    """Return (request text, slash command) typed by the user, or (None, None)."""
    content = (entry.get("message") or {}).get("content")
    if isinstance(content, list):
        parts = [b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text"]
        if not parts:  # tool results only
            return None, None
        content = "\n".join(parts)
    if not isinstance(content, str):
        return None, None
    text = content.strip()
    command = re.search(r"<command-name>\s*(/[\w:.-]+)", text)
    if command:
        return None, command.group(1)
    if text.startswith(INJECTED_PREFIXES):
        return None, None
    tag = re.match(r"<([\w-]+)>", text)
    if tag and tag.group(1).endswith("-command"):
        return None, "/" + tag.group(1)
    text = re.sub(r"</?pasted_content[^>]*>", " ", text)
    text = re.sub(r"<system-reminder>.*?</system-reminder>", " ", text, flags=re.S)
    if text.lstrip().startswith("<") or not text.strip():
        return None, None
    return text.strip(), None


def without_heredocs(command):
    """Drop the body of here-documents: it is data, not commands."""
    kept, delimiter = [], None
    for line in command.split("\n"):
        if delimiter:
            if line.strip() == delimiter:
                delimiter = None
            continue
        kept.append(line)
        start = re.search(r"<<-?\s*['\"]?(\w+)['\"]?", line)
        if start:
            delimiter = start.group(1)
    return "\n".join(kept)


def shell_segments(command):
    """Split a shell command on unquoted ;, &&, ||, | and line breaks."""
    segments, current, quote, escaped, index = [], [], None, False, 0
    while index < len(command):
        char = command[index]
        if escaped:
            current.append(char)
            escaped = False
        elif char == "\\" and quote != "'":
            current.append(char)
            escaped = True
        elif quote:
            current.append(char)
            if char == quote:
                quote = None
        elif char in "'\"":
            current.append(char)
            quote = char
        elif char in ";|\n" or command.startswith("&&", index):
            segments.append("".join(current))
            current = []
            if command.startswith(("&&", "||"), index):
                index += 1
        else:
            current.append(char)
        index += 1
    segments.append("".join(current))
    return [segment.strip() for segment in segments if segment.strip()]


def command_key(command):
    """Name a shell command by its first meaningful program, and subcommand when there is one.

    Returns (key, segment). The key is "~<program>" when the command only looks around or edits
    files."""
    exploration = None
    for segment in shell_segments(without_heredocs(command)):
        try:
            words = shlex.split(segment, comments=True)
        except ValueError:
            words = segment.split()
        while words and (words[0] in SHELL_KEYWORDS or ("=" in words[0] and not words[0].startswith("-"))):
            words = words[1:]  # do, then, VAR=value ...
        if not words or words[0] in SETUP_PROGRAMS or words[0] in SHELL_BLOCKS:
            continue
        program = os.path.basename(words[0])
        if program in EXPLORATION_PROGRAMS:
            exploration = exploration or ("~" + program, segment)
            continue
        arguments = [w for w in words[1:] if not w.startswith("-")]
        if program in PROGRAMS_WITH_SUBCOMMAND and arguments:
            if arguments[0] in ("exec", "dlx", "run", "x") and len(arguments) > 1:
                return f"{program} {arguments[0]} {os.path.basename(arguments[1])}", segment
            return f"{program} {arguments[0]}", segment
        return program, segment
    return exploration or (None, None)


def command_template(segment):
    """Shell command with paths, numbers and quoted text blurred, to spot exact repeats."""
    text = anonymize(segment)
    text = re.sub(r"'[^']*'|\"[^\"]*\"", "'…'", text)
    text = re.sub(r"\d+", "N", text)
    text = re.sub(r"(~|/)[\w./@-]+", "<path>", text)
    return " ".join(text.split())[:120]


def file_label(path, cwd):
    if cwd and path.startswith(cwd.rstrip("/") + "/"):
        return path[len(cwd.rstrip("/")) + 1:]
    return os.path.basename(path)


def tool_action(block, cwd):
    """Return (action key, raw example) for one tool call, or (None, None)."""
    name, data = block.get("name", ""), block.get("input") or {}
    if IGNORED_TOOLS.search(name):
        return None, None
    if name == "Bash":
        command = data.get("command", "")
        key, segment = command_key(command)
        if not key or key.startswith("~"):
            return None, None  # exploration: not a repeated action worth a component
        return f"run {key}", segment
    if name == "Skill":
        return f"skill {data.get('skill')}", None
    if name in ("Agent", "Task"):
        return f"agent {data.get('subagent_type') or 'default'}", data.get("description")
    if name == "Read" and data.get("file_path"):
        return f"read {file_label(data['file_path'], cwd)}", None
    if name in ("Edit", "Write", "NotebookEdit"):
        return None, None  # every edit touches different content
    return f"tool {name}", None


def read_sessions(args):
    since = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=args.days)
    sessions = []
    if not os.path.isdir(args.projects_dir):
        sys.exit(f"No history folder at {args.projects_dir}")
    for project in sorted(os.listdir(args.projects_dir)):
        folder = os.path.join(args.projects_dir, project)
        if not os.path.isdir(folder) or args.project not in project:
            continue
        for name in sorted(os.listdir(folder)):  # top level only: sub-folders hold sub-agents
            path = os.path.join(folder, name)
            if not name.endswith(".jsonl") or not os.path.isfile(path):
                continue
            if datetime.datetime.fromtimestamp(os.path.getmtime(path), datetime.timezone.utc) < since:
                continue
            session = read_session(path, since)
            if session["requests"] or session["actions"]:
                sessions.append(session)
    return sessions


def read_session(path, since):
    session = {"id": os.path.basename(path)[:8], "project": None, "requests": [], "actions": [],
               "after_component": []}
    last_component = None
    with open(path, encoding="utf-8", errors="replace") as handle:
        for line in handle:
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            if entry.get("type") not in ("user", "assistant") or entry.get("isSidechain") or entry.get("isMeta"):
                continue
            stamp = entry.get("timestamp")
            if stamp and stamp < since.isoformat().replace("+00:00", "Z"):
                continue
            cwd = entry.get("cwd") or ""
            if cwd and not session["project"]:
                session["project"] = os.path.basename(cwd.rstrip("/"))
            if entry["type"] == "user":
                text, command = user_text(entry)
                if command:
                    session["actions"].append((f"command {command}", None))
                    last_component = command
                if text:
                    session["requests"].append(text)
                    if last_component:
                        session["after_component"].append((last_component, text))
                        last_component = None
                continue
            content = (entry.get("message") or {}).get("content")
            for block in content if isinstance(content, list) else []:
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    key, raw = tool_action(block, cwd)
                    if key:
                        session["actions"].append((key, raw))
                        if key.startswith(("skill ", "agent ")):
                            last_component = key.split(" ", 1)[1]
    session["project"] = session["project"] or "unknown"
    return session


def load_decisions(path):
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def still_open(item, decisions):
    """Hide accepted and never-again patterns; bring back a rejected one once it has doubled."""
    decision = decisions.get(item["signature"])
    if not decision:
        return True
    if decision.get("decision") == "rejected":
        return item["count"] >= 2 * int(decision.get("count", 0) or 0)
    return False


def keep(items, args, decisions):
    items = [i for i in items if i["count"] >= args.min_count and len(i["sessions"]) >= args.min_sessions]
    items = [i for i in items if still_open(i, decisions)]
    items.sort(key=lambda i: (len(i["sessions"]), i["count"]), reverse=True)
    for item in items:
        item["sessions"] = sorted(item["sessions"])
        item["projects"] = sorted(item["projects"])
    return items[:MAX_ITEMS]


def repeated_requests(sessions):
    clusters = []
    for session in sessions:
        for text in session["requests"]:
            tokens = set(request_tokens(text))
            if not tokens:
                continue
            for cluster in clusters:
                if len(tokens & cluster["tokens"]) / len(tokens | cluster["tokens"]) >= SIMILARITY:
                    break
            else:
                cluster = {"tokens": tokens, "count": 0, "sessions": set(), "projects": set(), "examples": []}
                clusters.append(cluster)
            cluster["count"] += 1
            cluster["sessions"].add(session["id"])
            cluster["projects"].add(session["project"])
            if len(cluster["examples"]) < MAX_EXAMPLES:
                cluster["examples"].append(shorten(text))
    items = []
    for cluster in clusters:
        key = " ".join(sorted(cluster.pop("tokens")))
        items.append({"signature": signature("request", key), **cluster})
    return items


def repeated_commands(sessions):
    found = {}
    for session in sessions:
        for key, raw in session["actions"]:
            if not key.startswith("run ") or not raw:
                continue
            template = command_template(raw)
            item = found.setdefault(template, {"signature": signature("command", template), "template": template,
                                               "count": 0, "sessions": set(), "projects": set(), "examples": []})
            item["count"] += 1
            item["sessions"].add(session["id"])
            item["projects"].add(session["project"])
            if len(item["examples"]) < MAX_EXAMPLES and shorten(raw) not in item["examples"]:
                item["examples"].append(shorten(raw))
    return list(found.values())


def repeated_sequences(sessions):
    found = {}
    for session in sessions:
        actions = [key for key, _ in session["actions"]]
        actions = [a for i, a in enumerate(actions) if i == 0 or a != actions[i - 1]]
        for size in NGRAM_SIZES:
            for start in range(len(actions) - size + 1):
                gram = tuple(actions[start:start + size])
                if len(set(gram)) < 2:
                    continue
                item = found.setdefault(gram, {"signature": signature("sequence", " > ".join(gram)),
                                               "actions": list(gram), "count": 0, "sessions": set(),
                                               "projects": set()})
                item["count"] += 1
                item["sessions"].add(session["id"])
                item["projects"].add(session["project"])
    items = list(found.values())
    # Drop a sequence when a longer kept one contains it in the same sessions.
    longest_first = sorted(items, key=lambda i: len(i["actions"]), reverse=True)
    kept = []
    for item in longest_first:
        joined = " > ".join(item["actions"])
        if any(joined in " > ".join(k["actions"]) and k["sessions"] == item["sessions"] for k in kept):
            continue
        kept.append(item)
    return kept


def follow_ups(sessions):
    """Request that came right after each component ran: a correction there points to a fix."""
    found = collections.defaultdict(list)
    for session in sessions:
        for component, text in session["after_component"]:
            if len(found[component]) < 5:
                found[component].append({"session": session["id"], "request": shorten(text)})
    return dict(found)


def main():
    args = parse_args()
    decisions = load_decisions(args.decisions)
    sessions = read_sessions(args)
    usage = collections.Counter(key.split(" ", 1)[1] for s in sessions for key, _ in s["actions"]
                                if key.startswith(("skill ", "agent ", "command ")))
    result = {
        "format": FORMAT_VERSION,
        "source": "claude-code",
        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "window_days": args.days,
        "thresholds": {"min_count": args.min_count, "min_sessions": args.min_sessions},
        "sessions": [{"id": s["id"], "project": s["project"], "requests": len(s["requests"]),
                      "actions": len(s["actions"])} for s in sessions],
        "repeated_requests": keep(repeated_requests(sessions), args, decisions),
        "repeated_commands": keep(repeated_commands(sessions), args, decisions),
        "repeated_sequences": keep(repeated_sequences(sessions), args, decisions),
        "component_usage": dict(usage.most_common()),
        "requests": [{"session": s["id"], "project": s["project"], "text": shorten(t, 160)}
                     for s in sessions for t in s["requests"]][-MAX_REQUESTS:],
        "after_component": follow_ups(sessions),
    }
    json.dump(result, sys.stdout, ensure_ascii=False, indent=1)
    print()


if __name__ == "__main__":
    main()
