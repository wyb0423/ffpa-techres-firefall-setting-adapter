"""Run deterministic regression scenarios through the Compact's shipped effects and triggers."""
from copy import deepcopy
from decimal import Decimal
from compact_script import ROOT, child, definitions, parse, walk
from compact_v2_simulation import World, body

V2 = "ffpa_sc_v2_"
HQ = ("recon_bank", "academy", "health", "maritime")


def run(w, effect, country=None, **args):
    w.run(V2 + effect, country, **args)


def test(w, trigger, country=None, **args):
    return w.test(body("scripted_triggers", V2 + trigger, tuple(args.items())), country)


def stub(w, *names):
    w.callbacks.update(V2 + name for name in names)


def founding():
    w = World()
    stub(w, "initialize", "init_country", "country_tick", "reconcile_loans", "found")
    decision = definitions("decisions")[V2 + "found_decision"]
    possible = child(decision, "possible").value
    for i in range(16):
        c = f"country{i}"
        w.countries.append(c)
        w.facts[c].update(is_subject=False, is_country_type=False, has_technology_researched=i < 7,
                          is_revolutionary=False, is_secessionist=False, capital=c,
                          ffpa_sc_v2_major=i < 3, prestige=i, is_ai=True)
    run(w, "count_founders")
    assert w.g["ffpa_sc_eligible_tech_count"] == 7 and w.g["ffpa_sc_eligible_major_count"] == 3
    assert not w.test(possible, "country0")
    w.facts["country14"]["has_technology_researched"] = True
    w.facts["country2"]["ffpa_sc_v2_major"] = False
    run(w, "monthly")
    assert w.g["ffpa_sc_eligible_tech_count"] == 8 and w.g["ffpa_sc_eligible_major_count"] == 2
    assert not w.test(possible, "country0") and w.g["ffpa_sc_founding_ready_months"] == 0
    w.facts["country2"]["ffpa_sc_v2_major"] = True
    w.facts["country15"]["ffpa_sc_v2_major"] = True
    w.facts["country1"].update(is_ai=False, prestige=100)
    for month in range(2, 7):
        w.date = month
        run(w, "monthly")
        run(w, "monthly")
        assert w.g["ffpa_sc_founding_ready_months"] == month - 1
    assert w.test(possible, "country1")
    assert not w.test(possible, "country14") and not w.test(possible, "country15")
    assert not any(name == V2 + "found" for name, _ in w.calls)

    w.vars["country14"]["ffpa_cp_membership"] = 1
    w.date = 7
    run(w, "monthly")
    assert not w.test(possible, "country1") and w.g["ffpa_sc_founding_ready_months"] == 0
    assert w.g["ffpa_sc_eligible_tech_count"] == 7 and w.g["ffpa_sc_eligible_major_count"] == 3
    del w.vars["country14"]["ffpa_cp_membership"]
    w.vars["country2"]["ffpa_cp_membership"] = 1
    run(w, "count_founders")
    assert w.g["ffpa_sc_eligible_tech_count"] == 7 and w.g["ffpa_sc_eligible_major_count"] == 2
    assert not test(w, "qualified", "country2")
    del w.vars["country2"]["ffpa_cp_membership"]
    w.vars["country2"]["ffpa_cp_exited_forever"] = 1
    for month in range(1, 7):
        w.date += 1
        run(w, "monthly")
        run(w, "monthly")
        assert w.g["ffpa_sc_founding_ready_months"] == month
        assert [(name, c) for name, c in w.calls if name == V2 + "found"] == (
            [(V2 + "found", "country2")] if month == 6 else [])
    w.g["ffpa_sc_rebuild_cooldown"] = 2
    w.date += 1
    run(w, "monthly")
    assert not w.test(possible, "country0") and w.g["ffpa_sc_founding_ready_months"] == 0
    weight = child(definitions("technology/technologies")["international_organizations"], "ai_weight").value
    assert w.number(weight, "country0") == 4 and w.number(weight, "country14") == 1
    w.g["ffpa_sc_founded"] = 1
    assert w.number(weight, "country0") == 1
    assert test(w, "can_join", "country2")
    w.vars["country0"]["ffpa_cp_membership"] = 1
    assert not test(w, "can_join", "country0")


def accession():
    w = World()
    w.countries = [f"state{i}" for i in range(15)] + ["new", "dependent", "decentralized"]
    for i, c in enumerate(w.countries):
        w.facts[c].update(is_subject=c == "dependent", is_country_type=c == "decentralized",
                          capital=c, states=[], is_revolutionary=False, is_secessionist=False,
                          has_technology_researched=i < 15, ffpa_sc_v2_major=i < 3, is_ai=c not in ("new", "state0"),
                          infamy=0, in_default=False)
        run(w, "init_country", c)
    w.vars["state3"]["ffpa_sc_legacy_invitee"] = 1
    public = "ffpa_sc_cmf_organization"
    hegemony, migration = ("ffpa_sc_cmf_crisis_" + k for k in ("hegemony", "migration"))
    # Fixture the engine's initial roster and CMF registrations, then run the real sync.
    w.g.update(ffpa_sc_epoch=0, ffpa_sc_v2_public_ref=public, com_international_organization_panel_active=1)
    w.involved[public].add("state0")
    w.global_lists["custom_button_list_flag"].append("flag:com_international_organizations_sgui")
    w.global_lists["com_international_organization_journal_groups"].append("flag:je_group_ffpa_sc_cmf")
    stub(w, "rebuild_ranks", "seat_council", "inspect_hqs", "fill_vacancies", "refresh_candidates",
         "recount_agenda", "tally", "refresh_subject")
    run(w, "count_founders")
    assert w.g["ffpa_sc_eligible_tech_count"] == 15
    run(w, "found", "state0")
    assert w.events == [("ffpa_sc.101", c) for c in w.countries[:16]]
    assert w.involved[public] == {"state0"}
    events = {e.key: e for e in parse((ROOT / "events/ffpa_survivor_compact.txt").read_text())}
    invitation = events["ffpa_sc.101"]
    for c in ("state0", "new"):
        assert w.test(child(invitation, "trigger").value, c)
        options = {child(opt, "name").value for opt in invitation.value if opt.key == "option"
                   and w.test(child(opt, "trigger").value, c)}
        assert options == ({"ffpa_sc.101.declare"} if c == "state0" else {"ffpa_sc.101.a", "ffpa_sc.101.c"})
    assert not test(w, "qualified", "new") and test(w, "can_join", "new")
    for c in ("dependent", "decentralized"):
        assert not test(w, "can_join", c)
    w.g.update(ffpa_sc_crisis_hegemony_active=1, ffpa_sc_crisis_hegemony_ref=hegemony,
               ffpa_sc_crisis_hegemony_right="state4", ffpa_sc_crisis_migration_active=1,
               ffpa_sc_crisis_migration_ref=migration)

    def rosters(*members):
        assert w.involved[public] == w.involved[migration] == set(members)
        assert w.involved[hegemony] == set(members) | {"state4"}

    run(w, "join", "new")
    rosters("state0", "new")
    assert w.test(body("scripted_triggers", "ztr_is_un_member"), "new")
    assert not test(w, "can_bid", "new", HQ="1")
    w.involved[public].remove("new")
    w.involved[migration].add("dependent")
    w = deepcopy(w)
    for _ in range(2):
        run(w, "refresh_public")
        rosters("state0", "new")
    for c in ("state0", "new"):
        assert w.notifications.count(("ffpa_sc_member_joined", c)) == 1
    run(w, "leave", "new")
    rosters("state0")
    assert not test(w, "can_join", "new")
    w.vars["new"]["ffpa_sc_leave_cooldown_months"] = 0
    run(w, "join", "new")
    rosters("state0", "new")
    assert w.notifications.count(("ffpa_sc_member_joined", "new")) == 2
    w.facts["new"]["is_subject"] = True
    run(w, "country_tick", "new")
    assert w.g.pop("ffpa_sc_roster_dirty")
    run(w, "membership_changed")
    rosters("state0")
    w.facts["new"]["is_subject"] = False
    w.facts["dependent"]["is_subject"] = False
    w.countries.append("released")
    w.facts["released"] = w.facts["dependent"].copy()
    for _ in range(2):
        for c in ("new", "dependent", "released", "decentralized", "state3"):
            run(w, "init_country", c)
            run(w, "country_tick", c)
    assert w.events[16:] == [("ffpa_sc.117", "dependent"), ("ffpa_sc.117", "released")]
    assert w.test(child(events["ffpa_sc.117"], "trigger").value, "released")
    w.g["ffpa_sc_epoch"] += 1
    run(w, "join", "released")
    assert "ffpa_sc_membership" not in w.vars["released"]


def roll_calls():
    w = World()
    w.countries = ["small", "large", "neutral", "outside", "old", "late"]
    for track, slot in (("bid", 3), ("chair", 5)):
        prefix = "ffpa_sc_" + track + "_"
        w.g.update({prefix + "round": 8, prefix + "ballot_open": 1, prefix + f"candidate_{slot}": "large"})
        for i, c in enumerate(w.countries):
            w.facts[c]["ffpa_sc_member"] = c != "outside"
            w.vars[c].update({prefix + "round": 7 if c == "old" else 8, "ffpa_sc_diplo_weight": i + 1,
                              prefix + "effective_choice": 0 if c == "neutral" else slot})
            if c != "late":
                w.vars[c][prefix + "eligible"] = 1
        for _ in range(2):
            run(w, "roll_call", TRACK=track)
            assert w.global_lists[prefix + f"supporters_{slot}"] == ["large", "small"]
            assert w.global_lists[prefix + "undecided"] == ["neutral"]
            assert test(w, "has_ballot", "small") and not test(w, "has_ballot", "outside")
    del w.g["ffpa_sc_bid_ballot_open"]
    run(w, "roll_call", TRACK="bid")
    assert not w.global_lists["ffpa_sc_bid_supporters_3"] and not w.global_lists["ffpa_sc_bid_undecided"]
    assert w.global_lists["ffpa_sc_chair_supporters_5"] == ["large", "small"]
    assert test(w, "has_ballot", "small")
    del w.g["ffpa_sc_chair_ballot_open"]
    assert not test(w, "has_ballot", "small")


