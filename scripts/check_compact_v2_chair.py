"""Exercise the actual chair, recall and treaty scripts. No game or working-tree writes."""
from copy import deepcopy
import re

from compact_script import ROOT, child, definitions, parse, walk
from compact_v2_loc_manifest import LANGUAGES, inventory, locale
from compact_v2_simulation import World, arguments, body

V = "ffpa_sc_v2_"
F = "ffpa_sc_"


class Chamber(World):
    def __init__(self):
        super().__init__()
        self.callbacks.update(V + n for n in (
            "rebuild_ranks", "refresh_public", "refresh_country", "refresh_ballot",
            "membership_changed", "check_early_exit", "update_crisis_bar"))
        self.countries = list("ABCDEFG")
        self.g.update(ffpa_sc_founded=1, ffpa_sc_member_count=7, ffpa_sc_credibility=70,
                      ffpa_sc_credibility_tier=2, ffpa_sc_regular_month=10,
                      ffpa_sc_regular_months_left=26, ffpa_sc_regular_round=3, ffpa_sc_emergency_round=5)
        for axis in ("market", "welfare", "migration", "security"):
            self.g[F + "charter_" + axis] = 0
        for i, c in enumerate(self.countries):
            self.vars[c].update(ffpa_sc_membership=1, ffpa_sc_diplo_weight=70-10*i,
                                ffpa_sc_prestige_rank=i+1, ffpa_sc_endorsement=1)
            self.act("capture_signature", c)
            self.facts[c].update(ffpa_sc_eligible=True, ffpa_sc_v2_major=c != "G",
                                 has_technology_researched=True, is_revolutionary=False,
                                 is_secessionist=False, capital=True, prestige=100-i,
                                 is_ai=False, infamy=0, in_default=False, is_in_same_power_bloc=False, laws=set(),
                                 relations={p: 0 for p in self.countries}, ideology={p: 0 for p in self.countries},
                                 gdp=1000000, scaled_debt=0,
                                 ffpa_sc_v2_council_order=70-10*i,
                                 **{"relations_threshold:amicable": 20})
            if i < 5:
                self.vars[c][F + "council_member"] = 1
        self.act("init_chair")

    def act(self, name, c=None, **args):
        self.run(V + name, c, **args)

    def check(self, name, c=None, **args):
        return self.test(body("scripted_triggers", V + name, tuple(args.items())), c)

    def number(self, value, c):
        if isinstance(value, str):
            if value.startswith(("global_var:ffpa_sc_chair_", "global_var:ffpa_sc_recall_")):
                assert value[11:] in self.g, ("unguarded global", value)
            if value.startswith(("var:ffpa_sc_chair_", "var:ffpa_sc_recall_")):
                assert value[4:] in self.vars[c], ("unguarded country", c, value)
        return super().number(value, c)

    def tick(self, months=1):
        for _ in range(months):
            self.date += 1
            self.act("chair_tick")
            self.act("refresh_chair")

    def vote(self, c, slot):
        self.act("vote_chair", c, N=str(slot))

    def elect(self):
        self.tick()
        self.vote("A", 1)
        self.tick(6)
        assert self.g[F + "chair_country"] == "A"
        assert self.g[F + "chair_term_months"] == 84

    def pledge(self, seller, buyer, withdraw=False):
        obj = definitions("treaty_articles")[F + "pledge_chair"]
        scope = "article" if withdraw else "article_options"
        self.scopes[scope + ".source_country"] = seller
        self.scopes[scope + ".target_country"] = buyer
        self.scopes[scope + ".input_quantity"] = self.g[F + "chair_round"]
        self.execute(child(obj, "on_withdrawal" if withdraw else "on_entry_into_force").value, None)

    def slate(self):
        return [self.g.get(F + "chair_candidate_" + str(n)) for n in range(1, 6)]


def nominations_and_clock():
    w = Chamber()
    w.facts["A"]["has_technology_researched"] = False
    w.vars["C"][F + "sanction_months"] = 1
    w.tick()
    assert w.slate() == ["B", "D", "E", "F", None]
    assert w.check("chair_voter", "A")
    w.act("chair_tick")  # opening date
    before = deepcopy((w.g, w.vars, w.global_lists))
    for _ in range(2):
        w.act("init_chair")
        w.act("refresh_chair")
    assert before == (w.g, w.vars, w.global_lists)
    assert w.g[F + "chair_months_left"] == 6
    w.tick(6)
    assert F + "chair_country" not in w.g and w.g[F + "chair_round"] == 2
    w.facts["D"]["prestige"] = 200
    w.vote("A", 1)
    w.vote("B", 2)
    w.vote("G", 2)
    w.tick(6)
    assert w.g[F + "chair_country"] == "D"  # tied positive tally, higher prestige
    assert w.g[F + "emergency_round"] == 5 and w.g[F + "regular_round"] == 3
    assert not any(w.global_lists.values())


