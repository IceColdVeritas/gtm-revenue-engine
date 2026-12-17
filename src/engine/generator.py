"""The synthetic data generator (docs/architecture.md, section 4.2).

It simulates Tallywick forward in time, one account at a time: a first contact enters as a Lead,
moves through the funnel, and a won account lives through its terms, renewals and expansions.
Every rate, delay and size comes from config/engine.toml; the stages and allowed transitions come
from config/lifecycle.toml. Same seed and config give byte-identical CSV files.

What it writes and the rules each file follows: tests/acceptance/CONTRACT.md, sections 4, 5, 7 and
11. The two planted problems (section 4.3) and the signals of both expansion paths (section 3.4)
are generated here, at the sizes of the config's [answer_key].
"""

import csv
import datetime
import math
import os
import random
import sys

from . import lifecycle
from .dates import add_business_days, add_years

DAY = datetime.timedelta(days=1)
HOUR = datetime.timedelta(hours=1)

REGIONS = ["na", "emea", "apac"]
SEGMENTS = ["smb", "mid_market", "enterprise"]
INDUSTRIES = ["software", "financial_services", "healthcare", "manufacturing", "retail",
              "professional_services"]
PERSONAS = ["cfo", "controller", "finance_manager", "accountant"]
TRIAL_CHANNELS = ["organic_search", "paid_search", "paid_social", "referral", "events"]
LOST_REASONS = ["price", "competitor", "no_decision", "no_budget", "timing", "missing_feature"]
EMPLOYEES = {"smb": (1, 49), "mid_market": (50, 999), "enterprise": (1000, 20000)}
MOTION = {"smb": "self_serve", "mid_market": "sales_assisted", "enterprise": "sales_led"}

# Invented syllables for names (section 4.2: fully artificial).
SYLLABLES = ["ba", "ce", "da", "fe", "go", "ha", "ki", "lo", "ma", "ne", "or", "pa", "qui", "ra",
             "si", "ta", "ul", "va", "we", "xo", "ya", "ze", "vin", "dor", "mel", "tas", "rin", "lun"]
COMPANY_SUFFIXES = ["Labs", "Systems", "Group", "Works", "Partners", "Studio", "Holdings", "Co"]

COLUMNS = {
    "accounts": ["account_id", "name", "segment", "employees", "industry", "region", "created_at"],
    "contacts": ["contact_id", "account_id", "first_name", "last_name", "persona", "email", "channel",
                 "created_at"],
    "reps": ["rep_id", "role", "team", "region"],
    "stage_transitions": ["transition_id", "entity_type", "entity_id", "from_stage", "to_stage", "at",
                          "owner_rep_id"],
    "product_events": ["event_id", "account_id", "contact_id", "event_type", "at"],
    "opportunities": ["opportunity_id", "account_id", "contact_id", "subscription_id", "opportunity_type",
                      "motion", "arr", "created_at", "closed_at", "outcome", "lost_reason", "owner_rep_id"],
    "subscriptions": ["subscription_id", "account_id", "opportunity_id", "plan", "seats", "arr", "term_start",
                      "term_end", "status"],
    "invoices": ["invoice_id", "subscription_id", "amount", "issued_at", "paid_at"],
    "activities": ["activity_id", "contact_id", "opportunity_id", "activity_type", "rep_id", "at"],
}
PREFIX = {"accounts": "acc", "contacts": "con", "reps": "rep", "stage_transitions": "trn",
          "product_events": "evt", "opportunities": "opp", "subscriptions": "sub", "invoices": "inv",
          "activities": "act"}


class ConfigError(Exception):
    """The config or the lifecycle file cannot drive the generator."""


def weighted(rng, weights):
    """One key of ``weights`` (a dict of key -> weight), drawn by weight, in the dict's order."""
    keys = list(weights)
    return rng.choices(keys, [weights[k] for k in keys])[0]


def between(rng, low, high):
    """A random duration between ``low`` and ``high`` days, in whole seconds."""
    return datetime.timedelta(seconds=rng.randint(int(low * 86400), int(high * 86400)))


def stamp(moment):
    return moment.strftime("%Y-%m-%d %H:%M:%S")