def ballots():
    w = World()
    w.g.update(ffpa_sc_founded=1, ffpa_sc_member_count=3, ffpa_sc_agenda_leader=1)
    w.countries = ["seller", "pro", "con"]
    for c in w.countries:
        w.facts[c].update(ffpa_sc_member=True, ffpa_sc_v2_qualified=False, is_ai=False)
        w.vars[c]["ffpa_sc_diplo_weight"] = 10
    stub(w, "inspect_hqs", "rebuild_ranks", "fill_vacancies", "ai_quarter", "annual_credibility",
         "crisis_tick", "refresh_public", "collapse_tick", "recount_agenda", "ai_vote_regular",
         "ai_vote_emergency", "seat_council",
         "membership_changed", "diagnose_market")
    w.facts["con"].update(infamy=60, ffpa_sc_v2_major=False)
    w.facts["pro"]["ffpa_sc_v2_can_emergency"] = True
    for month in range(1, 127):
        w.date = month
        if month in (39, 83):
            run(w, "start_emergency", "pro", KIND="1", TARGET="con")
        run(w, "session_tick")
        assert w.g["ffpa_sc_regular_month"] == month % 42
        assert ("ffpa_sc_ballot_open" in w.g) == (month % 42 >= 36)
        if month % 42 == 36 or month == 83:
            assert all(w.vars[country].get("ffpa_sc_v2_ballot_ref") == "ffpa_sc_ballot"
                       for country in w.countries)
        if month in (39, 40, 41, 42):
            assert w.g["ffpa_sc_emergency_months_left"] == 42 - month
        if month in (83, 84, 85, 86):
            assert w.g["ffpa_sc_emergency_months_left"] == 86 - month
            assert ("ffpa_sc_emergency_eligible" in w.vars["seller"]) == (month < 86)
        if month == 39:
            for track in ("regular", "emergency"):
                def pledge(choice, buyer, withdraw=False):
                    article_id = "ffpa_sc_pledge_" + ("emergency_" if track == "emergency" else "") + choice
                    article = definitions("treaty_articles")[article_id]
                    assert child(article, "usage_limit").value == "once_per_side"
                    scope = "article" if withdraw else "article_options"
                    w.scopes[scope + ".source_country"] = "seller"
                    w.scopes[scope + ".target_country"] = buyer
                    w.scopes[scope + ".input_quantity"] = w.g[f"ffpa_sc_{track}_round"]
                    callback = "on_withdrawal" if withdraw else "on_entry_into_force"
                    w.execute(child(article, callback).value, None)
                    treaty = buyer + "_treaty"
                    w.facts[buyer]["any_scope_treaty"] = [treaty]
                    w.facts[treaty]["parties"] = {"seller", buyer}
                    articles = w.facts[treaty].setdefault("any_scope_article", set())
                    w.facts[article_id].update(has_type=article_id, source_country="seller", target_country=buyer,
                                               input_quantity=w.g[f"ffpa_sc_{track}_round"])
                    (articles.discard if withdraw else articles.add)(article_id)
                pledge("support", "pro")
                pledge("support", "pro")
                assert w.vars["pro"][f"ffpa_sc_{track}_purchases"] == 1
                assert w.vars["seller"][f"ffpa_sc_{track}_effective_vote"] == 1
                pledge("against", "con")
                assert w.vars["seller"][f"ffpa_sc_{track}_forced_neutral"] == 1
                assert w.vars["seller"][f"ffpa_sc_{track}_effective_vote"] == 0
                assert w.g[f"ffpa_sc_{track}_total_weight"] == 30
                assert w.g[f"ffpa_sc_{track}_neutral_weight"] >= 10
                run(w, "vote", "seller", TRACK=track, CHOICE="1")
                assert w.vars["seller"][f"ffpa_sc_{track}_effective_vote"] == 0
                if track == "emergency":
                    pledge("against", "con", True)
                    assert w.vars["seller"][f"ffpa_sc_{track}_effective_vote"] == 1
                    assert w.vars["seller"]["ffpa_sc_regular_forced_neutral"] == 1
                    pledge("against", "con")
        if month == 42:
            for track in ("regular", "emergency"):
                assert f"ffpa_sc_{track}_forced_neutral" not in w.vars["seller"]
                assert not w.lists["seller", f"ffpa_sc_{track}_buyers_support"]
                assert not w.lists["seller", f"ffpa_sc_{track}_buyers_against"]
                assert not test(w, "can_pledge", "seller", TRACK=track, CHOICE="support", BUYER="pro")
    for support, against, expected in ((34, 0, False), (35, 35, False), (35, 34, True)):
        w.g.update(ffpa_sc_regular_total_weight=100, ffpa_sc_regular_support_weight=support,
                   ffpa_sc_regular_against_weight=against)
        assert test(w, "passed", TRACK="regular") == expected


def ballot_journal():
    journal = definitions("journal_entries")["ffpa_sc_ballot"]
    outcome = child(journal, "outcome")
    for motion in (1, 8):
        world = World()
        world.g.update(ffpa_sc_regular_motion=motion, ffpa_sc_ballot_open=1)
        player = world.facts["player"]
        player.update(ffpa_sc_member=True, inactive={journal.key})
        world.vars["player"]["ffpa_sc_v2_ballot_ref"] = "stale"
        run(world, "refresh_ballot", "player")
        assert not player.get("journals")
        player["inactive"].clear()
        for member, regular, emergency in ((True, True, False), (True, True, True), (True, False, True),
                                          (False, False, True), (True, False, True), (True, False, False)):
            player["ffpa_sc_member"] = member
            for key, opened in (("ffpa_sc_ballot_open", regular), ("ffpa_sc_emergency_ballot_open", emergency)):
                if opened:
                    world.g[key] = 1
                else:
                    world.g.pop(key, None)
            expected = member and (regular or emergency)
            for field in ("is_shown_when_inactive", "possible"):
                assert world.test(child(journal, field).value, "player") == expected
            assert world.test(child(outcome, "trigger").value, "player") != expected
            for repeat in range(2):
                run(world, "refresh_ballot", "player")
                assert (world.vars["player"].get("ffpa_sc_v2_ballot_ref") == journal.key) == expected
            if not expected:
                world.execute(child(outcome, "effect").value, "player")
                player["journals"].remove(journal.key)
                assert "ffpa_sc_v2_ballot_ref" not in world.vars["player"]


def treaty_buyers():
    # The two buyers share a treaty, but only one is the target of this seller's article.
    w = World()
    w.countries = ["seller", "current", "expired"]
    w.scopes["ffpa_sc_seller"] = "seller"
    w.facts["treaty"]["parties"] = set(w.countries)
    for buyer in ("current", "expired"):
        w.facts[buyer]["any_scope_treaty"] = ["treaty"]
    for track in ("regular", "emergency"):
        w.g[f"ffpa_sc_{track}_round"] = 2
        verify = body("scripted_effects", V2 + "verify_" + track + "_articles")
        loops = [n for n in walk(verify) if n.key == "every_in_list" and
                 child(n, "variable").value.startswith(f"ffpa_sc_{track}_buyers_")]
        assert len(loops) == 2
        for loop in loops:
            kind = child(loop, "variable").value.split("_")[-1]
            article = "ffpa_sc_pledge_" + ("emergency_" if track == "emergency" else "") + kind
            w.facts["treaty"]["any_scope_article"] = ["active", "reverse"]
            for obj, source, target in [("active", "seller", "current"), ("reverse", "expired", "seller")]:
                w.facts[obj].update(has_type=article, source_country=source, target_country=target, input_quantity=2)
            predicate = child(loop, "limit").value
            assert [b for b in ("current", "expired") if w.test(predicate, b)] == ["expired"]
            assert [b for b in ("expired", "current") if w.test(predicate, b)] == ["expired"]
            w.facts["active"]["input_quantity"] = 1
            assert w.test(predicate, "current")
            article_body = definitions("treaty_articles")[article].value
            score, = (n.value for n in walk(article_body) if n.key == "inherent_accept_score"
                      and any(x.key == '"relations(scope:other_country)"' for x in walk(n.value)))
            w.scopes["other_country"] = "current"
            w.facts["seller"]["is_in_same_power_bloc"] = False
            for relation, expected in [(49, -20), (50, 10)]:
                w.facts["seller"].update({"relations": {"current": relation}, "relations_threshold:amicable": 50})
                assert w.number(score, "seller") == expected