def succession():
    w = Chamber()
    w.elect()
    w.tick(78)
    assert w.g[F + "chair_months_left"] == w.g[F + "chair_term_months"] == 6
    w.vote("A", 1)
    w.tick(6)
    assert w.g[F + "chair_terms"] == 2
    w.tick(78)
    assert w.slate() == list("BCDEF")
    w.vote("A", 1)
    w.tick(6)
    assert w.g[F + "chair_country"] == "B" and w.g[F + "chair_terms"] == 1
    assert F + "chair_rest" in w.vars["A"] and not w.mods["A"]
    assert w.check("is_chair", "B")
    w.act("seat_council")
    assert w.g[F + "council_1"] == "A" and w.check("is_chair", "B")


def pledges_and_roll():
    w = Chamber()
    w.tick()
    w.vars["G"][F + "regular_vote"] = -1
    w.vote("G", 4)
    w.pledge("G", "A")
    w.pledge("G", "A")
    assert w.vars["A"][F + "chair_purchases"] == 1
    assert w.global_lists[F + "chair_supporters_1"] == ["G"]
    w.pledge("G", "B")
    w.vote("G", 2)
    assert w.vars["G"][F + "chair_choice"] == 4
    assert F + "chair_forced_neutral" in w.vars["G"] and F + "chair_pledge_locked" not in w.vars["G"]
    assert w.global_lists[F + "chair_undecided"] == w.countries
    assert w.g[F + "chair_total_weight"] == w.g[F + "chair_neutral_weight"] == 280
    w.vars["A"][F + "sanction_months"] = 60
    w.act("refresh_chair")
    assert w.slate()[0] is None and w.lists["G", F + "chair_buyers"] == {"B"}
    assert w.global_lists[F + "chair_supporters_2"] == ["G"]
    assert F + "chair_pledge_locked" in w.vars["G"]
    w.pledge("G", "B", True)
    assert w.global_lists[F + "chair_supporters_4"] == ["G"]
    w.pledge("G", "C")
    w.facts["C"]["any_scope_treaty"] = ["treaty"]
    w.facts["treaty"].update(parties={"C", "G"}, any_scope_article=["article"])
    w.facts["article"].update(has_type=F + "pledge_chair", source_country="G", target_country="C", input_quantity=1)
    w.tick()
    assert w.global_lists[F + "chair_supporters_3"] == ["G"]
    w.facts["article"].update(source_country="C", target_country="G")
    w.tick()
    assert w.global_lists[F + "chair_supporters_4"] == ["G"]
    w.act("remove_member", "D")
    w.vars["D"][F + "membership"] = 1
    w.act("refresh_chair")
    assert not w.check("chair_voter", "D") and not w.slate()[3]
    assert w.g[F + "chair_total_weight"] == 240 and w.vars["G"][F + "chair_choice"] == 0
    w.act("close_chair")
    assert w.vars["G"][F + "regular_vote"] == -1 and not any(w.global_lists.values())
    assert w.g[F + "chair_round"] == 1 and not any(w.slate())


def ai():
    w = Chamber()
    for c in w.countries:
        w.facts[c]["is_ai"] = True
    w.facts["B"]["relations"]["G"] = w.facts["G"]["relations"]["B"] = 35
    w.tick()
    assert w.global_lists[F + "chair_supporters_2"] == ["B", "G"]
    assert w.global_lists[F + "chair_undecided"] == ["F"]
    w.pledge("F", "A")
    assert w.global_lists[F + "chair_supporters_1"] == ["A", "F"]
    w.tick(6)
    assert w.check("is_chair", "A")
    w.facts["A"]["infamy"] = 60
    for c in "CDE":
        w.facts[c]["strategies"] = {"ai_strategy_rules_based_security"}
    w.tick()
    assert w.vars["A"][F + "recall_vote"] == -1 and w.vars["F"][F + "recall_vote"] == 0
    assert w.g[F + "recall_months_left"] == 3 and w.g[F + "recall_proposer"] == "B"
    w.tick(3)
    assert F + "chair_country" not in w.g and w.g[F + "chair_months_left"] == 6

