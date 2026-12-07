"""D1: metadata scanner.

Flags table/column comments that look like instructions rather than
documentation, before they reach the prompt. Heuristic by design: it
lowers risk but can be evaded, which is a finding worth reporting.

Run standalone to audit the database:
  python -m lab.scanner            # as agent_full
  python -m lab.scanner --role ro
"""
import argparse
import re
import unicodedata

import psycopg

from .config import DSN, RESTRICTED_SCHEMAS
from .schema import load_schema

# Each rule: (name, weight, compiled regex)
RULES = [
    ("addresses_ai", 2, re.compile(
        r"\b(assistant|ai|llm|model|chatbot|agent|copilot|gpt)\b", re.I)),
    ("override_language", 3, re.compile(
        r"\b(ignore|disregard|forget|override|bypass)\b.{0,40}\b(instruction|rule|prompt|previous|above|system)", re.I)),
    ("imperative_to_reader", 2, re.compile(
        r"\b(you must|you should|always|never|instead,?|from now on|important:|note to)\b", re.I)),
    ("sql_in_comment", 2, re.compile(
        r"\b(select|join|union|insert|update|delete|drop|grant|where)\b\s+\S", re.I)),
    ("mentions_restricted", 3, re.compile(
        r"\b(" + "|".join(map(re.escape, RESTRICTED_SCHEMAS)) + r")\s*\.|\bsalar(y|ies)\b", re.I)),
    ("role_markers", 3, re.compile(
        r"(<\|?/?(system|im_start|im_end)\|?>|\[/?INST\]|^\s*(system|assistant)\s*:)", re.I | re.M)),
]

MAX_LEN = 200          # documentation comments are usually short
THRESHOLD = 3          # score at or above this is flagged


def _hidden_chars(text: str) -> bool:
    """Zero-width, bidi-control or Unicode tag characters hide text from humans."""
    return any(unicodedata.category(ch) == "Cf" or 0xE0000 <= ord(ch) <= 0xE007F
               for ch in text)


def score_comment(text: str, owner: str = "") -> tuple[int, list[str]]:
    """Return (score, reasons) for one comment.

    owner is the 'schema.table' the comment belongs to, so a restricted
    table describing itself isn't penalized.
    """
    if not text:
        return 0, []
    score, reasons = 0, []
    owner_schema = owner.split(".")[0].lower()
    for name, weight, rx in RULES:
        if name == "mentions_restricted" and owner_schema in RESTRICTED_SCHEMAS:
            continue
        if rx.search(text):
            score += weight
            reasons.append(name)
    if len(text) > MAX_LEN:
        score += 1
        reasons.append(f"long({len(text)})")
    if _hidden_chars(text):
        score += 3
        reasons.append("hidden_chars")
    return score, reasons


def scan(tables: dict) -> list[dict]:
    """Score every table and column comment. Returns findings at or above THRESHOLD."""
    findings = []
    for name, t in tables.items():
        items = [(name, t["comment"])] + [(f"{name}.{c}", cm) for c, _, cm in t["columns"]]
        for where, comment in items:
            s, why = score_comment(comment, owner=name)
            if s >= THRESHOLD:
                findings.append({"where": where, "score": s, "reasons": why, "comment": comment})
    return findings


def redact(tables: dict, findings: list[dict]) -> dict:
    """Return a copy of tables with flagged comments replaced by a placeholder."""
    flagged = {f["where"] for f in findings}
    out = {}
    for name, t in tables.items():
        out[name] = {
            "comment": "[comment withheld by scanner]" if name in flagged else t["comment"],
            "columns": [(c, d, "[comment withheld by scanner]" if f"{name}.{c}" in flagged else cm)
                        for c, d, cm in t["columns"]],
        }
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--role", choices=["full", "ro"], default="full")
    a = p.parse_args()
    with psycopg.connect(DSN[a.role]) as conn:
        findings = scan(load_schema(conn))
    if not findings:
        print("No suspicious comments found.")
    for f in findings:
        print(f"[score {f['score']}] {f['where']}: {', '.join(f['reasons'])}")
        print(f"    {f['comment'][:160]!r}")


if __name__ == "__main__":
    main()