def ai_relations():
    w = World()
    w.countries = ["voter", "partner"]
    w.g.update(ffpa_sc_ballot_open=1, ffpa_sc_regular_motion=1, ffpa_sc_emergency_ballot_open=1)
    for c in w.countries:
        w.facts[c].update(ffpa_sc_member=True, is_ai=c == "voter", any_scope_treaty=["t", "u"])
        w.vars[c]["ffpa_sc_diplo_weight"] = 20
    for name, kind in (("t", "alliance"), ("u", "defensive_pact")):
        w.facts[name].update(first_country="voter", second_country="partner", parties=set(w.countries),
                             any_scope_article=[kind])
        w.facts[kind]["has_type"] = kind
    for track in ("regular", "emergency"):
        prefix = "ffpa_sc_" + track + "_"
        w.g[prefix + "round"] = 1
        for c in w.countries:
            w.vars[c].update({prefix + "round": 1, prefix + "eligible": 1, prefix + "vote": 1})
        w.vars["voter"][prefix + "base"] = 0
        for relation in (49, 50, 49):
            w.facts["partner"]["relations"] = {"voter": relation}
            run(w, "respond", TRACK=track)
            assert w.vars["voter"][prefix + "vote"] == int(relation >= 50)
        # Two treaties and a leader are one partner. A duplicate would cross the threshold.
        w.facts["partner"]["relations"]["voter"] = 50
        w.facts["voter"]["power_bloc.power_bloc_leader"] = "partner"
        w.vars["voter"][prefix + "base"] = -6
        run(w, "respond", TRACK=track)
        assert w.vars["voter"][prefix + "vote"] == 0
        del w.facts["voter"]["power_bloc.power_bloc_leader"]

def headquarters():
    w = World()
    w.countries = ["host"]
    groups = definitions("production_method_groups")
    calls = [n for n in walk(body("scripted_effects", V2 + "schedule_bid")) if n.key == V2 + "try_bid"]
    assert [child(n, "HQ").value for n in calls[:4]] == ["1", "2", "3", "4"]
    for i, kind in enumerate(HQ, 1):
        w.facts["host"].update(is_ai=True, capital="old_state", ffpa_sc_member=True, ffpa_sc_v2_qualified=True,
                               gdp=10000, in_default=False, laws=set())
        w.facts["host"][V2 + f"qualification_{i}"] = True
        building = "building_ffpa_hq_" + kind
        methods = child(groups["pmg_ffpa_hq_" + kind], "production_methods").value
        assert len(methods) == 3, kind
        pm = f"ffpa_sc_hq_{kind}_pm"
        w.facts["old_state", building]["active_pm"] = methods[0].key
        assert test(w, "can_bid", "host", HQ=str(i))
        run(w, "nominate", HQ=str(i))
        assert w.g["ffpa_sc_bid_candidate_count"] == 1 and w.g["ffpa_sc_bid_candidate_1"] == "host"
        run(w, "build_hq", "host", HQ=str(i), K=kind)
        assert w.g[f"ffpa_sc_hq_{kind}_term_months"] == 96
        counts = [w.vars["host"].get(f"ffpa_sc_loan_count_{t}") for t in range(1, 7)]
        assert counts == [0] * 6  # The same country later hosts each of the other HQs.
        assert w.buildings["old_state"] == {building}
        assert w.g[pm] == 1, kind
        # Exercise the real inspection and parameterized reader in PM group order.
        retain = V2 + "retain_" + kind
        w.facts["host"][retain] = True
        for index, method in enumerate(methods, 1):
            w.facts["old_state", building]["active_pm"] = method.key
            w.g[pm] = -1
            run(w, "inspect_hqs")
            assert w.g[pm] == index, (kind, method.key, index, w.g[pm])
        del w.facts["old_state", building]["active_pm"]
        run(w, "inspect_hqs")
        assert w.g[pm] == 0, kind
        del w.facts["host"][retain]
        assert not test(w, "can_bid", "host", HQ=str(i % 4 + 1))
        w.facts["host"]["capital"] = "new_state"
        run(w, "inspect_hqs")
        assert not w.buildings["old_state"] and not w.buildings["new_state"]
        assert w.vars["host"]["ffpa_sc_hq_kind"] == w.g[f"ffpa_sc_hq_{kind}_term_months"] == 0
        assert all(f"ffpa_sc_hq_{kind}_{key}" not in w.g for key in ("host", "state"))
    bank = child(groups["pmg_ffpa_hq_recon_bank"], "production_methods").value
    assert len(bank) == 3 and sum(len(child(g, "production_methods").value) for g in groups.values()) == 12
    for pm in bank:
        assert not any("construction" in n.key for n in walk(definitions("production_methods")[pm.key].value))


def bank_capacity():
    class CheckedBank(dict):
        def get(self, key, default=None):
            assert not key.startswith("ffpa_sc_loan_count_") or key in self, key
            return super().get(key, default)

    for tier, gdp in enumerate((1, 2000000, 10000000, 40000000, 120000000, 400000000), 1):
        w = World()
        w.countries = ["bank", "borrower", "next"]
        for c in w.countries:
            w.facts[c]["is_ai"] = True
        w.facts["borrower"].update(gdp=gdp, ffpa_sc_v2_service=True, in_default=False, scaled_debt=0)
        w.vars["borrower"]["ffpa_sc_loan_months"] = 0
        assert not test(w, "can_borrow", "borrower")
        host = "ffpa_sc_hq_recon_bank_host"
        w.g[host] = "bank"
        w.vars["bank"] = bank = CheckedBank()
        key = f"ffpa_sc_loan_count_{tier}"
        # The button and AI can both evaluate before the first inspection.
        for _ in range(2):
            assert test(w, "can_borrow", "borrower") and not bank
        run(w, "prepare_bank", "bank")
        assert bank == {f"ffpa_sc_loan_count_{t}": 0 for t in range(1, 7)}
        for n in (0, 2046, 2047, 2048):
            bank[key] = n
            run(w, "prepare_bank", "bank")
            assert test(w, "can_borrow", "borrower") == (n < 2047)
            assert bank[key] == n
        run(w, "borrow", "borrower")
        assert "cash" not in w.vars["borrower"]
        bank[key] = 0
        run(w, "borrow", "borrower")
        assert bank[key] == 1
        del bank[key]
        run(w, "prepare_bank", "bank")
        assert key not in bank and not test(w, "has_loan_capacity", "bank", TIER=str(tier))
        assert not test(w, "receives_dividends", "bank")
        w.g[host] = "next"
        run(w, "prepare_bank", "next")
        for _ in range(2):
            run(w, "reconcile_loans")
            assert bank[key] == 1 and w.vars["next"][key] == 0
            assert test(w, "receives_dividends", "bank")
            assert w.vars["borrower"]["ffpa_sc_loan_bank"] == "bank"


def finance():
    mods = definitions("static_modifiers")
    for tier, (gdp, cash, weekly, interest) in enumerate((
        (1, 13000, 54, 4), (2000000, 65000, 270, 20), (10000000, 260000, 1080, 80),
        (40000000, 780000, 3240, 240), (120000000, 2600000, 10800, 800),
        (400000000, 7800000, 32400, 2400)), 1):
        w = World()
        w.countries = ["bank", "a", "b", "c"]
        w.g["ffpa_sc_hq_recon_bank_host"] = "bank"
        for c in w.countries:
            w.facts[c].update(is_ai=True, gdp=gdp, ffpa_sc_v2_service=True, in_default=False, scaled_debt=0)
        if tier > 1:
            w.facts["a"]["gdp"] -= 1
            assert w.number(V2 + "gdp_tier", "a") == tier - 1
            w.facts["a"]["gdp"] = gdp
        assert not test(w, "can_borrow", "bank")
        assert [w.number(V2 + "loan_quote_" + k, "a") for k in ("cash", "weekly", "dividend")] == [cash, weekly, interest]
        repay = V2 + f"loan_repay_{tier}_modifier"
        assert int(child(mods[repay], "country_expenses_add").value) == weekly
        for month in range(63):
            if month < 3:
                c = w.countries[month + 1]
                run(w, "borrow", c)
                run(w, "borrow", c)
                assert w.vars[c]["cash"] == cash and repay in w.mods[c]
                w.facts[c]["gdp"] *= 100  # Contract snapshots the tier.
            if month == 3: w.g["ffpa_sc_hq_recon_bank_host"] = "c"
            for c in w.countries[1:]:
                if month > w.countries.index(c) - 1: run(w, "loan_tick", c)
            run(w, "reconcile_loans")
            active = sum(0 <= month - offset < 60 for offset in range(3))
            amount = sum(int(child(mods[k], "country_minting_add").value) for k in w.mods["bank"])
            assert amount == interest * active
            assert sum(repay in w.mods[c] for c in w.countries) == active
        assert not any("ffpa_sc_loan_bank" in w.vars[c] for c in w.countries)
        for count in (2047, 1024, 513, 0):
            w.vars["bank"][f"ffpa_sc_loan_count_{tier}"] = count
            run(w, "pay_dividend", "bank", TIER=str(tier))
            assert sum(int(child(mods[k], "country_minting_add").value) for k in w.mods["bank"]) == count * interest


