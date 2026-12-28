"""Run the actual headquarters track."""
from collections import defaultdict
import re

import compact_v2_simulation as sim
from compact_script import ROOT, child, parse, walk
from compact_v2_loc_manifest import locale

V = "ffpa_sc_v2_"
HQ = ("recon_bank", "academy", "health", "maritime")


class Ballot(sim.World):
    """Supply engine facts and capture scopes at the midpoint event."""
    def __init__(self, slots=3, hq=1):
        super().__init__()
        self.g.update(ffpa_sc_epoch=7, ffpa_sc_founded=1, ffpa_sc_age_months=12,
                      ffpa_sc_regular_round=39, ffpa_sc_ballot_open=1,
                      ffpa_sc_emergency_ballot_open=1, ffpa_sc_chair_ballot_open=1)
        for kind in HQ:
            self.g[f"ffpa_sc_hq_{kind}_term_months"] = 0
            self.callbacks.add(V + "read_pm_" + kind)
        for i, (country, weight) in enumerate(zip(
                ("A", "B", "C", "D", "swing", "small", "tiny", "player"),
                (120, 100, 80, 60, 44, 16, 15, 150))):
            self.countries.append(country)
            self.facts[country].update(
                capital=country + "_capital", is_ai=country != "player", ffpa_sc_eligible=True,
                is_revolutionary=False, is_secessionist=False, has_technology_researched=i < 4,
                ffpa_sc_v2_major=i < 4, in_default=False, government=set(), total_export_value=50000, gdp=10**9, scaled_debt=0.1,
                average_sol=18, health=4, literacy_rate=0.92, naval_power_projection=3000,
                prestige=weight, laws=set(), relations=defaultdict(int), ideology=defaultdict(int),
                **{'"country_has_building_group_levels(bg_trade)"': 50})
            self.vars[country].update(
                ffpa_sc_membership=1, ffpa_sc_hq_kind=0, ffpa_sc_prestige_rank=i+1,
                ffpa_sc_diplo_weight=weight, ffpa_sc_tech_rank=1, ffpa_sc_regular_vote=1,
                ffpa_sc_emergency_vote=-1, ffpa_sc_chair_choice=4, ffpa_sc_charter_market_status=0,
                ffpa_sc_charter_welfare_status=0, ffpa_sc_charter_migration_status=0,
                ffpa_sc_charter_security_status=0)
            for j in range(1, 5):
                self.facts[country][V + f"qualification_{j}"] = i < slots and j == hq
        self.g["ffpa_sc_member_count"] = len(self.countries)
        self.snapshots = {}

    def number(self, v, c):
        if isinstance(v, str):
            if v.startswith("scope:") and ".var:" in v:
                owner, key = v.split(".var:")
                return self.vars[self.number(owner, c)][key]
            if v.startswith("global_var:") and v.endswith(".prestige"):
                return self.facts[self.number(v[:-9], c)]["prestige"]
            if v.startswith('"ai_ideological_opinion(scope:'):
                return self.facts[c]["ideology"][self.scopes[v.split(":")[1][:-2]]]
            if v == "relations_threshold:hostile":
                return -80
            if v == "relations_threshold:cordial":
                return 20
        return super().number(v, c)

    def condition(self, node, c):
        k, v = node.key, node.value
        if k in ("has_war_with", "is_in_same_power_bloc", "is_subject_of"):
            other = self.number(v, c) if v != "prev" else self.previous
            return other in self.facts[c].get(k, ())
        if k in ("has_diplomatic_pact", "has_attitude"):
            who = self.number(child(node, "who").value, c)
            kind = child(node, "type" if k == "has_diplomatic_pact" else "attitude").value
            return who in self.facts[c].get(kind, ())
        if k == "institution_investment_level":
            return self.facts[c]["health"] >= int(child(node, "value").value)
        if k == "scope:ffpa_sc_bid_competitor":
            self.previous = c
        return super().condition(node, c)

    def execute(self, nodes, c):
        for n in self.active(nodes, c):
            if n.key == "trigger_event" and n.value == "ffpa_sc.108":
                self.snapshots[c] = dict(self.scopes)
            super().execute([n], c)

    def do(self, name, c=None, **args):
        self.run(V + name, c, **{k: str(v) for k, v in args.items()})

    def ok(self, name, c, **args):
        return self.test(sim.body("scripted_triggers", V + name, tuple((k, str(v)) for k, v in args.items())), c)

    def tick(self, months=1):
        for _ in range(months):
            self.do("bid_tick")
            self.date += 1

    def roll(self):
        names = ["supporters_1", "supporters_2", "supporters_3", "undecided"]
        groups = [self.global_lists["ffpa_sc_bid_" + name] for name in names]
        seen = []
        for i, group in enumerate(groups):
            weights = [self.vars[c]["ffpa_sc_diplo_weight"] for c in group]
            assert weights == sorted(weights, reverse=True)
            assert all(self.vars[c]["ffpa_sc_bid_effective_choice"] == (i+1) % 4 for c in group)
            total = "neutral_weight" if i == 3 else f"weight_{i+1}"
            assert sum(weights) == self.g["ffpa_sc_bid_" + total]
            seen.extend(group)
        assert sorted(seen) == sorted(c for c in self.countries if self.ok("bid_voter", c))
        assert sum(self.vars[c]["ffpa_sc_diplo_weight"] for c in seen) == self.g["ffpa_sc_bid_total_weight"]
        return groups

    def pledge(self, seller, buyer, withdraw=False, serial=None):
        article = sim.definitions("treaty_articles")["ffpa_sc_pledge_bid"]
        phase = "on_withdrawal" if withdraw else "on_entry_into_force"
        ref = "article" if withdraw else "article_options"
        self.scopes.update({ref + ".source_country": seller, ref + ".target_country": buyer,
                            ref + ".input_quantity": self.g["ffpa_sc_bid_round"] if serial is None else serial})
        self.execute(child(article, phase).value, None)

    def treaty(self, seller, buyer, kind, serial=1):
        treaty, article = f"{seller}/{buyer}", f"{seller}/{buyer}/{kind}"
        self.facts[seller].setdefault("any_scope_treaty", []).append(treaty)
        self.facts[treaty].update(parties={seller, buyer}, any_scope_article=[article])
        self.facts[article].update(has_type=kind, source_country=seller, target_country=buyer,
                                   input_quantity=serial)
        return article


