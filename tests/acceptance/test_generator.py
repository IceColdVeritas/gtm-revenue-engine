"""Acceptance tests of the `generator` module (docs/architecture.md, section 6): same seed and
config give byte-identical files; another seed gives different files; every foreign key
resolves; every e-mail ends in @example.com; every transition is allowed by `lifecycle`; volumes
and segment mix within a tolerance of the config; each planted problem present at its configured
size within that tolerance, and moving with the config; both expansion paths and their signals
present. Names, rules, noise margins and sample sizes: tests/acceptance/CONTRACT.md, sections 2,
3.1, 5, 7, 8 and 11. The full dataset is generated once per test run and shared with the other
test files (_support.shared_pipeline); only the determinism checks (on a small copy of the config)
and the moved-config check generate again."""

import bisect
import collections
import datetime
import math
import os
import re
import shutil
import tempfile
import types
import unittest

from . import _support as S

CONFIG = os.path.join(S.ROOT, "config", "engine.toml")
DAY = datetime.timedelta(days=1)
TRIAL_CHANNELS = ["organic_search", "paid_search", "paid_social", "referral", "events"]
# CONTRACT.md 11, noise margins: the least conversion difference the generator plants for a
# direction check (slow follow-up converts worse; the planted trial channel reaches MQL less often).
DIRECTION_EFFECT = 0.10


def c2_entries(rows):
    """The MQL entries that can be C2 entries (CONTRACT.md 8): each contact's first MQL entry, and
    every edge-2 entry ("" -> mql, a free account's signal) even after an earlier MQL (chosen here,
    so that the SDR work on the free -> paid path stays visible). The caller keeps the sales path."""
    seen = set()
    for row in rows:
        if row["to_stage"] != "mql":
            continue
        first = row["entity_id"] not in seen
        seen.add(row["entity_id"])
        if first or row["from_stage"] == "":
            yield row