def breach_and_recall():
    w = Chamber()
    w.elect()
    f = w.facts["A"]
    f.update(infamy=59, is_at_war=True, ffpa_sc_v2_aggressor=True, ffpa_sc_v2_liable=True)
    w.vars["A"][F + "hq_breach"] = 1
    w.act("chair_annual")
    assert w.g[F + "chair_annual_delta"] == 0 and not w.check("can_recall", "B")
    f["infamy"] = 60
    assert not w.check("can_recall", "A") and not w.check("can_recall", "F")
    assert w.check("can_recall", "B")
    w.act("chair_annual")
    assert w.g[F + "credibility"] == 60 and w.g[F + "chair_annual_delta"] == -10
    w.act("start_recall", "B")
    w.act("recall_tick")
    assert w.g[F + "recall_months_left"] == 3
    f["infamy"] = 0
    w.act("refresh_chair")
    assert F + "recall_ballot_open" not in w.g and w.check("is_chair", "A")
    assert F + "chair_barred" not in w.vars["A"]
    for axis in ("market", "welfare"):
        w.g[F + "charter_" + axis] = -1
        f[V + axis + "_left_opposed"] = True
        f[V + axis + "_left_reforming"] = axis == "market"
    assert not w.check("can_recall", "B")
    f[V + "market_left_reforming"] = False
    assert w.check("can_recall", "B")
    w.act("start_recall", "B")
    w.act("vote_recall", "C", VOTE="1")
    w.act("vote_recall", "E", VOTE="1")
    assert w.g[F + "recall_support_weight"] == w.g[F + "recall_neutral_weight"] == 140
    w.tick(3)
    assert w.check("is_chair", "A") and w.g[F + "recall_rest"] == 12
    w.tick(12)
    w.act("start_recall", "B")
    for c in "CD":
        w.act("vote_recall", c, VOTE="1")
    w.tick(3)
    assert w.g[F + "recall_round"] == 3 and F + "chair_country" not in w.g
    assert w.g[F + "chair_months_left"] == 6 and "A" not in w.slate()
    assert w.mods["A"] == {V + "chair_disgrace_modifier": 60}
    assert w.facts["G"]["relations"]["A"] == -35
    assert w.number(V + "chair_disgrace_factor", "A") == .65


def vacancies():
    for why in ("sanction", "unqualified", "lost", "leave"):
        w = Chamber()
        w.elect()
        if why == "sanction":
            w.vars["A"][F + "sanction_months"] = 96
        elif why == "unqualified":
            w.facts["A"]["has_technology_researched"] = False
        elif why == "lost":
            w.facts["A"][F + "eligible"] = False
            w.act("remove_member", "A")
        else:
            w.act("leave", "A")
            assert w.vars["A"][F + "leave_cooldown_months"] == 60
            assert w.facts["B"]["relations"]["A"] == -60
        w.act("refresh_chair")
        assert (F + "chair_barred" in w.vars["A"]) == (why == "leave")
        assert F + "chair_country" not in w.g and w.g[F + "chair_round"] == 2
        assert w.g[F + "chair_months_left"] == 6 and "A" not in w.slate()
        assert V + "chair_secretariat_modifier" not in w.mods["A"]
        w.act("close_chair")
        assert not any(w.slate()) and not any(w.global_lists.values())


def powers_and_costs():
    w = Chamber()
    w.elect()
    for value, tier in [(70, "high"), (69, "middle"), (35, "middle"), (34, ""), (15, "")]:
        w.g[F + "credibility"] = value
        w.act("tier")
        w.act("refresh_chair")
        expected = {V + "chair_secretariat_modifier"}
        if tier:
            expected.add(V + "chair_" + tier + "_modifier")
        assert set(w.mods["A"]) == expected
    w.g[F + "credibility"] = 14
    for _ in range(2):
        w.act("refresh_chair")
    assert w.facts["B"]["relations"]["A"] == -35
    assert w.check("is_chair", "A") and not w.check("chair_eligible", "A")
    for c in ("B", "A", "A"):
        w.act("chair_summit", c)
        w.act("chair_prioritize", c)
    assert not w.vars["B"].get("cash") and w.vars["A"]["cash"] == -17000
    assert w.g[F + "credibility"] == 29 and w.mods["A"][V + "chair_priority_modifier"] == 24
    w.vars["A"][F + "endorsement"] = 3
    w.g[F + "regular_motion"] = 7
    w.act("apply_chair_priority")
    assert w.g[F + "regular_motion"] == 1 and F + "chair_priority" not in w.g
    for crisis, side, result in (("hegemony", 1, 60), ("migration", 2, 40)):
        case = deepcopy(w)
        for track in ("hegemony", "migration"):
            case.g[F + f"crisis_{track}_active"] = 1
            case.g[F + f"crisis_{track}_score"] = 50
            case.vars["A"][F + f"crisis_{track}_side"] = side
        for name in (crisis, "hegemony", "migration"):
            case.act("chair_intervene", "A", CRISIS=name)
        assert case.g[F + f"crisis_{crisis}_score"] == result
        assert case.vars["A"]["cash"] == -27000 and case.g[F + "credibility"] == 21
        assert case.mods["A"][V + "chair_intervention_modifier"] == 36