def timetable():
    w = Ballot(slots=0)
    for i, c in enumerate("ABCD", 1):
        w.facts[c][V + f"qualification_{i}"] = True
    w.g.update(ffpa_sc_age_months=11)
    w.tick()
    assert "ffpa_sc_bid_ballot_open" not in w.g
    w.g.update(ffpa_sc_age_months=12)
    for i, kind in enumerate(HQ, 1):
        w.tick()
        assert w.g["ffpa_sc_bid_round"] == w.g["ffpa_sc_bid_hq"] == i
        assert w.g["ffpa_sc_bid_months_left"] == 6
        assert w.g["ffpa_sc_bid_candidate_count"] == 1
        assert w.vars["player"]["ffpa_sc_v2_ballot_ref"] == "ffpa_sc_ballot"
        w.tick(2)
        assert ("ffpa_sc.108", "ABCD"[i-1]) not in w.events
        w.tick()
        w.do("init_bid")
        w.do("refresh_bid")
        w.do("refresh_bid")
        assert w.g["ffpa_sc_bid_months_left"] == 3
        w.tick(3)
        assert w.events.count(("ffpa_sc.108", "ABCD"[i-1])) == 1
        assert "ffpa_sc_bid_ballot_open" not in w.g and not any(w.roll())
        assert w.g[f"ffpa_sc_hq_{kind}_term_months"] == 96
        assert w.g[f"ffpa_sc_hq_{kind}_host"] == "ABCD"[i-1]
        assert w.g["ffpa_sc_regular_round"] == 39
        assert all(w.g["ffpa_sc_" + key] for key in ("ballot_open", "emergency_ballot_open", "chair_ballot_open"))
        assert w.vars["player"]["ffpa_sc_regular_vote"] == 1
        assert w.vars["player"]["ffpa_sc_emergency_vote"] == -1
        assert w.vars["player"]["ffpa_sc_chair_choice"] == 4
    w.tick()
    assert "ffpa_sc_bid_ballot_open" not in w.g
    w.g["ffpa_sc_hq_academy_term_months"] = 0
    w.tick()
    assert w.g["ffpa_sc_bid_hq"] == 2 and w.g["ffpa_sc_bid_candidate_1"] == "B"
    w.tick(6)
    assert w.g["ffpa_sc_hq_academy_term_months"] == 96
    w.vars["A"]["ffpa_sc_sanction_months"] = 1
    w.facts["A"]["capital"] = "new_state"
    for country, other in zip("BCD", HQ[1:]):
        w.facts[country][V + "retain_" + other] = True
    w.do("inspect_hqs")
    assert not w.buildings["A_capital"] and "ffpa_sc_hq_recon_bank_host" not in w.g
    w.facts["player"].update(has_technology_researched=True, ffpa_sc_v2_qualification_1=True)
    w.tick()
    assert w.g["ffpa_sc_bid_hq"] == 1 and w.g["ffpa_sc_bid_candidate_1"] == "player"


