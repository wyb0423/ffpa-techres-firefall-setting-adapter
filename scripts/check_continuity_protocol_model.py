"""Execute the shipped Hobart Accord hooks, triggers, buttons and effects.

The adapter supplies native scopes, calendar, bloc, journal and annex primitives.
No Accord effect or trigger is replaced by a fixture. Compact bookkeeping outside
the accession/founding boundary is tested separately by check_compact_v2_model.
"""
from copy import deepcopy
from math import ceil, isclose

from compact_script import ROOT, Entry, child, definitions, parse
from compact_v2_simulation import COMPARE, World, body

CP = "ffpa_cp_"
SC = "ffpa_sc_v2_"
PUBLIC = CP + "cmf_organization"
NATIONAL = CP + "national"
CORE = "WNZ WHY WUY WPT WTS WAK WIS WWA".split()
RIM = "WMN WMG WFI WGL WPX".split()
REGIONS = {
    "WTS": ["TASMANIA", "SOUTH_AUSTRALIA", "VICTORIA"],
    "WAK": ["ALASKA"], "WWA": ["WESTERN_AUSTRALIA"],
    "WNZ": ["NORTH_ISLAND", "SOUTH_ISLAND"], "WPT": ["PATAGONIA", "ARAUCANIA"],
    "WGL": ["GREENLAND"], "WMN": ["URGA", "ULIASTAI"],
    "WHY": ["HAWAIIAN_ISLANDS"], "WUY": ["URUGUAY"], "WFI": ["FIJI"], "WIS": ["ICELAND"],
    "WMG": ["NORTH_MADAGASCAR", "SOUTH_MADAGASCAR"], "WPX": ["EASTERN_NEW_GUINEA", "WESTERN_NEW_GUINEA"],
}
BASE_REGIONS = dict(REGIONS, WAK=["ALASKA", "YUKON_TERRITORY"], WTS=["TASMANIA"])
HOOKS = {n.key: n for n in parse((ROOT / "common/on_actions/ffpa_continuity_protocol.txt").read_text())}
EVENTS = {e.key: e for e in parse((ROOT / "events/ffpa_cp_events.txt").read_text())}
RANK = {"rank_value:minor_power": 1, "rank_value:major_power": 2, "rank_value:great_power": 3}