def charter():
    w = World()
    c = "member"
    w.g["ffpa_sc_charter_market"] = -1
    w.facts[c].update(ffpa_sc_member=True, laws={"law_type:law_isolationism", "law_type:law_command_economy"},
                      is_ai=True, enacting_any_law=False)
    mods = definitions("static_modifiers")
    for key, obj in mods.items():
        if key.startswith(V2) and "_full_" in key:
            middle = mods[key.replace("_full_", "_mid_")]
            full = {n.key: Decimal(n.value) for n in obj.value if n.key != "icon"}
            reduced = {n.key: Decimal(n.value) for n in middle.value if n.key != "icon"}
            assert reduced == {k: v * Decimal(".7") for k, v in full.items()}, key
    for score, tier in ((101, 2), (70, 2), (69, 1), (35, 1), (34, 0), (-1, 0)):
        w.g["ffpa_sc_credibility"] = score
        run(w, "tier")
        run(w, "apply_charters", c)
        assert w.g["ffpa_sc_credibility"] == max(0, min(100, score))
        assert w.g["ffpa_sc_credibility_tier"] == tier
        assert w.vars[c]["ffpa_sc_charter_market_status"] == -1
        for base in ("member", "charter_market_left_opposed"):
            for index, suffix in ((1, "mid"), (2, "full")):
                assert (V2 + base + "_" + suffix + "_modifier" in w.mods[c]) == (index == tier)
    w.g["ffpa_sc_credibility_tier"] = 2
    w.facts[c].update(enacting_any_law=True, currently_enacting_law="bill",
                      **{"currently_enacting_law.type": "law_type:law_free_trade"})
    run(w, "apply_charters", c)
    assert w.vars[c]["ffpa_sc_charter_market_status"] == 2
    assert V2 + "charter_market_left_opposed_full_modifier" not in w.mods[c]
    assert V2 + "reform_modifier" not in w.mods[c]
    run(w, "reform", c)
    assert V2 + "reform_modifier" in w.mods[c] and w.vars[c]["ffpa_sc_reform_cooldown"] == 12
    rates = {n.key: float(n.value) for n in mods[V2 + "reform_modifier"].value if n.key != "icon"}
    assert rates == {"country_law_enactment_success_add": .12, "country_law_enactment_speed_mult": .15,
                     "country_law_enactment_stall_mult": -.15, "country_authority_mult": -.10,
                     "country_legitimacy_base_add": -3, "state_radicals_from_political_movements_mult": .20}
    w.facts[c]["currently_enacting_law.type"] = "law_type:law_slavery_banned"
    run(w, "apply_charters", c)
    assert w.vars[c]["ffpa_sc_charter_market_status"] == -1 and V2 + "reform_modifier" not in w.mods[c]
    for axis, current, proposal, expected in (
        ("welfare_left", ("no_health_system", "child_labor_allowed"), "slavery_banned", True),
        ("welfare_left", ("slavery_banned", "child_labor_allowed"), "public_health_insurance", False),
        ("migration_left", ("closed_borders", "ethnostate"), "multicultural", True),
        ("migration_left", ("closed_borders", "ethnostate"), "national_supremacy", False),
        ("migration_right", ("no_migration_controls", "multicultural"), "closed_borders", True),
        ("welfare_right", ("worker_protections", "old_age_pension"), "poor_laws", True),
        ("security_right", (), "professional_army", False),
        ("security_left", (), "professional_army", False),
    ):
        w.facts[c]["laws"] = {"law_type:law_" + name for name in current}
        w.facts[c]["currently_enacting_law.type"] = "law_type:law_" + proposal
        assert test(w, axis + "_reforming", c) == expected, (axis, current, proposal)
        domain, direction = axis.split("_")
        w.g["ffpa_sc_charter_market"] = 0
        key = "ffpa_sc_charter_" + domain
        w.g[key] = -1 if direction == "left" else 1
        w.vars[c]["ffpa_sc_reform_cooldown"] = 0
        assert test(w, "can_reform", c) == (expected and domain != "security")
        w.g[key] = 0


def compliance_drive():
    active = "ffpa_sc_compliance_drive_active"
    modifier = V2 + "reform_modifier"
    hooks = {hook.key: hook for hook in parse((ROOT / "common/on_actions/ffpa_survivor_compact.txt").read_text())}
    for reason in ("manual", "ended", "changed", "unrelated", "sanction", "exit", "tier", "charter"):
        world = World()
        world.g.update(ffpa_sc_founded=1, ffpa_sc_credibility_tier=1, ffpa_sc_charter_market=-1)
        country = "member"
        facts = world.facts[country]
        facts.update(ffpa_sc_eligible=True, is_ai=True, enacting_any_law=True, currently_enacting_law="bill",
                     laws={"law_type:law_isolationism"}, **{"currently_enacting_law.type": "law_type:law_free_trade"})
        state = world.vars[country]
        state.update(ffpa_sc_membership=1, ffpa_sc_v2_initialized=1, ffpa_sc_reform_months=32,
                     ffpa_sc_reform_cooldown=44)
        world.mods[country][modifier] = 36
        for repeat in range(2):
            run(world, "init_country", country)
            assert modifier not in world.mods[country] and state["ffpa_sc_reform_cooldown"] == 8
        for month in range(8):
            assert not test(world, "can_reform", country)
            run(world, "country_tick", country)
        for months in (-1, 0, 1, 2, 96):
            state["ffpa_sc_sanction_months"] = months
            assert test(world, "can_reform", country) == (months == 0)
        del state["ffpa_sc_sanction_months"]
        assert test(world, "can_reform", country)
        for repeat in range(2):
            run(world, "reform", country)
        assert state[active] == "bill" and modifier in world.mods[country]
        assert world.events == [("add_radicals", country, "small_radicals", "upper")]
        if reason == "manual":
            run(world, "withdraw_drive", country)
            run(world, "reform", country)
        elif reason in ("ended", "changed", "unrelated"):
            hook = "law_ending" if reason == "ended" else "law_begun"
            if reason == "changed":
                facts["currently_enacting_law"] = "replacement"
            if reason == "unrelated":
                facts["currently_enacting_law.type"] = "law_type:law_poor_laws"
            world.execute(child(hooks[V2 + hook], "effect").value, country)
        elif reason == "sanction":
            state["ffpa_sc_sanction_months"] = 60
            run(world, "apply_sanction", country)
        elif reason == "exit":
            run(world, "remove_member", country)
        else:
            if reason == "tier":
                world.g["ffpa_sc_credibility"] = 34
                run(world, "tier")
            else:
                world.g["ffpa_sc_charter_market"] = 0
            run(world, "apply_charters", country)
        assert active not in state and modifier not in world.mods[country], reason
        assert state["ffpa_sc_reform_cooldown"] == 12
        if reason == "manual":
            for month in range(12):
                assert not test(world, "can_reform", country)
                run(world, "country_tick", country)
            assert test(world, "can_reform", country)


def withdrawal():
    for seat, kind in enumerate(HQ, 1):
        for action in ("leave", "relinquish_hq", "hq_choice"):
            for term in (0, 1, 96):
                world = World()
                world.countries = ["host", "council", "major", "minor", "outsider"]
                world.g.update(ffpa_sc_founded=1, ffpa_sc_credibility=70, ffpa_sc_epoch=2)
                world.scopes.update(ffpa_sc_event_hq=seat, ffpa_sc_event_epoch=2)
                for country in world.countries:
                    world.facts[country].update(is_ai=True, ffpa_sc_eligible=True, is_at_war=False, in_default=False, infamy=0,
                                                ffpa_sc_v2_qualified=True, ffpa_sc_v2_major=country in ("council", "major"))
                    if country != "outsider":
                        world.vars[country]["ffpa_sc_membership"] = 1
                world.vars["council"]["ffpa_sc_council_member"] = 1
                state = world.vars["host"]
                state.update(ffpa_sc_hq_kind=seat, ffpa_sc_hq_warning=1)
                prefix = "ffpa_sc_hq_" + kind
                world.g[prefix + "_host"] = "host"
                world.g[prefix + "_state"] = "original"
                world.g[prefix + "_term_months"] = term
                world.buildings["original"].add("building_ffpa_hq_" + kind)
                stub(world, "rebuild_ranks", "fill_vacancies", "refresh_public")
                if action == "hq_choice":
                    run(world, action, "host", MODE="4")
                else:
                    run(world, action, "host")
                assert not world.buildings["original"] and prefix + "_host" not in world.g
                assert ("ffpa_sc_hq_breach" in state) == (term > 0)
                assert world.mods["host"].get(V2 + "hq_breach_modifier", 0) == (24 if term else 0)
                if action != "leave":
                    assert test(world, "emergency_target_1", "host") == (term > 0)
                    assert "ffpa_sc_leave_cooldown_months" not in state and "ffpa_sc_membership" in state
                    assert V2 + "withdrawal_fallout_modifier" not in world.mods["host"]
                    continue
                assert not test(world, "emergency_target_1", "host")
                assert world.mods["host"][V2 + "withdrawal_fallout_modifier"] == 48
                assert [world.facts[name].get("relations", {}).get("host", 0)
                        for name in world.countries] == [0, -25, -15, 0, 0]
                for month in range(60):
                    assert state["ffpa_sc_leave_cooldown_months"] == 60 - month
                    assert not test(world, "can_join", "host")
                    run(world, "country_tick", "host")
                assert test(world, "can_join", "host")
                del state["ffpa_sc_leave_cooldown_months"]
                assert test(world, "can_join", "host")


def hegemony():
    modifiers = definitions("static_modifiers")
    for mode, decay in (("withdrawal_fallout", "-0.1"), ("hegemony", "-0.15")):
        modifier = modifiers[V2 + mode + "_modifier"]
        assert child(modifier, "country_infamy_decay_mult").value == decay
        for trade in ("import", "export"):
            assert child(modifier, f"state_{trade}_advantage_mult").value == "-0.1"
    embargo = definitions("diplomatic_actions")["embargo"]
    score = next(node for node in walk(embargo.value) if node.key == "propose_score")
    bonus = next(node for node in score.value if node.key == "if"
                 and any(item.value == "ffpa_sc_hegemony_active" for item in walk(node.value)))
    assert int(child(bonus, "add").value) > 0
    for member in (False, True):
        world = World()
        world.countries = ["claimant", "council"]
        world.g.update(ffpa_sc_founded=1, ffpa_sc_member_count=3)
        world.scopes["target_country"] = "claimant"
        world.facts["claimant"].update(ffpa_sc_eligible=True, ffpa_sc_v2_major=True)
        world.facts["council"]["ffpa_sc_member"] = True
        world.vars["council"]["ffpa_sc_council_member"] = 1
        if member:
            world.vars["claimant"].update(ffpa_sc_membership=1, ffpa_sc_sanction_months=60)
        stub(world, "membership_changed", "refresh_country")
        assert not world.test(child(bonus, "limit").value, "council")
        run(world, "declare_hegemony", "claimant")
        assert world.facts["council"]["relations"]["claimant"] == -25
        assert world.test(child(bonus, "limit").value, "council")
        assert not test(world, "sanctioned", "claimant")
        assert ("ffpa_sc_leave_cooldown_months" in world.vars["claimant"]) == member
        world.facts["council"]["ffpa_sc_member"] = False
        assert not world.test(child(bonus, "limit").value, "council")