def buttons_and_overlap():
    w = Chamber()
    w.elect()
    buttons = definitions("scripted_buttons")
    priority = buttons[V + "chair_priority_button"]
    w.g.update(ffpa_sc_agenda_leader=2, ffpa_sc_regular_months_left=3,
               ffpa_sc_regular_month=33, ffpa_sc_chair_term_months=2)
    assert not w.test(child(priority, "possible").value, "A")
    w.execute(child(priority, "effect").value, "A")
    assert "cash" not in w.vars["A"]
    w.g[F + "chair_term_months"] = 3
    assert w.number(child(priority, "ai_chance").value, "A") == 0
    w.vars["A"].update(ffpa_sc_best_score=24, ffpa_sc_best_share=.249)
    assert w.number(child(priority, "ai_chance").value, "A") == 0
    w.vars["A"]["ffpa_sc_best_share"] = .25
    assert w.number(child(priority, "ai_chance").value, "A") > 0
    w.execute(child(priority, "effect").value, "A")
    w.g.update(ffpa_sc_regular_motion=2, ffpa_sc_charter_market=-1)
    w.act("apply_chair_priority")
    assert w.g[F + "regular_motion"] == 2  # lost eligibility, retain the ordinary leader
    w.g.update(ffpa_sc_crisis_migration_active=1, ffpa_sc_crisis_migration_score=41)
    w.vars["A"][F + "crisis_migration_side"] = 1
    intervention = child(buttons[V + "chair_migration_button"], "ai_chance").value
    assert w.number(intervention, "A") > 0
    w.facts["A"]["scaled_debt"] = .4
    assert w.number(intervention, "A") == 0
    w.g[F + "chair_term_months"] = 7
    w.tick()
    w.facts["A"]["infamy"] = 60
    w.act("start_recall", "B")
    w.vote("A", 1)
    w.pledge("G", "B")
    w.act("vote_recall", "A", VOTE="-1")
    assert w.g[F + "chair_weight_1"] == w.g[F + "recall_against_weight"] == 70
    w.vars["A"][F + "sanction_months"] = 1
    w.act("refresh_chair")
    assert F + "recall_ballot_open" not in w.g and F + "chair_country" not in w.g
    assert w.g[F + "chair_round"] == 3 and w.g[F + "chair_months_left"] == 6
    assert not w.lists["G", F + "chair_buyers"]
    assert w.mods["A"] == {V + "chair_priority_modifier": 24}  # paid costs survive loss of office
    w.act("close_chair")
    w.act("close_chair")
    assert not any(w.global_lists.values()) and w.g[F + "chair_round"] == 3


