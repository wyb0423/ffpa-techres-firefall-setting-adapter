"""Exercise the two-step charter response, including late and duplicate replies."""
from copy import deepcopy
from math import isclose

from check_compact_v2_charters_notify import AXES, Session, V
from compact_script import ROOT, child, definitions, parse, walk
from compact_v2_loc_manifest import LANGUAGES, compact_locale

EVENTS = {int(e.key.split(".")[1]): e for e in parse((ROOT / "events/ffpa_survivor_compact.txt").read_text())
          if e.key.startswith("ffpa_sc.")}
NUMBERS = dict(zip(AXES, (104, 105, 107, 118)))
PENDING = ("ffpa_sc_receipt_pending", "ffpa_sc_policy_pending", "ffpa_sc_policy_axis")
BASE = V + "domestic_"
OPTIONS = {
    event: {child(o, "name").value.split(".")[-1]: o for o in EVENTS[event].value if o.key == "option"}
    for event in (103, *NUMBERS.values())
}
EXPECTED = {
    "market_a": {"state_trade_capacity_mult": .08, "state_export_advantage_mult": .05,
                 "interest_group_ig_trade_unions_approval_add": -1},
    "market_b": {"state_construction_mult": .05, "country_bureaucracy_mult": -.04,
                 "interest_group_ig_industrialists_approval_add": -1},
    "welfare_a": {"state_mortality_mult": -.03, "interest_group_ig_trade_unions_approval_add": 1},
    "welfare_b": {"building_group_bg_manufacturing_throughput_add": .04,
                  "interest_group_ig_trade_unions_approval_add": -1},
    "migration_a": {"state_turmoil_effects_mult": -.08, "state_migration_pull_mult": -.10},
    "migration_b": {"state_migration_pull_mult": .10, "state_pop_qualifications_mult": .05,
                    "country_bureaucracy_mult": -.04},
    "security_a": {"country_infamy_decay_mult": .10, "country_prestige_mult": .03, "country_influence_mult": -.05},
    "security_b": {"country_diplomatic_play_maneuvers_add": 5, "country_prestige_from_army_power_projection_mult": .05,
                   "country_military_goods_cost_mult": .05},
}


class Domestic(Session):
    def __init__(self):
        super().__init__()
        self.shocks = []
        self.facts["home"].update(gdp=1_000_000, bureaucracy=150, scaled_debt=.1, in_default=False, marginal=False)
        self.states = ["county"]
        self.buildings["county"].add("bg_manufacturing")
        self.stub("refresh_country", "membership_changed", "check_early_exit", "cancel_target_motion",
                  "close_bid", "close_chair", "close_emergency", "vacate", "close_crisis", "reset_session",
                  "rebuild_ranks", "seat_council")

    def condition(self, n, c):
        if n.key == "ig:ig_industrialists":
            assert [x.key for x in n.value] == ["is_marginal"]
            return self.facts[c]["marginal"] == (n.value[0].value == "yes")
        if n.key == "any_scope_building":
            assert [x.key for x in n.value] == ["is_building_group"]
            return n.value[0].value in self.buildings[c]
        return super().condition(n, c)

    def execute(self, nodes, c):
        for n in self.active(nodes, c):
            if n.key in ("add_radicals", "add_loyalists"):
                self.shocks.append((n.key, c, child(n, "value").value))
            else:
                super().execute([n], c)

    def settle(self, axis, target, result=1):
        motion = 2 * AXES.index(axis) + (1 if target < 0 else 2)
        self.g.update(ffpa_sc_regular_round=5, ffpa_sc_regular_axis=AXES.index(axis)+1,
                      ffpa_sc_regular_motion=motion, ffpa_sc_regular_target=target,
                      ffpa_sc_last_regular_motion=motion, ffpa_sc_last_regular_target=target,
                      ffpa_sc_last_regular_result=result)
        if result == 1:
            self.g["ffpa_sc_charter_" + axis] = target
        self.do("regular_receipt", AXIS=axis)
        self.g.update(ffpa_sc_regular_motion=0, ffpa_sc_regular_axis=0)
        self.g.pop("ffpa_sc_regular_target")

    def available(self, event, key):
        return all(self.test(n.value, "home") for n in OPTIONS[event][key].value if n.key == "trigger")

    def weight(self, event, key):
        if not self.available(event, key):
            return 0
        chance = child(OPTIONS[event][key], "ai_chance")
        return int(child(chance, "base").value) + sum(int(child(n, "add").value) for n in chance.value
                                                    if n.key == "modifier" and self.test(child(n, "trigger").value, "home"))

    def choose(self, event, key):
        self.execute([n for n in OPTIONS[event][key].value
                      if n.key not in ("trigger", "name", "ai_chance", "default_option", "custom_tooltip")], "home")

    def snapshot(self):
        return deepcopy((self.g, self.vars["home"], self.facts["home"], self.mods["home"], self.shocks, self.events))


