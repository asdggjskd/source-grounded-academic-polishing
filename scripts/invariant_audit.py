#!/usr/bin/env python3
"""Audit surface invariants between source and polished UTF-8 text.

This standard-library checker reports differences for manual review. It does not
prove semantic equivalence, grammar quality, terminology correctness, or task
completion. Exit codes: 0 = no detected differences, 1 = runtime/input error,
2 = differences require review.
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import pathlib
import re
import sys
from typing import Callable

NUMBER = r"[-+]?(?:\d+(?:,\d{3})*(?:\.\d+)?|\.\d+)(?:[eE][-+]?\d+)?"
NUMBER_RE = re.compile(r"(?<![A-Za-z0-9_])" + NUMBER + r"%?")
CITATION_RE = re.compile(r"\[\s*\d+(?:\s*[-–,]\s*\d+)*\s*\]")
URL_DOI_RE = re.compile(r"https?://[^\s<>()]+|\b10\.\d{4,9}/[^\s<>()]+", re.I)
LATEX_RE_RE = re.compile(
    r"\\(?:cite\w*|ref|eqref|autoref|cref|Cref|label)\s*(?:\[[^\]]*\])?\s*\{[^{}]*\}"
)
MATH_RE = re.compile(
    r"\$\$.*?\$\$|(?<!\\)\$(?!\$).*?(?<!\\)\$|\\\(.*?\\\)|\\\[.*?\\\]",
    re.S,
)
UNIT_RE = re.compile(
    r"(?<![A-Za-z0-9_])(" + NUMBER + r")\s*"
    r"(%|km|cm|mm|µm|μm|nm|pm|kg|mg|µg|μg|ng|kHz|MHz|GHz|Hz|kPa|MPa|GPa|Pa|bar|atm|"
    r"ms|µs|μs|ns|min|mol|mmol|µmol|μmol|mM|µM|μM|mL|µL|μL|kJ|MJ|keV|MeV|eV|"
    r"mV|mA|kW|MW|W|V|A|C|F|K|J|L|M|g|m|s|h|°C|℃)"
    r"(?![A-Za-z0-9µμ°])"
)


def normalized_counter(pattern: re.Pattern[str], text: str, normalizer: Callable[[str], str] = lambda x: x) -> dict[str, int]:
    values = (normalizer(match.group(0)) for match in pattern.finditer(text))
    return dict(sorted(collections.Counter(values).items()))


def normalize_space(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip())


def normalize_citation(value: str) -> str:
    return re.sub(r"\s+", "", value).replace("–", "-")


def normalize_unit(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip())


def crossrefs(text: str) -> dict[str, int]:
    specs = [
        ("figure", r"\bFig(?:ure)?s?\.?\s*([A-Z]?\d+(?:[.:-]\d+)*[a-z]?)", r"图\s*([A-Z]?\d+(?:[.:-]\d+)*[a-z]?)"),
        ("table", r"\bTables?\.?\s*([A-Z]?\d+(?:[.:-]\d+)*[a-z]?)", r"表\s*([A-Z]?\d+(?:[.:-]\d+)*[a-z]?)"),
        ("equation", r"\bEq(?:uation)?s?\.?\s*([A-Z]?\d+(?:[.:-]\d+)*[a-z]?)", r"(?:式|方程)\s*\(?\s*([A-Z]?\d+(?:[.:-]\d+)*[a-z]?)\s*\)?"),
        ("section", r"\bSections?\.?\s*([A-Z]?\d+(?:[.:-]\d+)*[a-z]?)", r"(?:节|章节)\s*([A-Z]?\d+(?:[.:-]\d+)*[a-z]?)"),
    ]
    found: list[str] = []
    for kind, english, chinese in specs:
        for pattern in (english, chinese):
            for match in re.finditer(pattern, text, re.I):
                found.append(f"{kind}:{match.group(1)}")
    return dict(sorted(collections.Counter(found).items()))


def extract(text: str) -> dict[str, dict[str, int]]:
    return {
        "numbers": normalized_counter(NUMBER_RE, text, normalize_space),
        "number_unit_pairs": normalized_counter(UNIT_RE, text, normalize_unit),
        "numeric_citations": normalized_counter(CITATION_RE, text, normalize_citation),
        "urls_dois": normalized_counter(URL_DOI_RE, text, lambda x: x.rstrip(".,;")),
        "latex_refs_labels": normalized_counter(LATEX_RE_RE, text, normalize_space),
        "math_spans": normalized_counter(MATH_RE, text, normalize_space),
        "cross_references": crossrefs(text),
    }


def difference(before: dict[str, int], after: dict[str, int]) -> dict[str, object]:
    before_counts = collections.Counter(before)
    after_counts = collections.Counter(after)
    removed = before_counts - after_counts
    added = after_counts - before_counts
    return {
        "removed": dict(sorted(removed.items())),
        "added": dict(sorted(added.items())),
        "requires_review": bool(removed or added),
    }


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def run(before_path: pathlib.Path, after_path: pathlib.Path, output_path: pathlib.Path) -> int:
    before_bytes = before_path.read_bytes()
    after_bytes = after_path.read_bytes()
    before_text = before_bytes.decode("utf-8")
    after_text = after_bytes.decode("utf-8")
    before_items = extract(before_text)
    after_items = extract(after_text)
    comparisons = {
        category: difference(before_items[category], after_items[category])
        for category in before_items
    }
    review_required = any(item["requires_review"] for item in comparisons.values())
    report = {
        "schema_version": "1.0",
        "status": "review_required" if review_required else "pass",
        "scope": "surface invariant audit only; not a semantic-equivalence or quality verdict",
        "inputs": {
            "before": {"path": str(before_path), "sha256": sha256(before_bytes)},
            "after": {"path": str(after_path), "sha256": sha256(after_bytes)},
        },
        "before": before_items,
        "after": after_items,
        "differences": comparisons,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"Surface invariant audit: {report['status']}; report={output_path}")
    return 2 if review_required else 0


class AuditArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        self.print_usage(sys.stderr)
        print(f"Invariant audit argument error: {message}", file=sys.stderr)
        raise SystemExit(1)


def main() -> int:
    parser = AuditArgumentParser(description=__doc__)
    parser.add_argument("--before", required=True, type=pathlib.Path, help="Original UTF-8 text")
    parser.add_argument("--after", required=True, type=pathlib.Path, help="Polished UTF-8 text")
    parser.add_argument("--output", required=True, type=pathlib.Path, help="JSON report path")
    args = parser.parse_args()
    try:
        return run(args.before, args.after, args.output)
    except (OSError, UnicodeError, re.error) as exc:
        print(f"Invariant audit failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
