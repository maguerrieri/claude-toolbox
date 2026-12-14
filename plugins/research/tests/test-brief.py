"""Offline checks of the actual decision tables consumed by the skill."""
import json
from pathlib import Path
import unittest

PLUGIN = Path(__file__).resolve().parents[1]
ROOT = PLUGIN.parents[1]


def manifest(directory):
    return json.loads((directory / ".claude-plugin/plugin.json").read_text())


def table(header):
    skill = (PLUGIN / "skills/brief/SKILL.md").read_text()
    lines = skill.split("| " + header + " |", 1)[1].split("\n\n", 1)[0].splitlines()
    return [[cell.strip() for cell in line.strip("|").split("|")] for line in lines[2:]]


def choose(header, facts):
    return next(action for required, action in table(header)
                if set(required.split()) <= set(facts.split()) or required == "otherwise")


class Brief(unittest.TestCase):
    def test_opt_in(self):
        catalog = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text())
        self.assertEqual([entry["source"] for entry in catalog["plugins"]
                          if entry["name"] == "research"], ["./plugins/research"])
        self.assertEqual(manifest(PLUGIN)["name"], "research")
        self.assertFalse(manifest(PLUGIN).get("dependencies"))
        self.assertNotIn("research", manifest(PLUGIN.parent / "defaults")["dependencies"])
        self.assertFalse((PLUGIN / "commands/brief.md").exists())

    def test_worker_choice(self):
        for facts, expected in [
            ("unsplit preferred", "solo"),
            ("unsplit preferred forbidden", "solo"),
            ("unsplit capable economy", "solo"),
            ("unsplit preferred capable", "solo"),
            ("preferred capable research economy", "preferred model"),
            ("preferred research economy", "solo"),
            ("preferred capable forbidden", "solo"),
            ("preferred forbidden", "solo"),
            ("reserved capable preferred", "requested model"),
            ("reserved capable forbidden", "blocked"),
            ("reserved research economy", "blocked"),
            ("unsplit reserved capable", "requested model"),
            ("unsplit reserved", "blocked"),
            ("unsplit reserved forbidden capable", "blocked"),
            ("forbidden", "solo"),
            ("forbidden research economy capable", "solo"),
            ("forbidden economy capable", "solo"),
            ("forbidden capable", "solo"),
            ("research capable economy", "research model"),
            ("research economy", "solo"),
            ("economy capable", "economy model"),
            ("economy", "solo"),
            ("capable", "host default"),
            ("", "solo"),
        ]:
            with self.subTest(facts=facts):
                self.assertEqual(choose("Conditions", facts), expected)

    def test_delivery(self):
        for facts, expected in [
            ("short artifact", "cited reply"),
            ("artifact output temporary", "host document"),
            ("output temporary", "user output folder"),
            ("temporary", "user-private temporary folder"),
            ("", "inline report"),
        ]:
            with self.subTest(facts=facts):
                self.assertEqual(choose("Available", facts), expected)

    def test_shared_budget(self):
        rows = table("Allocation")
        budget = {label: (int(q), int(r)) for label, q, r in rows}
        self.assertEqual(budget["Narrow aim"], (3, 5))
        self.assertEqual(budget["Run ceiling"], (12, 18))
        self.assertEqual(budget["Reserve"], (4, 6))
        for i in (0, 1):
            self.assertEqual(2 * budget["Each initial worker"][i] + budget["Reserve"][i],
                             budget["Run ceiling"][i])
        self.assertGreaterEqual(budget["Each initial worker"][1], 4)


if __name__ == "__main__":
    unittest.main()
