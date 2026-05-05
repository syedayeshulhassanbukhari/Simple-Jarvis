import os
import re
import subprocess
from urllib.parse import quote_plus

EXIT_PHRASES = {"q", "quit", "exit", "goodbye", "stop"}
DEFAULT_APP_ALIASES = {
    "chrome": "chrome",
    "google chrome": "chrome",
    "edge": "msedge",
    "microsoft edge": "msedge",
    "vscode": "code",
    "vs code": "code",
    "visual studio code": "code",
    "notepad": "notepad",
    "word": "winword",
    "microsoft word": "winword",
    "file explorer": "explorer",
    "explorer": "explorer",
}


def is_exit_command(text):
    return text.strip().lower() in EXIT_PHRASES


def open_word():
    subprocess.Popen(["cmd", "/c", "start", "", "winword"], shell=False)


def open_explorer(path=None):
    if path:
        subprocess.Popen(["explorer", path], shell=False)
        return
    subprocess.Popen(["cmd", "/c", "start", "", "explorer"], shell=False)


def _open_app(command):
    subprocess.Popen(["cmd", "/c", "start", "", command], shell=False)


def _open_path(path):
    os.startfile(path)


def _open_url(url, app_cmd=None):
    if app_cmd:
        subprocess.Popen(["cmd", "/c", "start", "", app_cmd, url], shell=False)
        return
    os.startfile(url)


def _normalize_path(text):
    trimmed = text.strip().strip("\"'")
    trimmed = re.sub(r"[\s\.,!?]+$", "", trimmed)
    expanded = os.path.expandvars(os.path.expanduser(trimmed))
    return os.path.normpath(expanded)


def _looks_like_path(text):
    if re.match(r"^[a-zA-Z]:[\\/]", text):
        return True
    if text.startswith("\\\\"):
        return True
    return "\\" in text or "/" in text


def _extract_open_target(text):
    match = re.search(r"\b(open|start|launch)\b\s+(.*)", text, flags=re.IGNORECASE)
    if not match:
        return ""
    target = match.group(2).strip()
    target = re.sub(r"^(the|a|an)\s+", "", target, flags=re.IGNORECASE)
    return target.strip()


def _extract_search_query(text):
    match = re.search(r"\bsearch\b\s+(?:for\s+)?(.+)", text, flags=re.IGNORECASE)
    if match:
        return match.group(1).strip()
    return ""


def _extract_explorer_path(text):
    match = re.search(
        r"\b(file explorer|explorer|file manager)\b\s*(?:to|at)?\s+(.+)",
        text,
        flags=re.IGNORECASE,
    )
    if not match:
        return ""
    return match.group(2).strip()


def _merge_aliases(cfg):
    aliases = dict(DEFAULT_APP_ALIASES)
    if cfg and isinstance(cfg.get("app_aliases"), dict):
        for key, value in cfg["app_aliases"].items():
            if key and value:
                aliases[str(key).lower()] = str(value)
    return aliases


def _match_app_alias(target, aliases):
    target_l = target.lower()
    if target_l in aliases:
        return aliases[target_l]
    for key in sorted(aliases.keys(), key=len, reverse=True):
        if key in target_l:
            return aliases[key]
    return None


def _search_file_by_name(filename, roots):
    if not filename:
        return None
    needle = filename.lower()
    for root in roots:
        if not os.path.isdir(root):
            continue
        for dirpath, _dirnames, filenames in os.walk(root):
            for name in filenames:
                if name.lower() == needle:
                    return os.path.join(dirpath, name)
    return None


def handle_action(text, cfg=None):
    lowered = text.lower()

    if not re.search(r"\b(open|start|launch)\b", lowered):
        if "search" not in lowered:
            return False, ""

    if re.search(r"\b(open|start|launch)\b.*\b(word|microsoft word)\b", lowered):
        open_word()
        return True, "Opening Word."

    if re.search(r"\b(file explorer|file manager|explorer)\b", lowered):
        path_hint = _extract_explorer_path(text)
        if path_hint:
            path = _normalize_path(path_hint)
            if os.path.exists(path):
                open_explorer(path)
                return True, f"Opening {path}."
            return True, f"Path not found: {path}"
        if re.search(r"\b(open|start|launch)\b", lowered):
            open_explorer()
            return True, "Opening File Explorer."

    target = _extract_open_target(text)
    if not target:
        return False, ""

    if _looks_like_path(target):
        path = _normalize_path(target)
        if os.path.exists(path):
            _open_path(path)
            return True, f"Opening {path}."
        return True, f"Path not found: {path}"

    aliases = _merge_aliases(cfg)

    if "search" in lowered and ("chrome" in lowered or "edge" in lowered):
        query = _extract_search_query(text)
        if query:
            app_cmd = "chrome" if "chrome" in lowered else "msedge"
            app_cmd = aliases.get(app_cmd, app_cmd)
            url = f"https://www.google.com/search?q={quote_plus(query)}"
            _open_url(url, app_cmd=app_cmd)
            return True, f"Searching for {query}."

    app_cmd = _match_app_alias(target, aliases)
    if app_cmd:
        _open_app(app_cmd)
        return True, f"Opening {target}."

    roots = []
    if cfg and isinstance(cfg.get("allowed_roots"), list):
        roots = [str(root) for root in cfg["allowed_roots"]]

    if roots:
        found = _search_file_by_name(target, roots)
        if found:
            _open_path(found)
            return True, f"Opening {found}."
        return True, "File not found in allowed roots."

    return True, "No allowed roots configured for file search."