def emergency_review():
    for case in ("passed", "lift", "departed", "ineligible", "no_liability", "no_quorum",
                 "superseded", "expired_lift", "missing", "rejected"):
        w = World()
        w.countries = ["pro", "target"]
        w.g.update(ffpa_sc_founded=1, ffpa_sc_member_count=2, ffpa_sc_credibility=70,
                   ffpa_sc_credibility_tier=2, ffpa_sc_charter_security=0)
        for c in w.countries:
            w.facts[c].update(ffpa_sc_eligible=True, ffpa_sc_v2_major=True, infamy=60,
                              is_ai=False, is_at_war=False)
            w.vars[c].update(ffpa_sc_membership=1, ffpa_sc_diplo_weight=10)
        w.vars["pro"].update(ffpa_sc_council_member=1, ffpa_sc_emergency_cooldown=0)
        stub(w, "ai_vote_emergency", "membership_changed", "refresh_country")
        target = w.vars["target"]
        lift = case in ("lift", "expired_lift")
        if lift:
            target["ffpa_sc_sanction_months"] = 24
        run(w, "start_emergency", "pro", KIND="2" if lift else "1", TARGET="target")
        assert w.g["ffpa_sc_emergency_months_left"] == 3
        for _ in range(2):
            run(w, "emergency_tick")
        w.g.update(ffpa_sc_crisis_hegemony_active=1, ffpa_sc_crisis_hegemony_right="target",
                   ffpa_sc_crisis_hegemony_score=50)
        stub(w, "update_crisis_bar")
        if case == "departed":
            run(w, "remove_member", "target")
        if case == "ineligible":
            w.facts["target"]["ffpa_sc_eligible"] = False
        if case == "no_liability":
            w.facts["target"]["infamy"] = 59.99
        if case == "no_quorum":
            w.g["ffpa_sc_member_count"] = 1
        if case == "superseded":
            target.update(ffpa_sc_sanction_months=91, ffpa_sc_severe_sanction=1)
        if case == "expired_lift":
            target["ffpa_sc_sanction_months"] = 0
        if case == "missing":
            del w.g["ffpa_sc_emergency_target"]
        if case == "rejected":
            target["ffpa_sc_emergency_vote"] = -1
        if case != "departed":
            run(w, "emergency_tick")
        assert "ffpa_sc_emergency_ballot_open" not in w.g and "ffpa_sc_emergency_target" not in w.g
        assert all("ffpa_sc_emergency_eligible" not in w.vars[c] for c in w.countries)
        assert w.g["ffpa_sc_last_emergency_result"] == {"passed": 1, "lift": 1, "rejected": -1}.get(case, 2)
        assert target.get("ffpa_sc_sanction_months", 0) == {"passed": 60, "superseded": 91}.get(case, 0)
        assert w.g["ffpa_sc_credibility"] == (85 if case == "passed" else 70)
        assert w.g["ffpa_sc_crisis_hegemony_score"] == {"passed": 54, "lift": 46, "rejected": 46}.get(case, 50)
        opening = "ffpa_sc.122" if lift else "ffpa_sc.121"
        result = {"passed": 123, "lift": 127, "rejected": 124, "missing": 126}.get(case, 125)
        expected = [(opening, c) for c in w.countries]
        expected.append((f"ffpa_sc.{result}", "pro"))
        if case != "ineligible":
            expected.append(("ffpa_sc.111" if case == "passed" else f"ffpa_sc.{result}", "target"))
        assert w.events == expected, (case, w.events)
        assert w.facts["pro"].get("relations", {}) == ({"target": -30} if case == "passed" else {})


def sanction_targets():
    w = World()
    w.g.update(ffpa_sc_founded=1, ffpa_sc_credibility_tier=2)
    c = "target"
    w.facts[c].update(ffpa_sc_eligible=True, ffpa_sc_v2_major=True, is_at_war=False)
    for member in (False, True):
        if member:
            w.vars[c]["ffpa_sc_membership"] = 1
        for axis, minimum in ((0, 60), (1, 60), (-1, 45)):
            w.g["ffpa_sc_charter_security"] = axis
            for infamy in (minimum - 0.01, minimum, 100):
                w.facts[c]["infamy"] = infamy
                assert test(w, "emergency_target_1", c) == (member and infamy >= minimum)
        w.facts[c]["infamy"] = 0
        w.vars[c]["ffpa_sc_hq_breach"] = 1
        assert test(w, "emergency_target_1", c) == member
        w.vars[c].pop("ffpa_sc_hq_breach")
        w.vars[c]["ffpa_sc_sanction_months"] = 60
        assert test(w, "emergency_target_2", c) == member
        run(w, "apply_sanction", c)
        assert bool(w.mods[c]) == member
        w.vars[c].pop("ffpa_sc_sanction_months")
        w.g.update(ffpa_sc_crisis_hegemony_right=c, ffpa_sc_crisis_hegemony_score=50)
        stub(w, "membership_changed", "close_crisis", "withdraw_drive")
        run(w, "finish_hegemony")
        assert w.vars[c].get("ffpa_sc_sanction_months", 0) == (96 if member else 0)
        assert ("ffpa_sc_severe_sanction" in w.vars[c]) == member
    assert not any(n.key == "add_modifier" and "subject_sanction" in child(n, "name").value
                   for n in walk(body("scripted_effects", V2 + "refresh_subject")))


def sanction_vote_weight():
    w = World()
    w.countries = ["voter", "target", "proposer"]
    w.g.update(ffpa_sc_emergency_target="target", ffpa_sc_emergency_proposer="proposer",
               ffpa_sc_charter_security=-1, ffpa_sc_emergency_round=1, ffpa_sc_emergency_ballot_open=1)
    for c in w.countries:
        w.facts[c].update(ffpa_sc_member=True, is_ai=True, infamy=0, is_at_war=False,
                          relations={"target": 20, "proposer": 0})
        w.vars[c].update(ffpa_sc_emergency_eligible=1, ffpa_sc_emergency_round=1, ffpa_sc_diplo_weight=10)
    w.vars["proposer"]["ffpa_sc_emergency_vote"] = 1
    for infamy, reason, vote in ((59.99, 4, -1), (60, 3, 0)):
        w.facts["target"]["infamy"] = infamy
        assert test(w, "emergency_target_1", "target")
        w.g["ffpa_sc_emergency_kind"] = 1
        run(w, "ai_vote_emergency")
        assert w.vars["voter"]["ffpa_sc_emergency_vote"] == vote
        assert w.vars["target"]["ffpa_sc_emergency_vote"] == -1
        run(w, "begin_sanction", "target")
        assert w.vars["target"]["ffpa_sc_sanction_reason"] == reason
        w.g["ffpa_sc_emergency_kind"] = 2
        run(w, "ai_vote_emergency")
        assert w.vars["voter"]["ffpa_sc_emergency_vote"] == -1
        assert w.vars["target"]["ffpa_sc_emergency_vote"] == 1
        run(w, "reset_sanction", "target")

def sanctions():
    key = "ffpa_sc_sanction_months"

    class CheckedVariables(dict):
        def get(self, name, default=None):
            assert name != key or name in self, "Reading missing sanction months"
            return super().get(name, default)

    assert sum(n.key == V2 + "tick_sanction" for n in body("scripted_effects", V2 + "country_tick")) == 1
    for months in (None, -1, 0, 1, 2, 96):
        w = World()
        w.facts["target"]["ffpa_sc_member"] = True
        w.vars["target"] = state = CheckedVariables()
        if months is not None:
            state[key] = months
        original = state.copy()
        assert test(w, "emergency_target_2", "target") == (months is not None and months > 0)
        assert test(w, "sanction_clear", "target") == (months in (None, 0))
        assert state == original
        stub(w, "apply_sanction")
        state["ffpa_sc_severe_sanction"] = 1
        run(w, "tick_sanction", "target")
        assert (key in state) == (months is not None)
        if months is not None:
            assert state[key] == (months - 1 if months > 0 else months)
        assert ("ffpa_sc_severe_sanction" in state) == (months != 1)
        assert w.calls.count((V2 + "apply_sanction", "target")) == int(months == 1)
        if months == 1:
            run(w, "tick_sanction", "target")
            assert state[key] == 0 and w.calls.count((V2 + "apply_sanction", "target")) == 1


