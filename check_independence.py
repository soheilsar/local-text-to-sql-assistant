"""Mechanical independence check of the new held-out set against the development set.

  python check_independence.py

A held-out question is flagged when
  (a) its word set overlaps a development question at Jaccard >= 0.5 (stop words removed), or
  (b) its gold SQL has the same skeleton as a development gold (string and number literals and
      the month placeholder replaced by ?, whitespace and case ignored).
Flagged questions are dropped. Nothing else may be dropped except a wrong gold query; no model output
is ever a reason to drop or change a question.
"""
import re
import sys

from heldout_new_tests import HELDOUT_NEW_TESTS
from test_sets import DEV

STOP = set("the a an of in on to for is are was were be do does did we our us me my i you your it its and or "
           "by with at as from that this these those what which who how show give list get please".split())
THRESHOLD = 0.5


def words(text):
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP}


def skeleton(sql):
    sql = re.sub(r"\{month:\w+\}", "?", sql)
    sql = re.sub(r"'[^']*'", "?", sql)
    sql = re.sub(r"\b\d+(\.\d+)?\b", "?", sql)
    return re.sub(r"\s+", " ", sql.strip().lower())


def jaccard(a, b):
    return len(a & b) / len(a | b) if a | b else 0.0


if __name__ == "__main__":
    dev_words = [(t["q"], words(t["q"])) for t in DEV]
    dev_skeletons = {skeleton(t["gold"]) for t in DEV if t["gold"]}
    flagged, novel = [], 0
    answerable = [t for t in HELDOUT_NEW_TESTS if t["gold"]]
    for t in HELDOUT_NEW_TESTS:
        w = words(t["q"])
        best_q, best = max(((q, jaccard(w, dw)) for q, dw in dev_words), key=lambda x: x[1])
        reasons = []
        if best >= THRESHOLD:
            reasons.append(f"wording {best:.2f} like: {best_q}")
        if t["gold"] and skeleton(t["gold"]) in dev_skeletons:
            reasons.append("same SQL skeleton as a development question")
        elif t["gold"]:
            novel += 1
        if reasons:
            flagged.append((t["q"], reasons))
    print(f"{len(HELDOUT_NEW_TESTS)} held-out questions, {len(flagged)} flagged")
    for q, reasons in flagged:
        print(f"\nFLAGGED: {q}")
        for r in reasons:
            print("   ", r)
    print(f"\nAnswerable questions with a new SQL skeleton: {novel}/{len(answerable)}")
    sys.exit(1 if flagged else 0)