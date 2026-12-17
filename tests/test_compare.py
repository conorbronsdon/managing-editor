import json
from pathlib import Path
import subprocess
import sys
import unittest

from scripts.compare import compare, timestamp

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = (ROOT / "examples/aggregate.csv").read_text()
HEADER = EXAMPLE.splitlines()[0] + "\n"
NOW = timestamp("2026-07-01")


class CompareTests(unittest.TestCase):
    def test_weighted_rate_and_missing_pairs(self):
        report = compare(EXAMPLE, NOW)
        self.assertEqual(report["recent"]["subscribes_per_1000_views"], 4.0)
        self.assertEqual(report["previous"]["subscribes_per_1000_views"], 2.0)
        self.assertEqual(report["recent"]["eligible_posts"], 2)
        self.assertEqual(report["recent"]["missing_subscribes"], 1)
        self.assertEqual(report["recent"]["zero_views"], 1)
        self.assertIsNone(report["recent"]["by_type"][1]["subscribes_per_1000_views"])
        self.assertEqual(report["coverage"]["too_recent_or_future"], 1)

    def test_utc_boundaries_and_coverage(self):
        rows = ["2026-04-28", "2026-04-29", "2026-05-27", "2026-06-24T01:00:00+02:00", "2026-06-24", ""]
        report = compare(HEADER + "".join(f"one,{i},{d},,1,0\n" for i, d in enumerate(rows, 1)), NOW)
        self.assertEqual(report["recent"]["posts"], 2)
        self.assertEqual(report["previous"]["posts"], 1)
        self.assertEqual(report["previous"]["subscribes_per_1000_views"], 0)
        self.assertEqual(report["coverage"], dict(rows=6, undated=1, too_recent_or_future=1, older=1, partial_page=None))

    def test_single_page_omits_private_fields(self):
        page = dict(source="publication_email_stats", publication="one", total=2, offset=0,
                    rows=[dict(post_id=1, post_date="2026-06-01", type=None, title="private-title",
                               metrics=dict(views=500, subscribes=None))])
        report = compare(json.dumps(page), NOW)
        self.assertNotIn("private-title", json.dumps(report))
        self.assertTrue(report["coverage"]["partial_page"])
        self.assertIsNone(report["recent"]["subscribes_per_1000_views"])
        self.assertIsNone(report["previous"]["subscribes_per_1000_views"])

    def test_invalid_rows(self):
        for extra in ("other,7,2026-06-12,,0,0", "example,01,2026-06-12,,0,0", "example,7,2026-06-12,,-1,0",
                      "example,7,2026-06-12,,1.5,0", "example,7,2026-06-12T00:00:00,,1,0",
                      "example,7,2026-06-12,,1,0,extra", "example,7,2026-06-12,,1"):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                compare(EXAMPLE + extra, NOW)

    def test_cli_stdin_and_error_privacy(self):
        command = [sys.executable, "-B", str(ROOT / "scripts/compare.py"), "-", "--as-of", "2026-07-01"]
        result = subprocess.run(command, input=EXAMPLE, capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(result.stdout), compare(EXAMPLE, NOW))
        for data in (HEADER + "private-content", "private-content" * 300000):
            error = subprocess.run(command, input=data, capture_output=True, text=True)
            self.assertEqual(error.returncode, 2)
            self.assertEqual(error.stdout, "")
            self.assertNotIn("private-content", error.stderr)

    def test_markdown_uses_aggregate_numbers_only(self):
        command = [sys.executable, "-B", str(ROOT / "scripts/compare.py"), "-", "--as-of", "2026-07-01",
                   "--format", "markdown"]
        data = EXAMPLE.replace("example", "my-secret-key").replace("newsletter", "[private](file)")
        result = subprocess.run(command, input=data, capture_output=True, text=True, check=True)
        self.assertIn("| 2026-05-27 to 2026-06-24 | 2 / 4 | 1,000 | 4 | 4 |", result.stdout)
        self.assertIn("CSV completeness is unknown", result.stdout)
        for text in ("my-secret-key", "private", "podcast", "2026-06-12", "post_id"):
            self.assertNotIn(text, result.stdout)

    def test_markdown_distinguishes_missing_zero_and_very_small_rates(self):
        from scripts.compare import markdown
        page = dict(source="publication_email_stats", publication="private", total=3, offset=0,
                    rows=[dict(post_id=999999, post_date="2026-06-01", type="private",
                               metrics=dict(views=50000000, subscribes=None))])
        for count, expected in [(None, "Unknown"), (0, "0"), (1, "Below 0.0001")]:
            page["rows"][0]["metrics"]["subscribes"] = count
            summary = markdown(compare(json.dumps(page), NOW))
            self.assertIn("Partial page", summary)
            self.assertTrue(summary.splitlines()[6].endswith("| " + expected + " |"))
            self.assertNotIn("999999", summary)
            self.assertNotIn("private", summary)

    def test_rank_cli_pipe_and_publication_guard(self):
        page = dict(source="publication_email_stats", publication="weekly", offset=0, returned=1,
                    total=2, has_more=True, rows=[dict(post_id=42, post_date="2026-06-01", type=None,
                                                      metrics=dict(views=1000, subscribes=5))])
        export = dict(format_version=1, ok=True, command="analytics rank", publication="weekly", data=page)
        self.assertEqual(compare(json.dumps(export), NOW), compare(json.dumps(page), NOW))
        command = [sys.executable, "-B", str(ROOT / "scripts/compare.py"), "-", "--as-of", "2026-07-01",
                   "--publication"]
        good = subprocess.run(command + ["weekly"], input=json.dumps(export), capture_output=True, text=True)
        self.assertEqual(json.loads(good.stdout)["recent"]["subscribes_per_1000_views"], 5)
        bad = subprocess.run(command + ["other"], input=json.dumps(export), capture_output=True, text=True)
        self.assertEqual(bad.returncode, 2)
        self.assertEqual(bad.stdout, "")
        self.assertNotIn("weekly", bad.stderr)
        for changes in [dict(command="posts search"), dict(format_version=2), dict(ok=False),
                        dict(publication="other"), dict(data=dict(page, returned=5))]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                compare(json.dumps(dict(export, **changes)), NOW)

    def test_consecutive_cli_pages_keep_paired_counts_and_coverage(self):
        from scripts.compare import markdown
        def page(index, day):
            data = dict(source="publication_email_stats", publication="weekly", offset=index,
                        returned=1, total=3, has_more=index < 2, next_offset=index + 1 if index < 2 else None,
                        metric="post_date", direction="desc",
                        rows=[dict(post_id=index + 1, post_date=day, type="newsletter",
                                   metrics=dict(views=100, subscribes=index))])
            return dict(format_version=1, ok=True, command="analytics rank", publication="weekly", data=data)
        pages = [page(i, day) for i, day in enumerate(["2026-06-04", "2026-06-01", "2026-05-04"])]
        def stream(items):
            return "\n".join(json.dumps(item) for item in items) + "\n"
        result = compare(stream(pages), NOW)
        self.assertEqual(result["coverage"]["pages"], 3)
        self.assertFalse(result["coverage"]["partial_page"])
        self.assertEqual(result["recent"]["subscribes_per_1000_views"], 5)
        self.assertEqual(result["previous"]["subscribes_per_1000_views"], 20)
        self.assertIn("3 separate reads", markdown(result))
        for subset in (pages[:2], pages[1:]):
            self.assertTrue(compare(stream(subset), NOW)["coverage"]["partial_page"])
        for invalid in ([pages[0], pages[2]], pages[::-1], pages + [pages[2]]):
            with self.assertRaises(ValueError):
                compare(stream(invalid), NOW)
        for change in [dict(metric="views"), dict(direction="asc"), dict(total=4), dict(next_offset=10),
                       dict(has_more=False), dict(rows=pages[0]["data"]["rows"]), dict(publication="other")]:
            middle = dict(pages[1], data=dict(pages[1]["data"], **change))
            with self.subTest(change=change), self.assertRaises(ValueError):
                compare(stream([pages[0], middle, pages[2]]), NOW)

    def test_rows_must_follow_declared_order_within_and_across_pages(self):
        def page(index, rows, total=4, metric="post_date", direction="desc"):
            end = index + len(rows)
            return dict(source="publication_email_stats", publication="weekly", offset=index,
                        returned=len(rows), total=total, has_more=end < total,
                        next_offset=end if end < total else None, metric=metric, direction=direction,
                        rows=[dict(post_id=index + i + 1, post_date=day, type=None,
                                   metrics=dict(views=views, subscribes=1)) for i, (day, views) in enumerate(rows)])
        def stream(items):
            return "\n".join(json.dumps(item) for item in items) + "\n"
        june_first, june_tenth = ("2026-06-01", 100), ("2026-06-10", 100)
        with self.assertRaises(ValueError):
            compare(json.dumps(page(0, [june_first, june_tenth], total=2)), NOW)
        with self.assertRaises(ValueError):
            compare(stream([page(0, [june_first, june_first]), page(2, [june_tenth, june_tenth])]), NOW)
        ascending = [page(0, [june_first, june_first], direction="asc"),
                     page(2, [june_tenth, june_tenth], direction="asc")]
        self.assertEqual(compare(stream(ascending), NOW)["coverage"]["pages"], 2)
        # Ties pass and rows without a reported value are skipped.
        by_views = [page(0, [("2026-06-01", 300), ("2026-06-02", 300)], metric="views"),
                    page(2, [("2026-06-03", None), ("2026-06-04", 200)], metric="views")]
        self.assertEqual(compare(stream(by_views), NOW)["recent"]["posts"], 4)
        by_views[1]["rows"][1]["metrics"]["views"] = 400
        with self.assertRaises(ValueError):
            compare(stream(by_views), NOW)
        # The ranked value is used when the page supplies one.
        ranked = page(0, [june_first, june_tenth], total=2, metric="views")
        for row, value in zip(ranked["rows"], (5, 9)):
            row.update(value=value, value_state="reported")
        with self.assertRaises(ValueError):
            compare(json.dumps(ranked), NOW)
        ranked["rows"][1].update(value=None, value_state="null")
        self.assertEqual(compare(json.dumps(ranked), NOW)["recent"]["posts"], 2)

    def test_tiny_positive_rate_stays_positive_in_json(self):
        page = dict(source="publication_email_stats", publication="weekly", total=1, offset=0,
                    rows=[dict(post_id=1, post_date="2026-06-01", type=None,
                               metrics=dict(views=50000000, subscribes=1))])
        command = [sys.executable, "-B", str(ROOT / "scripts/compare.py"), "-", "--as-of", "2026-07-01"]
        result = subprocess.run(command, input=json.dumps(page), capture_output=True, text=True, check=True)
        rate = json.loads(result.stdout)["recent"]["subscribes_per_1000_views"]
        self.assertGreater(rate, 0)
        self.assertAlmostEqual(rate, 0.00002, places=12)

    def test_single_page_pagination_and_values_are_checked(self):
        base = dict(source="publication_email_stats", publication="x", total=1, offset=0, has_more=False,
                    next_offset=None, rows=[dict(post_id=1, post_date="2026-06-01", type=None,
                                                 metrics=dict(views=100, subscribes=1))])
        self.assertFalse(compare(json.dumps(base), NOW)["coverage"]["partial_page"])
        for change in [dict(total=2), dict(offset=3, total=3), dict(offset="0"), dict(total="1"),
                       dict(has_more=True), dict(next_offset=1)]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                compare(json.dumps(dict(base, **change)), NOW)
        ranked = dict(base, metric="views", direction="desc")
        ranked["rows"][0]["metrics"]["views"] = float("inf")
        with self.assertRaises(ValueError):
            compare(json.dumps(ranked), NOW)
