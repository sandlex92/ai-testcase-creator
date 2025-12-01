import json
import re
from typing import Any, Optional

def _strip_code_fences(text: str) -> str:
    """Remove fenced code blocks (```...```) and inline backticks (`...`)."""
    # remove fenced code blocks
    text = re.sub(r'```[\s\S]*?```', '', text)
    # remove inline backticks
    text = re.sub(r'`[^`]*`', '', text)
    return text

def _clean_text(text: str) -> str:
    """Minimal cleanup: strip common bot prefixes and headings."""
    prefixes = [
        r"^Below is.*?:", r"^\*\*Reasoning\*\*", r"^\*\*JSON test case\*\*",
        r"^Explanation[:\-]*", r"^Here(?:'s| is) the JSON[:\-]*"
    ]
    for p in prefixes:
        text = re.sub(p, '', text, flags=re.IGNORECASE | re.MULTILINE)
    return text.strip()

def _find_balanced(text: str, open_ch: str, close_ch: str, start_idx: int) -> Optional[int]:
    """
    Given a start index at an open_ch, find the index of the matching close_ch.
    Returns the index of the closing char, or None if not found.
    """
    depth = 0
    i = start_idx
    L = len(text)
    while i < L:
        ch = text[i]
        if ch == open_ch:
            depth += 1
        elif ch == close_ch:
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return None

def find_first_json_snippet(text: str) -> Optional[str]:
    """
    Find the first JSON object or array in text by scanning for the first '{' or '['
    and locating its matching closing brace/bracket.
    Returns the JSON string or None if not found.
    """
    if not text:
        return None

    cleaned = _strip_code_fences(text)
    cleaned = _clean_text(cleaned)

    # search for first '{' or '['
    for idx, ch in enumerate(cleaned):
        if ch == '{' or ch == '[':
            close = '}' if ch == '{' else ']'
            end_idx = _find_balanced(cleaned, ch, close, idx)
            if end_idx is not None:
                return cleaned[idx:end_idx+1]
            # if not balanced, continue searching
    return None

def _try_fix_common_issues(s: str) -> str:
    """Attempt to fix a couple of common JSON issues: trailing commas."""
    # remove trailing commas before } or ]
    s_fixed = re.sub(r',\s*(?=[}\]])', '', s)
    return s_fixed

def parse_json_from_text(text: str) -> Any:
    """
    Extract and parse JSON (object or array) from model output text.
    Returns Python object (list/dict) or raises ValueError with helpful message.
    """
    if not isinstance(text, str):
        raise ValueError("Input must be a string")

    # direct parse attempt
    try:
        return json.loads(text)
    except Exception:
        pass

    snippet = find_first_json_snippet(text)
    if not snippet:
        # as a last resort, attempt to remove Markdown fences and try again
        alt = _strip_code_fences(text)
        alt = _clean_text(alt)
        try:
            return json.loads(alt)
        except Exception:
            raise ValueError("No JSON object or array found in text. Raw start: " + text[:200])

    # try parsing the snippet
    try:
        return json.loads(snippet)
    except Exception as exc:
        # try to fix common issues like trailing commas
        fixed = _try_fix_common_issues(snippet)
        try:
            return json.loads(fixed)
        except Exception:
            raise ValueError(f"Found JSON-like snippet but parsing failed: {exc}\nSnippet (truncated): {snippet[:400]}")