def snapshot_and_awards():
    w = Ballot(slots=4)
    w.facts["player"][V + "qualification_1"] = True
    w.tick()
    assert w.g["ffpa_sc_bid_candidate_count"] == 3
    assert [w.g[f"ffpa_sc_bid_candidate_{i}"] for i in (1, 2, 3)] == list("ABC")
    assert "player" in w.roll()[3]  # Unresearched, yet eligible to vote.
    w.do("vote_bid", "player", CANDIDATE=2)
    assert w.roll()[1] == ["player", "B"]
    w.do("vote_bid", "player", CANDIDATE=0)
    assert "player" in w.roll()[3]
    w.do("clear_bid_voter", "A")
    w.vars["small"]["ffpa_sc_bid_round"] -= 1
    w.do("refresh_bid")
    assert not w.ok("can_vote_bid", "small", CANDIDATE=2) and "small" not in sum(w.roll(), [])
    assert not w.ok("can_vote_bid", "A", CANDIDATE=2) and "A" not in sum(w.roll(), [])
    assert "ffpa_sc_bid_candidate_1" not in w.g and w.g["ffpa_sc_bid_candidate_2"] == "B"
    w.vars["C"]["ffpa_sc_diplo_weight"] = 100
    w.facts["C"]["prestige"] = 200
    w.tick(6)
    assert w.g["ffpa_sc_hq_recon_bank_host"] == "C"  # Highest prestige at equal weight.
    w = Ballot(slots=1)
    w.facts["A"]["is_ai"] = False
    w.tick(7)
    assert "ffpa_sc_hq_recon_bank_host" not in w.g and not any(w.roll())
    w.tick()
    assert w.g["ffpa_sc_bid_round"] == 2
    w.do("close_bid")
    w.g["ffpa_sc_epoch"] += 1
    w.tick()
    assert w.g["ffpa_sc_bid_round"] == 3