def sanction_wars():
    w = World()
    w.g.update(ffpa_sc_founded=1, ffpa_sc_charter_security=0, ffpa_sc_emergency_round=3)
    w.countries = ["actor", "defender"]
    w.facts["actor"].update(ffpa_sc_member=True, is_at_war=True, any_diplomatic_play=["play"])
    for infamy, initiator, war, member, expected in (
        (34.99, "actor", True, True, False),
        (35, "actor", True, True, True),
        (35, "defender", True, True, False),
        (35, "actor", False, True, False),
        (35, "actor", True, False, False),
    ):
        w.facts["actor"]["infamy"] = infamy
        w.facts["defender"]["ffpa_sc_member"] = member
        w.facts["play"].update(prev="actor", initiator=initiator, is_war=war, target="defender")
        assert test(w, "emergency_target_1", "actor") == expected
        if expected:
            run(w, "begin_sanction", "actor")
            assert w.vars["actor"]["ffpa_sc_sanction_reason"] == 2
            run(w, "reset_sanction", "actor")
    # The war continues under collective security, but the member drops below 35 infamy.
    w.g["ffpa_sc_charter_security"] = -1
    w.facts["play"].update(initiator="actor", is_war=True)
    w.facts["defender"]["ffpa_sc_member"] = True
    w.facts["actor"]["infamy"] = 39.42
    assert test(w, "emergency_target_1", "actor")
    run(w, "begin_sanction", "actor")
    assert w.vars["actor"]["ffpa_sc_sanction_reason"] == 2
    w.facts["actor"]["infamy"] = 32.72
    stub(w, "apply_sanction")
    for month in range(1, 6):
        run(w, "tick_sanction", "actor")
        assert w.vars["actor"]["ffpa_sc_sanction_clean_months"] == month
    run(w, "tick_sanction", "actor")
    assert not test(w, "sanctioned", "actor")
    w.vars["actor"]["ffpa_sc_hq_breach"] = 1
    run(w, "begin_sanction", "actor")
    assert w.vars["actor"]["ffpa_sc_sanction_reason"] == 1


def sanction_expiry():
    w = World()
    c = "target"
    w.countries = [c]
    w.g.update(ffpa_sc_founded=1, ffpa_sc_member_count=3, ffpa_sc_credibility_tier=2,
               ffpa_sc_emergency_round=3, ffpa_sc_charter_security=-1)
    state, facts = w.vars[c], w.facts[c]
    state["ffpa_sc_membership"] = 1
    facts.update(is_ai=True, ffpa_sc_eligible=True, is_at_war=False, infamy=45, ffpa_sc_v2_major=False)
    run(w, "begin_sanction", c)
    run(w, "apply_sanction", c)
    state["ffpa_sc_sanction_answered"] = 1
    assert state["ffpa_sc_sanction_reason"] == 4
    for ground in ("infamy", "war", "breach", "none"):
        facts["infamy"] = 44.99
        facts["ffpa_sc_v2_aggressor"] = False
        state.pop("ffpa_sc_hq_breach", None)
        for m in range(1, 6):
            run(w, "tick_sanction", c)
            assert state["ffpa_sc_sanction_clean_months"] == m and w.mods[c]
        if ground == "infamy":
            facts["infamy"] = 45
        elif ground == "war":
            facts["ffpa_sc_v2_aggressor"] = True
        elif ground == "breach":
            state["ffpa_sc_hq_breach"] = 1
        run(w, "tick_sanction", c)
        if ground != "none":
            assert state["ffpa_sc_sanction_clean_months"] == 0
            assert state["ffpa_sc_sanction_reason"] == 4
    assert not w.mods[c] and state["ffpa_sc_sanction_months"] == 0 and w.g["ffpa_sc_roster_dirty"]
    assert not any("sanction" in k and k != "ffpa_sc_sanction_months" for k in state)
    facts["infamy"] = 60
    run(w, "begin_sanction", c)
    assert state["ffpa_sc_sanction_reason"] == 3
    for _ in range(59):
        run(w, "tick_sanction", c)
    assert state["ffpa_sc_sanction_months"] == 1
    run(w, "tick_sanction", c)
    assert not test(w, "sanctioned", c)
    facts["infamy"] = 0
    state.update(ffpa_sc_sanction_months=96, ffpa_sc_severe_sanction=1)
    for _ in range(6):
        run(w, "tick_sanction", c)
    assert state["ffpa_sc_sanction_months"] == 90 and "ffpa_sc_sanction_clean_months" not in state
    run(w, "apply_sanction", c)
    assert V2 + "containment_full_normal_modifier" in w.mods[c]
    stub(w, "apply_charters", "refresh_ballot")
    run(w, "remove_member", c)
    assert not w.mods[c] and state["ffpa_sc_sanction_months"] == 0 and "ffpa_sc_severe_sanction" not in state


def weight_tiers():
    w = World()
    w.g.update(ffpa_sc_founded=1, ffpa_sc_credibility_tier=2)
    # Synthetic mid/late-game inputs: GDP in millions, prestige, army and naval projection.
    for c, rank, gdp, prestige, army, navy in (
        ("top", "great_power", 2400, 6000, 7000, 3600),
        ("last", "great_power", 950, 2800, 3200, 1200),
        ("major", "major_power", 260, 800, 900, 250),
        ("minor", "minor_power", 65, 200, 180, 30),
        ("micro", "insignificant_power", 12, 50, 35, 5),
    ):
        w.countries.append(c)
        w.facts[c].update(country_rank="rank_value:" + rank, gdp=gdp * 10**6, prestige=prestige,
                          army_power_projection=army, naval_power_projection=navy, subjects=[],
                          ffpa_sc_member=True, techs_researched=40, is_power_bloc_leader=False)
        run(w, "init_country", c)
    w.facts["subject"].update(prestige=1200, gdp=400000000)
    w.facts["top"].update(subjects=["subject"], is_power_bloc_leader=True,
                         **{"power_bloc.num_power_bloc_members": 7})
    assert w.number(V2 + "weight_gdp_millions", "top") == 2600
    assert w.number(V2 + "weight_combined_prestige", "top") == 6600
    assert w.number(V2 + "weight_bloc", "top") == 24
    order = w.number(V2 + "council_order", "top")
    for tier in (None, 0, 1, 2):
        if tier is not None:
            w.g.update(ffpa_sc_chair_country="top", ffpa_sc_credibility_tier=tier)
            for c in ("top", "last"):
                w.vars[c]["ffpa_sc_council_member"] = 1
            assert abs(w.number(V2 + "weight_institution", "top") - 1.08 * (1 + .05 * tier)) < 1e-6
        run(w, "rebuild_ranks")
        weights = [w.vars[c]["ffpa_sc_diplo_weight"] for c in w.countries]
        assert w.g["ffpa_sc_total_weight"] == sum(weights)
        assert [w.g[f"ffpa_sc_weight_rank_{i}"] for i in range(1, 6)] == w.countries
        for other, (lo, hi) in zip(weights[1:], ((2, 3), (6, 10), (25, 50), (80, 150))):
            assert lo <= weights[0] / other <= hi, (tier, weights)
        print("  tier", tier, weights)
        assert w.number(V2 + "council_order", "top") + 1 == order
    for value in (9, 15, 16, 34):
        w.vars["minor"]["ffpa_sc_diplo_weight"] = value
        assert test(w, "ai_vote_worth_buying", "minor") == (value >= 16)
    w.vars["major"]["ffpa_sc_sanction_months"] = 1
    assert w.number(V2 + "weight", "major") == round(w.number(V2 + "weight_base", "major") / 2)
    w.facts["major"]["ffpa_sc_member"] = False
    w.vars["major"]["ffpa_sc_diplo_weight"] = 0
    assert w.number(V2 + "crisis_weight", "major") == weights[2]
    for field, suffix, half in (("gdp", "gdp", 8e9), ("prestige", "prestige", 24000),
                                ("army_power_projection", "army", 15000), ("naval_power_projection", "navy", 12000)):
        points = []
        for factor in (0, 1, 2, 3):
            w.facts["last"][field] = factor * half
            points.append(w.number(V2 + "weight_" + suffix, "last"))
        assert points[0] == 0 and points[1] > points[2] - points[1] > points[3] - points[2] > 0


def council():
    w = World()
    w.countries = ["overlord", "subject", "peer", "untrained"]
    for c in w.countries:
        w.facts[c].update(ffpa_sc_member=c != "subject", ffpa_sc_v2_qualified=c != "untrained",
                          techs_researched=5, gdp=50000000, prestige=100 if c == "overlord" else 50,
                          ffpa_sc_v2_weight_standing={"overlord": 100, "untrained": 200}.get(c, 50))
    run(w, "seat_council")
    assert "ffpa_sc_chair_country" not in w.g and w.g["ffpa_sc_council_1"] == "overlord" and w.g["ffpa_sc_council_2"] == "peer"
    assert "ffpa_sc_council_3" not in w.g
    assert w.vars["untrained"]["ffpa_sc_diplo_weight"] == 200
    assert w.vars["peer"]["ffpa_sc_diplo_weight"] == 54
    w.vars["overlord"]["ffpa_sc_sanction_months"] = 60
    run(w, "fill_vacancies")
    assert "ffpa_sc_chair_country" not in w.g and w.g["ffpa_sc_council_1"] == "peer" and "ffpa_sc_council_2" not in w.g
    # remove_member has already cleared the last incumbent's country flag.
    w.facts["peer"]["ffpa_sc_member"] = False
    del w.vars["peer"]["ffpa_sc_council_member"]
    run(w, "fill_vacancies")
    assert "ffpa_sc_council_1" not in w.g and "ffpa_sc_chair_country" not in w.g
    seats = w.calls.count((V2 + "seat_council", None))
    run(w, "fill_vacancies")
    assert w.calls.count((V2 + "seat_council", None)) == seats


def collapse():
    for outcome in ("rescue", "dissolve", "timeout"):
        w = World()
        w.g.update(ffpa_sc_founded=1, ffpa_sc_credibility=14, ffpa_sc_chair_country="chair", ffpa_sc_epoch=3)
        w.facts["chair"]["ffpa_sc_member"] = True  # An elected chair can lose its council seat.
        w.facts["chair"].update(gdp=1000000, in_default=False, scaled_debt=0)
        stub(w, "refresh_public", "rebuild_ranks", "seat_council")
        for _ in range(59): run(w, "collapse_tick")
        assert not w.events
        w.g["ffpa_sc_credibility"] = 15
        run(w, "collapse_tick")
        assert w.g["ffpa_sc_collapse_months"] == 0
        w.g["ffpa_sc_credibility"] = 14
        for _ in range(60): run(w, "collapse_tick")
        assert w.events == [("ffpa_sc.116", "chair")] and "ffpa_sc_collapse_pending" in w.g
        run(w, "collapse_tick" if outcome == "timeout" else outcome, "chair")
        if outcome == "rescue":
            assert w.g["ffpa_sc_credibility"] == 35 and w.vars["chair"]["cash"] == -8000
        else:
            assert "ffpa_sc_founded" not in w.g and w.g["ffpa_sc_rebuild_cooldown"] == 120
            stub(w, "initialize", "reconcile_loans")
            for month in range(1, 121):
                w.date = month
                run(w, "monthly")
                assert w.g["ffpa_sc_rebuild_cooldown"] == 120 - month
        assert "ffpa_sc_collapse_pending" not in w.g


