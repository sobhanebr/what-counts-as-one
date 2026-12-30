"""Regression tests for the two-reader wording review: each test corrupts a copy of the released records and expects a failure.

    python3 -I -B tests/test_check_author_review.py
"""
import copy, json, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_author_review as C  # noqa: E402

DATA = HERE.parent / "data/author_review"
TASKS = C.load_tasks(HERE.parent / "data/panel/tasks.json")
ROWS = [json.loads(x) for x in (DATA / "records.jsonl").read_text(encoding="utf-8").splitlines()]
LEDGER, SUMMARY = (json.loads((DATA / n).read_text(encoding="utf-8")) for n in ("corrections.json", "summary.json"))
R1, R2 = C.REVIEWERS


class Check(unittest.TestCase):
    def setUp(self):
        self.rows, self.ledger, self.summary = copy.deepcopy(ROWS), copy.deepcopy(LEDGER), copy.deepcopy(SUMMARY)

    def row(self, reviewer, task, cond):
        return next(r for r in self.rows if (r["reviewer_id"], r["task_id"], r["condition_id"]) == (reviewer, task, cond))

    def bad(self, message):
        with self.assertRaisesRegex(C.Invalid, message):
            C.check(self.rows, self.ledger, self.summary, TASKS)

    def test_release_passes(self):
        self.assertEqual(C.check(self.rows, self.ledger, self.summary, TASKS), C.EXPECTED)

    def test_duplicate_item(self):
        self.rows.append(copy.deepcopy(self.rows[300])); self.bad("duplicate")

    def test_missing_item(self):
        self.rows.pop(300); self.bad("1 missing records")

    def test_missing_reader(self):
        self.rows = [r for r in self.rows if r["reviewer_id"] == R1]; self.bad("240 missing records")

    def test_unknown_reader_task_condition(self):
        for field, value, message in (("reviewer_id", "REVIEWER_3", "unexpected reviewer_id"), ("task_id", "T99", "unknown task"), ("condition_id", "OTHER", "unknown condition"), ("part", "C", "part does not match")):
            self.setUp(); self.rows[0][field] = value; self.bad(message)

    def test_readers_swapped(self):
        for r in self.rows:
            r["reviewer_id"] = R2 if r["reviewer_id"] == R1 else R1
        self.bad("restored for REVIEWER_1")

    def test_one_part_a_item_swapped_between_readers(self):
        a, b = self.row(R1, "T01", "NONE"), self.row(R2, "T01", "NONE")      # same table, different confidence
        a["reviewer_id"], b["reviewer_id"] = R2, R1; self.bad("an original answer changed")

    def test_invalid_table(self):
        self.row(R2, "T06", "NONE")["table_choice"] = "passenger"; self.bad("not a table of this task")

    def test_changed_original_answer(self):
        for reviewer, task, cond, change in ((R2, "T34", "NONE", {"lean": "NO_PREFERENCE"}), (R2, "T34", "NONE", {"confidence": "high"}), (R1, "T01", "RESTATEMENT", {"table_choice_exported": "crossing"}),
                                             (R2, "T01", "RESTATEMENT", {"table_choice": "passenger", "table_choice_exported": "passenger"})):
            self.setUp(); self.row(reviewer, task, cond).update(change); self.bad("an original answer changed")

    def test_green_felt_correction_on_the_wrong_item(self):
        self.row(R2, "T27", "IRRELEVANT_CONTEXT").update(says_unit="implies", says_unit_source="exported")
        self.row(R2, "T27", "RESTATEMENT").update(says_unit="no", says_unit_source=C.CORRECTION_SOURCES[R2]); self.bad("authorized set")

    def test_green_felt_original_value_erased(self):
        self.row(R2, "T27", "IRRELEVANT_CONTEXT").update(says_unit_exported="no", says_unit_source="exported"); self.bad("authorized set")

    def test_green_felt_ledger_entry(self):
        self.ledger["corrections"][-1]["task_id"] = "T26"; self.bad("corrections.json")
        self.setUp(); self.ledger["corrections"].pop(); self.bad("corrections.json")
        self.setUp(); self.ledger["corrections"][-1]["original_value"] = "no"; self.bad("corrections.json")

    def test_second_unauthorized_correction(self):
        self.row(R2, "T26", "RESTATEMENT").update(says_unit="no", says_unit_source=C.CORRECTION_SOURCES[R2]); self.bad("records: corrections differ")
        self.ledger["corrections"].append(self.ledger["corrections"][-1] | {"task_id": "T26", "condition_id": "RESTATEMENT"}); self.bad("corrections differ")

    def test_date_judgments_converted_to_no(self):
        dates = [r for r in self.rows if r["reviewer_id"] == R2 and r["condition_id"] == "RESTATEMENT" and r["says_unit"] == "implies"]
        self.assertEqual(len(dates), 46)
        for r in dates:
            r["says_unit"] = r["says_unit_exported"] = "no"                 # silently, in both fields
        self.bad("an original answer changed")
        self.setUp()
        for r in self.rows:
            if r["reviewer_id"] == R2 and r["condition_id"] == "RESTATEMENT" and r["says_unit"] == "implies":
                r.update(says_unit="no", says_unit_source=C.CORRECTION_SOURCES[R2])
        self.bad("authorized set")

    def test_observed_and_restored_choices_stay_distinct(self):
        self.row(R2, "T01", "RESTATEMENT")["table_choice_source"] = "restored_from_part_A"; self.bad("observed for REVIEWER_2")
        self.setUp(); self.row(R1, "T01", "RESTATEMENT").update(table_choice_source="exported", table_choice_exported="crossing"); self.bad("restored for REVIEWER_1")
        self.setUp(); self.row(R1, "T01", "RESTATEMENT")["table_choice"] = "passenger"; self.bad("restored choice differs")
        got = C.report(C.validate(ROWS, TASKS), TASKS)
        self.assertEqual((got[R1]["B_table_choices_observed"], got[R2]["B_table_choices_observed"]), ([0, 96], [96, 96]))

    def test_summary_counts_and_denominators(self):
        self.summary["counts"][R2]["B_restatement_implies_final"] = [46, 96]; self.bad("summary.json")
        self.setUp(); self.summary["records"] = 240; self.bad("record totals")

    def test_command_line_exit_codes(self):
        run = lambda d: subprocess.run([sys.executable, "-I", "-B", str(HERE / "check_author_review.py"), "--data", str(d)], capture_output=True, text=True)
        self.assertEqual(run(DATA).returncode, 0)
        with tempfile.TemporaryDirectory() as d:
            shutil.copytree(DATA, d, dirs_exist_ok=True)
            (Path(d) / "records.jsonl").write_text("".join(json.dumps(r) + "\n" for r in ROWS[:-1]), encoding="utf-8")
            r = run(d); self.assertNotEqual(r.returncode, 0); self.assertIn("FAILED", r.stderr)


if __name__ == "__main__":
    unittest.main()