def pledges():
    w = Ballot()
    w.tick()
    seller = w.vars["swing"]
    total = w.g["ffpa_sc_bid_total_weight"]
    article = sim.definitions("treaty_articles")["ffpa_sc_pledge_bid"]
    assert child(article, "maintenance_paid_by").value == "target_country"
    assert child(child(article, "required_inputs"), "quantity").key == "quantity"
    for field in ("quantity_min_value", "quantity_max_value"):
        assert w.number(child(article, field).value, "swing") == 1
    ai = child(article, "ai")
    assert w.number(child(ai, "evaluation_chance").value, "A") > 0
    assert w.number(child(ai, "quantity_input_value").value, "swing") == 1
    assert w.ok("can_pledge_bid", "small", BUYER="A")   # weight 16
    assert not w.ok("can_pledge_bid", "tiny", BUYER="A")
    w.pledge("swing", "A", serial=0)
    assert "ffpa_sc_bid_buyer_1" not in seller
    w.pledge("swing", "A")
    w.pledge("swing", "A")
    assert w.vars["A"]["ffpa_sc_bid_purchases"] == 1
    assert seller["ffpa_sc_bid_pledge_locked"] and "swing" in w.roll()[0]
    assert not w.ok("can_vote_bid", "swing", CANDIDATE=0)
    for track in ("regular", "emergency"):
        w.do("refresh_pledges", "swing", TRACK=track)
        w.do("clear_voter", "swing", TRACK=track)
        assert seller["ffpa_sc_bid_pledge_locked"] and seller["ffpa_sc_bid_effective_choice"] == 1
    assert not w.ok("can_pledge_bid", "swing", BUYER="B")
    w.pledge("small", "A")
    assert not w.ok("ai_buy_bid", "A")
    w.treaty("swing", "A", "ffpa_sc_pledge_bid")
    w.treaty("small", "A", "ffpa_sc_pledge_bid", serial=0)
    w.tick()
    assert "ffpa_sc_bid_pledge_locked" not in w.vars["small"]
    assert "swing" in w.roll()[0]
    w.facts["B"]["is_ai"] = False
    w.pledge("swing", "B")
    assert "ffpa_sc_bid_pledge_locked" not in seller and seller["ffpa_sc_bid_forced_neutral"]
    assert w.g["ffpa_sc_bid_total_weight"] == total and w.g["ffpa_sc_bid_forced_neutral_count"] == 1
    assert "swing" in w.roll()[3]
    w.facts["C"]["is_ai"] = False
    w.pledge("swing", "C")
    w.pledge("swing", "B", withdraw=True)
    assert seller["ffpa_sc_bid_forced_neutral"] and "swing" in w.roll()[3]
    w.pledge("swing", "B")
    w.pledge("swing", "C", withdraw=True)
    w.facts["C"]["is_ai"] = True
    w.pledge("swing", "B", withdraw=True, serial=0)
    assert seller["ffpa_sc_bid_forced_neutral"]
    w.pledge("swing", "B", withdraw=True)
    assert "swing" in w.roll()[0] and seller["ffpa_sc_bid_pledge_locked"]
    w.pledge("swing", "B")
    w.vars["A"]["ffpa_sc_sanction_months"] = 1
    w.do("refresh_bid")
    assert "ffpa_sc_bid_buyer_1" not in seller and "ffpa_sc_bid_forced_neutral" not in seller
    assert "swing" in w.roll()[1] and seller["ffpa_sc_bid_pledge_locked"]
    w.scopes.update(source_country="swing", target_country="B", is_treaty_active=1)
    maintenance = child(child(article, "requirement_to_maintain"), "trigger").value
    assert w.test(maintenance)
    w.scopes["article.input_quantity"] = 2
    assert not w.test(maintenance)
    w.tick()
    assert "ffpa_sc_bid_buyer_2" not in seller  # No active article for B.
    w.g["ffpa_sc_bid_lead"] = total / 4
    w.g["ffpa_sc_bid_months_left"] = 3
    assert w.ok("ai_buy_bid", "C")
    w.g["ffpa_sc_bid_lead"] += 1
    assert not w.ok("ai_buy_bid", "C")
    w.g.update(ffpa_sc_bid_lead=0, ffpa_sc_bid_months_left=2)
    assert not w.ok("ai_buy_bid", "C")
    w.do("close_bid")
    assert not w.test(maintenance) and not any(w.roll())