def opened(axis, target, ai=False):
    w = Domestic()
    w.facts["home"].update(is_ai=ai, laws={"law_type:law_" + k for k in (
        "slavery_banned", "worker_protections", "professional_army", "no_migration_controls",
        "free_trade" if target < 0 else "interventionism", "protectionism" if target > 0 else "multicultural")})
    w.settle(axis, target)
    assert w.events == [("ffpa_sc.103", "home")], (axis, target, w.events)
    assert w.test(child(EVENTS[103], "trigger").value, "home")
    return w


def offered(axis, target, ai=False):
    w = opened(axis, target, ai)
    w.choose(103, "c")
    assert w.events == [("ffpa_sc.103", "home"), (f"ffpa_sc.{NUMBERS[axis]}", "home")]
    assert w.test(child(EVENTS[NUMBERS[axis]], "trigger").value, "home")
    snap = w.snapshot()
    w.choose(103, "c")
    w.choose(103, "b")
    assert w.snapshot() == snap
    return w


def policies():
    for axis, event in NUMBERS.items():
        assert set(OPTIONS[event]) == set("abc")
        assert child(OPTIONS[event]["c"], "default_option").value == "yes"
        for lang in LANGUAGES:
            rows = compact_locale(lang)
            assert f"#tooltip:[GetPlayer.GetTooltipTag],ffpa_sc_v2_rules_{axis} " in rows[f"ffpa_sc.{event}.d"]
            for k in "ab":
                label = child(child(child(OPTIONS[event][k], "trigger"), "custom_tooltip"), "text").value
                assert "$" + label + "$" in rows[V + "rules_" + axis]
        for target in (-1, 1):
            w = offered(axis, target, ai=True)
            preferred = "a" if (target < 0) != (axis == "migration") else "b"
            assert w.weight(event, preferred) > w.weight(event, "b" if preferred == "a" else "a") > 0
            for k in "abc":
                trial = deepcopy(w)
                key = BASE + axis + "_" + k + "_modifier"
                pair = [BASE + axis + "_" + suffix + "_modifier" for suffix in "ab"]
                trial.mods["home"].update({m: 6 for m in pair})
                trial.mods["home"]["independent_effect"] = 8
                assert trial.available(event, k)
                trial.choose(event, k)
                assert not set(PENDING).intersection(trial.vars["home"])
                assert trial.g == w.g and trial.facts["home"] == w.facts["home"]
                assert trial.mods["home"]["independent_effect"] == 8
                if k == "c":
                    assert all(trial.mods["home"][m] == 6 for m in pair)
                else:
                    assert {m: t for m, t in trial.mods["home"].items() if m in pair} == {key: 36}
                    fields = {n.key: float(n.value) for n in definitions("static_modifiers")[key].value if n.key != "icon"}
                    assert fields == EXPECTED[axis + "_" + k]
                assert trial.vars["home"].get("cash", 0) == ({"a": -1000, "b": -500}.get(k, 0) if axis == "welfare" else 0)
                assert trial.shocks[len(w.shocks):] == ([] if k == "c" or axis == "security" else
                      [("add_loyalists", "home", "0.02"), ("add_radicals", "home", "0.01")])
                snap = trial.snapshot()
                for repeated in "abc":
                    trial.choose(event, repeated)
                    assert snap == trial.snapshot()
            # Each active policy can become unavailable while the window is open.
            w.facts["home"].update(marginal=True, bureaucracy=-1, in_default=True, infamy=20)
            assert [w.weight(event, k) for k in "abc"] == [0, 0, 20]
            for k in "abc":
                trial = deepcopy(w)
                trial.choose(event, k)
                assert trial.mods == w.mods and trial.shocks == w.shocks
                assert not trial.vars["home"].get("cash") and not set(PENDING).intersection(trial.vars["home"])


def combined_effects():
    # Verify the additive values when an aligned full-strength charter and
    # the corresponding temporary domestic policy are active simultaneously.
    mods = definitions("static_modifiers")
    for axis, side, choice, field, total in (
        ("market", "left", "a", "state_trade_capacity_mult", .33),
        ("market", "right", "b", "state_construction_mult", .20),
        ("welfare", "left", "a", "state_mortality_mult", -.11),
        ("security", "left", "a", "country_infamy_decay_mult", .35),
        ("security", "right", "b", "country_diplomatic_play_maneuvers_add", 20),
        ("security", "right", "b", "country_prestige_from_army_power_projection_mult", .20),
    ):
        charter = mods[f"{V}charter_{axis}_{side}_aligned_full_modifier"]
        policy = mods[f"{BASE}{axis}_{choice}_modifier"]
        assert isclose(sum(float(child(m, field).value) for m in (charter, policy)), total)
    # A rejected motion and a return to neutrality are receipts. A cancelled
    # motion gets its own notification from the cancellation path.
    w = Domestic()
    w.g.update(ffpa_sc_regular_motion=1, ffpa_sc_regular_origin=0,
               ffpa_sc_regular_target=-1, ffpa_sc_ballot_open=1)
    w.vars["home"]["ffpa_sc_regular_eligible"] = 1
    w.stub("refresh_ballot")
    w.do("cancel_regular")
    assert ("home", "motion_cancelled") in [(c, k) for c, k, _ in w.notices]
    assert not w.events and not set(PENDING).intersection(w.vars["home"])


