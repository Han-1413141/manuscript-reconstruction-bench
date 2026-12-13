import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import witness
from knowledge import score as knowledge_score
from practice import score as practice_score


def write_answers(path, answers):
    path.write_text("".join(json.dumps({"id": key, "answer": value}) + "\n"
                            for key, value in answers.items()), encoding="utf-8")


class WitnessTests(unittest.TestCase):
    def test_public_answer_formats(self):
        practice = witness.load_questions("practice").values()
        knowledge = witness.load_questions("knowledge").values()
        tray = next(q for q in practice if "candidates" in q)
        code = tray["candidates"][0]["code"]
        other_code = next(c["code"] for q in practice for c in q.get("candidates", [])
                          if c["code"] not in {item["code"] for item in tray["candidates"]})
        inspection = next(q for q in practice if "images" in q)
        layout = next(q for q in practice if q.get("groups") == 2)
        a, b, c, d = (piece["code"] for piece in layout["pieces"])
        choice = next(q for q in knowledge if "choices" in q)
        cases = [
            (tray, [code], [other_code, "null"]),
            (inspection, ["接", "不接"], ["是", "接或不接"]),
            (layout, [f"{c}-{d}|{a}-{b}"], [f"{a}-{b}|{a}-{d}", f"{a}-{b}-{c}-{d}",
             f"{a}-{b}|{c}", f"{a}-{b}|{c}-?", f"{a}-{b}/{c}-{d}", f"{a}|{b}-{c}-{d}"]),
            (choice, [" A "], ["a", "E", choice["choices"]["A"]]),
            (next(q for q in practice if "fragment" in q), ["甲子"], []),
            (next(q for q in knowledge if "choices" not in q), ["古籍名称"], []),
        ]
        for question, valid, invalid in cases:
            for value in [None, *valid]:
                with self.subTest(question=question["id"], value=value):
                    witness.check_answer(question, value)
            for value in invalid:
                with self.subTest(question=question["id"], value=value):
                    with self.assertRaisesRegex(ValueError, question["id"]):
                        witness.check_answer(question, value)

    def test_check_command(self):
        questions = witness.load_questions("knowledge")
        key = next(q["id"] for q in questions.values() if "choices" in q)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "answers.jsonl"
            with patch.object(sys, "argv", ["witness.py", "check", "knowledge", str(path)]):
                write_answers(path, {key: None})
                output = io.StringIO()
                with redirect_stdout(output):
                    witness.main()
                self.assertEqual(json.loads(output.getvalue()), dict(
                    questions=len(questions), rows=1, abstained=1, missing=len(questions)-1))
                write_answers(path, {key: "无此项"})
                with self.assertRaisesRegex(ValueError, key):
                    witness.main()

    def test_score_keeps_invalid_answers(self):
        layout = dict(kind="arrangement", answer="A-B|C-D", codes=list("ABCD"), group_count=2,
                      unit="u", stratum="s", condition="c")
        choice = dict(kind="choice", accepted=["A"], domain="d", level="l")
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "answers.jsonl"
            for module, case, correct, invalid in [
                (practice_score, layout, "C-D|A-B", "A-B|A-D"),
                (knowledge_score, choice, "A", "E"),
            ]:
                with self.subTest(kind=case["kind"]):
                    gold = {key: dict(case, id=key, family="f", source="s", split="test")
                            for key in ("right", "wrong", "abstain", "missing")}
                    write_answers(path, {"right": correct, "wrong": invalid, "abstain": None})
                    with patch.object(module, "unseal", return_value=gold):
                        report, rows = module.score(None, None, path)
                    self.assertEqual([row["status"] for row in rows], list(gold))
                    self.assertEqual(report["overall"], dict(
                        n=4, right=1, answered=2, abstain=1, missing=1,
                        accuracy=0.25, coverage=0.5, answered_accuracy=0.5))


if __name__ == "__main__":
    unittest.main()