class Protocol(World):
    def __init__(self, western=True, outsiders=1):
        super().__init__()
        self.nodes = CORE[:8 if western else 7] + RIM
        self.countries = self.nodes + [f"outside{i}" for i in range(outsiders)]
        self.g.update(ffpa_sc_v2_state_ready=1, ffpa_sc_epoch=0, ffpa_sc_rebuild_cooldown=0)
        self.callbacks.update(SC + name for name in ("membership_changed", "refresh_public", "reset_session"))
        self.truces = {}
        self.absorbed = []
        self.expiry = {}
        for i, c in enumerate(self.countries):
            self.facts[c].update(states=[], laws=set(), is_subject=False, is_country_type=False,
                                 is_secessionist=False, is_revolutionary=False, is_at_war=False,
                                 in_default=False, is_ai=False, infamy=0, prestige=500 - i * 10,
                                 country_rank=2 if i < 3 else 1, techs_researched=180, gdp=20000000,
                                 has_technology_researched=True, army_power_projection=80,
                                 naval_power_projection=100, cultures={f"culture_{c}"}, subjects=[],
                                 influence=200, authority=100, bureaucracy=100, roll=99)
            for region in (REGIONS if western else BASE_REGIONS).get(c, [c]):
                self.state(c, region, False)
            self.facts[c]["capital"] = self.facts[c]["states"][0]
        self.hook("game_started")

    def state(self, owner, region, colony=True):
        state = f"state_{len(self.states)}"
        self.states.append(state)
        self.facts[owner]["states"].append(state)
        self.facts[state].update(owner=owner, state_region=region, is_under_colonization=colony,
                                 is_incorporated=not colony, is_split_state=colony,
                                 is_homeland_of_country_cultures=False)
        return state

    def hook(self, name, scope=None):
        ref, = child(HOOKS["on_" + name], "on_actions").value
        self.execute(child(HOOKS[ref.key], "effect").value, scope)

    def months(self, count=1):
        for _ in range(count):
            self.date += 1
            for (c, key), until in list(self.expiry.items()):
                if until <= self.date:
                    self.vars[c].pop(key, None)
                    del self.expiry[c, key]
            self.hook("monthly_pulse")

    def can(self, trigger, c=None):
        return self.test(body("scripted_triggers", CP + trigger), c)

    def choose(self, number, choice, c):
        key = f"ffpa_cp.{number}"
        assert (key, c) in self.events, (key, c)
        event = EVENTS[key]
        assert self.test(child(event, "trigger").value, c), (key, c)
        option, = [n for n in event.value if n.key == "option" and child(n, "name").value == key + "." + choice]
        for n in option.value:
            if n.key == "trigger":
                assert self.test(n.value, c), (key, choice, c)
        self.execute([n for n in option.value if n.key not in
                      {"name", "trigger", "ai_chance", "default_option", "custom_tooltip"}], c)

    def press(self, button, c):
        obj = definitions("scripted_buttons")[CP + button + "_button"]
        for field in ("visible", "possible"):
            assert self.test(child(obj, field).value, c), (button, field, c)
        self.execute(child(obj, "effect").value, c)

    def summit(self, route, dissent=()):
        for c in self.nodes:
            self.vars[c][CP + "stance"] = (3 if route == 1 else 1) if c in dissent else route
        self.g.update(ffpa_cp_phase=2, ffpa_cp_fracture_months=60, ffpa_cp_awakening=100)
        self.run(CP + "resolve_summit")
        assert self.g[CP + "route"] == route and self.g[CP + "phase"] == 3

    def number(self, value, c):
        if isinstance(value, list):
            if value and value[-1].key in ("ceiling", "modulo"):
                operand = self.number(value[:-1], c)
                return ceil(operand) if value[-1].key == "ceiling" else operand % int(value[-1].value)
            # The only value iterators used by the Accord sum per-scope terms.
            if not any(n.key in ("every_country", "every_scope_state") for n in value):
                return super().number(value, c)
            expanded = []
            for n in value:
                if n.key not in ("every_country", "every_scope_state"):
                    expanded.append(n)
                    continue
                total = 0
                for scope in self.countries if n.key == "every_country" else self.facts[c]["states"]:
                    if self.test(child(n, "limit").value, scope):
                        total += self.number([x for x in n.value if x.key != "limit"], scope)
                expanded.append(Entry("add", "=", str(total), 0, 0))
            return super().number(expanded, c)
        if value.startswith('"relations(scope:'):
            other = self.scopes[value[len('"relations(scope:'):-2]]
            return self.facts[c].get("relations", {}).get(other, 0)
        if value.startswith("c:"):
            return next((p for p in self.countries if self.facts[p].get("tag", p) == value[2:]), None)
        if value in RANK:
            return RANK[value]
        if value.startswith("flag:"):
            return value
        if value == "power_bloc":
            return self.facts[c].get("bloc")
        if value == "power_bloc.current_cohesion_number":
            return self.facts[self.number("power_bloc", c)]["cohesion"]
        if value == "scope:power_bloc.power_bloc_leader":
            return self.facts[self.scopes["power_bloc"]]["leader"]
        if value.startswith("prev."):
            return self.number(value[5:], self.prev)
        if value == "overlord":
            return self.facts[c].get(value)
        return super().number(value, c)

    def test(self, nodes, country=None):
        if any(n.key == "trigger_else" for n in nodes):
            branches = [Entry(n.key.removeprefix("trigger_"), n.op, n.value, n.start, n.end)
                        if n.key in ("trigger_if", "trigger_else") else n for n in nodes]
            nodes = list(self.active(branches, country))
        return super().test(nodes, country)

    def condition(self, n, c):
        k, v = n.key, n.value
        if k == "ig:ig_armed_forces":
            return self.test(v, (c, "army"))
        if k == "is_powerful":
            return self.facts[c].get(k, False) == (v == "yes")
        if k == "prev" or (k.startswith(("scope:", "var:")) and isinstance(v, list)
                           and not any(x.key == "value" for x in v)):
            if n.op == "?=" and not self.exists(k, c):
                return False
            target = self.number(k, c)
            previous, self.prev = self.prev, c
            result = self.test(v, target)
            self.prev = previous
            return result
        if k in ("owner", "overlord", "power_bloc", "scope:power_bloc.power_bloc_leader") and isinstance(v, list):
            target = self.number(k, c)
            if target is None:
                assert n.op == "?=", (k, c)
                return False
            previous, self.prev = self.prev, c
            result = self.test(v, target)
            self.prev = previous
            return result
        if k == "any_scope_state":
            predicate = [x for x in v if x.key != "count"]
            states = self.facts[c].get("states")
            if states is None:
                states = [s for s in self.states if self.facts[s]["state_region"] == c]
            count = sum(self.test(predicate, s) for s in states)
            if not any(x.key == "count" for x in v):
                return count > 0
            requirement = child(n, "count")
            return COMPARE[requirement.op](count, int(requirement.value))
        if k == "any_country":
            previous, self.prev = self.prev, c
            result = super().condition(n, c)
            self.prev = previous
            return result
        if k == "is_diplomatic_play_type":
            return self.facts[c]["play"] == v
        if k == "has_identity":
            return "identity:" + self.facts[c]["identity"] == v
        if k == "has_principle":
            return "principle:" + self.facts[c]["principle"] == v
        if k == "is_subject_of":
            return self.facts[c].get("overlord") == self.number(v, c)
        if k == "is_in_power_bloc":
            return bool(self.number("power_bloc", c)) == (v == "yes")
        if k == "is_power_bloc_leader":
            return (self.facts[self.number("power_bloc", c)].get("leader") == c) == (v == "yes")
        if k == "is_in_same_power_bloc":
            bloc = self.number("power_bloc", c)
            return bool(bloc) and bloc == self.number("power_bloc", self.number(v, c))
        if k == "country_has_primary_culture":
            return self.number(v, c) in self.facts[c]["cultures"]
        if k == "has_dlc_feature":
            return False
        if k.startswith(("var:", "global_var:")) and n.op != "?=":
            assert self.exists(k, c), ("undefined read", c, k)
        return super().condition(n, c)

    def create_bloc(self, c, fields):
        assert not self.number("power_bloc", c)
        identity = definitions("power_bloc_identities")[fields["identity"]]
        for key in ("visible", "possible"):
            assert self.test(child(identity, key).value, c)
        group, = [g for g in definitions("power_bloc_principle_groups").values()
                  if child(g, "primary_for_identity").value == identity.key]
        assert child(group, "unlocking_identity").value == identity.key
        levels = [n.key for n in child(group, "levels").value]
        assert len(levels) == 3 and levels[0] == fields["principle"]
        for name in levels:
            for n in definitions("power_bloc_principles")[name].value:
                if n.key in ("possible", "visible"):
                    assert self.test(n.value, c)
        bloc = self.scopes["power_bloc"] = self.facts[c]["bloc"] = "bloc_" + c
        self.facts[bloc].update(leader=c, cohesion=70, **fields)
        self.execute(child(identity, "on_created").value, c)

    def execute(self, nodes, c):
        for n in self.active(nodes, c):
            k, v = n.key, n.value
            f = {x.key: x.value for x in v} if isinstance(v, list) else {}
            if k in ("every_country", "ordered_country", "every_scope_state", "every_primary_culture",
                     "every_direct_subject", "random_country"):
                candidates = {"every_scope_state": "states", "every_primary_culture": "cultures",
                              "every_direct_subject": "subjects"}
                items = self.facts[c][candidates[k]] if k in candidates else self.countries
                previous, self.prev = self.prev, c
                selected = [item for item in items if self.test(f.get("limit", []), item)]
                if k == "ordered_country":
                    selected.sort(key=lambda item: self.number(f["order_by"], item), reverse=True)
                commands = [x for x in v if x.key not in ("limit", "max", "order_by", "check_range_bounds")]
                for item in selected[:1 if k == "random_country" else int(f.get("max", len(selected)))]:
                    self.execute(commands, item)
                self.prev = previous
            elif k == "add_loyalists":
                self.events.append((k, c, f["value"], f.get("interest_group", f.get("strata"))))
            elif k.startswith("c:") or k in ("prev", "owner", "scope:power_bloc.power_bloc_leader"):
                target = self.number(k, c)
                if target is None:
                    assert n.op == "?=", (k, c)
                    continue
                previous, self.prev = self.prev, c
                self.execute(v, target)
                self.prev = previous
            elif k == "save_temporary_scope_as":
                self.scopes[v] = c
            elif k == "create_bidirectional_truce":
                self.truces[frozenset((c, self.number(f["country"], c)))] = int(f["months"])
            elif k == "create_power_bloc":
                self.create_bloc(c, f)
            elif k == "leave_power_bloc":
                self.facts[c].pop("bloc")
            elif k == "join_power_bloc":
                leader = self.number(v, c)
                bloc = self.number("power_bloc", leader)
                assert bloc and self.facts[bloc]["leader"] == leader and not self.number("power_bloc", c)
                self.scopes["power_bloc"] = bloc
                identity = definitions("power_bloc_identities")[self.facts[bloc]["identity"]]
                assert self.test(child(identity, "can_join").value, c)
                self.facts[c]["bloc"] = bloc
            elif k == "add_primary_culture":
                self.facts[c]["cultures"].add(self.number(v, c))
            elif k == "transfer_subject":
                subject = self.number(v, c)
                self.facts[subject]["overlord"] = c
                self.facts[c]["subjects"].append(subject)
            elif k == "annex_with_incorporation":
                target = self.number(v, c)
                assert self.facts[target]["is_ai"] and target != c, ("unsafe annex", c, target)
                self.absorbed.append(target)
                self.countries.remove(target)
            elif k == "change_tag":
                assert v in definitions("country_definitions") and not self.exists("c:" + v, c)
                self.facts[c]["tag"] = v
            elif k == "com_add_journal_group_to_interorg_list_and_hide_from_journal":
                for key in ("com_international_organization_journal_groups", "com_hidden_journal_groups"):
                    self.global_lists[key].append("flag:" + f["name"])
            elif k == "com_activate_interorg_sidebar":
                self.g["com_international_organization_panel_active"] = 1
            elif k == "com_hide_all_journal_elements_for_interorg_effect":
                assert c == PUBLIC
            elif k == "add_contextless_journal_entry":
                assert v == PUBLIC and CP + "public_ref" not in self.g
                self.scopes["journal_entry"] = v
                self.execute(child(definitions("journal_entries")[v], "immediate").value, None)
            else:
                if k == "set_variable" and "months" in f:
                    self.expiry[c, f["name"]] = self.date + int(f["months"])
                super().execute([n], c)
                if k == "trigger_event" and f.get("id", "").startswith("ffpa_cp."):
                    for prop in EVENTS[f["id"]].value:
                        if prop.key == "immediate":
                            self.execute(prop.value, c)


