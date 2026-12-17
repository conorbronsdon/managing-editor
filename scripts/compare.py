"""Compare one publication's current totals by post date. No network or file writes."""
import argparse
import csv
from datetime import date, datetime, time, timedelta, timezone
from io import StringIO
import json
import math
from pathlib import Path
import re
import sys

UTC = timezone.utc
MAX_BYTES = 4 * 1024 * 1024
COLUMNS = ("publication", "post_id", "post_date", "type", "views", "subscribes")


def label(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 128 or not value.isprintable():
        raise ValueError("invalid label")
    return value.strip()


def count(value):
    if value in ("", None):
        return None
    if type(value) not in (int, str) or not re.fullmatch("[0-9]{1,16}", str(value)):
        raise ValueError("invalid count")
    return int(value)


def timestamp(value):
    if value in ("", None):
        return None
    if not isinstance(value, str):
        raise ValueError("invalid date")
    if re.fullmatch(r"\d{4}-\d\d-\d\d", value):
        return datetime.combine(date.fromisoformat(value), time(), UTC)
    parsed = datetime.fromisoformat(value.removesuffix("Z") + ("+00:00" if value.endswith("Z") else ""))
    if parsed.tzinfo is None:
        raise ValueError("timestamp missing offset")
    return parsed.astimezone(UTC)


def rank_page(page):
    if not isinstance(page, dict):
        raise ValueError("expected JSON object")
    if "format_version" in page or "command" in page:
        version = page.get("format_version")
        if (type(version) is not int or version != 1 or page.get("ok") is not True
                or page.get("command") != "analytics rank" or not isinstance(page.get("data"), dict)
                or label(page["publication"]) != label(page["data"]["publication"])):
            raise ValueError("expected a successful analytics rank export for one publication")
        page = page["data"]
    if page.get("source") != "publication_email_stats" or not isinstance(page.get("rows"), list):
        raise ValueError("expected rank_posts output")
    if "returned" in page and page["returned"] != len(page["rows"]):
        raise ValueError("inconsistent page")
    offset, total = page["offset"], page["total"]
    if type(offset) is not int or type(total) is not int or offset < 0:
        raise ValueError("inconsistent page")
    end = offset + len(page["rows"])
    if end > total:
        raise ValueError("inconsistent page")
    if "has_more" in page and page["has_more"] is not (end < total):
        raise ValueError("inconsistent page")
    if "next_offset" in page and page["next_offset"] != (end if end < total else None):
        raise ValueError("inconsistent page")
    return page


def sort_value(metric, item):
    """Return the reported ranking value, or None when the row is unranked."""
    if "value" in item:
        if item.get("value_state", "reported") != "reported":
            return None
        value = item["value"]
    else:
        value = item["post_date"] if metric == "post_date" else item["metrics"].get(metric)
    if value is None:
        return None
    if metric == "post_date":
        return timestamp(value)
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("invalid ranking value")
    return value


def check_order(page, item, previous):
    """Reject rows whose reported values contradict the declared ordering.

    Ties are allowed. Rows without a reported value are skipped because Substack
    does not guarantee where missing values appear.
    """
    metric, direction = label(page["metric"]), page.get("direction")
    if direction not in ("asc", "desc"):
        raise ValueError("unknown ranking direction")
    value = sort_value(metric, item)
    if value is None:
        return previous
    if previous is not None and (value < previous if direction == "asc" else value > previous):
        raise ValueError("rows are out of order")
    return value


def read_ranking(text):
    try:
        pages = [rank_page(json.loads(text))]
    except json.JSONDecodeError:
        # CLI output is one complete JSON object per line. Keep accepting a
        # single pretty-printed MCP result as well.
        lines = [line for line in text.split("\n") if line.strip()]
        if len(lines) > 500:
            raise ValueError("too many pages")
        pages = [rank_page(json.loads(line)) for line in lines]
    first = pages[0]
    rows = []
    previous = None
    for page in pages:
        if len(pages) > 1:
            size = len(page["rows"])
            offset, total = page["offset"], page["total"]
            metric = label(page["metric"])
            expected_offset = first["offset"] + len(rows)
            end = offset + size
            if (type(offset) is not int or type(total) is not int or offset < 0
                    or not 1 <= size <= 20 or end > total
                    or offset != expected_offset
                    or page["has_more"] is not (end < total)
                    or page["next_offset"] != (end if page["has_more"] else None)
                    or metric != first["metric"] or page["direction"] not in ("asc", "desc")
                    or any(page[key] != first[key] for key in ("publication", "total", "direction"))):
                raise ValueError("pages must be consecutive and use the same query")
        for item in page["rows"]:
            metrics = item["metrics"]
            if page.get("metric") is not None:
                previous = check_order(page, item, previous)
            rows.append((page["publication"], item["post_id"], item["post_date"], item["type"],
                         metrics.get("views"), metrics.get("subscribes")))
    partial = first.get("offset") != 0 or first.get("total") != len(rows) or bool(pages[-1].get("has_more"))
    return rows, "rank_posts", partial, len(pages)


def read_rows(text):
    if text.lstrip().startswith("{"):
        return read_ranking(text)
    reader = csv.DictReader(StringIO(text), strict=True)
    if sorted(reader.fieldnames or []) != sorted(COLUMNS):
        raise ValueError("expected aggregate CSV columns")
    rows = []
    for row in reader:
        if None in row or None in row.values():
            raise ValueError("incomplete row")
        rows.append(tuple(row[key] for key in COLUMNS))
    return rows, "csv", None, 0


def summarize(rows):
    paired = [r for r in rows if r["views"] and r["subscribes"] is not None]
    views = sum(r["views"] for r in paired)
    outcomes = sum(r["subscribes"] for r in paired)
    return {
        "posts": len(rows), "eligible_posts": len(paired),
        "eligible_views": views, "eligible_subscribes": outcomes,
        "subscribes_per_1000_views": 1000 * outcomes / views if views else None,
        "missing_views": sum(r["views"] is None for r in rows),
        "zero_views": sum(r["views"] == 0 for r in rows),
        "missing_subscribes": sum(r["subscribes"] is None for r in rows),
    }


def cohort(rows, start, end):
    groups = {}
    for row in rows:
        groups.setdefault(row["type"], []).append(row)
    return {
        "start_inclusive": start.isoformat(), "end_exclusive": end.isoformat(),
        **summarize(rows),
        "by_type": [{"type": key, **summarize(group)} for key, group in groups.items()],
        "evidence": rows,
    }


def compare(text, as_of):
    rows, source, partial, pages = read_rows(text)
    if not rows or len(rows) > 10000:
        raise ValueError("invalid row count")
    end = as_of - timedelta(days=7)
    middle = end - timedelta(days=28)
    start = middle - timedelta(days=28)
    publication = label(rows[0][0])
    ids = set()
    recent, previous = [], []
    undated = too_new = older = 0
    for key, post_id, post_date, kind, views, subscribes in rows:
        if label(key) != publication:
            raise ValueError("mixed publications")
        post_id = count(post_id)
        if not post_id or post_id in ids:
            raise ValueError("missing or repeated post ID")
        ids.add(post_id)
        when = timestamp(post_date)
        row = {"post_id": post_id, "post_date": when.isoformat() if when else None,
               "type": label(kind) if kind not in ("", None) else None,
               "views": count(views), "subscribes": count(subscribes)}
        if when is None:
            undated += 1
        elif when >= end:
            too_new += 1
        elif when < start:
            older += 1
        else:
            (recent if when >= middle else previous).append(row)
    return {
        "publication": publication, "source": source, "as_of": as_of.isoformat(),
        "coverage": {"rows": len(rows), "undated": undated, "too_recent_or_future": too_new,
                     "older": older, "partial_page": partial, **({"pages": pages} if pages else {})},
        "caveat": "Only supplied rows. These are current totals grouped by post date. "
                  "Older posts have had longer to accumulate views. Missing counts are unknown.",
        "recent": cohort(recent, middle, end), "previous": cohort(previous, start, middle),
    }


def markdown(report):
    """Use fixed labels and aggregate numbers only. Do not copy row text into Markdown."""
    coverage = report["coverage"]
    partial = "Partial page set" if coverage.get("pages", 0) > 1 else "Partial page"
    page_note = {
        None: "CSV completeness is unknown.",
        True: f"**{partial}.** The selected ranking can skew this comparison.",
        False: "Supplied rows match the reported total for the query.",
    }[coverage["partial_page"]]
    if coverage.get("pages", 0) > 1:
        page_note += f" {coverage['pages']} separate reads may reflect changes between requests."
    lines = [
        "# Subscription efficiency",
        "",
        f"Captured {report['as_of']}. {page_note}",
        "",
        "| Post dates (UTC) | Eligible / supplied | Views | Subscribes | Per 1,000 views |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    omissions = []
    for key in ("recent", "previous"):
        group = report[key]
        rate = group["subscribes_per_1000_views"]
        value = "Unknown" if rate is None else f"{rate:,.4f}".rstrip("0").rstrip(".")
        if rate is not None and 0 < rate < 0.0001:
            value = "Below 0.0001"
        span = " to ".join(group[field].removesuffix("+00:00").removesuffix("T00:00:00")
                           for field in ("start_inclusive", "end_exclusive"))
        lines.append(f"| {span} | {group['eligible_posts']:,} / {group['posts']:,} | "
                     f"{group['eligible_views']:,} | {group['eligible_subscribes']:,} | {value} |")
        omissions.append(f"| {key.title()} | {group['missing_views']:,} | "
                         f"{group['zero_views']:,} | {group['missing_subscribes']:,} |")
    lines.extend([
        "",
        "Each period includes its first date and excludes its end. Totals count only posts "
        "with positive views and a known subscription count.",
        "",
        "## Coverage",
        "",
        "| Period | Missing views | Zero views | Missing subscribes |",
        "| --- | ---: | ---: | ---: |",
        *omissions,
        "",
        f"Of {coverage['rows']:,} supplied posts, {coverage['undated']:,} were undated, "
        f"{coverage['too_recent_or_future']:,} fell on or after the cutoff and {coverage['older']:,} "
        "predated both periods.",
        "",
        "Missing counts can overlap. Older posts have had longer to accumulate views. "
        "These totals cannot establish what caused a difference.",
    ])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="Aggregate CSV or rank_posts JSON file, or - for stdin")
    parser.add_argument("--as-of", required=True, help="Capture date (UTC) or timestamp with offset")
    parser.add_argument("--format", choices=("json", "markdown"), default="json",
                        help="Detailed JSON (default) or a Markdown summary without row identifiers")
    parser.add_argument("--publication", help="Reject input for a different publication key")
    args = parser.parse_args()
    try:
        if args.input == "-":
            data = sys.stdin.buffer.read(MAX_BYTES + 1)
        else:
            path = Path(args.input)
            if not path.is_file():
                raise ValueError("not a regular file")
            with path.open("rb") as stream:
                data = stream.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError("oversized input")
        result = compare(data.decode("utf-8-sig"), timestamp(args.as_of))
        if args.publication is not None and label(args.publication) != result["publication"]:
            print("This report belongs to a different publication. Check the selected key.", file=sys.stderr)
            return 2
    except (ValueError, KeyError, TypeError, AttributeError, OSError, OverflowError, RecursionError, csv.Error):
        print("Cannot compare this input. Check the capture date, aggregate columns, single publication, "
              "unique IDs, consecutive pages and limits in performance.md.", file=sys.stderr)
        return 2
    print(markdown(result) if args.format == "markdown" else json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