def preferences():
    for kind, low, high in (
        (1, dict(gdp=10**8, scaled_debt=0.45), dict(gdp=3*10**9, scaled_debt=0.0)),
        (2, dict(literacy_rate=0.6), dict(literacy_rate=0.98)),
        (3, dict(average_sol=12, health=3), dict(average_sol=20, health=5)),
        (4, dict(naval_power_projection=100, **{'"country_has_building_group_levels(bg_trade)"': 10}),
         dict(naval_power_projection=9000, **{'"country_has_building_group_levels(bg_trade)"': 95})),
    ):
        w = Ballot(slots=2, hq=kind)
        w.facts["A"].update(low)
        w.facts["B"].update(high)
        w.vars["A"]["ffpa_sc_tech_rank"] = 8
        w.facts["swing"]["relations"].update(A=50, B=50)
        w.tick()
        rank = int(w.vars["B"]["ffpa_sc_hq_bid_rank"])
        assert rank in (1, 2) and w.g[f"ffpa_sc_bid_candidate_{rank}"] == "B"
        assert "swing" in w.roll()[int(rank)-1] and "small" in w.roll()[3]
    for relation in ("has_war_with", "rivalry", "antagonistic", "belligerent",
                     "alliance", "defensive_pact", "is_in_same_power_bloc", "is_subject_of"):
        w = Ballot()
        if relation in ("alliance", "defensive_pact"):
            w.treaty("swing", "B", relation)
        else:
            w.facts["swing"][relation] = {"B"}
        hostile = relation in ("has_war_with", "rivalry", "antagonistic", "belligerent")
        if hostile:
            w.facts["swing"]["relations"]["B"] = 100
        w.tick()
        assert "swing" in w.roll()[3 if hostile else 1], relation
    w = Ballot()
    w.facts["swing"]["relations"].update(A=55, B=55)
    w.vars["swing"]["ffpa_sc_charter_welfare_status"] = 1
    w.vars["A"]["ffpa_sc_charter_welfare_status"] = -1
    w.vars["B"]["ffpa_sc_charter_welfare_status"] = 1
    w.facts["small"]["relations"].update(A=60, B=60)
    w.facts["D"]["relations"]["C"] = 26
    w.facts["D"]["ideology"]["C"] = 35
    w.tick()
    assert "swing" in w.roll()[1] and "D" in w.roll()[2] and "small" in w.roll()[3]
    w.facts["small"]["relations"]["A"] = 100
    w.do("refresh_bid")
    assert "small" in w.roll()[3]
    w.tick()
    assert "small" in w.roll()[0]  # Improved relations can move an undecided voter.
    w.facts["small"]["has_war_with"] = {"A"}
    w.do("vote_bid", "player", CANDIDATE=1)
    w.facts["player"]["has_war_with"] = {"A"}
    w.tick()
    assert "small" in w.roll()[1] and "player" in w.roll()[0]