def bootstrap():
    for western in (False, True):
        w = Protocol(western)
        assert w.g[CP + "member_count"] == 12 + western
        assert w.g[CP + "integrity"] == 85 and w.g[CP + "awakening"] == 0
        assert w.g[CP + "phase"] == 1 and w.g[CP + "route"] == 0
        assert w.involved[PUBLIC] == set(w.nodes)
        assert w.global_lists[CP + "ranked_members"] == w.nodes
        assert {c for c in w.nodes if w.can("is_core_node", c)} == set(w.nodes) - set(RIM)
        assert not w.can("member", "outside0")
        w.press("archive", "WNZ")
        w.choose(114, "a", "WNZ")
        assert w.mods["WNZ"][CP + "archive_research"] == 24 and w.vars["WNZ"]["cash"] == -20000
        w.press("strategy", "WHY")
        w.press("stance_2", "WHY")
        assert w.g[CP + "awakening"] == 4 and w.vars["WHY"][CP + "action_cd"] == 48
        w.months()
        assert w.vars["WNZ"][CP + "archive_cd"] == 35
        assert w.vars[PUBLIC][CP + "awakening_bar"] == w.g[CP + "awakening"]
        w.state("WNZ", "LATER")
        # Save/load retains variables, not the Python instance or a rebuilt starting map.
        loaded = deepcopy(w)
        loaded.hook("game_started")
        loaded.hook("monthly_pulse")
        assert loaded.g == w.g and loaded.global_lists == w.global_lists and loaded.vars == w.vars
        assert loaded.lists == w.lists and loaded.involved == w.involved and loaded.mods == w.mods
        assert loaded.global_lists["com_international_organization_journal_groups"] == ["flag:je_group_ffpa_cp_cmf"]
        f = loaded.facts["WHY"]
        f["journals"].clear()
        f["inactive"] = {NATIONAL}
        loaded.run(CP + "refresh_country", "WHY")
        assert not f["journals"]
        f["inactive"].clear()
        for _ in range(2):
            loaded.run(CP + "refresh_country", "WHY")
        assert f["journals"] == {NATIONAL}
        loaded.facts["WGL"]["techs_researched"] = 240
        loaded.press("promote", "WGL")
        loaded.run(CP + "refresh_views")
        assert loaded.can("is_core_node", "WGL")
        assert loaded.notifications.count(("ffpa_cp_promoted", "WGL")) == 1
        loaded.press("stance_1", "WGL")
        assert loaded.vars["WGL"][CP + "stance"] == 1 and not loaded.can("can_set_stance", "WGL")


def defensive_strategy():
    strategies = definitions("ai_strategies")
    defence = strategies["ai_strategy_ffpa_cp_armed_defence"]
    assert child(defence, "type").value == "diplomatic"
    w = Protocol()
    possible = child(defence, "possible").value
    assert w.number(child(defence, "weight").value, "WNZ") == 20000
    assert w.number(child(defence, "aggression").value, "WNZ") == -0.45
    assert {n.key: float(n.value) for n in child(defence, "secret_goal_weights").value} == {
        "conquer": 0.05, "dominate": 0.05}
    assert {n.key: float(n.value) for n in child(defence, "wargoal_weights").value} == dict.fromkeys(
        ("conquer_state", "return_state", "annex_country", "take_treaty_port",
         "make_subject", "transfer_subject", "reduce_autonomy", "release_as_subject"), 0.05)
    assert not w.test(possible, "WNZ")  # human
    for c in w.countries:
        w.facts[c]["is_ai"] = True
    w.facts["WIS"]["is_subject"] = True
    # Exercise the actual terminal scaling on a known upstream weight.
    scales = [[Entry("value", "=", "100", 0, 0),
               *child(strategies["ai_strategy_" + name], "weight").value[-2:]]
              for name in ("territorial_expansion", "colonial_expansion", "world_revolution")]
    for phase in (1, 2):
        w.g[CP + "phase"] = phase
        assert {c for c in w.countries if w.test(possible, c)} == set(w.nodes) - {"WIS"}
        for scale in scales:
            assert w.number(scale, "WNZ") == 1 and w.number(scale, "outside0") == 100
    w.facts["WIS"]["is_subject"] = False
    for route in (1, 2, 3):
        outcome = deepcopy(w)
        outcome.summit(route)
        assert not any(outcome.test(possible, c) for c in outcome.nodes)
        for scale in scales:
            assert outcome.number(scale, "WNZ") == (250 if route == 1 else 100)
    w.run(CP + "remove_membership", "WNZ")
    assert not w.test(possible, "WNZ")


def colony():
    base = Protocol(western=False)
    for c, region, exempt in (("WAK", "ALASKA", True), ("WAK", "YUKON_TERRITORY", True),
                              ("WTS", "TASMANIA", True), ("WTS", "VICTORIA", False)):
        s = base.state(c, region)
        base.hook("colony_created", s)
        assert base.can("is_starting_region", s) == exempt
        assert (CP + "quarantine_colony_freeze" in base.mods[s]) != exempt
    w = Protocol()
    # Core Balance keeps WAK in Alaska. Do not grant an exemption by hardcoded tag.
    yukon = w.state("WAK", "YUKON_TERRITORY")
    w.hook("colony_created", yukon)
    assert CP + "quarantine_colony_freeze" in w.mods[yukon]
    for c in ("WTS", "WAK", "WWA", "WPT", "WGL", "WMN"):
        assert w.lists[c, CP + "starting_state_regions"] == set(REGIONS[c])
        for region in REGIONS[c]:
            s = w.state(c, region)
            w.hook("colony_created", s)
            assert not w.mods[s], (c, region)
    external = w.state("WTS", "OUTER")
    w.hook("colony_created", external)
    prefix = CP + "quarantine_colony_"
    assert set(w.mods[external]) == {prefix + "freeze"}
    for integrity, level, rate in ((65, "freeze", -0.85), (64, "mid", -0.6), (35, "mid", -0.6), (34, "low", -0.35)):
        w.g[CP + "integrity"] = integrity
        w.months()
        assert set(w.mods[external]) == {prefix + level}
        assert float(child(definitions("static_modifiers")[prefix + level], "state_colony_growth_speed_mult").value) == rate
    w.facts[external]["is_under_colonization"] = False
    w.months()
    assert not w.mods[external]
    w.facts[external]["is_under_colonization"] = True
    w.g.update(ffpa_cp_phase=2, ffpa_cp_integrity=85)
    w.months()
    assert set(w.mods[external]) == {prefix + "mid"}
    for outcome in (1, 2, 3):
        copy = deepcopy(w)
        copy.summit(outcome)
        assert not copy.mods[external]
    w.press("exit", "WTS")
    assert ("add_radicals_in_state", w.facts["WTS"]["capital"], "0.05", "lower") in w.events
    assert not w.mods[external]


def sanctuary():
    w = Protocol()
    for integrity, tier, birth, death, research, cap in (
            (65, "high", .20, -.10, .15, 20), (64, "mid", .14, -.07, .10, 14),
            (35, "mid", .14, -.07, .10, 14), (34, "low", .08, -.04, .06, 8)):
        w.g[CP + "integrity"] = integrity
        w.run(CP + "sync_seals")
        active = w.mods["WGL"]
        assert set(active) == {CP + "dormant_" + kind + "_" + tier for kind in ("restraint", "sanctuary")}
        stats = {n.key: n.value for key in active for n in definitions("static_modifiers")[key].value}
        assert stats["country_cannot_join_power_bloc_bool"] == stats["country_cannot_be_subjugated_bool"] == "yes"
        assert not any("trade" in k or "goods_cost" in k or "wages" in k for k in stats)
        assert [float(stats[key]) for key in ("state_birth_rate_mult", "state_mortality_mult",
                "country_tech_research_speed_mult", "country_weekly_innovation_max_add")] == [birth, death, research, cap]
    # Execute all four application paths, including the upstream actor/target distinctions.
    w.facts["outside0"]["bloc"] = "foreign"
    w.facts["foreign"]["leader"] = "outside0"
    for phase in (1, 2, 3):
        w.g[CP + "phase"] = phase
        for folder, name, field, actor, target in (
                ("diplomatic_actions", "join_power_bloc", "potential", "WGL", "outside0"),
                ("diplomatic_actions", "invite_to_power_bloc", "potential", "outside0", "WGL"),
                ("treaty_articles", "join_power_bloc", "possible", "WGL", "outside0"),
                ("war_goal_types", "join_power_bloc", "valid", "outside0", "WGL")):
            w.scopes = {"other_country": target} if folder == "treaty_articles" else {"target_country": target}
            obj = definitions(folder)[name]
            prefix = {"diplomatic_actions": "REPLACE:", "treaty_articles": "INJECT:",
                      "war_goal_types": ""}[folder]
            assert obj.key == prefix + name
            assert sum(n.key == field for n in obj.value) == 1
            assert w.test(child(obj, field).value, actor) == (phase == 3), (folder, name, phase)
    w = Protocol()
    w.g[CP + "integrity"] = 10
    w.months(23)
    assert w.g[CP + "phase"] == 1
    w.months()
    assert w.g[CP + "phase"] == 4 and not any(w.can("member", c) for c in w.nodes)