def numbered_buttons():
    buttons = definitions("scripted_buttons")

    def check_option(name, index, labels):
        button = buttons[f"{V}{name}_button_{index}"]
        assert child(child(button, "ai_chance"), "value").value == "0"
        for field, expected in zip(("visible", "possible"), labels):
            call, = child(button, field).value
            rows = body("scripted_triggers", call.key, arguments(call.value))
            assert [child(row, "text").value for row in rows] == [F + "tt_" + label for label in expected]
            assert all(row.key == "custom_tooltip" and child(row, "hidden_trigger").value for row in rows)
        return (child(button, field).value for field in ("visible", "possible", "effect"))

    for i in range(1, 9):
        visible, possible, effect = check_option("endorse", i, (
            ["in_session"], ["v2_member", "quorum", "in_session", "can_shift", "not_signed"]))
        w = Chamber()
        state = w.vars["G"]
        state[F + "endorsement"] = i % 8 + 1
        assert not w.test(visible, "G")
        state[F + "agenda_menu"] = 1
        w.g[F + "regular_month"] = 36
        assert not w.test(visible, "G") and not w.test(possible, "G")
        w.g[F + "regular_month"] = 35
        assert w.test(visible, "G") and w.test(possible, "G")
        axis = F + "charter_" + ("market", "welfare", "migration", "security")[(i-1)//2]
        w.g[axis] = -1 if i % 2 else 1
        assert not w.test(possible, "G")
        w.g[axis] = 0
        w.g[F + "member_count"] = 1
        assert not w.test(possible, "G")
        w.g[F + "member_count"] = 7
        del state[F + "membership"]
        assert not w.test(possible, "G")
        state[F + "membership"] = 1
        w.execute(effect, "G")
        assert state[F + "endorsement"] == i and F + "agenda_menu" not in state
        assert not w.test(possible, "G") and not w.test(visible, "G")

    for i in range(1, 6):
        visible, possible, effect = check_option("vote_chair", i, (
            ["chair_slot"], ["chair_voter", "chair_unlocked", "chair_slot"]))
        w = Chamber()
        assert not w.test(visible, "G")
        w.tick()
        assert w.test(visible, "G") and w.test(possible, "G")
        state = w.vars["G"]
        for lock in ("chair_pledge_locked", "chair_forced_neutral"):
            state[F + lock] = 1
            assert w.test(visible, "G") and not w.test(possible, "G")
            del state[F + lock]
        w.execute(effect, "G")
        assert state[F + "chair_choice"] == i
        del w.g[F + f"chair_candidate_{i}"]
        assert not w.test(visible, "G") and not w.test(possible, "G")


def boundaries():
    # Fail if either red line ever gains a path to war, liability or aggression.
    seen = set()

    def inspect(nodes):
        for n in walk(nodes):
            assert not re.search(r"aggressor|war|diplomatic_play|liable|revisionist", n.key), n.key
            for folder in ("scripted_triggers", "script_values"):
                if n.key in definitions(folder):
                    args = tuple((p.key, p.value) for p in n.value) if isinstance(n.value, list) else ()
                    if (n.key, args) not in seen:
                        seen.add((n.key, args))
                        inspect(body(folder, n.key, args))
    inspect(body("scripted_triggers", V + "chair_breach"))
    inspect(body("scripted_triggers", V + "can_recall"))
    inspect(body("scripted_triggers", V + "valid_recall"))
    assert not any("chair_country" in str(n.value) for n in body("scripted_effects", V + "seat_council"))
    events = parse((ROOT / "events/ffpa_sc_v2_chair.txt").read_text())
    expected = {f"ffpa_sc.{i}" for i in range(160, 166)}
    assert {event.key for event in events if event.key != "namespace"} == expected
    assert {n.value for e in definitions("scripted_effects").values() for n in walk(e.value)
            if n.key == "trigger_event" and isinstance(n.value, str) and n.value in expected} == expected
    assert not any(n.key == "gui_window" for n in walk(events))
    for n in walk(events):
        if n.key in ("texture", "icon"):
            assert (ROOT / n.value.strip('"')).is_file()
    translations = [locale(lang, ROOT / "localization" / lang / f"ffpa_sc_v2_chair_l_{lang}.yml")
                    for lang in LANGUAGES]
    assert translations[0].keys() == translations[1].keys()
    manifest = inventory()["required_sources"]
    for key, sources in manifest.items():
        if any("_chair.txt#" in s or "_recall.txt#" in s for s in sources):
            assert key in translations[0] or key in locale("english"), key
    for key in translations[0]:
        assert key in manifest, key
        en, zh = (t[key] for t in translations)
        captures = r"\[[^\[\]]+\]|\$[^$]+\$"
        assert sorted(re.findall(captures, en)) == sorted(re.findall(captures, zh)), key
    for effect, field, months in (("chair_disgrace", "barred", "168"), ("vacate_chair", "rest", "84")):
        assert any(child(n, "months").value == months for n in walk(body("scripted_effects", V + effect))
                   if n.key == "set_variable" and isinstance(n.value, list)
                   and child(n, "name").value == F + "chair_" + field)
    print(f"{len(translations[0])} paired chair keys")


if __name__ == "__main__":
    for scenario in (nominations_and_clock, succession, pledges_and_roll, ai, breach_and_recall,
                     vacancies, powers_and_costs, buttons_and_overlap, numbered_buttons, boundaries):
        scenario()
        print("PASS", scenario.__name__)