def campaign():
    for mode in (0, 1, 2):
        w = Ballot()
        w.tick(4)
        w.scopes = w.snapshots["A"]
        target = w.scopes["ffpa_sc_bid_contact"]
        assert target == "D"
        assert {s["ffpa_sc_bid_contact"] for s in w.snapshots.values()} == {"D", "swing", "small"}
        assert all("ffpa_sc_bid_contact_reserved" not in state for state in w.vars.values())
        previous = {c: w.vars[c]["ffpa_sc_bid_choice"] for c in w.countries}
        for field in ("ffpa_sc_event_epoch", "ffpa_sc_event_round", "ffpa_sc_event_hq"):
            w.scopes[field] += 1
            assert not w.ok("can_bid_commit", "A", MODE=mode)
            w.scopes[field] -= 1
        assert not w.ok("can_bid_commit", "B", MODE=mode)
        w.facts[target]["rivalry"] = {"A"}
        assert w.ok("can_bid_commit", "A", MODE=mode) == (mode == 0)
        w.facts[target]["rivalry"].clear()
        assert w.ok("can_bid_commit", "A", MODE=mode)
        w.do("bid_commit", "A", MODE=mode)
        assert not w.ok("can_bid_commit", "A", MODE=mode)
        changed = [c for c in w.countries if w.vars[c]["ffpa_sc_bid_choice"] != previous[c]]
        assert changed == ([target] if mode else [])
        assert w.vars[target].get("ffpa_sc_bid_pitch_1", 0) == (0, 20, 12)[mode]
        assert w.mods["A"].get(V + "bid_envoy_modifier", 0) == (12 if mode == 2 else 0)
        assert V + "bid_concession_modifier" not in w.mods["A"]
        if mode:
            assert target in w.roll()[0]
        w.tick(3)
        assert w.mods["A"].get(V + "bid_concession_modifier", 0) == (24 if mode == 1 else 0)
        assert "ffpa_sc_bid_pitch_1" not in w.vars[target]
    w = Ballot()
    w.tick(4)
    w.scopes = w.snapshots["B"]
    w.do("bid_commit", "B", MODE=1)
    w.do("vote_bid", "player", CANDIDATE=1)
    w.tick(3)
    assert w.g["ffpa_sc_hq_recon_bank_host"] == "A" and not w.mods["B"]
    w = Ballot()
    for c in w.countries[3:]:
        w.facts[c]["is_ai"] = False
    w.tick(4)
    w.scopes = w.snapshots["A"]
    assert w.ok("can_bid_commit", "A", MODE=0)
    for mode in (1, 2):
        assert not w.ok("can_bid_commit", "A", MODE=mode)
        w.do("bid_commit", "A", MODE=mode)
    assert not w.mods["A"] and "ffpa_sc_bid_concession" not in w.vars["A"]


def text_and_scope():
    rows = []
    for lang in ("english", "simp_chinese"):
        rows.append(locale(lang, ROOT / "localization" / lang / f"ffpa_sc_v2_bid_l_{lang}.yml"))
        assert not rows[-1].keys() & locale(lang).keys()
    assert rows[0].keys() == rows[1].keys()
    for key in rows[0]:
        assert len({tuple(re.findall(r"\[[^\]]+\]|#(?:!|[A-Za-z_]+)", lang[key])) for lang in rows}) == 1, key
    events = {}
    for path in ("ffpa_survivor_compact.txt", "ffpa_sc_v2_bid.txt"):
        events.update({obj.key: obj for obj in parse((ROOT / "events" / path).read_text(encoding="utf-8-sig"))})
    assert not any("vote_bid" in n.key for n in walk(events["ffpa_sc.102"].value))
    for event in ("ffpa_sc.108", "ffpa_sc.140"):
        for field in walk(events[event].value):
            if field.key in {"title", "desc", "flavor", "name", "text", "custom_tooltip"} and isinstance(field.value, str):
                assert field.value in rows[0] or field.value in locale("english"), field.value
    for name, cost in (("concession", "-0.15"), ("envoy", "-0.10")):
        modifier = sim.definitions("static_modifiers")[V + "bid_" + name + "_modifier"]
        assert child(modifier, "country_influence_mult").value == cost
    for folder in ("scripted_effects", "scripted_triggers", "script_values"):
        for pattern in ("ffpa_sc_v2_bid*.txt", "ffpa_sc_v2_headquarters.txt"):
            for path in (ROOT / "common" / folder).glob(pattern):
                source = path.read_text()
                assert not re.search(r"ffpa_sc_(regular_|ballot_open)|bid_diplomacy_modifier|ai_vote_regular", source), path


if __name__ == "__main__":
    for check in (timetable, snapshot_and_awards, pledges, preferences, campaign, text_and_scope):
        check()
        print("PASS", check.__name__)
