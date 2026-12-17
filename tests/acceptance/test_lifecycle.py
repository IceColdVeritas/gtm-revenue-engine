"""Acceptance tests of the `lifecycle` module (docs/architecture.md, section 6): every stage has an
entry and an exit criterion and an owner; every step of 3.2 links two defined stages; the allowed
transitions form the graph of 3.1 and nothing else. Names: tests/acceptance/CONTRACT.md, sections
3.2, 7 and 8."""

import copy
import importlib
import os
import sys
import tempfile
import unittest

from . import _support as S

LIFECYCLE = os.path.join(S.ROOT, "config", "lifecycle.toml")


@unittest.skipUnless(S.module_exists("lifecycle"), S.skip_reason("lifecycle"))
class LifecycleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Import engine.lifecycle without leaving src/ on sys.path or bytecode in src/.
        src = os.path.join(S.ROOT, "src")
        saved_path, saved_flag = list(sys.path), sys.dont_write_bytecode
        sys.path.insert(0, src)
        sys.dont_write_bytecode = True
        try:
            cls.lifecycle = importlib.import_module("engine.lifecycle")
        finally:
            sys.path[:] = saved_path
            sys.dont_write_bytecode = saved_flag
        cls.data = S.load_toml(LIFECYCLE)

    def test_load_reads_the_config_file(self):
        self.assertEqual(self.data, self.lifecycle.load(LIFECYCLE))
        cwd = os.getcwd()
        try:
            os.chdir(S.ROOT)
            self.assertEqual(self.data, self.lifecycle.load())
        finally:
            os.chdir(cwd)

    def test_the_stages_are_those_of_section_3_1(self):
        stages = self.data["stages"]
        self.assertEqual([s[0] for s in S.STAGES], [stage["id"] for stage in stages])
        for expected, stage in zip(S.STAGES, stages, strict=True):
            stage_id, number, entity, owner, self_serve_owner = expected
            self.assertEqual(number, stage["number"], stage_id)
            self.assertEqual(entity, stage["entity"], stage_id)
            self.assertEqual(owner, stage["owner"], stage_id)
            self.assertEqual(self_serve_owner, stage.get("self_serve_owner"), stage_id)

    def test_the_stage_names_are_those_of_section_3_1(self):
        self.assertEqual([S.STAGE_NAMES[s[0]] for s in S.STAGES], [stage["name"] for stage in self.data["stages"]])

    def test_every_stage_has_an_entry_an_exit_and_an_owner(self):
        for stage in self.data["stages"]:
            for key in ("name", "entry", "exit", "owner"):
                self.assertIsInstance(stage.get(key), str, (stage["id"], key))
                self.assertTrue(stage[key].strip(), (stage["id"], key))

    def test_every_step_links_defined_stages(self):
        ids = {stage["id"] for stage in self.data["stages"]}
        steps = self.data["steps"]
        self.assertEqual(S.STEP_IDS, [step["id"] for step in steps])
        for expected, step in zip(S.STEPS, steps, strict=True):
            step_id, start, to, path, sla, kind, owner_from, owner_to, days, unit = expected
            self.assertIn(step["from"], ids, step_id)
            for stage in step["to"]:
                self.assertIn(stage, ids, step_id)
            self.assertEqual(start, step["from"], step_id)
            self.assertEqual(to, step["to"], step_id)
            self.assertEqual(path, step["path"], step_id)
            # SLAs of 3.2: hand-offs H1 1, H2 3, H3 5 business days; R1 a deadline, 0 calendar
            # days after Renewal due (CONTRACT.md 8).
            self.assertEqual(sla, step.get("sla"), step_id)
            self.assertEqual(kind, step.get("sla_kind"), step_id)
            self.assertEqual(owner_from, step.get("owner_from"), step_id)
            self.assertEqual(owner_to, step.get("owner_to"), step_id)
            self.assertEqual(days, step.get("sla_days"), step_id)
            self.assertEqual(unit, step.get("day_unit"), step_id)
            # Each step's from -> to is an edge of the graph (CONTRACT.md 7 and 8).
            for stage in step["to"]:
                self.assertIn((step["from"], stage), S.EDGES, step_id)

    def test_the_transitions_are_the_graph_of_section_3_1_and_nothing_else(self):
        in_file = {(edge["from"], edge["to"]) for edge in self.data["transitions"]}
        self.assertEqual(len(self.data["transitions"]), len(in_file), "an edge listed twice")
        self.assertEqual(S.EDGES, frozenset(in_file))
        self.assertEqual(S.EDGES, self.lifecycle.allowed_transitions(self.data))
        self.assertEqual(S.EDGES, self.lifecycle.allowed_transitions())
        self.assertIsInstance(self.lifecycle.allowed_transitions(), frozenset)

    def test_allowed_transitions_follow_a_changed_file(self):
        with open(LIFECYCLE, encoding="utf-8") as handle:
            text = handle.read()
        with tempfile.TemporaryDirectory() as temp:
            path = os.path.join(temp, "lifecycle.toml")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(text + '\n[[transitions]]\nfrom = "lead"\nto = "sql"\n')
            changed = self.lifecycle.load(path)
        self.assertEqual(S.EDGES | {("lead", "sql")}, self.lifecycle.allowed_transitions(changed))
        fewer = copy.deepcopy(self.data)
        fewer["transitions"] = [e for e in fewer["transitions"] if (e["from"], e["to"]) != ("mql", "sql")]
        self.assertEqual(S.EDGES - {("mql", "sql")}, self.lifecycle.allowed_transitions(fewer))

    def test_the_graph_is_forward_only_except_the_next_term(self):
        # 3.1, allowed transitions: "Renewed or Expanded -> Onboarded (the next term starts)" are
        # the only edges back (CONTRACT.md 7, edges 16 and 17).
        number = {s[0]: s[1] for s in S.STAGES}
        back = {(a, b) for a, b in self.lifecycle.allowed_transitions() if a and number[b] <= number[a]}
        self.assertEqual({("renewed", "onboarded"), ("expanded", "onboarded")}, back)

    def test_validate_accepts_the_config(self):
        self.assertEqual([], self.lifecycle.validate(self.data))

    def test_validate_finds_each_kind_of_problem(self):
        def broken(change):
            data = copy.deepcopy(self.data)
            change(data)
            return self.lifecycle.validate(data)

        cases = {
            "a stage without an exit": lambda d: d["stages"][0].pop("exit"),
            "a stage with a blank entry": lambda d: d["stages"][2].update(entry=" "),
            # CONTRACT.md 3.2: blank = nothing left after str.strip(), so tabs and line ends too.
            "a stage with a blank exit": lambda d: d["stages"][3].update(exit="\t\n"),
            "a stage with an empty owner": lambda d: d["stages"][5].update(owner=""),
            "a stage without an owner": lambda d: d["stages"][4].pop("owner"),
            "a step from an undefined stage": lambda d: d["steps"][0].update({"from": "nurture"}),
            "a step to an undefined stage": lambda d: d["steps"][6].update(to=["renewed", "won"]),
            "an edge to an undefined stage": lambda d: d["transitions"].append({"from": "lead", "to": "x"}),
            "an edge from an undefined stage": lambda d: d["transitions"].append({"from": "x", "to": "mql"}),
        }
        for name, change in cases.items():
            problems = broken(change)
            self.assertIsInstance(problems, list, name)
            self.assertTrue(problems, name)


if __name__ == "__main__":
    unittest.main()