def play(w, initiator, target, kind="dp_conquer_state"):
    w.scopes.update(initiator=initiator, target=target)
    w.facts["play"]["play"] = kind
    w.hook("diplomatic_play_started", "play")


def breach():
    w = Protocol()
    c = "WNZ"
    play(w, c, "outside0", "dp_independence")
    assert not w.vars[c][CP + "breach_count"]
    play(w, c, "outside0")
    assert (w.g[CP + "integrity"], w.g[CP + "awakening"]) == (75, 3)
    assert w.mods[c][CP + "breach_penalty"] == 36 and w.vars[c][CP + "breach_window"] == 120
    assert w.facts["WHY"]["relations"][c] == -30
    w.choose(105, "a", c)
    repeat = deepcopy(w)
    w.months(35)
    assert not any("sanctuary" in key for key in w.mods[c]) and not w.can("can_archive_sync", c)
    w.months()
    assert CP + "dormant_sanctuary_high" in w.mods[c] and CP + "breach_penalty" not in w.mods[c]
    w.months(84)
    assert not w.vars[c][CP + "breach_count"]
    play(repeat, c, "WHY")
    assert not repeat.can("member", c) and repeat.mods[c][CP + "expelled_stigma"] == 48
    assert repeat.vars[c][CP + "exited_forever"] and ("ffpa_cp.106", c) in repeat.events
    assert not repeat.g[CP + "deterrence_months"] and CP + "breach_penalty" not in repeat.mods[c]
    assert (repeat.g[CP + "integrity"], repeat.g[CP + "awakening"]) == (65, 6)


def exit_rules():
    w = Protocol()
    c = "WGL"
    f = w.facts[c]
    f["gdp"] = 25000000
    w.g[CP + "months_elapsed"] = 119
    assert not w.can("can_voluntary_exit", c)
    w.run(CP + "execute_exit", c)
    assert w.can("member", c)
    w.g[CP + "integrity"] = 49
    assert w.can("can_voluntary_exit", c)
    w.g.update(ffpa_cp_integrity=85, ffpa_cp_months_elapsed=120)
    for key in ("is_at_war", "in_default"):
        f[key] = True
        assert not w.can("can_voluntary_exit", c)
        f[key] = False
    w.mods[c]["declared_bankruptcy"] = 1
    assert not w.can("can_voluntary_exit", c)
    del w.mods[c]["declared_bankruptcy"]
    f["gdp"] -= 1
    assert not w.can("can_voluntary_exit", c)
    f["country_rank"] = 2
    assert w.can("can_voluntary_exit", c)
    f["country_rank"] = 1
    w.state(c, "SECOND", False)
    for law in ("law_isolationism", "law_closed_borders"):
        f["laws"] = {"law_type:" + law}
        assert not w.can("can_voluntary_exit", c)
    f["laws"].clear()
    assert not w.test(body("scripted_triggers", "ffpa_sc_eligible"), c)
    w.press("exit", c)
    assert w.test(body("scripted_triggers", "ffpa_sc_eligible"), c)
    assert w.g["ffpa_sc_eligible_tech_count"] == 2 and c not in w.involved[PUBLIC]
    assert w.mods[c] == {CP + "severance_shock": 60} and w.vars[c][CP + "exited_forever"]
    assert (w.g[CP + "integrity"], w.g[CP + "awakening"]) == (73, 5)
    assert w.facts["WHY"]["relations"][c] == -40
    w.hook("game_started")
    w.run(CP + "register_node", c, TIER="2", STANCE="1")
    assert not w.can("member", c)
    w.facts["WAK"].update(is_subject=True, overlord="outside0")
    w.hook("become_subject", "WAK")
    assert not w.can("member", "WAK")


def deterrence():
    w = Protocol()
    play(w, "outside0", "WNZ")
    assert (w.g[CP + "integrity"], w.g[CP + "awakening"]) == (79, 5)
    assert w.g[CP + "deterrence_target"] == "WNZ" and w.g[CP + "deterrence_months"] == 24
    assert {c for key, c in w.events if key == "ffpa_cp.107"} == set(w.nodes) - {"WNZ"}
    w.choose(107, "a", "WHY")
    assert w.mods["WNZ"][CP + "deterrence_support"] == 24
    w.run(CP + "send_support", "WHY")
    assert w.vars["WHY"][CP + "contribution_points"] == 20 and w.vars["WHY"]["cash"] == -20000
    play(w, "outside0", "WAK")
    assert w.g[CP + "deterrence_target"] == "WNZ" and w.g[CP + "awakening"] == 5
    assert CP + "attacked_recently" in w.vars["WAK"]
    w.months(17)
    assert w.g[CP + "awakening_breach_cd"] == 1
    w.months()
    s = w.facts["WAK"]["states"].pop()
    w.facts[s]["owner"] = "outside0"
    w.facts["outside0"]["states"].append(s)
    before = w.g[CP + "awakening"]
    w.hook("state_owner_change", s)
    assert w.g[CP + "deterrence_target"] == "WAK" and w.g[CP + "awakening"] == before + 5
    w.months(24)
    assert CP + "deterrence_target" not in w.g and CP + "aid_offer" not in w.vars["WHY"]


