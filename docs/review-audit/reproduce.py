"""Recompute the descriptive comparisons from the frozen public fields."""
import csv
from pathlib import Path
from statistics import mean


def ranks(values):
    ordered = sorted(values)
    return [ordered.index(x) + (ordered.count(x) + 1) / 2 for x in values]


def centered(values):
    scores = ranks(values)
    return [x - mean(scores) for x in scores]


def rho(rows, field):
    x = centered([int(r[field]) for r in rows])
    y = centered([int(r["rounds"]) for r in rows])
    return sum(a*b for a, b in zip(x, y)) / (
        sum(a*a for a in x) * sum(b*b for b in y)
    ) ** 0.5


def report(label, rows):
    print(label, len(rows), *(round(rho(rows, field), 3)
                              for field in ("first_review_lines", "first_review_files")))
    for long in (True, False):
        group = [r for r in rows if (int(r["rounds"]) > 5) == long]
        grown = [r for r in group if 2*int(r["latest_diff_lines"]) >
                 3*int(r["first_review_lines"])]
        print("  >5" if long else "  1–5", len(grown), "of", len(group))


with Path(__file__).with_name("reviews.csv").open() as source:
    data = list(csv.DictReader(source))
positive = [r for r in data if int(r["rounds"] or 0) > 0]
print("total, positive, zero, missing, at cap among positive")
print(len(data), len(positive), sum(r["rounds"] == "0" for r in data),
      sum(not r["rounds"] for r in data), sum(r["rounds"] == r["cap"] for r in positive))
original = [r for r in positive if r["first_review_head"]]
print("sample, n, line rho, file rho and growth by group")
report("snapshot", original)
report("merged", [r for r in original if r["state"] == "merged"])
report("open", [r for r in original if r["state"] == "open"])
report("reported", [r for r in original if r["base_source"] == "reported range"])
extra = next(r for r in positive if r["pr"].endswith("/557"))
expanded = original + [dict(extra, first_review_lines=154, first_review_files=7)]
report("with 557", expanded)
report("with 557 and 12 heads for 511",
       [dict(r, rounds=12) if r["pr"].endswith("/511") else r for r in expanded])
report("490 own delta", [
    dict(r, first_review_lines=372, first_review_files=11, latest_diff_lines=853)
    if r["pr"].endswith("/490") else r for r in original
])
# First heads descending from 2fe08acd in the original sample.
report("487 policy in tree", [r for r in original if r["pr"].split("/")[-1]
                              not in {"480", "487", "501", "496", "490"}])
for long in (True, False):
    group = [r for r in original if (int(r["rounds"]) > 5) == long]
    print("above 1.25x and 2x", "long" if long else "short",
          *(sum(4 * int(r["latest_diff_lines"]) > k * int(r["first_review_lines"])
                for r in group) for k in (5, 8)))