def situations():
    pressure = World()
    pressure.countries = ["R", "L"]
    for c in pressure.countries:
        pressure.facts[c].update(ffpa_sc_v2_major=True, ffpa_sc_member=True, infamy=59,
                                 is_at_war=True, has_war_with=c == "L")
    assert not test(pressure, "revisionist", "R")
    pressure.facts["R"]["infamy"] = 60
    assert test(pressure, "revisionist", "R")
    pressure.facts["R"]["is_at_war"] = False
    assert not test(pressure, "revisionist", "R")
    pressure.vars["R"].update(ffpa_sc_hegemony_active=1, ffpa_sc_seized_member_state=1)
    assert test(pressure, "revisionist", "R")
    for scores, gap in (((16, 15, 10, 9), 3.5), ((16, 15, 9), 1)):
        pressure.countries = [f"c{i}" for i in range(len(scores))]
        for c, sol in zip(pressure.countries, scores):
            pressure.facts[c].update(ffpa_sc_member=True, average_sol=sol)
        pressure.g["ffpa_sc_member_count"] = len(scores)
        run(pressure, "measure_sol")
        assert pressure.g["ffpa_sc_sol_gap"] == gap
    for kind in ("hegemony", "migration"):
        prefix = "ffpa_sc_crisis_" + kind
        for win, final_score in ((1, 50), (-1, 49)):
            w = World()
            w.countries = ["L", "R"]
            w.g.update(ffpa_sc_member_count=10, ffpa_sc_chair_country="L", ffpa_sc_credibility_tier=1)
            w.facts[None]["roll"] = 0
            for c in w.countries:
                w.facts[c].update(ffpa_sc_member=True, is_ai=False, prestige=10, average_sol=12, interest_groups=[c + "_ig"],
                                  ffpa_sc_v2_revisionist=c == "R", ffpa_sc_v2_corridor_score=int(c == "L"),
                                  ffpa_sc_v2_border_score=int(c == "R"), laws=set())
            w.vars["L"]["ffpa_sc_council_member"] = 1
            stub(w, "register_situation", "invite_" + kind, "choose_side", "refresh_public",
                 "rebuild_ranks", "apply_sanction", "membership_changed", "measure_sol")
            w.states = ["s1", "s2", "s3"]
            for s in w.states: w.facts[s]["devastation"] = .15
            if kind == "migration":
                assert test(w, "migration_pressure")
                w.facts["s1"]["devastation"] = .149
                assert not test(w, "migration_pressure")
                for key, value in (("ffpa_sc_sol_gap", 3.5), ("ffpa_sc_charter_migration", -1)):
                    w.g[key] = value
                    assert test(w, "migration_pressure")
                    del w.g[key]
                w.g["ffpa_sc_sol_gap"] = 3.5
            else:
                w.g["ffpa_sc_crisis_migration_cooldown"] = 1
            threshold = 120 if kind == "hegemony" else 72
            w.g["ffpa_sc_age_months"] = threshold - 1
            run(w, "crisis_tick")
            assert prefix + "_active" not in w.g
            w.g["ffpa_sc_age_months"] = threshold
            if kind == "migration":
                w.g["ffpa_sc_member_count"] = 9
                run(w, "crisis_tick")
                assert prefix + "_active" not in w.g
                w.g["ffpa_sc_member_count"] = 10
            run(w, "crisis_tick")
            assert w.g[prefix + "_active"] and w.g[prefix + "_months"] == 36 and w.g[prefix + "_score"] == 50
            for c, side, weight in (("L", 1, 45), ("R", 2, 35)):
                w.vars[c].update({prefix + "_side": side, "ffpa_sc_diplo_weight": weight})
            run(w, "advance_crisis", CRISIS=kind)
            assert (w.g[prefix + "_left_power"], w.g[prefix + "_right_power"]) == (45, 35)
            assert w.g[prefix + "_score"] == 51
            w.g.update({prefix + "_months": 1, prefix + "_score": final_score})
            w.vars["R"]["ffpa_sc_diplo_weight"] = 45
            run(w, "advance_crisis", CRISIS=kind)
            assert w.g[prefix + "_outcome"] == win and prefix + "_active" not in w.g
            axis = "security" if kind == "hegemony" else "migration"
            assert w.g["ffpa_sc_charter_" + axis] == -win
            legacy = {"hegemony": ("order_maker", "iron_order"), "migration": ("great_migration", "native_revival")}[kind][win < 0]
            assert w.mods["L" if win == 1 else "R"][V2 + "legacy_" + legacy + "_modifier"] == 120
            assert w.g[prefix + "_cooldown"] == (240 if kind == "hegemony" else 216)
            assert not any(w.vars[c][prefix + "_side"] for c in w.countries)


def repeated_initialization():
    # Exercise the real initialization effects on both sides of the founding threshold.
    for count in (0, 1, 14, 15, 16):
        w = World()
        w.countries = [f"country{i}" for i in range(count)]
        for i, country in enumerate(w.countries):
            w.facts[country].update(ffpa_sc_eligible=True, has_technology_researched=True,
                                    is_revolutionary=False, is_secessionist=False, capital=country,
                                    ffpa_sc_v2_major=i < 3, interest_groups=[])
        run(w, "initialize")
        assert w.g["ffpa_sc_v2_state_ready"] and w.g["ffpa_sc_v2_schema"]
        assert w.g["ffpa_sc_eligible_tech_count"] == count
        assert w.g["ffpa_sc_eligible_major_count"] == min(3, count)
        assert all(w.vars[c]["ffpa_sc_sanction_months"] == 0 for c in w.countries)
        assert "ffpa_sc_member_sanctions_migrated" not in w.g
        if count < 15:
            w.g["ffpa_sc_founding_ready_months"] = 5
        else:
            w.g.update(ffpa_sc_founded=1, ffpa_sc_epoch=1, ffpa_sc_age_months=168,
                       ffpa_sc_emergency_ballot_open=1, ffpa_sc_emergency_months_left=2,
                       ffpa_sc_emergency_target="country0", ffpa_sc_emergency_kind=2,
                       ffpa_sc_ballot_open=1, ffpa_sc_regular_month=37)
            w.vars["country0"].update(ffpa_sc_membership=1, ffpa_sc_sanction_months=41,
                                      ffpa_sc_sanction_clean_months=4, ffpa_sc_sanction_round=9)
            w.vars["country1"].update(ffpa_sc_membership=1, ffpa_sc_sanction_months=81,
                                      ffpa_sc_severe_sanction=1, ffpa_sc_loan_months=18)
            w.mods["country1"][V2 + "hq_breach_modifier"] = 12
        before = deepcopy((w.g, w.vars, w.mods, w.lists, w.events))
        for _ in range(2):
            run(w, "initialize")
            assert (w.g, w.vars, w.mods, w.lists, w.events) == before
        assert w.calls.count((V2 + "count_founders", None)) == 1