def stale():
    for changed in ("epoch", "round", "axis", "target", "motion", "result", "receipt", "member", "charter", "founded"):
        for event in (103, 104):
            w = opened("market", -1) if event == 103 else offered("market", -1)
            if changed == "receipt":
                w.vars["home"].pop(PENDING[int(event == 104)])
            elif changed == "member":
                w.vars["home"].pop("ffpa_sc_membership")
            elif changed == "charter":
                w.g["ffpa_sc_charter_market"] = 0
            elif changed == "founded":
                del w.g["ffpa_sc_founded"]
            else:
                key = "ffpa_sc_event_" + ("policy_" if changed in ("axis", "target") else "") + changed
                w.scopes[key] *= -1
            assert not w.test(child(EVENTS[event], "trigger").value, "home")
            snap = w.snapshot()
            for k in "abc":
                w.choose(event, k)
                assert snap == w.snapshot(), (changed, event)
    for target, result in ((0, 1), (-1, -1), (-1, 1)):
        w = Domestic()
        if target == 0 or result < 0:
            w.vars["home"]["ffpa_sc_charter_market_status"] = 1
        w.settle("market", target, result)
        assert w.events == [("ffpa_sc.120", "home")]
        assert not set(PENDING).intersection(w.vars["home"])
    w = Domestic()
    w.facts["home"].update(enacting_any_law=True, currently_enacting_law="bill", laws={"law_type:law_isolationism"})
    w.facts["home"]["currently_enacting_law.type"] = "law_type:law_free_trade"
    w.settle("market", -1)
    assert w.available(103, "a")
    w.choose(103, "a")
    assert w.vars["home"]["ffpa_sc_compliance_drive_active"] == "bill"
    assert w.events[-1] == ("ffpa_sc.104", "home")
    for action in ("leave", "remove_member", "wind_up"):
        w = opened("welfare", -1) if action == "leave" else offered("welfare", -1)
        w.mods["home"].update({BASE + key + "_modifier": 18 for key in EXPECTED})
        if action == "leave":
            assert w.available(103, "b")
            w.choose(103, "b")
            assert w.events == [("ffpa_sc.103", "home")]
        else:
            w.do(action)
        assert not set(PENDING).intersection(w.vars["home"])
        assert not any(k.startswith(BASE) for k in w.mods["home"])
        assert "ffpa_sc_membership" not in w.vars["home"]
        snap = w.snapshot()
        w.choose(105, "a")
        assert w.snapshot() == snap


def gates():
    w = offered("market", -1)
    w.facts["home"]["laws"].add("law_type:law_command_economy")
    assert not w.available(104, "a")
    w.facts["home"]["laws"].add("law_type:law_laissez_faire")
    assert not w.available(104, "b")
    w = offered("migration", -1)
    w.facts["home"]["bureaucracy"] = 0
    assert w.weight(107, "a") > w.weight(107, "b") > 0
    w.facts["home"]["laws"].add("law_type:law_closed_borders")
    assert not w.available(107, "b")
    w = offered("welfare", -1)
    w.facts["home"]["scaled_debt"] = .7
    assert w.weight(105, "b") < w.weight(105, "c")
    w.facts["home"]["laws"].clear()
    w.buildings["county"].clear()
    assert not w.available(105, "a") and not w.available(105, "b")
    w = offered("security", -1)
    w.vars["home"]["ffpa_sc_sanction_months"] = 1
    assert not w.available(118, "a")
    w.vars["home"].pop("ffpa_sc_sanction_months")
    w.facts["home"].update(is_at_war=True, any_diplomatic_play=["conflict"])
    w.facts["conflict"].update(initiator="home", is_war=True, prev="home", target="other")
    assert not w.available(118, "a")
    w.facts["conflict"].update(initiator="other", target="home")
    assert w.weight(118, "b") > w.weight(118, "a") > 0
    w.facts["home"]["laws"].clear()
    assert not w.available(118, "b")
    assert not any(n.key.startswith("ffpa_sc_v2_reform") for n in walk(EVENTS[118].value))


if __name__ == "__main__":
    for check in (policies, combined_effects, stale, gates):
        check()
        print("PASS", check.__name__)