def summit():
    w = Protocol()
    w.g.update(ffpa_cp_awakening=59.9, ffpa_cp_months_elapsed=239)
    w.months()
    assert w.g[CP + "phase"] == 2 and w.g[CP + "fracture_months"] == 0
    lobby = deepcopy(w)
    lobby.facts["WPX"]["is_ai"] = True
    lobby.run(CP + "refresh_views")
    lobby.press("lobby", "WNZ")
    assert CP + "lobby_2" in lobby.vars["WPX"] and lobby.vars["WPX"][CP + "stance"] == 3 and lobby.vars["WNZ"][CP + "contribution_points"] == 12
    assert lobby.vars["WNZ"][CP + "lobby_cd"] == 12
    w.press("stance_2", "WUY")
    for month in range(1, 60):
        w.months()
        if month in (6, 18, 30, 42):
            event = "ffpa_cp." + str(101 + month // 12)
            assert w.events.count((event, "WNZ")) == 1
        assert w.g[CP + "phase"] == 2
        assert isclose(w.g[CP + "awakening"], 60 + 40 * month / 60)
    w.months()
    assert w.g[CP + "phase"] == 3 and w.g[CP + "awakening"] == 100
    assert w.notifications.count(("ffpa_cp_fracture", "WNZ")) == 1
    assert w.g[CP + "route"] == 2 and w.events.count(("ffpa_cp.100", "WNZ")) == 1

    # Tied at seven each. The third route uses two cores and three peripheral votes.
    w = Protocol()
    routes = [2, 1, 3, 2, 1, 3, 2, 1, 2, 1, 3, 3, 3]
    for c, route in zip(w.nodes, routes):
        w.vars[c][CP + "stance"] = route
    w.g.update(ffpa_cp_phase=2, ffpa_cp_fracture_months=59, ffpa_cp_months_elapsed=299)
    w.months()  # Publish the reserve ballot and scores through the real first vote.
    assert [w.g[CP + f"votes_{i}"] for i in (1, 2, 3)] == [7, 7, 7]
    assert w.g[CP + "route"] == 0 and CP + "reconsidering" in w.g
    for c in w.nodes:
        if w.vars[c][CP + "stance"] == 3:
            w.press("strategy", c)
            w.press("stance_2", c)
    w.months(12)
    assert w.g[CP + "route"] == 2 and w.g[CP + "runoff_2"] == 14
    w.choose(108, "b", "WUY")
    assert w.mods["WUY"][CP + "severance_shock_summit"] == 24

    for route in (1, 3):
        w = Protocol()
        w.g[CP + "integrity"] = 34
        dissent = ["WNZ", "WHY", "WMN", "WMG", "WGL"]
        for c in w.nodes:
            w.facts[c]["is_ai"] = True
        w.summit(route, dissent)
        assert all(w.number(CP + "ai_dissent_score", c) >= 90 for c in dissent)
        exits = set(w.global_lists[CP + "exited_members"])
        assert len(exits) == w.g[CP + "summit_exits"] == 2 and exits <= set(dissent[2:])
        assert not any(event[0] == "ffpa_cp.108" for event in w.events)
        for c in exits:
            assert w.mods[c][CP + "severance_shock_summit"] == 24
            for retained in set(w.nodes) - exits:
                assert w.truces[frozenset((c, retained))] == 60
        assert [w.g[CP + f"votes_{i}"] for i in (1, 2, 3)] == ([14, 0, 7] if route == 1 else [7, 0, 14])


def establish_compact(w):
    for i in range(3):
        w.facts[f"outside{i}"]["country_rank"] = 2
    w.run(SC + "count_founders")
    assert w.g["ffpa_sc_eligible_tech_count"] == 8 and w.g["ffpa_sc_eligible_major_count"] == 3
    w.run(SC + "found", "outside0")
    assert w.g["ffpa_sc_founded"] and w.g["ffpa_sc_credibility"] == 60
    assert not any(("ffpa_sc.101", c) in w.events for c in w.nodes)
    w.vars["outside0"]["ffpa_sc_council_member"] = 1


def hegemony():
    w = Protocol(outsiders=8)
    establish_compact(w)
    assert w.g[CP + "awakening"] == 5 and w.vars[PUBLIC][CP + "awakening_bar"] == 5
    w.run(CP + "on_compact_founded", "outside0")
    assert w.g[CP + "awakening"] == 5
    w.summit(1)
    c = "WNZ"
    assert w.vars["outside0"][CP + "compact_alert"]
    w.choose(109, "a", c)
    assert w.facts["outside0"]["relations"][c] == -25
    assert CP + "awakened_reclamation" in w.mods[c]
    w.press("mandate", c)
    assert w.facts[w.number("power_bloc", c)]["identity"] == "identity_ffpa_cp_hegemony"
    w.months()
    assert w.events.count(("ffpa_cp.109", c)) == 1
    s = w.state(c, "FOREIGN")
    w.months()
    assert w.vars[c][CP + "overextension"] == 6
    w.facts[c]["infamy"] = 50
    w.months()
    assert w.vars[c][CP + "overextension"] == 7.5
    w.facts[s]["is_incorporated"] = True
    w.facts[c]["infamy"] = 49
    w.months()
    assert w.vars[c][CP + "overextension"] == .5
    prefix = CP + "overextension_"
    for value, tier in ((24, 0), (25, 1), (50, 2), (60, 2), (61, 2), (75, 3), (74, 2), (49, 1), (24, 0)):
        w.vars[c][CP + "overextension"] = value
        w.run(CP + "sync_overextension", c)
        penalties = {k for k in w.mods[c] if k.startswith(prefix)}
        assert penalties == ({prefix + str(tier)} if tier else set())
        if value == 60:
            assert ("ffpa_cp.111", c) not in w.events
    assert w.events.count(("ffpa_cp.111", c)) == 1
    delayed = Protocol(outsiders=8)
    delayed.summit(1)
    establish_compact(delayed)
    assert delayed.events.count(("ffpa_cp.109", c)) == 1


def convergence():
    succession = Protocol()
    succession.summit(2)
    succession.g[CP + "awakening_months"] = 23
    assert not succession.can("can_form_bloc", "WHY")
    succession.months()
    assert succession.can("can_form_bloc", "WHY") and not succession.can("can_form_bloc", "WUY")
    w = Protocol()
    for c in w.nodes:
        w.facts[c]["is_ai"] = c not in ("WHY", "WIS")
    w.summit(2)
    w.facts["WNZ"]["bloc"] = "foreign"
    w.facts["WPT"]["bloc"] = "foreign"
    w.facts["WPT"]["subjects"] = ["outside0"]
    w.facts["WPT"]["cultures"].add("extra_culture")
    w.months()
    leader = w.g[CP + "bloc_leader"]
    bloc = w.number("power_bloc", leader)
    assert leader == "WNZ" and w.facts[bloc]["identity"] == "identity_ffpa_cp_directorate"
    assert w.number("power_bloc", "WPT") == bloc and not w.number("power_bloc", "WHY")
    allowed = child(definitions("power_bloc_identities")[w.facts[bloc]["identity"]], "can_join").value
    assert not w.test(allowed, "outside0")
    w.facts["outside0"]["overlord"] = leader
    assert w.test(allowed, "outside0")
    w.facts["outside0"]["overlord"] = "WPT"
    assert w.events.count(("ffpa_cp.110", "WHY")) == 1
    w.choose(110, "a", "WHY")
    w.choose(110, "a", "WIS")
    w.months(35)
    assert w.g[CP + "bloc_months"] == 35 and not w.can("convergence_ready", leader)
    w.facts[bloc]["cohesion"] = 69
    w.months()
    assert w.g[CP + "bloc_months"] == 36 and not w.g[CP + "convergence_progress"]
    w.facts[bloc]["cohesion"] = 70
    assert w.can("convergence_ready", leader)
    for level, gain in enumerate((2, 2.5, 3.3), 1):
        w.facts[bloc]["principle"] = f"principle_ffpa_cp_convergence_{level}"
        assert isclose(w.number(CP + "convergence_gain", leader), gain)
    w.g[CP + "convergence_progress"] = 99
    w.run(CP + "launch_grand_convergence", leader)
    assert CP + "consultation" not in w.g
    w.months()
    assert w.g[CP + "convergence_progress"] == 100 and not w.absorbed
    assert {c for event, c in w.events if event == "ffpa_cp.112"} == {"WHY", "WIS"}
    timeout, counter, cancelled = deepcopy(w), deepcopy(w), deepcopy(w)
    # An allied player who disconnects after recording independence must also survive.
    switched = deepcopy(w)
    switched.choose(112, "a", "WHY")
    switched.facts["WHY"]["is_ai"] = True
    switched.choose(112, "b", "WIS")
    assert switched.g[CP + "unified"] and "WHY" not in switched.absorbed and "WIS" not in switched.absorbed
    assert switched.vars["WIS"][CP + "exited_forever"]
    cancelled.facts[bloc]["cohesion"] = 69
    cancelled.months()
    assert CP + "consultation" not in cancelled.g and not cancelled.absorbed
    w.choose(112, "a", "WHY")
    assert not w.absorbed
    w.choose(112, "a", "WIS")
    assert set(w.absorbed) == set(w.nodes) - {"WHY", "WIS", leader}
    assert set(w.global_lists[CP + "incorporated_tags"]) == {"flag:" + c for c in w.absorbed}
    assert w.facts[leader]["cultures"] == {"culture_" + c for c in [*w.absorbed, leader]} | {"extra_culture"}
    assert w.facts["outside0"]["overlord"] == leader
    assert w.g[CP + "unified"] == 1 and w.number("c:CTY", None) == leader
    assert w.mods[leader][CP + "federation_birth"] == 120
    assert {c for event, c in w.events if event == "ffpa_cp.200"} == set(w.countries)
    timeout.months(3)
    assert timeout.g[CP + "unified"] and timeout.absorbed == w.absorbed
    threshold = counter.g[CP + "bid_threshold"]
    assert isclose(threshold, .85 * counter.vars[leader][CP + "standing_cached"])
    counter.vars["WHY"][CP + "standing_cached"] = threshold - .01
    assert not counter.can("can_counterbid", "WHY")
    counter.vars["WHY"][CP + "standing_cached"] = threshold
    counter.choose(112, "c", "WHY")
    assert not counter.absorbed
    counter.vars["WIS"][CP + "standing_cached"] = threshold + 1
    counter.choose(112, "c", "WIS")
    assert counter.g[CP + "federation"] == "WIS" and "WHY" not in counter.absorbed
    assert counter.mods["WIS"][CP + "bid_cost"] == 60 and CP + "bid_cost" not in counter.mods["WHY"]


def integration():
    w = Protocol(outsiders=8)
    establish_compact(w)
    w.vars["WGL"]["ffpa_sc_leave_cooldown_months"] = 50
    w.summit(3, {"WIS"})
    assert w.g["ffpa_sc_credibility"] == 70
    for c in w.nodes:
        assert not w.can("member", c) and w.test(body("scripted_triggers", "ffpa_sc_eligible"), c)
        assert w.mods[c][CP + "awakened_integration"] == 120
        assert w.vars[c]["ffpa_sc_invited_epoch"] == w.g["ffpa_sc_epoch"]
    assert ("ffpa_cp.113", "WIS") not in w.events
    w.choose(108, "a", "WIS")
    assert w.events.count(("ffpa_cp.113", "WIS")) == 1
    w.choose(113, "a", "WGL")
    assert w.vars["WGL"]["ffpa_sc_membership"] and not w.vars["WGL"]["ffpa_sc_leave_cooldown_months"]
    w.choose(113, "b", "WIS")
    w.run(SC + "init_country", "WIS")
    w.run(SC + "country_tick", "WIS")
    assert ("ffpa_sc.117", "WIS") not in w.events
    w.months(35)
    assert w.g[CP + "phase"] == 3
    w.months()
    assert w.g[CP + "phase"] == 4 and not w.involved[PUBLIC]
    w = Protocol(western=False, outsiders=0)
    ready = body("scripted_triggers", SC + "founding_ready")
    assert not w.g["ffpa_sc_eligible_tech_count"] and not w.test(ready)
    w.summit(3)
    assert w.g["ffpa_sc_eligible_tech_count"] == 12 and w.test(ready)
    for i, c in enumerate(w.nodes):
        w.facts[c]["has_technology_researched"] = i < 7
    w.run(SC + "count_founders")
    assert not w.test(ready)
    w.facts[w.nodes[7]]["has_technology_researched"] = True
    w.facts["WUY"]["country_rank"] = 1
    w.run(SC + "count_founders")
    assert not w.test(ready)
    w.facts["WUY"]["country_rank"] = 2
    w.run(SC + "count_founders")
    assert w.test(ready) and w.g["ffpa_sc_eligible_tech_count"] == 8 and w.g["ffpa_sc_eligible_major_count"] == 3


def revision_clock():
    for powers, expected in enumerate((300, 284, 269, 255, 255)):
        w = Protocol(outsiders=powers)
        for i in range(powers):
            w.facts[f"outside{i}"]["country_rank"] = 3
        w.months(expected-1)
        assert w.g[CP + "phase"] == 1 and w.g[CP + "awakening"] < 60
        w.months()
        assert w.g[CP + "phase"] == 2 and w.g[CP + "awakening"] == 60
        assert w.g[CP + "months_elapsed"] == expected
    w = Protocol()
    for compliance, rate in [(65, .04), (64, .06), (35, .06), (34, .10)]:
        w.g[CP + "integrity"] = compliance
        assert isclose(w.number(CP + "awakening_drift", None), rate)
    w.g.update(ffpa_cp_months_elapsed=238, ffpa_cp_awakening=99)
    w.months()
    assert w.g[CP + "phase"] == 1 and w.g[CP + "awakening"] == 60
    w.months()
    assert w.g[CP + "phase"] == 2 and not w.can("can_catalyze_awakening", "WNZ")
    w.g.update(ffpa_sc_founded=1, ffpa_sc_member_count=8)
    w.run(CP + "on_compact_founded")
    play(w, "outside0", "WHY")
    assert w.g[CP + "awakening"] == 60
    w.months()
    assert isclose(w.g[CP + "awakening"], 60+40/60)
    w = Protocol()
    w.g[CP + "months_elapsed"] = 299
    w.months()
    assert w.g[CP + "phase"] == 2 and w.g[CP + "awakening"] == 60
    w = Protocol()
    w.g.update(ffpa_cp_months_elapsed=299, ffpa_cp_integrity=10, ffpa_cp_low_integrity_months=23)
    w.months()
    assert w.g[CP + "phase"] == 4
    # An ongoing old negotiation has a live clock but no history or scores.
    w = Protocol()
    w.g.update(ffpa_cp_phase=2, ffpa_cp_fracture_months=48, ffpa_cp_awakening=98)
    del w.vars["WNZ"][CP + "origin"]
    w.months()
    assert w.vars["WNZ"][CP + "origin"] == 2 and w.g[CP + "fracture_months"] == 49
    assert not any(e[0] in {f"ffpa_cp.{i}" for i in range(101, 105)} for e in w.events)
    assert w.vars["WNZ"][CP + "partners"] == 0


def pressure_window():
    w = Protocol()
    play(w, "outside0", "WNZ")
    w.months()
    for c in ("WIS", "WPX", "WGL"):
        play(w, c, "outside0")
    before = w.g[CP + "awakening"]
    w.g[CP + "integrity"] = 40
    w.press("exit", "WHY")
    assert isclose(w.g[CP + "awakening"], before + 1) and w.g[CP + "integrity"] == 28
    w.months(34)
    before = w.g[CP + "awakening"]
    play(w, "outside0", "WPT")
    assert isclose(w.g[CP + "awakening"], before) and CP + "attacked_recently" in w.vars["WPT"]
    loaded = deepcopy(w)
    loaded.hook("game_started")
    loaded.months()
    before = loaded.g[CP + "awakening"]
    for c in ("WWA", "WTS"):
        play(loaded, c, "outside0")
    # Only the first five points have expired.
    assert isclose(loaded.g[CP + "awakening"], before + 5)


def economic_ties():
    w = Protocol(outsiders=3)
    c = "WIS"
    w.g[CP + "months_elapsed"] = 228
    for i in range(3):
        other = f"outside{i}"
        treaty = "treaty_" + other
        w.facts[c].setdefault("any_scope_treaty", []).append(treaty)
        w.facts[other].update(any_scope_treaty=[treaty], relations={c: 50})
        w.facts[treaty].update(parties={c, other}, any_scope_article=["trade", "invest"] if not i else ["invest"])
    w.facts["trade"]["has_type"] = "trade_privilege"
    w.facts["invest"]["has_type"] = "foreign_investment_rights"
    w.facts["outside1"]["relations"][c] = 49
    w.facts["outside2"]["is_subject"] = True
    w.months(11)
    assert w.vars[c][CP + "partners"] == 0
    w = deepcopy(w)
    w.hook("game_started")
    w.months()
    assert w.vars[c][CP + "partners"] == 1
    w.run(CP + "snapshot")
    assert w.vars[c][CP + "facts_3"] == 11
    w.facts["outside0"]["relations"][c] = 49
    w.facts["outside1"]["relations"][c] = 50
    w.facts["outside2"]["is_subject"] = False
    w.facts["outside2"]["is_country_type"] = True
    w.months()
    assert w.vars[c][CP + "partners"] == 0
    w.facts["outside0"]["relations"][c] = 50
    w.facts["outside2"]["is_country_type"] = False
    w.months(11)
    assert w.vars[c][CP + "partners"] == 1
    w.months()
    assert w.vars[c][CP + "partners"] == 3 and not w.vars["WPT"][CP + "partners"]
    w.g.update(ffpa_sc_founded=1, ffpa_sc_member_count=2)
    w.facts[c]["laws"].update(["law_type:law_free_trade", "law_type:law_no_migration_controls"])
    w.run(CP + "snapshot")
    assert w.vars[c][CP + "facts_3"] == 32
    play(w, "outside1", c)
    w.g["ffpa_sc_member_count"] = 1
    w.facts[c]["laws"] = {"law_type:law_isolationism", "law_type:law_closed_borders"}
    w.run(CP + "snapshot")
    assert w.vars[c][CP + "facts_3"] == -8


def national_scores():
    w = Protocol()
    strong, weak, middle = "WNZ", "WHY", "WIS"
    w.facts[strong]["prestige"] = 1200
    w.facts[weak]["prestige"] = 1000
    w.facts[strong]["army_power_projection"] = 125
    w.facts[weak]["army_power_projection"] = 34
    w.facts[middle]["army_power_projection"] = 35
    w.facts["WPX"]["army_power_projection"] = 126
    play(w, "outside0", weak)
    play(w, "outside0", strong)
    w.choose(107, "a", "WIS")
    w.facts[strong, "army"]["is_powerful"] = True
    w.facts["WUY"]["relations"] = {weak: 50}
    w.facts[middle]["relations"] = {weak: 50}
    w.run(CP + "snapshot")
    def facts(c):
        return tuple(w.vars[c][CP + f"facts_{i}"] for i in (1, 2, 3))
    assert facts(strong) == (30, 5, -12) and facts(weak) == (-1, 36, -12)
    assert facts(middle) == (0, 0, 0)
    assert w.vars[strong][CP + "score_2"] == 13 and w.vars[weak][CP + "score_2"] == 45
    w.facts[strong]["in_default"] = True
    w.vars[strong][CP + "breach_window"] = 61
    w.run(CP + "snapshot")
    assert facts(strong) == (20, 9, -12)
    w.months(18)
    play(w, "outside0", weak)
    w.choose(107, "a", middle)
    w.run(CP + "snapshot")
    assert facts(middle)[1] == 0  # Two shipments to one recipient.
    w.months(18)
    play(w, "outside0", "WPX")
    w.choose(107, "a", middle)
    w.run(CP + "snapshot")
    assert facts(middle)[1] == 6
    w.months(24)
    w.run(CP + "snapshot")
    assert facts(strong) == (-2, 4, 0) and facts(weak)[1] == 36
    w.months(18)
    w.run(CP + "snapshot")
    assert facts(middle)[1] == 0 and facts(weak)[1] == 10
    # Losing a later acquisition or retaining a foothold gives no territorial bonus.
    for region in ("NEW", "ICELAND"):
        w.state("outside0", region, False)
    w.run(CP + "snapshot")
    assert facts(middle)[:2] == (0, 0)
    state = w.facts[middle]["states"].pop()
    w.facts[state]["owner"] = "outside0"
    w.run(CP + "snapshot")
    assert facts(middle)[:2] == (10, 4)
    w.state(middle, "ICELAND", False)
    w.g[CP + "integrity"] = 34
    w.run(CP + "snapshot")
    assert facts(middle)[:2] == (0, -8)


def delegation_reviews():
    w = Protocol()
    first, second, neutral = "WNZ", "WHY", "WIS"
    for c in w.nodes:
        w.facts[c].update(is_ai=True, influence=0)
    w.facts[first].update(army_power_projection=500)
    w.g.update(ffpa_cp_months_elapsed=239, ffpa_cp_awakening=60)
    play(w, "outside0", first)
    w.months(7)
    assert w.vars[first][CP + "pending"] == 1 and w.vars[first][CP + "stance"] == 2
    w = deepcopy(w)
    w.hook("game_started")
    w.months(6)
    assert w.vars[first][CP + "stance"] == 1 and w.vars[first][CP + "stance_cd"] == 12
    assert w.vars[neutral][CP + "score_2"] == 5  # The first seat moved after the snapshot.
    w.months(6)
    assert w.vars[neutral][CP + "score_2"] == 2 and w.vars[neutral][CP + "score_1"] == 3
    assert CP + "pending" not in w.vars[first]
    assert w.vars[second][CP + "stance"] == 2
    w.vars[neutral].update(ffpa_cp_leader=2, ffpa_cp_margin=8)
    w.run(CP + "ai_align", neutral)
    assert w.vars[neutral][CP + "pending"] == 2
    w.vars[neutral][CP + "margin"] = 7
    w.run(CP + "ai_align", neutral)
    assert CP + "pending" not in w.vars[neutral]
    w.vars[neutral][CP + "margin"] = 8
    w.run(CP + "ai_align", neutral)
    w.vars[neutral][CP + "leader"] = 1
    w.run(CP + "ai_align", neutral)
    assert w.vars[neutral][CP + "stance"] == 3 and w.vars[neutral][CP + "pending"] == 1
    w.run(CP + "ai_align", neutral)
    assert w.vars[neutral][CP + "stance"] == 1 and CP + "pending" not in w.vars[neutral]
    w.vars[neutral].update(ffpa_cp_leader=0, ffpa_cp_pending=2)
    w.run(CP + "ai_align", neutral)
    assert CP + "pending" not in w.vars[neutral]


def lobbying():
    w = Protocol()
    w.g.update(ffpa_cp_months_elapsed=239, ffpa_cp_awakening=60)
    w.months()
    for c in ("WHY", "WPX", "WGL", "WPT"):
        w.facts[c]["is_ai"] = True
        w.vars[c].update(ffpa_cp_best=12, ffpa_cp_score_2=10)
    w.vars["WHY"].update(ffpa_cp_stance=1, ffpa_cp_score_2=12)
    w.vars["WPT"][CP + "score_2"] = 3
    w.run(CP + "refresh_views")
    # Ignore the second seat and prefer the smaller gap, then the higher rank.
    assert w.vars["WNZ"][CP + "lobby_pick"] == "WGL"
    stale = deepcopy(w)
    stale.vars["WGL"][CP + "stance"] = 2
    stale.run(CP + "lobby_node", "WNZ")
    assert not stale.vars["WNZ"][CP + "lobby_cd"] and CP + "lobby_cost" not in stale.mods["WNZ"]
    w.press("lobby", "WNZ")
    assert w.vars["WGL"][CP + "stance"] == 3 and not w.vars["WGL"][CP + "stance_cd"]
    assert w.mods["WNZ"][CP + "lobby_cost"] == 12
    assert w.vars["WWA"][CP + "lobby_pick"] == "WPX"
    w.run(CP + "snapshot")
    assert w.vars["WGL"][CP + "score_2"] - w.vars["WPX"][CP + "score_2"] == 8
    assert w.vars["WPT"][CP + "lobby_cd"] == 0
    w.months(24)
    assert CP + "lobby_2" not in w.vars["WGL"]
    # AI sponsor needs both a ten-point lead and a target within eight.
    w = Protocol()
    w.g.update(ffpa_cp_phase=2, ffpa_cp_fracture_months=11)
    w.facts["WNZ"].update(is_ai=True, influence=100, in_default=True)
    w.facts["WIS"].update(is_ai=True, influence=0)
    w.vars["WIS"][CP + "archive_cd"] = 12
    w.vars["WNZ"][CP + "received_aid"] = 1
    w.months()
    assert w.vars["WNZ"][CP + "lobby_cd"] == 12 and CP + "lobby_2" in w.vars["WIS"]
    assert w.vars["WIS"][CP + "stance"] == 3
    w.vars["WIS"].pop(CP + "lobby_2")
    w.vars["WIS"].update(ffpa_cp_best=15, ffpa_cp_score_2=6)
    w.run(CP + "pick_lobby", "WNZ")
    assert CP + "lobby_pick" not in w.vars["WNZ"]


def consultation_choices():
    def available(number):
        options = [n for n in EVENTS[f"ffpa_cp.{number}"].value if n.key == "option"]
        result = []
        for option in options:
            chance = child(option, "ai_chance")
            assert child(chance, "base").value == "0"
            modifier, = [x for x in chance.value if x.key == "modifier"]
            assert child(modifier, "add").value == "100"
            if w.test(child(modifier, "trigger").value, c):
                result.append(child(option, "name").value[-1])
        return "".join(result)

    w = Protocol()
    c = "WNZ"
    w.g.update(ffpa_cp_months_elapsed=239, ffpa_cp_awakening=60)
    w.months(7)
    assert available(101) == "a" and available(103) == "a"
    w.facts[c]["in_default"] = True
    assert available(101) == "b"
    w.vars[c][CP + "partners"] = 1
    assert available(101) == "c" and available(103) == "b"
    w.vars[c].update(ffpa_cp_force_band=2, ffpa_cp_attacked_recently=1)
    assert available(101) == "b"
    w.facts[c]["in_default"] = False
    w.vars[c].update(ffpa_cp_score_1=5, ffpa_cp_score_2=5, ffpa_cp_score_3=2, ffpa_cp_best=5)
    assert available(102) == available(104) == "ab"
    for i, routes in enumerate(("213", "123", "23", "123")):
        n = 101 + i
        if i:
            w.months(12)
        for label, route in zip("abc", routes):
            trial = deepcopy(w)
            before = trial.g[CP + "integrity"]
            trial.choose(n, label, c)
            assert trial.vars[c][CP + f"opinion_{n}"] == int(route)
            assert trial.expiry[c, CP + f"opinion_{n}"] == trial.date + 24
            assert trial.vars[c][CP + "stance"] == 2 and not trial.vars[c][CP + "stance_cd"]
            assert trial.g[CP + "awakening"] == w.g[CP + "awakening"]
            assert isclose(trial.g[CP + "integrity"] - before,
                           {"101a": .25, "102a": .25, "102b": .25, "102c": -.25, "103a": .25}.get(str(n)+label, 0))
        w.choose(n, "a", c)
    assert CP + "opinion_102" not in w.vars[c]
    w.vars[c].update(ffpa_cp_opinion_101=1, ffpa_cp_opinion_102=1)
    w.run(CP + "snapshot")
    assert w.vars[c][CP + "score_1"] == w.vars[c][CP + "facts_1"] + 4


def dual_majority():
    def ballot(routes, western=True, equal=False):
        w = Protocol(western)
        assert len(routes) == len(w.nodes)
        for c, vote in zip(w.nodes, routes):
            w.vars[c][CP + "stance"] = int(vote)
            if equal:
                w.vars[c][CP + "tier"] = 2
        w.g.update(ffpa_cp_phase=2, ffpa_cp_fracture_months=59, ffpa_cp_months_elapsed=299)
        w.months()
        return w

    # Seven cores supply 14/21 votes but fewer than 60 percent of members.
    w = ballot("3333333122222")
    assert w.g[CP + "phase"] == 2 and w.g[CP + "parity_members"] == 7
    # Eight countries with only 11 votes also fail.
    w = ballot("3331112233333")
    assert w.g[CP + "phase"] == 2 and w.g[CP + "votes_3"] == 11
    assert ballot("3333331233112").g[CP + "route"] == 3  # 14 and 8, both exactly sufficient
    assert ballot("333333331122", False, True).g[CP + "route"] == 3
    w = ballot("111111222333", False, True)
    assert w.g[CP + "phase"] == 2  # 12/24 including the first seat
    assert ballot("111111122333", False, True).g[CP + "route"] == 1
    # Recreate the 2095 save's 8/6/10 tally. The presiding parity voter
    # breaks a 12/12 tie according to their own reserve, never a half vote.
    base = ballot("333331111222", False, True)
    assert [base.g[CP + f"votes_{i}"] for i in (1, 2, 3)] == [8, 6, 10]
    assert base.g[CP + "phase"] == 2 and CP + "reconsidering" in base.g
    assert not any(e[0] == "ffpa_cp.100" for e in base.events)
    base = deepcopy(base)
    base.hook("game_started")
    base.months(11)
    assert base.notifications.count(("ffpa_cp_reconsider", "WNZ")) == 1
    assert base.g[CP + "route"] == 0 and base.can("sealed")
    for choices, expected in [("12222", 2), ("11222", 1), ("21122", 2), ("11122", 1)]:
        w = deepcopy(base)
        for c, vote in zip(w.nodes, choices):
            w.press("strategy", c)
            w.press("stance_" + vote, c)
            assert w.vars[c][CP + "stance"] == 3 and not w.vars[c][CP + "stance_cd"]
        w.months()
        assert w.g[CP + "route"] == expected and w.g[CP + "phase"] == 3
        assert w.g[CP + "runoff_1"] == 8 + choices.count("1") * 2
        assert w.g[CP + "runoff_1"] + w.g[CP + "runoff_2"] == 24
        assert [w.g[CP + f"votes_{i}"] for i in (1, 2, 3)] == [8, 6, 10]
        assert w.events.count(("ffpa_cp.100", "WNZ")) == 1
        assert not any(e[0] in {f"ffpa_cp.{i}" for i in range(101, 105)} for e in w.events)
        w.hook("monthly_pulse")
        w.run(CP + "resolve_summit")
        assert w.events.count(("ffpa_cp.100", "WNZ")) == 1
    for c in base.nodes[5:8]:
        base.press("stance_3", c)
    base.months()
    assert base.g[CP + "route"] == 3 and CP + "runoff_1" not in base.g


def option_presentation():
    from compact_v2_loc_manifest import compact_locale

    def visible(nodes):
        for item in nodes:
            if item.key == "hidden_effect":
                continue
            yield item
            if isinstance(item.value, list):
                yield from visible(item.value)

    for lang in ("english", "simp_chinese"):
        loc = compact_locale(lang)
        for number in range(101, 115):
            event = EVENTS[f"ffpa_cp.{number}"]
            for option in (n for n in event.value if n.key == "option"):
                name = child(option, "name").value
                shown = list(visible(option.value))
                hints = [n.value for n in shown if n.key == "custom_tooltip" and isinstance(n.value, str)]
                assert all(loc[k].strip() and "\\n" not in loc[k] for k in hints), name
                assert not {"change_variable", "set_variable", "remove_variable"} & {n.key for n in shown}
                if number == 104:
                    assert sum(n.key == "add_loyalists" for n in shown) == (2 if name.endswith(".b") else 1)
                if number == 109 or name in ("ffpa_cp.103.a", "ffpa_cp.111.a", "ffpa_cp.111.b"):
                    assert sum(n.key == "add_modifier" for n in shown) == 1
                if number == 114:
                    assert hints == ["ffpa_cp.114.cost_tt", name + "_tt", name + "_tt_2"]
                    assert all(amount in loc[hints[0]] for amount in ("0.1%", "£1,000", "£100,000"))
                    assert "15" in loc[hints[1]] and "36" in loc[hints[2]]
                    assert "0.1%" not in loc["ffpa_cp.114.f"]
                    assert sum(n.key == "ffpa_cp_do_archive_sync" for n in shown) == 1
    for effect in ("do_archive_sync", "send_support"):
        shown = list(visible(definitions("scripted_effects")[CP + effect].value))
        for command in ("add_treasury", "add_modifier"):
            assert sum(n.key == command for n in shown) == 1, (effect, command)


if __name__ == "__main__":
    scenarios = (bootstrap, colony, sanctuary, breach, exit_rules, deterrence,
                 summit, hegemony, convergence, integration, defensive_strategy,
                 revision_clock, pressure_window, economic_ties, national_scores,
                 delegation_reviews, lobbying, consultation_choices, dual_majority, option_presentation)
    for index, scenario in enumerate(scenarios, 1):
        scenario()
        print(f"PASS {index}/{len(scenarios)} {scenario.__name__}")