class Generator:
    def __init__(self, config, lifecycle_data, seed):
        problems = lifecycle.validate(lifecycle_data)
        if problems:
            raise ConfigError("lifecycle: " + "; ".join(problems))
        self.edges = lifecycle.allowed_transitions(lifecycle_data)
        self.entity_of = {stage["id"]: stage["entity"] for stage in lifecycle_data["stages"]}
        self.c = config
        self.rng = random.Random(seed)
        try:
            sim = config["simulation"]
            self.start = datetime.datetime.fromisoformat(sim["start_date"])
            self.as_of = datetime.datetime.fromisoformat(sim["as_of"])
            self.key = config["answer_key"]
            self.volumes = config["volumes"]
            self.mix = config["segment_mix"]
        except (KeyError, ValueError) as error:
            raise ConfigError("config: %s" % error)
        if self.as_of <= self.start:
            raise ConfigError("config: as_of must lie after start_date")
        self.rows = {table: [] for table in COLUMNS}
        self.counters = {table: 0 for table in COLUMNS}
        self.transitions = []  # (at, sequence, entity_type, entity_id, from, to, owner)
        self.account_contacts = {}  # account id -> [(contact id, created_at)]
        self.reps = {}  # (role, team, region) -> [rep ids]
        self.opportunity_created = {}  # opportunity id -> created_at
        self.account_terms = {}  # account id -> its paid subscription rows
        self.planted_buy = self.planted_trial_buy_share()

    # -- identifiers and rows ------------------------------------------------------------------

    def new_id(self, table):
        self.counters[table] += 1
        return "%s_%06d" % (PREFIX[table], self.counters[table])

    def add(self, table, values):
        """Append a row; ``values`` maps column -> value (None for an empty field). Returns its id."""
        row_id = self.new_id(table)
        values[COLUMNS[table][0]] = row_id
        self.rows[table].append(values)
        return row_id

    def before_end(self, moment):
        return moment is not None and moment < self.as_of

    def transition(self, entity_id, from_stage, to_stage, at, owner=None):
        """Record a stage change, checked against the lifecycle's allowed transitions."""
        if (from_stage, to_stage) not in self.edges:
            raise AssertionError("transition %r -> %r is not allowed by lifecycle" % (from_stage, to_stage))
        if not self.before_end(at):
            return False
        self.transitions.append((at, len(self.transitions), self.entity_of[to_stage], entity_id,
                                 from_stage, to_stage, owner))
        return True

    def event(self, account, contact, event_type, at):
        if self.before_end(at) and at >= self.start:
            self.add("product_events", {"account_id": account, "contact_id": contact, "event_type": event_type,
                                        "at": at})
            return True
        return False

    def activity(self, kind, rep, at, contact=None, opportunity=None):
        if self.before_end(at):
            self.add("activities", {"contact_id": contact, "opportunity_id": opportunity, "activity_type": kind,
                                    "rep_id": rep, "at": at})

    # -- time and names ------------------------------------------------------------------------

    def moment_on(self, day):
        """A time during the working day (08:00 to 18:00) of ``day``."""
        return datetime.datetime.combine(day, datetime.time(8)) + datetime.timedelta(
            seconds=self.rng.randint(0, 10 * 3600))

    def name(self):
        return "".join(self.rng.choice(SYLLABLES) for _ in range(2)).capitalize()

    def rep(self, role, segment, region):
        return self.rng.choice(self.reps[(role, segment, region)])

    # -- reps, accounts and contacts -----------------------------------------------------------

    def make_reps(self):
        for role in ("sdr", "ae", "csm"):
            for team in SEGMENTS:
                for region in REGIONS:
                    ids = [self.add("reps", {"role": role, "team": team, "region": region}) for _ in range(2)]
                    self.reps[(role, team, region)] = ids

    def contact(self, account, channel, created_at, persona=None):
        first, last = self.name(), self.name()
        contact_id = self.add("contacts", {"account_id": account, "first_name": first, "last_name": last,
                                           "persona": persona or self.rng.choice(PERSONAS), "email": None,
                                           "channel": channel, "created_at": created_at})
        row = self.rows["contacts"][-1]
        row["email"] = "%s.%s.%s@example.com" % (first.lower(), last.lower(), contact_id[4:])
        self.account_contacts[account].append((contact_id, created_at))
        return contact_id

    def users_by(self, account, moment):
        """The account's contacts created at or before ``moment``."""
        return [c for c, created in self.account_contacts[account] if created <= moment]

    def ensure_users(self, account, count, moment):
        """Add product users (channel `product`, no stage) until ``count`` contacts exist at ``moment``."""
        while len(self.users_by(account, moment)) < count:
            created = moment - between(self.rng, 1, 5)
            created = max(self.start, min(created, self.as_of - HOUR))
            self.contact(account, "product", created)

    # -- the simulation ------------------------------------------------------------------------

    def run(self):
        self.make_reps()
        days = (self.as_of - self.start).days
        for _ in range(self.volumes["accounts"]):
            segment = weighted(self.rng, self.mix)
            region = self.rng.choice(REGIONS)
            entered = self.moment_on(self.start.date() + datetime.timedelta(days=self.rng.randrange(days)))
            if not self.before_end(entered):
                entered = self.as_of - HOUR
            low, high = EMPLOYEES[segment]
            account = self.add("accounts", {
                "name": "%s %s" % (self.name(), self.rng.choice(COMPANY_SUFFIXES)), "segment": segment,
                "employees": self.rng.randint(low, high), "industry": self.rng.choice(INDUSTRIES),
                "region": region, "created_at": entered})
            self.account_contacts[account] = []
            if segment == "smb":
                self.trial(account, region, entered)
            else:
                self.sales_lead(account, segment, region, entered)
        self.pad_contacts()
        most = self.volumes["contacts"] * (1 + self.key["tolerance_relative"])
        if len(self.rows["contacts"]) > most:
            # Any positive volume is accepted (CONTRACT.md 3.1), so this warns instead of failing.
            print("generate: warning: the funnel made %d contacts, more than [volumes] contacts = %d "
                  "plus %d %%; raise it (about 4 contacts per account)"
                  % (len(self.rows["contacts"]), self.volumes["contacts"], round(100 * self.key["tolerance_relative"])),
                  file=sys.stderr)

    def pad_contacts(self):
        """Users added to accounts without any stage, up to [volumes] contacts (CONTRACT.md 5)."""
        accounts = self.rows["accounts"]
        while len(self.rows["contacts"]) < self.volumes["contacts"]:
            account = self.rng.choice(accounts)
            created = account["created_at"] + between(self.rng, 0, 30)
            if not self.before_end(created):
                created = account["created_at"]
            self.contact(account["account_id"], "product", created)

    # -- self-serve trials (SMB) ---------------------------------------------------------------

    def planted_trial_buy_share(self):
        """The planted channel's purchase share of its MQLs, so that its trial -> paid rate is
        trial_rate_ratio times the other channels' (section 4.3)."""
        trials = self.c["trials"]
        other_rate = trials["mql_share"] * trials["buy_share_of_mql"]
        return self.key["trial_rate_ratio"] * other_rate / trials["mql_share_planted"]

    def trial_channel_weights(self):
        weights = dict(self.c["channels"]["smb"])
        weights[self.key["trial_channel"]] = self.c["channels"]["trial_channel_weight"]
        return weights

    def trial(self, account, region, signed_up):
        rng, trials = self.rng, self.c["trials"]
        channel = weighted(rng, self.trial_channel_weights())
        planted = channel == self.key["trial_channel"]
        person = self.contact(account, channel, signed_up)
        self.transition(person, "", "lead", signed_up)
        self.event(account, person, "sign_up", signed_up)
        trial_end = signed_up + trials["days"] * DAY
        mql_share = trials["mql_share_planted"] if planted else trials["mql_share"]
        bought = False
        if rng.random() < mql_share:
            # The activation event: 3 key actions within 7 days; the MQL is the third (section 3.1).
            first = signed_up + between(rng, 0.05, 3)
            second = first + between(rng, 0.2, 3)
            third = second + between(rng, 0.2, 3)
            for moment in (first, second, third):
                self.event(account, person, "key_action", moment)
            if self.transition(person, "lead", "mql", third):
                buy_share = self.planted_buy if planted else trials["buy_share_of_mql"]
                if rng.random() < buy_share:
                    latest = (signed_up.date() - third.date()).days + trials["days"] - 1
                    day = third.date() + datetime.timedelta(days=rng.randint(1, max(1, latest)))
                    purchase = self.moment_on(day)
                    if purchase > signed_up + (trials["days"] - 0.5) * DAY:
                        purchase = signed_up + (trials["days"] - 0.5) * DAY
                    if purchase.date() > third.date() and self.before_end(purchase):
                        self.self_serve_purchase(account, region, person, purchase)
                        bought = True
        else:
            for _ in range(rng.randint(0, 2)):
                self.event(account, person, "key_action", signed_up + between(rng, 0.05, trials["days"] - 0.5))
        if not bought and self.before_end(trial_end):
            self.free_plan(account, region, person, signed_up, trial_end)

    def self_serve_purchase(self, account, region, person, purchase):
        """A trial buys by card: the first paid invoice closes the opportunity (section 3.1)."""
        seats, arr, plan = self.price("smb")
        opportunity = self.add("opportunities", {
            "account_id": account, "contact_id": person, "subscription_id": None, "opportunity_type": "new",
            "motion": "self_serve", "arr": arr, "created_at": purchase, "closed_at": purchase, "outcome": "won",
            "lost_reason": None, "owner_rep_id": None})
        self.transition(opportunity, "mql", "closed_won", purchase)
        self.customer(account, "smb", region, opportunity, purchase, plan, seats, arr, "self_serve",
                      paid_at_close=True)

    def free_plan(self, account, region, person, signed_up, trial_end):
        """A trial that does not buy falls back to a free plan (section 2); some reach the 3-user
        cap with more people trying to join, the path-1 signal of section 3.4."""
        rng, signals = self.rng, self.c["signals"]
        start_day = trial_end.date()
        free_start = datetime.datetime.combine(start_day, datetime.time())
        signal_at = None
        if rng.random() < signals["free_signal_share"]:
            candidate = free_start + between(rng, *signals["free_signal_days"])
            if self.before_end(candidate):
                signal_at = candidate
        invites = self.c["trials"]["invites_max"] if signal_at else rng.randint(0, self.c["trials"]["invites_max"])
        for _ in range(invites):
            joined = signed_up + between(rng, 1, self.c["trials"]["days"] - 1)
            user = self.contact(account, "product", joined)
            self.event(account, person, "invite", joined)
            self.event(account, user, "login", joined + between(rng, 0.01, 0.5))
        subscription = self.add("subscriptions", {
            "account_id": account, "opportunity_id": None, "plan": "free", "seats": 3, "arr": 0,
            "term_start": start_day, "term_end": None, "status": "active"})
        if signal_at is None:
            return
        # 3 active users in the last 30 days, and a join request: the free account's signal.
        for user in self.users_by(account, signal_at - 30 * DAY)[:3]:
            self.event(account, user, "active_user", signal_at - between(rng, 0, 29))
        self.event(account, None, "join_request", signal_at - between(rng, 0, 29))
        self.event(account, None, "signal_usage_growth", signal_at)
        self.path1_free(account, region, subscription, signal_at)

    def path1_free(self, account, region, subscription, signal_at):
        """After a free account's signal, an SDR works a new MQL (product path, every segment); a
        share buys within 90 days, a company-wide plan (section 3.4 path 1)."""
        rng = self.rng
        buys = rng.random() < self.key["path1_buy_share"]
        if not buys and rng.random() >= self.c["signals"]["free_mql_share_no_buy"]:
            return
        mql_at = signal_at + between(rng, 0.02, 2)
        if not self.before_end(mql_at):
            return
        person = self.contact(account, "product", mql_at)
        self.transition(person, "", "mql", mql_at)
        delay = weighted(rng, {0: 0.6, 1: 0.4})
        touch = self.sdr_touch(person, "smb", region, mql_at, delay)
        if touch is None:
            return
        if buys:
            sql_at = touch + between(rng, 0.2, 7)
            opportunity = self.sql_to_opportunity(account, "smb", region, person, sql_at, motion="sales_assisted")
            if opportunity is None:
                return
            created = self.opportunity_created[opportunity]
            close = created + between(rng, 10, 40)
            self.close_opportunity(opportunity, close, won=True)
            if self.before_end(close):
                seats, arr, plan = self.price("smb")
                self.set_opportunity_arr(opportunity, arr)
                sub = self.subscription_row(subscription)
                sub["term_end"] = close.date()
                sub["status"] = "upgraded"
                self.customer(account, "smb", region, opportunity, close, plan, seats, arr, "sales_assisted",
                              last_signal=signal_at)
        elif rng.random() < 0.35:
            sql_at = touch + between(rng, 0.2, 10)
            opportunity = self.sql_to_opportunity(account, "smb", region, person, sql_at, motion="sales_assisted")
            if opportunity:
                created = self.opportunity_created[opportunity]
                self.close_opportunity(opportunity, created + between(rng, 10, 60), won=False)

    def subscription_row(self, subscription_id):
        index = int(subscription_id[4:]) - 1
        return self.rows["subscriptions"][index]

    # -- the sales path (Mid-market and Enterprise) --------------------------------------------

    def sales_lead(self, account, segment, region, entered):
        rng, sales = self.rng, self.c["sales"]
        channel = weighted(rng, self.c["channels"][segment])
        person = self.contact(account, channel, entered)
        self.transition(person, "", "lead", entered)
        if rng.random() >= sales["lead_to_mql"][segment]:
            return
        mql_at = entered + between(rng, *sales["mql_days"])
        if not self.transition(person, "lead", "mql", mql_at):
            return
        planted = segment == self.key["h1_segment"] and region == self.key["h1_region"]
        if planted:
            offsets = sales["h1_delay_planted_offsets"]
            delay = self.key["h1_median_business_days"] + int(weighted(rng, offsets))
        else:
            delay = int(weighted(rng, sales["h1_delay_normal"]))
        touch = self.sdr_touch(person, segment, region, mql_at, max(0, delay))
        if touch is None:
            return
        actual = self.business_days(mql_at, touch)
        share = sales["sql_share_by_delay"].get(str(actual), sales["sql_share_slow"])
        if rng.random() >= share:
            return
        sql_at = touch + between(rng, 0.1, 10)
        if rng.random() >= sales["sql_to_opportunity"]:
            self.transition(person, "mql", "sql", sql_at, self.rep("sdr", segment, region))
            return
        opportunity = self.sql_to_opportunity(account, segment, region, person, sql_at, motion=MOTION[segment])
        if opportunity is None:
            return
        created = self.opportunity_created[opportunity]
        close = created + between(rng, *sales["close_days"])
        won = rng.random() < sales["win_share"][segment]
        self.close_opportunity(opportunity, close, won)
        if won and self.before_end(close):
            seats, arr, plan = self.price(segment)
            self.set_opportunity_arr(opportunity, arr)
            self.customer(account, segment, region, opportunity, close, plan, seats, arr, MOTION[segment])

    @staticmethod
    def business_days(a, b):
        """Monday-Friday dates after a's date up to and including b's date (CONTRACT.md 10)."""
        count, day = 0, a.date()
        while day < b.date():
            day += DAY
            count += day.weekday() < 5
        return count

    def sdr_touch(self, person, segment, region, mql_at, delay):
        """The first SDR touch, ``delay`` business days after the MQL (H1), and a follow-up."""
        rng = self.rng
        if delay == 0:
            midnight = datetime.datetime.combine(mql_at.date() + DAY, datetime.time())
            room = max(1, min(3 * 3600, int((midnight - mql_at).total_seconds()) - 1))
            touch = mql_at + datetime.timedelta(seconds=rng.randint(1, room))
        else:
            touch = self.moment_on(add_business_days(mql_at.date(), delay))
            if touch < mql_at:
                touch = mql_at + datetime.timedelta(minutes=5)
        if not self.before_end(touch):
            return None
        rep = self.rep("sdr", segment, region)
        self.activity(rng.choice(["call", "email"]), rep, touch, contact=person)
        self.activity("email", rep, touch + between(rng, 1, 5), contact=person)
        return touch

    def sql_to_opportunity(self, account, segment, region, person, sql_at, motion):
        """SQL, then an opportunity created a few business days later (H2)."""
        rng = self.rng
        if not self.transition(person, "mql", "sql", sql_at, self.rep("sdr", segment, region)):
            return None
        delay = int(weighted(rng, self.c["sales"]["h2_delay"]))
        created = self.moment_on(add_business_days(sql_at.date(), delay))
        if created < sql_at:
            created = sql_at + datetime.timedelta(minutes=30)
        if not self.before_end(created):
            return None
        owner = self.rep("ae", segment, region)
        seats, arr, _ = self.price(segment)
        opportunity = self.add("opportunities", {
            "account_id": account, "contact_id": person, "subscription_id": None, "opportunity_type": "new",
            "motion": motion, "arr": arr, "created_at": created, "closed_at": None, "outcome": "open",
            "lost_reason": None, "owner_rep_id": owner})
        self.opportunity_created[opportunity] = created
        self.transition(opportunity, "sql", "opportunity", created, owner)
        self.activity("meeting", owner, created + between(rng, 1, 10), opportunity=opportunity)
        return opportunity

    def opportunity_row(self, opportunity_id):
        return self.rows["opportunities"][int(opportunity_id[4:]) - 1]

    def set_opportunity_arr(self, opportunity_id, arr):
        self.opportunity_row(opportunity_id)["arr"] = arr

    def close_opportunity(self, opportunity_id, close, won):
        """Closed-won or closed-lost at ``close``; still open when that lies on or after as_of."""
        if not self.before_end(close):
            return
        row = self.opportunity_row(opportunity_id)
        row["closed_at"] = close
        row["outcome"] = "won" if won else "lost"
        if not won:
            row["lost_reason"] = self.rng.choice(LOST_REASONS)
        self.transition(opportunity_id, "opportunity", "closed_won" if won else "closed_lost", close,
                        row["owner_rep_id"])

    def price(self, segment):
        plan = self.c["plans"][segment]
        seats = self.rng.randint(*plan["seats"])
        return seats, seats * plan["price_per_seat"], plan["plan"]

    # -- customers: terms, activation, signals and renewals ------------------------------------

    def customer(self, account, segment, region, opportunity, close, plan, seats, arr, motion,
                 paid_at_close=False, last_signal=None):
        rng, cust = self.rng, self.c["customers"]
        csm = None if motion == "self_serve" else self.rep("csm", segment, region)
        start_day = close.date()
        term_end = add_years(start_day)
        term = self.add("subscriptions", {
            "account_id": account, "opportunity_id": opportunity, "plan": plan, "seats": seats, "arr": arr,
            "term_start": start_day, "term_end": term_end, "status": "active"})
        if paid_at_close:
            self.invoice(term, arr, close, close)
        else:
            issued = close + between(rng, 0.05, 1)
            self.invoice(term, arr, issued, issued + between(rng, 1, 30))
        term_start = datetime.datetime.combine(start_day, datetime.time())
        self.ensure_users(account, seats, term_start + 5 * DAY)
        if csm:
            # H3: the CSM's kickoff meeting on the won opportunity.
            delay = int(weighted(rng, cust["h3_delay"]))
            kickoff = self.moment_on(add_business_days(start_day, delay))
            self.activity("meeting", csm, max(kickoff, close + HOUR), opportunity=opportunity)
        # Activation: 3 key actions within 30 days of term start, or flagged (section 3.1).
        users = self.users_by(account, term_start + 5 * DAY)
        if rng.random() < self.key["not_activated_share"]:
            count, stage = rng.randint(0, 2), None
        else:
            count, stage = rng.randint(3, 6), "onboarded"
        times = sorted(term_start + between(rng, 0.3, 29.5) for _ in range(count))
        for moment in times:
            self.event(account, rng.choice(users), "key_action", moment)
        current = "closed_won"
        if stage and self.transition(account, "closed_won", "onboarded", times[2], csm):
            current = "onboarded"
        self.terms(account, segment, region, motion, csm, term, current, last_signal)

    def invoice(self, subscription, amount, issued, paid):
        if self.before_end(issued):
            self.add("invoices", {"subscription_id": subscription, "amount": amount, "issued_at": issued,
                                  "paid_at": paid if self.before_end(paid) else None})

    def running_terms(self, account, day):
        return [s for s in self.account_terms[account]
                if s["term_start"] <= day < s["term_end"]]

    def terms(self, account, segment, region, motion, csm, term, current, last_signal):
        """Each term of a paid account: a usage-growth signal mid-term for some (path 1), then
        Renewal due 90 days before its end, the renewal-usage signal (path 2) and the renewal."""
        rng, cust, signals = self.rng, self.c["customers"], self.c["signals"]
        while True:
            base = self.subscription_row(term)
            self.account_terms.setdefault(account, []).append(base)
            start_day, end_day = base["term_start"], base["term_end"]
            term_start = datetime.datetime.combine(start_day, datetime.time())
            term_end = datetime.datetime.combine(end_day, datetime.time())
            if rng.random() < signals["paid_signal_share"]:
                last_signal = self.path1_paid(account, segment, region, motion, base, term_start,
                                              last_signal) or last_signal
            due = term_end - cust["renewal_due_days"] * DAY
            if not self.transition(account, current, "renewal_due", due, csm):
                return
            running = self.running_terms(account, due.date())
            seats = sum(s["seats"] for s in running)
            old_arr = sum(s["arr"] for s in running if s["term_end"] == end_day)
            signalled = rng.random() < signals["renewal_signal_share"]
            limit = math.floor(0.9 * seats)
            if signalled:
                active = rng.randint(limit + 1, max(limit + 1, seats))
            else:
                active = rng.randint(max(0, limit - max(2, seats // 3)), limit)
            self.ensure_users(account, active, due - 31 * DAY)
            for user in self.users_by(account, due - 31 * DAY)[:active]:
                self.event(account, user, "active_user", due - between(rng, 0, 29))
            if signalled:
                self.event(account, None, "signal_renewal_usage", due)
            # R1: the renewal opportunity, opened on the day of Renewal due or later, never earlier.
            opened_day = due.date()
            if rng.random() >= cust["renewal_on_time_share"]:
                opened_day += rng.randint(*cust["renewal_late_days"]) * DAY
            opened = self.moment_on(opened_day)
            if not self.before_end(opened):
                return
            if signalled:
                draw = rng.random()
                if draw < self.key["path2_expanded_share"]:
                    outcome = "expanded"
                elif draw < 1 - cust["churn_share_signalled"]:
                    outcome = "renewed"
                else:
                    outcome = "churned"
            else:
                outcome = "churned" if rng.random() < cust["churn_share"] else "renewed"
            if outcome == "expanded":
                new_arr = max(old_arr + 1, round(old_arr * rng.uniform(*cust["expansion_factor"])))
                new_seats = max(seats + 1, round(seats * rng.uniform(*cust["expansion_factor"])))
            elif outcome == "renewed" and rng.random() < cust["contraction_share"]:
                new_arr = round(old_arr * rng.uniform(*cust["contraction_factor"]))
                new_seats = max(1, round(seats * rng.uniform(*cust["contraction_factor"])))
            else:
                new_arr, new_seats = old_arr, seats
            close = term_end - between(rng, *cust["renewal_close_days_before_end"])
            if close < opened:
                close = opened + HOUR
            renewal = self.add("opportunities", {
                "account_id": account, "contact_id": None, "subscription_id": term, "opportunity_type": "renewal",
                "motion": motion, "arr": new_arr, "created_at": opened, "closed_at": None, "outcome": "open",
                "lost_reason": None, "owner_rep_id": csm})
            if not self.before_end(close):
                return
            row = self.opportunity_row(renewal)
            row["closed_at"] = close
            ending = [s for s in running if s["term_end"] == end_day]
            if outcome == "churned":
                row["outcome"], row["lost_reason"] = "lost", rng.choice(LOST_REASONS)
                for s in ending:
                    s["status"] = "churned"
                self.transition(account, "renewal_due", "churned", term_end, csm)
                return
            row["outcome"] = "won"
            for s in ending:
                s["status"] = outcome
            next_term = self.add("subscriptions", {
                "account_id": account, "opportunity_id": renewal, "plan": base["plan"], "seats": new_seats,
                "arr": new_arr, "term_start": end_day, "term_end": add_years(end_day), "status": "active"})
            issued = term_end + between(rng, 0.3, 0.7)
            self.invoice(next_term, new_arr, issued, issued + between(rng, 1, 30))
            if not self.transition(account, "renewal_due", outcome, term_end, csm):
                self.account_terms[account].append(self.subscription_row(next_term))
                return
            self.ensure_users(account, new_seats, term_end)
            self.transition(account, outcome, "onboarded", term_end, csm)
            term, current = next_term, "onboarded"

    def path1_paid(self, account, segment, region, motion, base, term_start, last_signal):
        """A paid account's active users reach at least 5 and grow by 50 % in 30 days: the
        usage-growth signal; a share buys an add-on within 90 days (section 3.4 path 1)."""
        rng, signals = self.rng, self.c["signals"]
        signal_at = term_start + between(rng, *signals["paid_signal_days"])
        if last_signal is not None and signal_at < last_signal + 91 * DAY:
            signal_at = last_signal + 91 * DAY
        end = datetime.datetime.combine(base["term_end"], datetime.time())
        if not self.before_end(signal_at) or signal_at > end - 185 * DAY:
            return None
        active = max(5, rng.randint(5, max(5, base["seats"])))
        self.ensure_users(account, active, signal_at - 31 * DAY)
        for user in self.users_by(account, signal_at - 31 * DAY)[:active]:
            self.event(account, user, "active_user", signal_at - between(rng, 0, 29))
        self.event(account, None, "signal_usage_growth", signal_at)
        draw = rng.random()
        if draw >= self.key["path1_buy_share"] + signals["expansion_lost_share"]:
            return signal_at
        won = draw < self.key["path1_buy_share"]
        owner = self.rep("ae", segment, region)
        created = signal_at + between(rng, 1, 20)
        close = created + between(rng, 10, 60)
        factor = rng.uniform(*signals["expansion_factor"])
        arr, seats = max(1, round(base["arr"] * factor)), max(1, round(base["seats"] * factor))
        if not self.before_end(created):
            return signal_at
        opportunity = self.add("opportunities", {
            "account_id": account, "contact_id": None, "subscription_id": None, "opportunity_type": "expansion",
            "motion": "sales_assisted" if motion == "self_serve" else motion, "arr": arr, "created_at": created,
            "closed_at": None, "outcome": "open", "lost_reason": None, "owner_rep_id": owner})
        self.transition(opportunity, "", "opportunity", created, owner)
        self.close_opportunity(opportunity, close, won)
        if won and self.before_end(close):
            addon = self.add("subscriptions", {
                "account_id": account, "opportunity_id": opportunity, "plan": base["plan"], "seats": seats,
                "arr": arr, "term_start": close.date(), "term_end": base["term_end"], "status": "active"})
            self.account_terms[account].append(self.subscription_row(addon))
            issued = close + between(rng, 0.05, 1)
            self.invoice(addon, arr, issued, issued + between(rng, 1, 30))
        return signal_at

    # -- output --------------------------------------------------------------------------------

    def finish(self):
        """Stage rows sorted by time (then by the order they happened in), with their ids."""
        self.transitions.sort(key=lambda t: (t[0], t[1]))
        for at, _, entity_type, entity_id, from_stage, to_stage, owner in self.transitions:
            self.add("stage_transitions", {"entity_type": entity_type, "entity_id": entity_id,
                                           "from_stage": from_stage or None, "to_stage": to_stage, "at": at,
                                           "owner_rep_id": owner})

    def write(self, folder):
        os.makedirs(folder, exist_ok=True)
        for table, columns in COLUMNS.items():
            with open(os.path.join(folder, table + ".csv"), "w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle, lineterminator="\n")
                writer.writerow(columns)
                for row in self.rows[table]:
                    writer.writerow([text(row[column]) for column in columns])


def text(value):
    if value is None:
        return ""
    if isinstance(value, datetime.datetime):
        return stamp(value)
    if isinstance(value, datetime.date):
        return value.isoformat()
    return str(value)


def generate(config, lifecycle_data, seed, out):
    """Generate the raw CSV files into ``out``/data/raw/ and return their row counts."""
    generator = Generator(config, lifecycle_data, seed)
    generator.run()
    generator.finish()
    folder = os.path.join(out, "data", "raw")
    generator.write(folder)
    return {table: len(rows) for table, rows in generator.rows.items()}
