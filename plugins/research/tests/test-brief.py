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
    rows = table(header)
    supplied = set(facts.split())
    known = {word for required, _ in rows for word in required.split()} - {"otherwise"}
    if supplied - known:
        raise ValueError(f"Unknown {header} facts: {sorted(supplied - known)}")
    return next(action for required, action in rows
                if set(required.split()) <= supplied or required == "otherwise")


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
            # Model and tools exist, but the provider differs or is unknown.
            ("reserved capable", "blocked"),
            ("preferred capable", "solo"),
            ("research capable", "solo"),
            ("economy capable", "solo"),
            ("capable", "solo"),
            # The right provider alone does not establish capability.
            ("reserved same-provider", "blocked"),
            ("preferred same-provider", "solo"),
            ("research same-provider", "solo"),
            ("economy same-provider", "solo"),
            ("same-provider", "solo"),
            ("unsplit preferred", "solo"),
            ("unsplit preferred forbidden", "solo"),
            ("unsplit capable same-provider economy", "solo"),
            ("unsplit preferred capable same-provider", "solo"),
            ("preferred capable same-provider research economy", "preferred model"),
            ("preferred research economy", "solo"),
            ("preferred capable same-provider forbidden", "solo"),
            ("preferred forbidden", "solo"),
            ("reserved capable same-provider preferred", "requested model"),
            ("reserved capable same-provider forbidden", "blocked"),
            ("reserved research economy", "blocked"),
            ("unsplit reserved capable same-provider", "requested model"),
            ("unsplit reserved", "blocked"),
            ("unsplit reserved forbidden capable same-provider", "blocked"),
            ("forbidden", "solo"),
            ("forbidden research economy capable same-provider", "solo"),
            ("forbidden economy capable same-provider", "solo"),
            ("forbidden capable same-provider", "solo"),
            ("research capable same-provider economy", "research model"),
            ("research economy", "solo"),
            ("economy capable same-provider", "economy model"),
            ("economy", "solo"),
            ("capable same-provider", "host default"),
            ("", "solo"),
        ]:
            with self.subTest(facts=facts):
                self.assertEqual(choose("Conditions", facts), expected)

    def test_one_follow_up_across_launches_and_resumes(self):
        ready = {"both", "gap", "funded", "authorized"}
        self.assertEqual(choose("Follow-up", " ".join(ready)), "allow one")
        for missing in ready:
            self.assertEqual(choose("Follow-up", " ".join(ready - {missing})), "stop")
        for previous in ("launched", "resumed"):
            self.assertEqual(choose("Follow-up", " ".join(ready | {previous})), "stop")

    def test_unknown_facts_are_rejected(self):
        for header, facts in [("Follow-up", "resume"), ("Evidence", "summary supported"),
                              ("Evidence", "otherwise")]:
            with self.subTest(facts=facts), self.assertRaises(ValueError):
                choose(header, facts)

    def test_summary_only_disclosure(self):
        skill = (PLUGIN / "skills/brief/SKILL.md").read_text()
        self.assertIn("Low confidence — search summaries only", skill)
        self.assertIn("including any separate chat summary", skill)
        self.assertIn("Search snippets and generated summaries are leads only. They never count "
                      "toward corroboration.", " ".join(skill.split()))

    def test_requirement_audit(self):
        for facts, expected in [
            ("exception", "unverified"),
            ("contradicted exception", "unmet"),
            ("supported contradicted exception", "unresolved"),
            ("", "unverified"),
            ("supported", "met"),
            ("supported exception", "conditional"),
            ("supported contradicted", "unresolved"),
            ("contradicted", "unmet"),
        ]:
            with self.subTest(facts=facts):
                self.assertEqual(choose("Evidence", facts), expected)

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