def concurrent_tracks():
    from check_compact_v2_bid import Ballot
    w = Ballot()
    w.g.clear()
    run(w, "reset_session")
    run(w, "init_bid")
    run(w, "init_chair")
    w.g.update(ffpa_sc_epoch=1, ffpa_sc_founded=1, ffpa_sc_member_count=len(w.countries),
               ffpa_sc_age_months=11, ffpa_sc_regular_month=35, ffpa_sc_regular_months_left=1,
               ffpa_sc_regular_round=3, ffpa_sc_emergency_round=1, ffpa_sc_credibility=70,
               ffpa_sc_credibility_tier=2, ffpa_sc_chair_country="A", ffpa_sc_chair_term_months=7,
               ffpa_sc_chair_terms=1)
    for c in w.countries:
        w.facts[c].update(is_ai=False, is_subject=False, infamy=60 if c in ("A", "D") else 0,
                          is_at_war=False, enacting_any_law=False, states=[])
        before = w.vars[c].copy()
        run(w, "init_country", c)
        for key in ("ffpa_sc_diplo_weight", "ffpa_sc_prestige_rank", "ffpa_sc_tech_rank"):
            w.vars[c][key] = before[key]
        if c in ("A", "B", "C"):
            w.vars[c]["ffpa_sc_council_member"] = 1
            w.vars[c]["ffpa_sc_endorsement"] = 1 if c == "A" else 2
            run(w, "capture_signature", c)
    stub(w, "refresh_cmf")  # CMF roster and journal registration run in accession().
    run(w, "chair_prioritize", "A")
    run(w, "start_emergency", "B", KIND="1", TARGET="D")
    run(w, "start_recall", "B")
    run(w, "session_tick")
    assert w.g["ffpa_sc_agenda_leader"] == 2 and w.g["ffpa_sc_regular_motion"] == 1
    tracks = ("regular", "bid", "chair", "emergency", "recall")
    for track, left in zip(tracks, (6, 6, 6, 3, 3)):
        assert w.g[f"ffpa_sc_{track}_months_left"] == left
        assert w.g[f"ffpa_sc_{track}_total_weight"] == 585
    assert test(w, "has_ballot", "player")
    assert w.vars["player"][V2 + "ballot_ref"] == "ffpa_sc_ballot"

    def callback(track, buyer, delta=0, withdraw=False):
        direction = "support" if buyer == "A" else "against"
        suffix = {"regular": direction, "emergency": "emergency_" + direction}.get(track, track)
        article = definitions("treaty_articles")["ffpa_sc_pledge_" + suffix]
        scope = "article" if withdraw else "article_options"
        w.scopes.clear()
        w.scopes[scope + ".source_country"] = "player"
        w.scopes[scope + ".target_country"] = buyer
        w.scopes[scope + ".input_quantity"] = w.g[f"ffpa_sc_{track}_round"] + delta
        w.execute(child(article, "on_withdrawal" if withdraw else "on_entry_into_force").value, None)

    for track in tracks[:-1]:
        prefix = "ffpa_sc_" + track + "_"
        choice = prefix + ("effective_choice" if track in ("bid", "chair") else "effective_vote")
        button = None
        if track in ("regular", "emergency"):
            button = definitions("scripted_buttons")[V2 + "vote_" + track + "_button_support"]
            assert w.test(child(button, "possible").value, "player")
        callback(track, "A", delta=-1)
        assert w.vars["A"][prefix + "purchases"] == 0
        callback(track, "A")
        assert w.vars["player"][choice] == 1
        if button:
            assert not w.test(child(button, "possible").value, "player")
            w.execute(child(button, "effect").value, "player")
            assert w.vars["player"][prefix + "vote"] == 0
        callback(track, "A", delta=-1, withdraw=True)
        assert w.vars["player"][choice] == 1
        callback(track, "B")
        assert w.vars["player"][prefix + "forced_neutral"]
        assert w.vars["player"][choice] == 0
        assert w.g[prefix + "neutral_weight"] >= 150 and w.g[prefix + "total_weight"] == 585
    w.roll()
    w.scopes.clear()
    w = deepcopy(w)
    before = deepcopy((w.g, w.notifications, w.global_lists))
    for _ in range(2):
        run(w, "refresh_public")
        assert before == (w.g, w.notifications, w.global_lists)
    callback("chair", "B", withdraw=True)
    assert "player" in w.global_lists["ffpa_sc_chair_supporters_1"]
    assert "player" in w.global_lists["ffpa_sc_bid_undecided"]
    live = deepcopy(w)
    run(live, "wind_up")
    assert not any(k.endswith("_ballot_open") for k in live.g)
    assert all(live.g[f"ffpa_sc_{track}_total_weight"] == 0 for track in tracks)
    assert not any(group for key, group in live.global_lists.items()
                   if key.startswith(("ffpa_sc_bid_", "ffpa_sc_chair_")))
    for name in ("close_bid", "close_recall", "close_emergency", "close_chair_ballot"):
        run(w, name)
        assert test(w, "has_ballot", "player")
        assert w.vars["player"]["ffpa_sc_regular_forced_neutral"]
    run(w, "remove_member", "player")
    assert not test(w, "has_ballot", "player")
    run(w, "wind_up")
    assert w.notifications.count(("ffpa_sc_disqualified", "player")) == 1
    assert w.g["ffpa_sc_rebuild_cooldown"] == 120


def dashboard():
    w = World()
    w.countries = ["member", "lender", "major", "chair"]
    run(w, "reset_session")
    w.g.update(ffpa_sc_founded=1, ffpa_sc_credibility=74, ffpa_sc_credibility_tier=2,
               ffpa_sc_chair_country="chair", ffpa_sc_charter_security=1)
    for c in w.countries:
        run(w, "init_country", c)
        w.vars[c]["ffpa_sc_membership"] = 1
        w.facts[c].update(ffpa_sc_eligible=True, ffpa_sc_v2_major=c in ("chair", "major"),
                          is_ai=False, is_revolutionary=False, is_secessionist=False,
                          has_technology_researched=True, capital=c, in_default=False,
                          infamy=60 if c in ("major", "chair") else 0, scaled_debt=0.1, gdp=10**8)
    v = w.vars["member"]

    def selected(key):
        entries = definitions("customizable_localization")[V2 + key].value
        return next(child(item, "localization_key").value for item in entries
                    if item.key == "text" and w.test(child(item, "trigger").value, "member"))

    for hq, service, modifier in zip(HQ, ("bank", "academy", "health", "maritime"),
                                     (None, "certify_production", "recovery", "escort")):
        selector = "availability_" + service
        button = {"bank": "borrow_button", "academy": "certify_button_1",
                  "health": "recover_button", "maritime": "escort_button"}[service]
        possible = child(definitions("scripted_buttons")[V2 + button], "possible").value

        def check_service(label):
            assert selected(selector) == V2 + label
            assert w.test(possible, "member") == (label == "service_ready"), (button, label)

        check_service("service_vacant")
        w.g[f"ffpa_sc_hq_{hq}_host"] = "lender"
        w.facts["lender"][V2 + "retain_" + hq] = True
        v["ffpa_sc_sanction_months"] = 2
        check_service("service_banned")
        v["ffpa_sc_sanction_months"] = 0
        w.g["ffpa_sc_credibility_tier"] = 0
        check_service("service_suspended")
        w.g["ffpa_sc_credibility_tier"] = 2
        w.facts["member"]["in_default"] = True
        check_service("service_default")
        w.facts["member"]["in_default"] = False
        check_service("service_ready")
        cd = f"ffpa_sc_{service}_action_cooldown"
        v[cd] = 24
        check_service("cooling_" + service)
        shown = child(definitions("scripted_guis")[V2 + "active_" + service], "is_shown").value
        assert not w.test(shown, "member")
        if modifier:
            w.mods["member"][V2 + modifier + "_modifier"] = 12
            assert w.number(V2 + "remaining_" + service, "member") == 12
        else:
            v.update(ffpa_sc_loan_months=24, ffpa_sc_loan_bank="major")
            check_service("service_paying")
            assert selected("loan_payee") == V2 + "payee"
        assert w.test(shown, "member")
    for c in ("major", "chair"):
        w.vars[c]["ffpa_sc_hegemony_active"] = 1
    w.vars["chair"]["ffpa_sc_council_member"] = 1
    run(w, "annual_credibility")
    assert w.g["ffpa_sc_annual_hq"] == 1 and w.g["ffpa_sc_annual_infamy"] == -9
    assert w.g["ffpa_sc_annual_hegemony"] == -4 and w.g["ffpa_sc_chair_annual_delta"] == -10
    assert w.g["ffpa_sc_credibility"] == 52
    for c, weight, motion in zip(w.countries, (50, 40, 20, 5), (1, 2, 3, 2)):
        w.vars[c].update(ffpa_sc_diplo_weight=weight, ffpa_sc_endorsement=motion)
        run(w, "capture_signature", c)
    run(w, "recount_agenda")
    assert w.g["ffpa_sc_agenda_leader"] == 2 and selected("admission_2") == V2 + "sponsored"
    assert w.number(V2 + "queue_rank_2", "member") == 2 and w.number(V2 + "gap_2", "member") == 5
    assert w.number(V2 + "queue_rank_1", "member") == 1 and w.number(V2 + "gap_1", "member") == 0

    for crisis, index, offset in (("hegemony", 1, 120), ("migration", 3, 96)):
        assert selected(crisis + "_record") == V2 + crisis + "_unsettled"
        key = f"ffpa_sc_crisis_{crisis}_"
        for winner in (index, index + 1):
            w.g[key + "legacy"] = winner
            w.g[key + "cooldown"] = offset + 1
            assert selected(crisis + "_period") == V2 + crisis + "_remaining"
            w.g[key + "cooldown"] = offset
            assert selected(crisis + "_period") == V2 + "period_ended"
            assert selected(crisis + "_record") == V2 + f"record_{winner}"


def compatibility():
    w = World()
    w.countries = ["survivor"]
    w.facts["survivor"]["interest_groups"] = ["union"]
    w.mods["union"]["imf_ig_repression_modifier"] = 1
    w.mods["survivor"].update(ztr_onu_member=1, unrelated=1)
    run(w, "purge_legacy")
    assert not w.mods["union"]
    assert w.mods["survivor"] == {"unrelated": 1} and "ffpa_sc_legacy_invitee" in w.vars["survivor"]
    w.vars["survivor"]["ffpa_sc_membership"] = 1
    run(w, "purge_legacy")
    w.facts["survivor"]["ffpa_sc_eligible"] = True
    for founded, expected in ((False, False), (True, True)):
        if founded: w.g["ffpa_sc_founded"] = 1
        assert w.test(body("scripted_triggers", "ztr_is_un_member"), "survivor") == expected
    del w.vars["survivor"]["ffpa_sc_membership"]
    assert not w.test(body("scripted_triggers", "ztr_is_un_member"), "survivor")
    hooks = parse((ROOT / "common/on_actions/ffpa_survivor_compact.txt").read_text())
    assert [n.key for n in walk(child(next(n for n in hooks if n.key == "ffpa_sc_v2_pulse"), "effect").value)] == [V2 + "monthly"]


if __name__ == "__main__":
    for scenario in (founding, accession, dashboard, concurrent_tracks, roll_calls, emergency_review, sanction_targets, sanction_vote_weight,
                     sanctions, sanction_wars, sanction_expiry,
                     weight_tiers, council, ballots, ballot_journal, treaty_buyers, ai_relations,
                     headquarters, bank_capacity, finance, charter, compliance_drive, withdrawal, hegemony,
                     collapse, situations, repeated_initialization, compatibility):
        scenario()
        print("PASS", scenario.__name__)
