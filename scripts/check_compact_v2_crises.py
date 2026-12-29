"""Run the two crisis scripts, their event options and effective political hooks offline."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re

from compact_script import ROOT, child, definitions, parse, walk
from compact_v2_loc_manifest import LANGUAGES, locale
from compact_v2_simulation import World

V = "ffpa_sc_v2_"
H, M = "hegemony", "migration"
KINDS = (H, M)
EVENTS = {e.key: e for e in parse((ROOT / "events/ffpa_sc_v2_crises.txt").read_text())
          if e.key != "namespace"}
BATTLE = next(n for n in parse((ROOT / "common/on_actions/ffpa_survivor_compact.txt").read_text())
              if n.key == V + "crisis_battle")
LEGACIES = ("order_maker", "iron_order", "great_migration", "native_revival")
IRON_ORDER = "ffvc_p15_iron_order"
LEGACY_POLITICS = {
    "order_maker": ({"liberal": .35}, {"pacifist": .5, "reformer": .3}),
    "iron_order": ({"fascist": .45, "reactionary": .2}, {"jingoist_leader": .5, "fascist": .6}),
    "great_migration": ({"cultural_minority": .4, "liberal": .2}, {"humanitarian": .6}),
    "native_revival": ({"cultural_majority": .4, "reactionary": .2},
                       {"ethno_nationalist": .5, "protectionist": .4}),
}


def prefix(kind):
    return "ffpa_sc_crisis_" + kind + "_"


class CrisisWorld(World):
    """Supply engine battle scopes and observe population effects and popups."""
    def __init__(self):
        super().__init__()
        self.shocks = []
        self.popups = []
        self.countries = ["L", "R", "active", "quiet", "neutral"]
        self.g.update(ffpa_sc_quarter=1, ffpa_sc_credibility=60, ffpa_sc_epoch=1,
                      ffpa_sc_charter_security=0, ffpa_sc_charter_migration=0)
        for c in self.countries:
            self.facts[c].update(ffpa_sc_member=True, ffpa_sc_eligible=True, is_ai=False, government=set(), infamy=0,
                                 gdp=1000000, in_default=False, scaled_debt=0, is_at_war=False,
                                 has_war_with=False, laws=set(), interest_groups=[c + "_ig"],
                                 relations={x: 0 for x in self.countries}, roll=0)
            self.vars[c]["ffpa_sc_diplo_weight"] = 100
            for kind in KINDS:
                for field in ("side", "contribution", "action_cooldown"):
                    self.vars[c][prefix(kind) + field] = 0
        self.callbacks.update(V + name for name in ("refresh_public", "rebuild_ranks",
                              "register_situation", "update_crisis_bar", "membership_changed",
                              "cancel_target_motion", "withdraw_drive", "apply_sanction"))

    def number(self, value, country):
        if isinstance(value, str) and value.startswith("root.var:"):
            return self.vars[self.root][value[9:]]
        return super().number(value, country)

    def execute(self, nodes, c):
        for n in self.active(nodes, c):
            if n.key == "trigger_event" and isinstance(n.value, list):
                event = child(n, "id").value
                if any(e.key == "popup" and e.value == "yes" for e in n.value):
                    self.popups.append((event, c))
                self.events.append((event, c))
            elif n.key in ("add_loyalists", "add_radicals"):
                self.shocks.append((n.key, c, tuple((e.key, e.value) for e in n.value)))
            else:
                super().execute([n], c)

    def start(self, kind):
        p = prefix(kind)
        self.g.update({p + "left": "L", p + "right": "R", p + "serial": 0, p + "count": 0})
        self.run(V + "start_crisis", CRISIS=kind)
        assert self.vars["L"][p + "side"] == 1 and self.vars["R"][p + "side"] == 2
        assert self.g[p + "months"] == 36 and self.g[p + "score"] == 50

    def respond(self, event, index, country):
        option = [n for n in EVENTS["ffpa_sc." + str(event)].value if n.key == "option"][index]
        self.execute([n for n in option.value if n.key not in
                      ("trigger", "name", "ai_chance", "default_option", "custom_tooltip")], country)

    def battle(self, winner, loser):
        self.root = winner
        self.scopes["enemy_country"] = loser
        if self.test(child(BATTLE, "trigger").value, winner):
            self.execute(child(BATTLE, "effect").value, winner)


def power():
    w = CrisisWorld()
    w.g.update(ffpa_sc_credibility=14, ffpa_sc_collapse_months=59, ffpa_sc_chair_country="L")
    w.run(V + "collapse_tick")
    assert ("ffpa_sc.116", "L") in w.popups
    for kind in KINDS:
        p = prefix(kind)
        w.start(kind)
        assert {c for event, c in w.popups if event == ("ffpa_sc.112" if kind == H else "ffpa_sc.114")} == set(w.countries)
        for gap, step in [(0, 0), (1, 1), (99, 1), (100, 2), (399, 2), (400, 3),
                          (999, 3), (1000, 4), (3200, 4)]:
            for sign in (-1, 1):
                w.vars["L"]["ffpa_sc_diplo_weight"] = 100 + max(0, gap * sign)
                w.vars["R"]["ffpa_sc_diplo_weight"] = 100 + max(0, -gap * sign)
                w.run(V + "refresh_crises")
                assert w.g[p + "gap"] == gap * sign and w.g[p + "push"] == step * sign
                assert w.g[p + "forecast"] == step * sign and w.g[p + "months"] == 36
    w.vars["quiet"].update(ffpa_sc_diplo_weight=500, ffpa_sc_crisis_migration_side=1)
    w.facts["R"].update(ffpa_sc_member=False, ffpa_sc_v2_weight=1333)
    w.vars["R"]["ffpa_sc_diplo_weight"] = 0
    w.run(V + "refresh_crises")
    w.run(V + "refresh_crises")
    assert w.g[prefix(H) + "right_power"] == 1333 and w.g[prefix(M) + "right_power"] == 0
    assert w.global_lists[prefix(M) + "left_supporters"] == ["L", "quiet"]
    assert w.global_lists[prefix(H) + "right_supporters"] == ["R"]
    assert w.vars["R"][prefix(M) + "side"] == 0
    w.facts["L"]["ffpa_sc_member"] = False
    w.vars["active"][prefix(M) + "side"] = 2
    w.vars["quiet"][prefix(H) + "side"] = 2
    w.run(V + "refresh_crises")
    assert w.g[prefix(M) + "left"] == "quiet" and w.g[prefix(M) + "right"] == "active"
    assert w.g[prefix(H) + "right"] == "R"
    w.vars["quiet"][prefix(H) + "side"] = 0
    w.facts["R"]["ffpa_sc_eligible"] = False
    w.run(V + "refresh_crises")
    assert w.g[prefix(H) + "right_power"] == 0 and not w.global_lists[prefix(H) + "right_supporters"]
    assert not any("crisis_" in m for m in w.mods["R"])
    w.run(V + "advance_crisis", CRISIS=H)
    assert w.g[prefix(H) + "outcome"] == 1 and w.g[prefix(M) + "active"]


def battles():
    w = CrisisWorld()
    w.start(H)
    w.start(M)
    p = prefix(H)
    w.battle("L", "neutral")
    w.battle("L", "L")
    w.facts["quiet"]["ffpa_sc_member"] = False
    w.vars["quiet"][p + "side"] = 2
    w.battle("L", "quiet")
    assert w.g[p + "battles"] == 0
    w.battle("R", "L")
    assert w.g[p + "battle_push"] == -3
    for _ in range(5):
        w.battle("L", "R")
    assert w.g[p + "battle_push"] == 6 and w.g[prefix(M) + "battle_push"] == 0
    for sign in (1, -1):
        w.g[p + "battles"] = sign * 12
        w.g[p + "actions"] = sign * 40
        w.g[p + "score"] += sign * 4
        w.run(V + "advance_crisis", CRISIS=H)
        assert w.g[p + "last_delta"] == sign * 8
        assert w.g[p + "battles"] == w.g[p + "actions"] == 0
    assert w.g[p + "score"] == 50 and w.g[prefix(M) + "months"] == 36
    w.g.update({p + "score": 99, p + "anchor": 99, p + "actions": 12})
    w.run(V + "advance_crisis", CRISIS=H)
    assert w.g[p + "score"] == 100 and w.g[p + "last_delta"] == 1


def actions():
    cases = [(H, "lobby", "L", 4, 1, 0, "lobby"),
             (H, "fund_hegemony", "R", 6, -2, -1000, "embargo"),
             (H, "deterrence", "L", 9, 3, 0, "deterrence"),
             (M, "fund_migration", "L", 6, 2, -1000, "resettle"),
             (M, "fund_migration", "R", 8, -3, -500, "border"),
             (M, "quota", "L", 4, 1, 0, "expand"), (M, "quota", "R", 4, -1, 0, "restrict")]
    for kind, action, c, months, delta, cash, mod in cases:
        w = CrisisWorld()
        w.start(kind)
        p = prefix(kind)
        w.facts["neutral"].update(is_ai=True, relations={"L": 30})
        w.facts["quiet"]["relations"]["L"] = 80
        w.facts[c]["in_default"] = True
        w.run(V + "crisis_" + action, c)
        assert w.g[p + "actions"] == 0
        w.facts[c]["in_default"] = False
        balance = w.vars[c].get("cash", 0)
        for _ in range(2):
            w.run(V + "crisis_" + action, c)
        assert w.g[p + "actions"] == delta and w.vars[c][p + "contribution"] == 1
        assert w.vars[c].get("cash", 0) - balance == cash
        assert w.vars[c][p + "action_cooldown"] == months
        assert w.mods[c][V + "crisis_" + mod + "_modifier"] == months
        if action == "lobby":
            assert w.vars["neutral"][p + "side"] == 1 and w.vars["quiet"][p + "side"] == 0
        w.run(V + "contribute", c, CRISIS=kind, SIDE="1" if c == "L" else "2")
        assert w.vars[c][p + "contribution"] == 1
    for kind, war, debt, expected in [(H, True, 0, 3), (H, False, .2, 1), (M, False, .2, 1), (M, False, 0, 2)]:
        w = CrisisWorld()
        w.start(kind)
        w.facts["L"].update(is_ai=True, is_at_war=war, scaled_debt=debt, ffpa_sc_v2_major=True)
        w.run(V + "choose_" + kind, "L")
        w.run(V + "invest", CRISIS=kind)
        assert w.g[prefix(kind) + "actions"] == expected

def turns():
    for kind, number in [(H, 180), (M, 181)]:
        for score, months in [(50, 19), (30, 32), (70, 32)]:
            p = prefix(kind)
            w = CrisisWorld()
            w.start(kind)
            w.g.update({p + "score": score, p + "anchor": score, p + "months": months})
            w.vars["active"][p + "side"] = 1
            w.vars["quiet"][p + "side"] = 2
            for _ in range(2):
                w.run(V + "advance_crisis", CRISIS=kind)
            recipients = [c for e, c in w.events if e == f"ffpa_sc.{number}"]
            assert sorted(recipients) == sorted(["active", "quiet", "L", "R"])
            blocked = deepcopy(w)
            blocked.respond(number, 1, "L")
            assert blocked.vars["L"][p + "side"] == 1
            blocked.scopes["ffpa_sc_event_crisis_serial"] += 1
            blocked.respond(number, 0, "active")
            assert blocked.g[p + "actions"] == 0
            reverse = deepcopy(w)
            reverse.respond(number, 1, "quiet")
            assert reverse.vars["quiet"][p + "side"] == 1
            assert reverse.facts["quiet"]["relations"]["R"] == -15
            assert not reverse.vars["quiet"].get("cash")
            w.respond(number, 1, "active")
            assert w.facts["active"]["relations"]["L"] == (-25 if kind == H else -15)
            assert w.vars["active"].get("cash", 0) == (0 if kind == H else -250)
            assert w.vars["active"][p + "side"] == 2
            assert w.mods["active"][V + "crisis_defection_modifier"] == 24
            w.respond(number, 0, "active")
            assert w.g[p + "actions"] == 0
            w.respond(number, 0, "quiet")
            assert w.g[p + "actions"] == -3 and w.vars["quiet"]["cash"] == -2000
            w.respond(number, 2, "L")
            assert w.g[p + "actions"] == -3 + (score < 50) - (score > 50)
            assert w.mods["L"][V + "crisis_truce_modifier"] == 12
            w.run(V + "close_crisis", CRISIS=kind)
            assert p + "turn_pending" not in w.vars["R"]
            w.respond(number, 0, "R")
            assert not w.vars["R"][p + "contribution"]


def settlements():
    hook = definitions("scripted_triggers")[IRON_ORDER].value
    for kind, first, passive, cooldown in [(H, 182, 113, 240), (M, 186, 115, 216)]:
        for score, win, lose, result in [(50, "L", "R", 1), (49, "R", "L", -1)]:
            w = CrisisWorld()
            w.facts["L"]["interest_groups"].append("L_second_ig")
            assert not w.test(hook, "L_ig")
            w.start(M if kind == H else H)
            w.start(kind)
            p = prefix(kind)
            w.vars["active"].update({p + "side": 2, p + "contribution": 1})
            w.vars["quiet"][p + "side"] = 1
            w.g.update({p + "score": score, p + "anchor": score, p + "months": 1})
            w.run(V + "advance_crisis", CRISIS=kind)
            legacy_id = 1 + 2 * (kind == M) + (result < 0)
            legacy = LEGACIES[legacy_id - 1]
            assert w.g["ffpa_sc_last_crisis_legacy"] == w.g[p + "legacy"] == legacy_id
            assert w.g[p + "legacy_score"] == score and w.g[p + "outcome"] == result
            assert w.g[p + "winner"] == win and w.g[p + "loser"] == lose
            assert w.facts[win]["relations"][lose] == -15
            assert w.g[p + "cooldown"] == cooldown and p + "active" not in w.g
            assert w.g[prefix(M if kind == H else H) + "active"]
            assert w.mods[win][V + "legacy_" + legacy + "_modifier"] == 120
            if kind == M and result == 1:
                for c in w.countries:
                    assert w.mods[c].get(V + "migration_exodus_modifier", 0) == (0 if c in ("L", "quiet") else 120)
                    assert (V + "legacy_great_migration_modifier" in w.mods[c]) == (c in ("L", "quiet"))
            assert w.g["ffpa_sc_charter_" + ("security" if kind == H else M)] == -result
            if kind == H:
                assert w.g["ffpa_sc_credibility"] == (85 if result == 1 else 25)
                assert w.vars["R"].get("ffpa_sc_sanction_months", 0) == (96 if result == 1 else 0)
            for c in w.countries:
                assert w.mods[c][V + "crisis_" + legacy + "_movement_modifier"] == 120
                assert not w.test(hook, c), (legacy, c, "country bonus must not qualify")
                for ig in w.facts[c]["interest_groups"]:
                    assert w.mods[ig][V + "crisis_" + legacy + "_leaders_modifier"] == 120
                    assert w.test(hook, ig) == (legacy == "iron_order"), (legacy, ig)
                assert w.vars[c][p + "side"] == 0 and p + "switch_lock" not in w.vars[c]
            assert not w.global_lists[p + "left_supporters"] and not w.global_lists[p + "right_supporters"]
            assert (f"ffpa_sc.{passive}", "quiet") in w.events
            for offset, c in enumerate((win, lose, "active", "neutral")):
                number = first + offset
                assert w.events.count((f"ffpa_sc.{number}", c)) == 1
                for option in (0, 1):
                    trial = deepcopy(w)
                    trial.scopes["ffpa_sc_event_crisis_serial"] += 1
                    trial.respond(number, option, c)
                    assert trial.vars == w.vars and trial.shocks == w.shocks
                    trial.scopes["ffpa_sc_event_crisis_serial"] -= 1
                    trial.respond(number, option, c)
                    assert p + "response_pending" not in trial.vars[c]
                    state = (trial.g, trial.vars, trial.facts, trial.mods, trial.shocks)
                    snapshot = deepcopy(state)
                    trial.respond(number, option, c)
                    assert state == snapshot and trial.g == w.g
                    assert trial.mods != w.mods or trial.shocks != w.shocks or trial.facts != w.facts
            for elapsed in (0, 1, 119, 120, 121):
                w.g[p + "cooldown"] = cooldown - elapsed
                assert w.number(V + "legacy_" + kind + "_months", "L") == max(0, 120 - elapsed)
                # Model engine expiry from the durations actually awarded by the script.
                ig = win + "_ig"
                w.mods[ig] = {name: months for name, months in w.mods[ig].items() if months > elapsed}
                assert w.test(hook, ig) == (legacy == "iron_order" and elapsed < 120), (legacy, elapsed)
    w = CrisisWorld()
    w.facts["R"].update(ffpa_sc_member=False, ffpa_sc_v2_weight=400)
    w.start(H)
    w.run(V + "finish_hegemony")
    assert "ffpa_sc_sanction_months" not in w.vars["R"] and ("ffpa_sc.183", "R") in w.events


def concurrent():
    w = CrisisWorld()
    w.start(H)
    w.start(M)
    for kind in KINDS:
        w.g[prefix(kind) + "months"] = 1
    w.run(V + "advance_crisis", CRISIS=H)
    first = w.scopes.copy()
    w.g[prefix(M) + "actions"] = -1
    w.run(V + "advance_crisis", CRISIS=M)
    assert w.g[prefix(H) + "legacy"] == 1 and w.g[prefix(M) + "legacy"] == 4
    assert w.g["ffpa_sc_last_crisis_legacy"] == 4
    # Both pending decisions have serial 1. Only the matching event can consume one.
    w.respond(182, 0, "L")
    assert prefix(H) + "response_pending" in w.vars["L"]
    w.respond(187, 0, "L")
    assert prefix(M) + "response_pending" not in w.vars["L"]
    w.scopes = first
    w.respond(182, 0, "L")
    assert prefix(H) + "response_pending" not in w.vars["L"]
    assert w.mods["L"][V + "crisis_guarantees_modifier"] == 36
    assert w.vars["L"]["cash"] == -1500
    assert w.number(V + "legacy_hegemony_months", "L") == 120
    assert w.number(V + "legacy_migration_months", "L") == 120


def effective(roots, folder, selected, allow_law_injections=False):
    paths = {}
    for root in roots:
        metadata = root / ".metadata/metadata.json"
        if metadata.is_file():
            info = json.loads(metadata.read_text(encoding="utf-8-sig"))
            for base in info.get("game_custom_data", {}).get("replace_paths", []):
                paths = {p: f for p, f in paths.items() if not p.is_relative_to(base)}
        for file in sorted((root / "common" / folder).rglob("*.txt")):
            paths[file.relative_to(root)] = file
    found = {}
    for file in sorted(paths.values(), key=lambda f: f.name):
        text = file.read_text(encoding="utf-8-sig")
        if not any(re.search(r"(?m)^\s*(?:\w+:)?" + key + r"\s*=", text) for key in selected):
            continue
        for entry in parse(text):
            key = entry.key.split(":")[-1]
            if key in selected:
                if allow_law_injections and entry.key.startswith("INJECT:"):
                    # The previous Core only injected law stances, never leader weights.
                    assert folder == "ideologies" and key in found
                    assert all(n.key.startswith("lawgroup_") for n in entry.value), (file, key)
                    continue
                assert not entry.key.startswith("INJECT:"), (file, key)
                found[key] = (file, entry)
    assert found.keys() == selected, selected - found.keys()
    return found


def politics(roots, load_order=None):
    mods = definitions("static_modifiers")
    exodus = mods[V + "migration_exodus_modifier"]
    assert float(child(exodus, "country_tech_spread_mult").value) == .05
    assert all(float(child(exodus, field).value) < 0
               for field in ("state_migration_pull_mult", "state_pop_qualifications_mult"))
    movement_keys, ideologies = set(), set()
    costs = ["country_bureaucracy_mult", "country_infamy_decay_mult",
             "country_bureaucracy_mult", "state_migration_quota_mult"]
    for legacy, cost in zip(LEGACIES, costs):
        fields = {e.key: float(e.value) for e in mods[V + "legacy_" + legacy + "_modifier"].value
                  if e.key != "icon"}
        assert fields[cost] < 0 < max(fields.values())
        if legacy == "iron_order":
            assert fields["state_import_advantage_mult"] < 0 and fields["state_export_advantage_mult"] < 0
        movement, leaders = LEGACY_POLITICS[legacy]
        for suffix, pattern, keys, expected in [
            ("movement", r"state_pop_support_movement_(\w+)_mult", movement_keys, movement),
            ("leaders", r"interest_group_ideology_(\w+)_leader_chance_mult", ideologies, leaders),
        ]:
            effects = [e for e in mods[V + "crisis_" + legacy + "_" + suffix + "_modifier"].value if e.key != "icon"]
            assert effects and all(float(e.value) > 0 for e in effects)
            actual = {re.fullmatch(pattern, e.key)[1]: float(e.value) for e in effects}
            assert len(effects) == len(expected) and actual == expected, (legacy, suffix, actual)
            keys.update(("movement_" if suffix == "movement" else "ideology_") + name for name in actual)
    assert {"movement_fascist", "movement_liberal", "movement_cultural_minority",
            "movement_cultural_majority", "movement_reactionary"} <= movement_keys
    assert {"ideology_jingoist_leader", "ideology_fascist", "ideology_pacifist",
            "ideology_humanitarian", "ideology_ethno_nationalist"} <= ideologies
    fallback_path, fallback = effective(roots[:-1], "scripted_triggers", {IRON_ORDER})[IRON_ORDER]
    assert fallback_path.is_relative_to(roots[-2]) and fallback.key == IRON_ORDER
    assert [(n.key, n.op, n.value) for n in fallback.value] == [("always", "=", "no")]
    check_providers(roots, movement_keys, ideologies)
    if load_order:
        from check_compact import P15_TECH
        mods = json.loads(load_order.read_text(encoding="utf-8-sig"))["enabledMods"]
        active = [roots[0], *(Path(m["path"]).resolve() for m in mods)]
        assert [p for p in active if p in roots] == roots, "incorrect dependency order"
        check_providers(active, movement_keys, ideologies, playset=True)
        for key, (path, entry) in effective(active, "technology/technologies", set(P15_TECH)).items():
            assert path.is_relative_to(ROOT) and entry == definitions("technology/technologies")[key], (key, path)
        print("PASS 4 effective political technology overrides")


def check_providers(roots, movement_keys, ideologies, playset=False):
    triggers = effective(roots, "scripted_triggers", {IRON_ORDER, "ffvc_p15_enabled"})
    path, hook = triggers[IRON_ORDER]
    assert path.is_relative_to(ROOT) and hook.key == "REPLACE:" + IRON_ORDER
    assert hook == definitions("scripted_triggers")[IRON_ORDER]
    enabled = child(triggers["ffvc_p15_enabled"][1], "always").value == "yes"
    movements = effective(roots, "political_movements", movement_keys | {"movement_communist"})
    for key, (path, entry) in movements.items():
        if key == "movement_communist":
            assert path.is_relative_to(ROOT), path
            assert [n.key for n in child(entry, "character_ideologies").value] == [
                "ideology_communist_leader", "ideology_vanguardist"]
        elif not playset:
            assert path.is_relative_to(roots[1]), (key, path)
        creation = child(entry, "creation_trigger").value
        disband = child(entry, "disband_trigger").value
        assert creation or key == "movement_cultural_minority"
        assert disband and child(entry, "pop_support_weight").value
        assert all("ffpa_sc" not in str(node.value) for node in creation + disband)
        print("PASS", key, "creation", len(creation), "disband", len(disband), path.name)
    leaders = effective(roots, "ideologies", ideologies, allow_law_injections=playset)
    for key, (path, entry) in leaders.items():
        if not playset:
            assert path.is_relative_to(roots[0]), (key, path)
        mod = "modifier:interest_group_" + key + "_leader_chance_mult"
        for prefix, scope in [("", ""), ("non_", "interest_group.")]:
            weight = child(entry, prefix + "interest_group_leader_weight")
            matches = [n for n in weight.value if n.key == "multiply" and isinstance(n.value, list)
                       and any(x.key == "add" and x.value == scope + mod for x in n.value)]
            assert len(matches) == 1 and child(matches[0], "value").value == "1", (path, key, prefix)
            assert sum(n.value == scope + mod for n in walk(weight.value)) == 1, (path, key, prefix)
        if key == "ideology_fascist":
            exceptions = [n.value for n in walk(child(entry, "interest_group_leader_trigger").value)
                          if n.key == IRON_ORDER]
            assert exceptions == (["yes"] if enabled else []), (path, exceptions)
            assert sum(n.key == IRON_ORDER for n in walk(entry.value)) == len(exceptions)
    print("PASS", len(leaders), "leader and non-leader multipliers, Iron Order, Core active:", enabled)


def bilingual():
    assert set(EVENTS) == {f"ffpa_sc.{i}" for i in range(180, 190)}
    expected = set()
    for event in EVENTS.values():
        assert all(n.key != "gui_window" for n in event.value)
        assert (ROOT / child(child(event, "event_image"), "texture").value.strip('"')).is_file()
        for n in walk(event.value):
            if n.key in ("name", "title", "desc", "flavor", "custom_tooltip", "text") and isinstance(n.value, str):
                expected.add(n.value)
    turn = parse((ROOT / "common/scripted_effects/ffpa_sc_v2_crisis_turn.txt").read_text())
    expected.update(n.value for n in walk(turn) if n.key == "custom_tooltip")
    effects = definitions("scripted_effects")
    response_body = child(effects[V + "crisis_response"], "if")
    assert child(response_body, V + "response_$CHOICE$").value == "yes"
    assert child(child(response_body, "hidden_effect"), "remove_variable").value.endswith("_response_pending")
    for key, native in (("escalate", "add_treasury"), ("defect", "add_modifier"), ("compromise", "add_modifier")):
        action = effects[V + "crisis_turn_" + key]
        assert child(action if key == "compromise" else child(action, "if"), native)
    for number in range(182, 190):
        options = [n for n in EVENTS[f"ffpa_sc.{number}"].value if n.key == "option"]
        assert len(options) == 2
        for option in options:
            # Native consequence lines come from the same guarded script as settlement.
            assert [n.key for n in option.value if n.key.startswith(V)] == [V + "crisis_response"]
            assert not any(n.key in ("custom_tooltip", "hidden_effect") for n in option.value)
            response = V + "response_" + child(child(option, V + "crisis_response"), "CHOICE").value
            assert len(definitions("scripted_effects")[response].value) >= 2
    for button in parse((ROOT / "common/scripted_buttons/ffpa_sc_v2_crises.txt").read_text()):
        expected.update(n.value for n in walk(button.value) if n.key in ("text", "name", "desc"))
    for mod in definitions("static_modifiers"):
        if mod.startswith(V + "crisis_") and not mod.startswith((V + "crisis_hegemony_", V + "crisis_migration_")):
            expected.update((mod, mod + "_desc"))
    translations = []
    for lang in LANGUAGES:
        path = ROOT / "localization" / lang / f"ffpa_sc_v2_crises_l_{lang}.yml"
        rows = locale(lang, path)
        shared = locale(lang, ROOT / "localization" / lang / f"ffpa_sc_v2_dashboard_l_{lang}.yml")
        assert "ffpa_sc_tt_solvent" in shared
        for legacy, result in zip(LEGACIES, ("hegemony_left", "hegemony_right", "migration_left", "migration_right")):
            report = rows[f"ffpa_sc_crisis_{result}_report"]
            for kind, prefix, names in zip(("movement", "leaders"), ("movement", "ideology"), LEGACY_POLITICS[legacy]):
                desc = rows[f"{V}crisis_{legacy}_{kind}_modifier_desc"]
                tokens = sorted(f"${prefix}_{name}$" for name in names)
                for text in (desc, report):
                    assert sorted(re.findall(rf"\${prefix}_\w+\$", text)) == tokens, (lang, legacy, kind)
        for number in range(182, 190):
            track = H if number <= 185 else M
            key = f"ffpa_sc.{number}.d"
            for side in ("left", "right"):
                text = rows[key + "_" + side]
                report = f"ffpa_sc_crisis_{track}_{side}_report"
                assert f"${key}$" in text and f"#tooltip:[GetPlayer.GetTooltipTag],{report} " in text
                expected.update((key, report))
        assert expected == rows.keys() | {"ffpa_sc_tt_solvent"}, expected ^ rows.keys()
        for key, value in rows.items():
            assert value and value.count("#!") == len(re.findall(r"#\w+", value)), key
        translations.append({key: sorted(re.findall(r"\[[^\]]+\]|\$[^$]+\$", v)) for key, v in rows.items()})
    assert translations[0] == translations[1]
    print("PASS", len(expected), "paired crisis keys and event textures")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    layers = ("game", "cmf", "techres", "firefall", "compat")
    for layer in layers:
        parser.add_argument(f"--{layer}-root", type=Path, required=True)
    parser.add_argument("--load-order", type=Path, help="also check political hooks in content_load.json")
    args = parser.parse_args()
    for scenario in (power, battles, actions, turns, settlements, concurrent, bilingual):
        scenario()
        print("PASS", scenario.__name__)
    politics([getattr(args, layer + "_root").resolve() for layer in layers] + [ROOT], args.load_order)