def scaled_volumes(text, divisor):
    """``text`` (engine.toml) with [volumes] accounts and contacts divided by ``divisor``; and the
    number of keys replaced (CONTRACT.md 3.1: keys at the start of a line)."""
    match = re.search(r"(?ms)^\[volumes\][^\n]*\n(.*?)(?=^\[|\Z)", text)
    if not match:
        return text, 0
    body, found = match.group(1), 0
    for key in ("accounts", "contacts"):
        body, n = re.subn(r"(?m)^(%s[ \t]*=[ \t]*)(\d+)(?=[ \t]*(?:#.*)?$)" % key,
                          lambda m: m.group(1) + str(max(1, int(m.group(2)) // divisor)), body)
        found += n
    return text[:match.start(1)] + body + text[match.end(1):], found


def analyse(raw, config):
    """The maps the tests read, built once per generated folder."""
    d = types.SimpleNamespace(raw=raw, config=config)
    d.accounts = {r["account_id"]: r for r in raw["accounts"]}
    d.contacts = {r["contact_id"]: r for r in raw["contacts"]}
    d.reps = {r["rep_id"]: r for r in raw["reps"]}
    d.opportunities = {r["opportunity_id"]: r for r in raw["opportunities"]}
    d.subscriptions = raw["subscriptions"]
    d.as_of = S.as_datetime(config["simulation"]["as_of"])
    d.start = S.as_datetime(config["simulation"]["start_date"])
    d.window = config["metrics"]["cohort_window_days"]
    rows = sorted(raw["stage_transitions"], key=lambda r: (r["at"], r["transition_id"]))
    d.rows = rows
    d.by_entity = collections.defaultdict(list)
    d.reached = collections.defaultdict(dict)  # entity id -> to_stage -> first time
    d.times = collections.defaultdict(lambda: collections.defaultdict(list))  # entity -> to_stage -> times
    for row in rows:
        d.by_entity[(row["entity_type"], row["entity_id"])].append(row)
        d.reached[row["entity_id"]].setdefault(row["to_stage"], S.ts(row["at"]))
        d.times[row["entity_id"]][row["to_stage"]].append(S.ts(row["at"]))
    d.new_opps_of_contact = collections.defaultdict(list)
    for opp in raw["opportunities"]:
        if opp["opportunity_type"] == "new" and opp["contact_id"]:
            d.new_opps_of_contact[opp["contact_id"]].append(opp["opportunity_id"])
    d.paid_accounts = {s["account_id"] for s in raw["subscriptions"] if s["plan"] != "free"}
    d.events = collections.defaultdict(list)  # (account, event_type) -> sorted times
    d.contact_events = collections.defaultdict(list)  # (contact, event_type) -> sorted times
    d.active = collections.defaultdict(lambda: collections.defaultdict(list))  # account -> contact -> times
    for event in raw["product_events"]:
        moment = S.ts(event["at"])
        d.events[(event["account_id"], event["event_type"])].append(moment)
        if event["contact_id"]:
            d.contact_events[(event["contact_id"], event["event_type"])].append(moment)
        if event["event_type"] == "active_user":
            d.active[event["account_id"]][event["contact_id"]].append(moment)
    for times in list(d.events.values()) + list(d.contact_events.values()):
        times.sort()
    d.sdr_touches = collections.defaultdict(list)
    for act in raw["activities"]:
        if act["contact_id"] and d.reps[act["rep_id"]]["role"] == "sdr":
            d.sdr_touches[act["contact_id"]].append(S.ts(act["at"]))
    sign_ups = {(e["contact_id"], e["at"]) for e in raw["product_events"] if e["event_type"] == "sign_up"}
    d.trials = []  # (contact, sign-up time) of every smb trial sign-up (CONTRACT.md 8, TP)
    for row in rows:
        if row["from_stage"] == "" and row["to_stage"] == "lead" and (row["entity_id"], row["at"]) in sign_ups:
            if d.accounts[d.contacts[row["entity_id"]]["account_id"]]["segment"] == "smb":
                d.trials.append((row["entity_id"], S.ts(row["at"])))
    return d


def mature(d, moment):
    return S.is_mature(S.month_start(moment), d.as_of, d.window)


def first_after(times, moment):
    """The first of the sorted ``times`` at or after ``moment``, or None."""
    i = bisect.bisect_left(times, moment)
    return times[i] if i < len(times) else None


def within(d, entry, reached):
    return reached is not None and reached - entry <= datetime.timedelta(days=d.window)


def h1_slice_delays(d, region):
    """H1 delays (business days) of the mature C2 entries of h1_segment in ``region``; an entry
    without an SDR touch counts as infinitely late (math.inf), as in the marts (CONTRACT.md 8, 9)."""
    key = d.config["answer_key"]
    delays = []
    for row in c2_entries(d.rows):
        if not mature(d, S.ts(row["at"])):
            continue
        account = d.accounts[d.contacts[row["entity_id"]]["account_id"]]
        if account["segment"] != key["h1_segment"] or account["region"] != region:
            continue
        if account["segment"] == "smb" and row["from_stage"] != "":
            continue  # the self-serve path has no H1 (CONTRACT.md 8)
        touch = first_after(sorted(d.sdr_touches[row["entity_id"]]), S.ts(row["at"]))
        delays.append(math.inf if touch is None else S.business_days(S.ts(row["at"]), touch))
    return delays


def trial_counts(d):
    """TP per channel on mature cohorts: (sign-ups, bought within the window, reached MQL within it)."""
    entered, bought, qualified = collections.Counter(), collections.Counter(), collections.Counter()
    for contact, start in d.trials:
        if not mature(d, start):
            continue
        channel = d.contacts[contact]["channel"]
        won = [d.reached[o].get("closed_won") for o in d.new_opps_of_contact[contact]]
        entered[channel] += 1
        bought[channel] += any(within(d, start, w) for w in won)
        qualified[channel] += within(d, start, first_after(d.times[contact]["mql"], start))
    return entered, bought, qualified


def trial_ratio(case, entered, bought, planted):
    """The planted channel's rate / the other channels' pooled rate, and its relative standard
    deviation: sqrt((1 - p1) / (n1 p1) + (1 - p0) / (n0 p0)) (delta method, CONTRACT.md 11).
    Fails with a message, never a ZeroDivisionError, when a count or a rate is 0."""
    others = [c for c in entered if c != planted]
    n1, n0 = entered[planted], sum(entered[c] for c in others)
    case.assertGreater(n1, 0, "no mature trial sign-up in the planted channel %s" % planted)
    case.assertGreater(n0, 0, "no mature trial sign-up in the other channels")
    b1, b0 = bought[planted], sum(bought[c] for c in others)
    case.assertGreater(b1, 0, "no trial of the planted channel bought: the ratio is 0")
    case.assertGreater(b0, 0, "no trial of the other channels bought: the ratio is undefined")
    p1, p0 = b1 / n1, b0 / n0
    return p1 / p0, math.sqrt((1 - p1) / (n1 * p1) + (1 - p0) / (n0 * p0)), others, n0


def assert_rate_gap(case, better, worse, what):
    """A direction check with its noise margin (CONTRACT.md 11): ``better`` and ``worse`` are lists
    of 0/1 outcomes; SE = sqrt(p1 (1 - p1) / n1 + p0 (1 - p0) / n0). The data must have
    3 SE <= DIRECTION_EFFECT (else it is too small to tell the groups apart), and the observed
    difference p1 - p0 must be at least DIRECTION_EFFECT - 3 SE, so a generator that plants the
    effect fails by noise in at most about 0.13 % of seeds."""
    case.assertTrue(better and worse, "%s: a group is empty (%d and %d)" % (what, len(better), len(worse)))
    p1, p0 = sum(better) / len(better), sum(worse) / len(worse)
    se = math.sqrt(p1 * (1 - p1) / len(better) + p0 * (1 - p0) / len(worse))
    case.assertLessEqual(3 * se, DIRECTION_EFFECT, "%s: data too small to tell the groups apart "
                         "(3 SE = %.4f; n = %d and %d)" % (what, 3 * se, len(better), len(worse)))
    case.assertGreaterEqual(p1 - p0, DIRECTION_EFFECT - 3 * se, "%s: rates %.4f and %.4f, margin %.4f"
                            % (what, p1, p0, DIRECTION_EFFECT - 3 * se))


@unittest.skipUnless(S.module_exists("generator"), S.skip_reason("generator"))
class GeneratorTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = S.load_toml(CONFIG)
        cls.seed = cls.config["seed"]
        cls.temp = tempfile.mkdtemp()
        cls.outs = {}
        cls.processes = {}
        # The full dataset, generated once per test run and shared (CONTRACT.md 11, "Speed").
        shared = S.shared_pipeline()
        cls.processes["shared"] = shared.generate
        cls.raw_dir = shared.raw_dir
        with open(CONFIG, encoding="utf-8") as handle:
            text = handle.read()
        # CONTRACT.md 12: determinism on a copy of the config with a tenth of the volumes.
        small_text, cls.small_found = scaled_volumes(text, 10)
        small_config = os.path.join(cls.temp, "small.toml")
        with open(small_config, "w", encoding="utf-8") as handle:
            handle.write(small_text)
        # CONTRACT.md 11: a copy of the config whose planted region and channel are moved.
        key = cls.config["answer_key"]
        cls.moved_region = S.REGIONS[(S.REGIONS.index(key["h1_region"]) + 1) % len(S.REGIONS)]
        cls.moved_channel = [c for c in TRIAL_CHANNELS if c != key["trial_channel"]][0]
        text, n1 = re.subn(r'(?m)^(h1_region[ \t]*=[ \t]*)"[^"\\\n]*"(?=[ \t]*(?:#.*)?$)', r'\g<1>"%s"' % cls.moved_region, text)
        text, n2 = re.subn(r'(?m)^(trial_channel[ \t]*=[ \t]*)"[^"\\\n]*"(?=[ \t]*(?:#.*)?$)', r'\g<1>"%s"' % cls.moved_channel, text)
        cls.moved_found = (n1, n2)
        moved_config = os.path.join(cls.temp, "moved.toml")
        with open(moved_config, "w", encoding="utf-8") as handle:
            handle.write(text)
        for name, seed, config in (("small", cls.seed, small_config), ("again", cls.seed, small_config),
                                   ("other", cls.seed + 1, small_config), ("moved", cls.seed, moved_config)):
            out = os.path.join(cls.temp, name)
            cls.processes[name] = S.engine(["generate", "--config", config, "--seed", str(seed), "--out", out],
                                           timeout=300)
            cls.outs[name] = os.path.join(out, "data", "raw")
        cls.raw = None
        if shared.generate.returncode == 0:
            cls.raw = S.read_raw(cls.raw_dir)
            for name, value in vars(analyse(cls.raw, cls.config)).items():
                setattr(cls, name, value)
        cls.moved = None
        if cls.processes["moved"].returncode == 0:
            cls.moved = analyse(S.read_raw(cls.outs["moved"]), S.load_toml(moved_config))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.temp, ignore_errors=True)

    def setUp(self):
        for name, process in self.processes.items():
            S.check_ok(self, process, "generate (%s)" % name)

    # -- determinism -------------------------------------------------------------------------

    def files(self, folder):
        return sorted(name for name in os.listdir(folder) if name.endswith(".csv"))

    def test_same_seed_and_config_give_byte_identical_files(self):
        self.assertEqual(2, self.small_found, "[volumes] accounts and contacts must each be written as "
                         "`key = 123` at the start of a line, plain digits, no underscores (CONTRACT.md 3.1)")
        self.assertEqual(sorted(t + ".csv" for t in S.RAW_SCHEMA), self.files(self.raw_dir))
        first, again = self.outs["small"], self.outs["again"]
        self.assertEqual(sorted(t + ".csv" for t in S.RAW_SCHEMA), self.files(first))
        self.assertEqual(self.files(first), self.files(again))
        for name in self.files(first):
            with open(os.path.join(first, name), "rb") as a, open(os.path.join(again, name), "rb") as b:
                self.assertEqual(a.read(), b.read(), name)

    def test_another_seed_gives_different_files(self):
        first, other = self.outs["small"], self.outs["other"]
        differ = []
        for name in self.files(first):
            with open(os.path.join(first, name), "rb") as a, open(os.path.join(other, name), "rb") as b:
                if a.read() != b.read():
                    differ.append(name)
        self.assertTrue(differ, "seed %d and %d gave identical files" % (self.seed, self.seed + 1))

    # -- schema and values -------------------------------------------------------------------

    def test_every_file_has_the_columns_of_the_contract(self):
        for table, columns in S.RAW_SCHEMA.items():
            header, rows = S.read_csv(os.path.join(self.raw_dir, table + ".csv"))
            self.assertEqual([c for c, _ in columns], header, table)
            self.assertTrue(rows, "%s is empty" % table)

    def test_keys_are_prefixed_unique_and_values_well_formed(self):
        lists = {"segment": S.SEGMENTS, "region": S.REGIONS, "industry": S.INDUSTRIES,
                 "persona": S.PERSONAS, "channel": S.CHANNELS, "role": S.ROLES, "team": S.TEAMS,
                 "event_type": S.EVENT_TYPES, "opportunity_type": S.OPPORTUNITY_TYPES,
                 "motion": S.MOTIONS, "outcome": S.OUTCOMES, "plan": S.PLANS,
                 "activity_type": S.ACTIVITY_TYPES, "entity_type": S.ENTITY_TYPES}
        for table, columns in S.RAW_SCHEMA.items():
            key = columns[0][0]
            pattern = re.compile(r"^%s_\d{6,}$" % S.ID_PREFIX[table])
            rows = self.raw[table]
            keys = [row[key] for row in rows]
            self.assertEqual(len(keys), len(set(keys)), "%s: duplicate %s" % (table, key))
            for row in rows:
                self.assertRegex(row[key], pattern, table)
                for column, kind in columns:
                    value = row[column]
                    if value == "":
                        self.assertIn(column, S.NULLABLE.get(table, set()), "%s.%s empty" % (table, column))
                        continue
                    if kind == "BIGINT":
                        self.assertRegex(value, r"^-?\d+$", "%s.%s" % (table, column))
                    elif kind == "TIMESTAMP":
                        S.ts(value)
                    elif kind == "DATE":
                        S.date(value)
                    if column in lists:
                        self.assertIn(value, lists[column], "%s.%s" % (table, column))
                if table == "subscriptions":
                    self.assertIn(row["status"], S.STATUSES)
                    # 3.1 "Free plan": plan free and ARR 0; it has no opportunity (no Closed-won).
                    free = row["plan"] == "free"
                    self.assertEqual(free, row["arr"] == "0", row[key])
                    self.assertEqual(free, row["opportunity_id"] == "", row[key])
                    if row["term_end"] == "":
                        self.assertTrue(free, "%s: only a free plan may have no term_end" % row[key])
                if table == "opportunities":
                    self.assertEqual(row["closed_at"] == "", row["outcome"] == "open", row[key])
                    self.assertEqual(row["lost_reason"] != "", row["outcome"] == "lost", row[key])
                    if row["lost_reason"]:
                        self.assertIn(row["lost_reason"], S.LOST_REASONS)
                if table == "stage_transitions":
                    for column in ("from_stage", "to_stage"):
                        if row[column]:
                            self.assertIn(row[column], S.STAGE_ENTITY, row[key])

    def test_employees_match_the_segment(self):
        bounds = {"smb": (1, 49), "mid_market": (50, 999), "enterprise": (1000, math.inf)}
        for account in self.raw["accounts"]:
            low, high = bounds[account["segment"]]
            self.assertTrue(low <= int(account["employees"]) <= high, account["account_id"])

    def test_every_foreign_key_resolves(self):
        tables = {"account_id": self.accounts, "contact_id": self.contacts, "rep_id": self.reps,
                  "owner_rep_id": self.reps, "opportunity_id": self.opportunities,
                  "subscription_id": {r["subscription_id"]: r for r in self.raw["subscriptions"]}}
        for table, columns in S.RAW_SCHEMA.items():
            own = columns[0][0]
            for row in self.raw[table]:
                for column, _ in columns:
                    if column != own and column in tables and row[column]:
                        self.assertIn(row[column], tables[column], "%s %s.%s" % (row[own], table, column))
        entity_tables = {"contact": self.contacts, "opportunity": self.opportunities, "account": self.accounts}
        for row in self.raw["stage_transitions"]:
            self.assertIn(row["entity_id"], entity_tables[row["entity_type"]], row["transition_id"])
        # A contact or opportunity on a record belongs to the record's account.
        for table in ("product_events", "opportunities"):
            for row in self.raw[table]:
                if row["contact_id"]:
                    self.assertEqual(row["account_id"], self.contacts[row["contact_id"]]["account_id"])
        for row in self.raw["activities"]:
            self.assertEqual(1, bool(row["contact_id"]) + bool(row["opportunity_id"]), row["activity_id"])

    def test_every_email_is_at_example_com(self):
        for contact in self.raw["contacts"]:
            self.assertRegex(contact["email"], r"^[^@\s]+@example\.com$")
        self.assertEqual([], S.foreign_emails(self.raw_dir))

    def test_every_timestamp_lies_in_the_simulated_period(self):
        for table, columns in S.RAW_SCHEMA.items():
            for column, kind in columns:
                if kind != "TIMESTAMP":
                    continue
                for row in self.raw[table]:
                    if row[column]:
                        moment = S.ts(row[column])
                        self.assertTrue(self.start <= moment < self.as_of, "%s.%s %s" % (table, column, moment))

    # -- transitions -------------------------------------------------------------------------

    def test_every_transition_is_allowed_by_lifecycle(self):
        for row in self.raw["stage_transitions"]:
            self.assertIn((row["from_stage"], row["to_stage"]), S.EDGES, row["transition_id"])
            self.assertEqual(S.STAGE_ENTITY[row["to_stage"]], row["entity_type"], row["transition_id"])

    def test_each_entity_moves_one_allowed_stage_at_a_time(self):
        first_from = {"contact": {""}, "opportunity": {"sql", "mql", ""}, "account": {"closed_won"}}
        for (entity_type, entity_id), rows in self.by_entity.items():
            self.assertIn(rows[0]["from_stage"], first_from[entity_type], entity_id)
            for before, after in zip(rows[:-1], rows[1:], strict=True):
                if entity_type == "contact" and after["from_stage"] == "":
                    self.assert_new_entry(entity_id, after)
                    continue
                self.assertEqual(before["to_stage"], after["from_stage"], entity_id)
            at = S.ts(rows[0]["at"])
            if entity_type == "contact":
                self.assertEqual(self.contacts[entity_id]["created_at"], rows[0]["at"], entity_id)
            elif rows[0]["from_stage"] == "":
                # 3.1: "(entry) -> Opportunity": only an expansion opportunity of path 1, which
                # has no contact (CONTRACT.md 5) and belongs to an account with a paid term.
                opportunity = self.opportunities[entity_id]
                self.assertEqual("expansion", opportunity["opportunity_type"], entity_id)
                self.assertIn(opportunity["account_id"], self.paid_accounts, entity_id)
            elif entity_type == "opportunity":
                contact = self.opportunities[entity_id]["contact_id"]
                self.assertTrue(contact, entity_id)
                reached = self.reached[contact].get(rows[0]["from_stage"])
                self.assertIsNotNone(reached, entity_id)
                self.assertLessEqual(reached, at, entity_id)
            else:
                won = [o for o in self.opportunities.values()
                       if o["account_id"] == entity_id and o["opportunity_type"] == "new" and o["outcome"] == "won"]
                self.assertEqual(1, len(won), entity_id)
                self.assertLessEqual(S.ts(won[0]["closed_at"]), at, entity_id)

    def assert_new_entry(self, contact, row):
        """3.1: a contact enters again only as "a contact of a closed-lost account" (a new Lead)
        or by "a free account's usage-growth signal" (a new MQL)."""
        account = self.contacts[contact]["account_id"]
        moment = S.ts(row["at"])
        if row["to_stage"] == "lead":
            lost = [o for o in self.opportunities.values() if o["account_id"] == account and o["outcome"] == "lost"
                    and S.ts(o["closed_at"]) <= moment]
            self.assertTrue(lost, "%s enters again with no closed-lost opportunity" % row["transition_id"])
        else:
            self.assertEqual("mql", row["to_stage"], row["transition_id"])
            self.assertTrue(self.on_free_plan(account, moment), row["transition_id"])
            signals = self.events[(account, "signal_usage_growth")]
            self.assertTrue(signals and signals[0] <= moment, row["transition_id"])

    def test_terms_follow_each_other_and_renewals_fall_on_term_dates(self):
        subscriptions = self.raw["subscriptions"]
        starts = {(s["account_id"], s["term_start"]) for s in subscriptions}
        for sub in subscriptions:
            if sub["term_end"] == "":
                continue  # an ongoing free plan
            self.assertLess(S.date(sub["term_start"]), S.date(sub["term_end"]), sub["subscription_id"])
            follows = (sub["account_id"], sub["term_end"]) in starts
            if sub["status"] in ("renewed", "expanded"):
                self.assertTrue(follows, "%s has no next term" % sub["subscription_id"])
            if sub["status"] == "churned":
                self.assertFalse(follows, "%s churned but has a next term" % sub["subscription_id"])
        # 3.2 R1: the renewal opportunity is opened on the day of Renewal due or later, never
        # earlier; it renews a term of its account.
        by_id = {s["subscription_id"]: s for s in subscriptions}
        for opportunity in self.opportunities.values():
            if opportunity["opportunity_type"] != "renewal":
                continue
            term = by_id[opportunity["subscription_id"]]
            self.assertEqual(opportunity["account_id"], term["account_id"], opportunity["opportunity_id"])
            due = S.date(term["term_end"]) - datetime.timedelta(days=90)
            self.assertLessEqual(due, S.ts(opportunity["created_at"]).date(), opportunity["opportunity_id"])
        ends = {(s["account_id"], s["term_end"]) for s in subscriptions}
        for row in self.raw["stage_transitions"]:
            moment = S.ts(row["at"])
            if row["to_stage"] == "renewal_due":
                # CONTRACT.md 7: 00:00:00 of term_end - 90 days.
                term_end = (moment + datetime.timedelta(days=90)).date().isoformat()
            elif row["to_stage"] in ("renewed", "expanded", "churned"):
                term_end = moment.date().isoformat()  # 00:00:00 of term_end
            elif row["to_stage"] == "onboarded" and row["from_stage"] in ("renewed", "expanded"):
                term_end = moment.date().isoformat()  # the next term starts at the old term's end
            else:
                continue
            self.assertEqual("00:00:00", row["at"][11:], row["transition_id"])
            self.assertIn((row["entity_id"], term_end), ends, row["transition_id"])

    def test_renewed_or_expanded_follows_the_renewal_arr(self):
        # 3.1 stage 8 (CONTRACT.md 5): a won renewal whose term's arr is at most the arr of the
        # account's terms it replaces (those ending on its term_start, base and add-ons) is
        # Renewed; above it, Expanded. The account's row at 00:00 of that day says which.
        subscriptions = [s for s in self.raw["subscriptions"] if s["plan"] != "free"]
        outcome = {(r["entity_id"], r["at"]): r["to_stage"] for r in self.raw["stage_transitions"]
                   if r["to_stage"] in ("renewed", "expanded", "churned")}
        checked = 0
        for opportunity in self.opportunities.values():
            if opportunity["opportunity_type"] != "renewal" or opportunity["outcome"] != "won":
                continue
            terms = [s for s in subscriptions if s["opportunity_id"] == opportunity["opportunity_id"]]
            self.assertEqual(1, len(terms), "%s: one term per won renewal" % opportunity["opportunity_id"])
            term = terms[0]
            if S.as_datetime(term["term_start"]) >= self.as_of:
                continue  # its stage row lies on or after as_of: not written yet (CONTRACT.md 5)
            old = sum(int(s["arr"]) for s in subscriptions
                      if s["account_id"] == term["account_id"] and s["term_end"] == term["term_start"])
            self.assertGreater(old, 0, "%s renews no term" % opportunity["opportunity_id"])
            expected = "expanded" if int(term["arr"]) > old else "renewed"
            stage = outcome.get((term["account_id"], term["term_start"] + " 00:00:00"))
            self.assertEqual(expected, stage, "%s: arr %s against %d replaced"
                             % (opportunity["opportunity_id"], term["arr"], old))
            checked += 1
        self.assertGreater(checked, 0, "no won renewal to check")

    # -- volumes, mix and the answer key -----------------------------------------------------

    def test_the_answer_key_holds_the_design_defaults(self):
        key = self.config["answer_key"]
        self.assertEqual(0.05, key["tolerance_relative"])
        self.assertEqual(0.05, key["tolerance_points"])
        self.assertEqual(0.5, key["tolerance_days"])  # 6: medians in days within 0.5 days
        self.assertEqual(0.2, key["trial_ratio_tolerance_relative"])  # 6: 0.267 to 0.400
        self.assertEqual(0.15, key["not_activated_share"])  # 3.3
        self.assertEqual(0.25, key["path1_buy_share"])  # 3.4 path 1
        self.assertEqual(0.5, key["path2_expanded_share"])  # 3.4 path 2
        self.assertEqual("mid_market", key["h1_segment"])
        self.assertIn(key["h1_region"], S.REGIONS)
        self.assertEqual(4, key["h1_median_business_days"])
        self.assertEqual(1, key["h1_sla_business_days"])
        self.assertIn(key["trial_channel"], S.CHANNELS)
        self.assertNotIn(key["trial_channel"], ("outbound", "product"))
        self.assertAlmostEqual(1 / 3, key["trial_rate_ratio"], delta=1e-6)
        lifecycle = S.load_toml(os.path.join(S.ROOT, "config", "lifecycle.toml"))
        h1 = [step for step in lifecycle["steps"] if step.get("sla") == "H1"]
        self.assertEqual(1, len(h1))
        self.assertEqual(key["h1_sla_business_days"], h1[0]["sla_days"])
        self.assertEqual(90, self.config["metrics"]["cohort_window_days"])
        # CONTRACT.md 3.1 (the owner's decision of 2026-12-16): at least 24 calendar months
        # simulated, by date: as_of on or after start_date plus 24 months (start 2025-01-31 needs
        # as_of 2027-01-31 or later).
        least = S.add_months(self.start.date(), 24)
        self.assertGreaterEqual(self.as_of.date(), least, "as_of must be on or after %s" % least)

    def test_volumes_and_segment_mix_within_tolerance_of_the_config(self):
        key = self.config["answer_key"]
        volumes = self.config["volumes"]
        for table in ("accounts", "contacts"):
            expected = volumes[table]
            actual = len(self.raw[table])
            self.assertLessEqual(abs(actual - expected), key["tolerance_relative"] * expected,
                                 "%s: %d against %d" % (table, actual, expected))
        mix = self.config["segment_mix"]
        self.assertAlmostEqual(1.0, sum(mix[s] for s in S.SEGMENTS), places=9)
        counts = collections.Counter(a["segment"] for a in self.raw["accounts"])
        for segment in S.SEGMENTS:
            # CONTRACT.md 11: enough accounts for 3 standard deviations of each share.
            self.assertGreaterEqual(len(self.raw["accounts"]), S.min_sample(mix[segment], key["tolerance_points"]))
            share = counts[segment] / len(self.raw["accounts"])
            self.assertLessEqual(abs(share - mix[segment]), key["tolerance_points"],
                                 "%s: %.4f against %.4f" % (segment, share, mix[segment]))

    # -- planted problems (CONTRACT.md 11), on mature cohorts --------------------------------

    def test_planted_problem_1_slow_sales_handoff(self):
        key = self.config["answer_key"]
        sla = key["h1_sla_business_days"]
        target = key["h1_median_business_days"]
        slice_converted, fast, slow = [], [], []
        for row in c2_entries(self.rows):
            mql = S.ts(row["at"])
            if not mature(self, mql):
                continue
            contact = row["entity_id"]
            account = self.accounts[self.contacts[contact]["account_id"]]
            if account["segment"] == "smb" and row["from_stage"] != "":
                continue  # the self-serve path has no H1 (CONTRACT.md 8)
            touch = first_after(sorted(self.sdr_touches[contact]), mql)
            # No SDR touch: infinitely late (CONTRACT.md 9), so in the slow group.
            delay = math.inf if touch is None else S.business_days(mql, touch)
            # Converted from this entry: the first SQL at or after this MQL, within the window.
            converted = within(self, mql, first_after(self.times[contact]["sql"], mql))
            (fast if delay <= sla else slow).append(converted)
            if account["segment"] == key["h1_segment"] and account["region"] == key["h1_region"]:
                slice_converted.append((delay, converted))
        delays = h1_slice_delays(self, key["h1_region"])
        self.assertEqual(len(delays), len(slice_converted))
        # CONTRACT.md 11: min_sample(0.5, 0.10) = 9 * 0.25 / 0.01 = 225 MQLs for the median.
        self.assertGreaterEqual(len(delays), S.min_sample(0.5, 0.10), "too few MQLs in the planted slice")
        median = S.quantile(delays, 0.5)
        self.assertLessEqual(abs(median - target), key["tolerance_days"],
                             "median H1 delay %.2f against %d" % (median, target))
        # 4.3: the generator lowers MQL -> SQL conversion as the delay grows (with its margin).
        assert_rate_gap(self, fast, slow, "C2 conversion, delay <= SLA against > SLA")
        # Also inside the slow slice: below the configured median converts better than above it.
        below = [c for d, c in slice_converted if d < target]
        above = [c for d, c in slice_converted if d > target]
        assert_rate_gap(self, below, above, "C2 conversion in the planted slice, below against above the median")

    def assert_leaky_trial(self, d, planted):
        """4.3 problem 2 in ``d``: ratio, its 3-SD volume, the volume rule and the C1 drop-out."""
        key = d.config["answer_key"]
        entered, bought, qualified = trial_counts(d)
        ratio, rel_sd, others, others_entered = trial_ratio(self, entered, bought, planted)
        self.assertTrue(others, "no other channel with a trial sign-up")
        tolerance = key["trial_ratio_tolerance_relative"]
        # CONTRACT.md 11: three standard deviations of the ratio, from the observed counts, fit in
        # its tolerance (this replaces any fixed minimum volume).
        self.assertLessEqual(3 * rel_sd, tolerance, "relative SD %.4f: data too small for the ratio" % rel_sd)
        # Volume, with its noise margin: at least the others' mean m minus 3 * sqrt(m), the
        # standard deviation of a count near m.
        mean = others_entered / len(others)
        self.assertGreaterEqual(entered[planted], mean - 3 * math.sqrt(mean),
                                "planted volume %d below the mean %.1f by more than the noise" % (entered[planted], mean))
        target = key["trial_rate_ratio"]
        self.assertLessEqual(abs(ratio - target), tolerance * target,
                             "trial -> paid ratio %.4f against %.4f" % (ratio, target))
        # 4.3 "trials ... rarely reach activation": they drop out at C1 (Lead -> MQL); the planted
        # channel's trial Lead -> MQL share is below every other channel's, with the margin.
        for channel in others:
            assert_rate_gap(self, [1] * qualified[channel] + [0] * (entered[channel] - qualified[channel]),
                            [1] * qualified[planted] + [0] * (entered[planted] - qualified[planted]),
                            "trial Lead -> MQL share, %s against the planted %s" % (channel, planted))

    def test_planted_problem_2_leaky_trial(self):
        self.assert_leaky_trial(self, self.config["answer_key"]["trial_channel"])

    def test_planted_problems_follow_the_config(self):
        # CONTRACT.md 11: with h1_region and trial_channel moved in a copy of the config, both
        # problems move with them; so the generator reads them from its config.
        self.assertEqual((1, 1), self.moved_found, "h1_region and trial_channel must each be written once as "
                         '`key = "value"` at the start of a line, double quotes (CONTRACT.md 3.1)')
        S.check_ok(self, self.processes["moved"], "generate with the moved config")
        key = self.config["answer_key"]
        delays = h1_slice_delays(self.moved, self.moved_region)
        self.assertGreaterEqual(len(delays), S.min_sample(0.5, 0.10))
        self.assertLessEqual(abs(S.quantile(delays, 0.5) - key["h1_median_business_days"]), key["tolerance_days"])
        old = h1_slice_delays(self.moved, key["h1_region"])
        self.assertGreaterEqual(len(old), S.min_sample(0.5, 0.10),
                                "too few MQLs in the old region's slice to compare its median")
        self.assertLess(S.quantile(old, 0.5), S.quantile(delays, 0.5), "the old region is still the slow one")
        self.assert_leaky_trial(self.moved, self.moved_channel)

    # -- activation and expansion (3.1, 3.3, 3.4) ---------------------------------------------

    def test_activation_decides_onboarded_or_renewal_due(self):
        # 3.1: activation = at least 3 key actions of the account within 30 days of term start;
        # Onboarded at the third (CONTRACT.md 7), else Renewal due without Onboarded. The won
        # accounts come from their opportunities and terms, not from their stage rows, so an
        # account whose rows are missing is caught too.
        key = self.config["answer_key"]
        flagged = counted = 0
        for opportunity in self.opportunities.values():
            if opportunity["opportunity_type"] != "new" or opportunity["outcome"] != "won":
                continue
            account = opportunity["account_id"]
            terms = [s for s in self.subscriptions if s["opportunity_id"] == opportunity["opportunity_id"]]
            self.assertEqual(1, len(terms), opportunity["opportunity_id"])
            start = S.as_datetime(terms[0]["term_start"])
            if start + 30 * DAY > self.as_of:
                continue  # its 30 days have not passed
            actions = [t for t in self.events[(account, "key_action")] if start <= t < start + 30 * DAY]
            activated = len(actions) >= 3
            counted += 1
            flagged += not activated
            rows = self.by_entity.get(("account", account), [])
            if activated:
                self.assertTrue(rows, "%s activated but has no account row" % account)
                self.assertEqual(("closed_won", "onboarded"), (rows[0]["from_stage"], rows[0]["to_stage"]), account)
                self.assertEqual(actions[2], S.ts(rows[0]["at"]), account)
            else:
                due = S.as_datetime(terms[0]["term_end"]) - 90 * DAY
                if due < self.as_of:
                    self.assertTrue(rows, "%s: no renewal_due row" % account)
                if rows:
                    self.assertEqual(("closed_won", "renewal_due"), (rows[0]["from_stage"], rows[0]["to_stage"]), account)
                    self.assertEqual(due, S.ts(rows[0]["at"]), account)
        share = key["not_activated_share"]
        self.assertGreaterEqual(counted, S.min_sample(share, key["tolerance_points"]),
                                "too few won accounts past 30 days (CONTRACT.md 11)")
        self.assertLessEqual(abs(flagged / counted - share), key["tolerance_points"],
                             "won but not activated: %d of %d" % (flagged, counted))

    def paid_seats(self, account, moment):
        """Seats of the account's paid terms running at ``moment`` (base term and add-ons)."""
        day = moment.date()
        return sum(int(s["seats"]) for s in self.subscriptions
                   if s["account_id"] == account and s["plan"] != "free"
                   and S.date(s["term_start"]) <= day < S.date(s["term_end"]))

    def on_free_plan(self, account, moment):
        day = moment.date()
        return any(s["account_id"] == account and s["plan"] == "free" and S.date(s["term_start"]) <= day
                   and (s["term_end"] == "" or day < S.date(s["term_end"])) for s in self.subscriptions)

    def test_path_1_signals_follow_the_usage_rules_of_3_4(self):
        key = self.config["answer_key"]
        signals = [(a, t) for (a, kind), times in self.events.items() if kind == "signal_usage_growth" for t in times]
        self.assertTrue(signals, "no usage-growth signal")
        kinds = collections.Counter()
        bought = counted = 0
        for account, moment in signals:
            users = S.active_users(self.active[account], moment)
            if self.on_free_plan(account, moment):
                # 3.4: a free account "reaches its user cap (3 users) and more of its people try
                # to join": 3 active users and a join request in the last 30 days.
                kinds["free"] += 1
                self.assertEqual(3, users, (account, moment))
                joins = self.events[(account, "join_request")]
                self.assertTrue(any(moment - 30 * DAY < t <= moment for t in joins), (account, moment))
                wanted = ("new",)
            else:
                # 3.4: a paid account's active users "reach at least 5 and grow by 50 % against the
                # count 30 days earlier".
                kinds["paid"] += 1
                self.assertGreater(self.paid_seats(account, moment), 0, (account, moment))
                before = S.active_users(self.active[account], moment - 30 * DAY)
                self.assertGreaterEqual(users, 5, (account, moment))
                self.assertGreaterEqual(users, 1.5 * before, (account, moment))
                wanted = ("expansion",)
            other = [t for t in self.events[(account, "signal_usage_growth")] if t != moment]
            self.assertFalse([t for t in other if abs(t - moment) < 90 * DAY], "two signals of %s within 90 days" % account)
            if moment + 90 * DAY <= self.as_of:
                # 3.4: "A share of signalled accounts buys (25 % within 90 days)".
                counted += 1
                bought += any(o["account_id"] == account and o["opportunity_type"] in wanted and o["outcome"] == "won"
                              and S.ts(o["created_at"]) >= moment and S.ts(o["closed_at"]) <= moment + 90 * DAY
                              for o in self.opportunities.values())
        self.assertTrue(kinds["free"] and kinds["paid"], kinds)
        share = key["path1_buy_share"]
        self.assertGreaterEqual(counted, S.min_sample(share, key["tolerance_points"]), "too few mature signals")
        self.assertLessEqual(abs(bought / counted - share), key["tolerance_points"],
                             "path 1: %d of %d bought" % (bought, counted))

    def test_path_2_signals_follow_the_usage_rule_of_3_4(self):
        # 3.4: at Renewal due, active users above 90 % of the current subscription's seats give a
        # signal, and those accounts are Expanded for a share of 50 %; no other account expands.
        key = self.config["answer_key"]
        expanded = signalled = 0
        for (entity_type, account), rows in self.by_entity.items():
            if entity_type != "account":
                continue
            for i, row in enumerate(rows):
                if row["to_stage"] != "renewal_due":
                    continue
                moment = S.ts(row["at"])
                rule = S.active_users(self.active[account], moment) > 0.9 * self.paid_seats(account, moment)
                self.assertEqual(rule, moment in self.events[(account, "signal_renewal_usage")], (account, moment))
                outcome = rows[i + 1]["to_stage"] if i + 1 < len(rows) else None
                if outcome == "expanded":
                    self.assertTrue(rule, "%s expanded without the signal" % account)
                if rule and outcome is not None:
                    signalled += 1
                    expanded += outcome == "expanded"
        share = key["path2_expanded_share"]
        self.assertGreaterEqual(signalled, S.min_sample(share, key["tolerance_points"]), "too few path-2 signals")
        self.assertLessEqual(abs(expanded / signalled - share), key["tolerance_points"],
                             "path 2: %d of %d expanded" % (expanded, signalled))

    def test_both_expansion_paths_and_their_signals_are_present(self):
        free = {s["account_id"] for s in self.subscriptions if s["plan"] == "free"}
        growth = {a for a, kind in self.events if kind == "signal_usage_growth"}
        # Path 1 on a free account: a signal, then a new MQL entry of a contact of that account,
        # and a won new opportunity.
        mql_entries = [r for r in self.raw["stage_transitions"] if r["from_stage"] == "" and r["to_stage"] == "mql"]
        self.assertTrue(mql_entries, "no (entry) -> MQL row")
        for row in mql_entries:
            account = self.contacts[row["entity_id"]]["account_id"]
            self.assertIn(account, free & growth, row["transition_id"])
            self.assertLessEqual(self.events[(account, "signal_usage_growth")][0], S.ts(row["at"]), row["transition_id"])
        bought = {self.contacts[r["entity_id"]]["account_id"] for r in mql_entries
                  if any(self.opportunities[o]["outcome"] == "won" for o in self.new_opps_of_contact[r["entity_id"]])}
        self.assertTrue(bought, "no free account bought after a usage-growth signal")
        # Path 1 on a paid account: every expansion opportunity follows a signal of its account.
        expansions = [o for o in self.opportunities.values() if o["opportunity_type"] == "expansion"]
        self.assertTrue([o for o in expansions if o["outcome"] == "won"], "no won expansion opportunity")
        for opportunity in expansions:
            signals = self.events[(opportunity["account_id"], "signal_usage_growth")]
            self.assertTrue(signals and signals[0] <= S.ts(opportunity["created_at"]), opportunity["opportunity_id"])
        # Path 2: every Expanded renewal had a renewal-usage signal at its Renewal due.
        expanded = [r for r in self.raw["stage_transitions"] if r["to_stage"] == "expanded"]
        self.assertTrue(expanded, "no Expanded renewal")
        for row in expanded:
            moment = S.ts(row["at"]) - 90 * DAY
            self.assertIn(moment, self.events[(row["entity_id"], "signal_renewal_usage")], row["transition_id"])

    # -- the other rules of 3.1 and 2 ----------------------------------------------------------

    def test_leads_qualify_within_90_days_and_trials_follow_their_rules(self):
        # 3.1 Lead exit: "90 days without qualifying" ends a Lead, so every lead -> mql comes at
        # most 90 days after its Lead entry.
        for (entity_type, contact), rows in self.by_entity.items():
            if entity_type != "contact":
                continue
            for before, after in zip(rows[:-1], rows[1:], strict=True):
                if before["to_stage"] == "lead" and after["to_stage"] == "mql":
                    self.assertLessEqual(S.ts(after["at"]) - S.ts(before["at"]), 90 * DAY, contact)
        for contact, start in self.trials:
            # 3.1 MQL, product path: "trial reached the activation event (3 key actions in 7
            # days)": an smb trial's MQL is at a key action with at least 3 in the 7 days to it.
            actions = self.contact_events[(contact, "key_action")]
            mql = first_after(self.times[contact]["mql"], start)
            if mql is not None:
                self.assertIn(mql, actions, contact)
                self.assertGreaterEqual(len([t for t in actions if mql - 7 * DAY <= t <= mql]), 3, contact)
            # 4.3 and 2: a trial lasts 14 days; it buys within them or falls back to a free plan
            # that starts on the day the trial ends.
            won = [S.ts(self.opportunities[o]["closed_at"]) for o in self.new_opps_of_contact[contact]
                   if self.opportunities[o]["outcome"] == "won" and self.opportunities[o]["motion"] == "self_serve"]
            for moment in won:
                self.assertLessEqual(moment - start, 14 * DAY, contact)
            account = self.contacts[contact]["account_id"]
            ends = (start + 14 * DAY).date().isoformat()
            if not won and start + 14 * DAY < self.as_of:
                self.assertTrue([s for s in self.subscriptions if s["account_id"] == account and s["plan"] == "free"
                                 and s["term_start"] == ends], "%s: no free plan after its trial" % contact)

    def test_terms_last_a_year_and_self_serve_wins_are_paid_invoices(self):
        # 2: billed as annual ARR, so a base term (of a new or renewal opportunity) lasts one year;
        # an add-on ends with the base term it runs in (CONTRACT.md 5).
        invoices = collections.defaultdict(list)
        for invoice in self.raw["invoices"]:
            if invoice["paid_at"]:
                invoices[invoice["subscription_id"]].append(S.ts(invoice["paid_at"]))
        for sub in self.subscriptions:
            if sub["plan"] == "free":
                continue
            start, end = S.date(sub["term_start"]), S.date(sub["term_end"])
            kind = self.opportunities[sub["opportunity_id"]]["opportunity_type"]
            if kind == "expansion":
                bases = [s for s in self.subscriptions if s["account_id"] == sub["account_id"] and s is not sub
                         and s["plan"] != "free" and S.date(s["term_start"]) <= start < S.date(s["term_end"])]
                self.assertIn(sub["term_end"], [s["term_end"] for s in bases], sub["subscription_id"])
            else:
                try:
                    year_later = start.replace(year=start.year + 1)
                except ValueError:  # 29 February
                    year_later = start.replace(year=start.year + 1, day=28)
                self.assertEqual(year_later, end, sub["subscription_id"])
            # 3.1 Closed-won: "first paid invoice (self-serve)".
            opportunity = self.opportunities[sub["opportunity_id"]]
            if opportunity["opportunity_type"] == "new" and opportunity["motion"] == "self_serve":
                self.assertTrue(invoices[sub["subscription_id"]], sub["subscription_id"])
                self.assertEqual(min(invoices[sub["subscription_id"]]), S.ts(opportunity["closed_at"]),
                                 sub["subscription_id"])


if __name__ == "__main__":
    unittest.main()
