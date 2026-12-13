"""Run deterministic regression scenarios through the Compact's shipped effects and triggers."""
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
        w.facts[c].update(ffpa_sc_eligible=True, has_technology_researched=i < 14,
                          ffpa_sc_v2_major=i < 3, prestige=i, is_ai=True)
    run(w, "count_founders")
    assert w.g["ffpa_sc_eligible_tech_count"] == 14 and w.g["ffpa_sc_eligible_major_count"] == 3
    assert not w.test(possible, "country0")
    w.facts["country14"]["has_technology_researched"] = True
    w.facts["country2"]["ffpa_sc_v2_major"] = False
    run(w, "monthly")
    assert w.g["ffpa_sc_eligible_tech_count"] == 15 and w.g["ffpa_sc_eligible_major_count"] == 2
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

    w.facts["country14"]["ffpa_sc_eligible"] = False
    w.date = 7
    run(w, "monthly")
    assert not w.test(possible, "country1") and w.g["ffpa_sc_founding_ready_months"] == 0
    w.facts["country14"]["ffpa_sc_eligible"] = True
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


def ballots():
    w = World()
    w.g.update(ffpa_sc_founded=1, ffpa_sc_member_count=3, ffpa_sc_agenda_leader=1)
    w.countries = ["seller", "pro", "con"]
    for c in w.countries:
        w.facts[c].update(ffpa_sc_member=True, is_ai=False)
        w.vars[c]["ffpa_sc_diplo_weight"] = 10
    stub(w, "inspect_hqs", "rebuild_ranks", "fill_vacancies", "ai_quarter", "annual_credibility",
         "crisis_tick", "refresh_public", "collapse_tick", "recount_agenda", "ai_vote_regular",
         "ai_vote_emergency", "verify_regular_articles", "verify_emergency_articles", "seat_council",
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
                    callback = "on_withdrawal" if withdraw else "on_entry_into_force"
                    w.execute(child(article, callback).value, None)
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
    # Two different candidate buyers cannot both receive the seller's headquarters vote.
    w.g.update(ffpa_sc_regular_motion=9, ffpa_sc_bid_candidate_1="pro", ffpa_sc_bid_candidate_2="con")
    for i in (1, 2): w.facts["seller"][V2 + f"slot_{i}"] = True
    w.lists["seller", "ffpa_sc_regular_buyers_bid"].update(("pro", "con"))
    run(w, "refresh_regular_bid", "seller")
    assert w.vars["seller"]["ffpa_sc_bid_effective_choice"] == 0
    assert w.vars["seller"]["ffpa_sc_bid_forced_neutral"]


def ballot_journal():
    journal = definitions("journal_entries")["ffpa_sc_ballot"]
    outcome = child(journal, "outcome")
    for motion in (1, 9):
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
        verify = body("scripted_effects", V2 + "verify_" + track + "_articles")
        loops = [n for n in walk(verify) if n.key == "every_in_list" and
                 child(n, "variable").value.startswith(f"ffpa_sc_{track}_buyers_")]
        assert len(loops) == (3 if track == "regular" else 2)
        for loop in loops:
            kind = child(loop, "variable").value.split("_")[-1]
            article = "ffpa_sc_pledge_" + ("emergency_" if track == "emergency" else "") + kind
            w.facts["treaty"]["any_scope_article"] = ["active", "reverse"]
            for obj, source, target in [("active", "seller", "current"), ("reverse", "expired", "seller")]:
                w.facts[obj].update(has_type=article, source_country=source, target_country=target)
            predicate = child(loop, "limit").value
            assert [b for b in ("current", "expired") if w.test(predicate, b)] == ["expired"]
            assert [b for b in ("expired", "current") if w.test(predicate, b)] == ["expired"]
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
    w.scopes["ffpa_sc_voter"] = "voter"
    w.vars["partner"].update(ffpa_sc_regular_eligible=1, ffpa_sc_emergency_eligible=1)
    w.facts["partner"]["relations_threshold:amicable"] = 50
    w.g["ffpa_sc_emergency_target"] = "partner"
    for slot in range(1, 4):
        w.g[f"ffpa_sc_bid_candidate_{slot}"] = "partner"
    for effect, actor, expected in [("align_regular", "partner", 2), ("align_emergency", "partner", 2),
                                    ("ai_vote_regular", "voter", 3), ("ai_vote_emergency", "voter", 1)]:
        script = body("scripted_effects", V2 + effect)
        assert any(n.key == "save_scope_as" and n.value == "ffpa_sc_voter" for n in walk(script))
        limits = [n.value for n in walk(script) if n.key == "limit"
                  and any(x.key == '"relations(scope:ffpa_sc_voter)"' for x in walk(n.value))]
        assert len(limits) == expected
        for relation in (49, 50):
            w.facts["partner"]["relations"] = {"voter": relation}
            assert all(w.test(limit, actor) == (relation >= 50) for limit in limits)


def headquarters():
    w = World()
    w.countries = ["host"]
    calls = [n for n in walk(body("scripted_effects", V2 + "regular_tick")) if n.key == V2 + "nominate"]
    assert [[(arg.key, arg.value) for arg in call.value] for call in calls] == [
        [("HQ", str(i))] for i in range(1, 5)]
    for i, kind in enumerate(HQ, 1):
        w.facts["host"].update(capital="old_state", ffpa_sc_member=True, gdp=10000, in_default=False, laws=set())
        w.facts["host"][V2 + f"qualification_{i}"] = True
        stub(w, "read_pm_" + kind)
        assert test(w, "can_bid", "host", HQ=str(i))
        w.execute([calls[i - 1]], None)
        assert w.g["ffpa_sc_bid_candidate_count"] == 1 and w.g["ffpa_sc_bid_candidate_1"] == "host"
        run(w, "build_hq", "host", HQ=str(i), K=kind)
        assert w.g[f"ffpa_sc_hq_{kind}_term_months"] == 96
        counts = [w.vars["host"].get(f"ffpa_sc_loan_count_{t}") for t in range(1, 7)]
        assert counts == [0] * 6  # The same country later hosts each of the other HQs.
        assert w.buildings["old_state"] == {"building_ffpa_hq_" + kind}
        assert not test(w, "can_bid", "host", HQ=str(i % 4 + 1))
        w.facts["host"]["capital"] = "new_state"
        run(w, "inspect_hqs")
        assert not w.buildings["old_state"] and not w.buildings["new_state"]
        assert w.vars["host"]["ffpa_sc_hq_kind"] == w.g[f"ffpa_sc_hq_{kind}_term_months"] == 0
        assert all(f"ffpa_sc_hq_{kind}_{key}" not in w.g for key in ("host", "state"))
    groups = definitions("production_method_groups")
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
            w.facts[c].update(gdp=gdp, ffpa_sc_v2_service=True, in_default=False, scaled_debt=0)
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
        ("security_right", (), "professional_army", True),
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
                    world.facts[country].update(ffpa_sc_eligible=True, is_at_war=False, in_default=False, infamy=0,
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
        stub(w, "ai_vote_emergency", "membership_changed", "verify_emergency_articles", "refresh_country")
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
        assert w.events == ([("ffpa_sc.111", "target")] if case == "passed" else [])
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
    w.countries = ["voter", "target"]
    w.g.update(ffpa_sc_emergency_target="target", ffpa_sc_charter_security=-1, ffpa_sc_emergency_round=1)
    w.facts["voter"].update(ffpa_sc_member=True, is_ai=True)
    w.vars["voter"]["ffpa_sc_emergency_eligible"] = 1
    w.facts["target"].update(ffpa_sc_member=True, is_ai=False, is_at_war=False,
                             is_in_same_power_bloc=False, relations={"voter": 50})
    w.facts["target"]["relations_threshold:amicable"] = 50
    stub(w, "align_emergency", "tally")
    # An amicable voter opposes a charter-only case, but abstains at the general threshold.
    for infamy, reason, vote in ((59.99, 4, -1), (60, 3, 0)):
        w.facts["target"]["infamy"] = infamy
        assert test(w, "emergency_target_1", "target")
        w.g["ffpa_sc_emergency_kind"] = 1
        run(w, "ai_vote_emergency")
        assert w.vars["voter"]["ffpa_sc_emergency_vote"] == vote
        run(w, "begin_sanction", "target")
        assert w.vars["target"]["ffpa_sc_sanction_reason"] == reason
        w.g["ffpa_sc_emergency_kind"] = 2
        run(w, "ai_vote_emergency")
        assert w.vars["voter"]["ffpa_sc_emergency_vote"] == -vote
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
    facts.update(ffpa_sc_eligible=True, is_at_war=False, infamy=45, ffpa_sc_v2_major=False)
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


def council():
    w = World()
    w.countries = ["overlord", "subject", "peer"]
    w.facts["overlord"].update(country_rank="rank_value:major_power", prestige=200, gdp=50000000,
                               subjects=["subject"], is_power_bloc_leader=False)
    w.facts["subject"].update(prestige=80, gdp=20000000)
    assert w.number(V2 + "weight", "overlord") == 10 + 20 + 12 + 12 + 4
    w.facts["overlord"].update(prestige=1e9, gdp=1e12, is_power_bloc_leader=True,
                               **{"power_bloc.num_power_bloc_members": 20})
    assert w.number(V2 + "weight", "overlord") == 10 + 20 + 120 + 120 + 4 + 20 + 18
    for c in w.countries:
        w.facts[c]["ffpa_sc_member"] = c != "subject"
        w.vars[c]["ffpa_sc_diplo_weight"] = 100 if c == "overlord" else 50
    run(w, "seat_council")
    assert w.g["ffpa_sc_chair_country"] == "overlord" and w.g["ffpa_sc_council_2"] == "peer"
    assert "ffpa_sc_council_3" not in w.g
    w.vars["overlord"]["ffpa_sc_sanction_months"] = 60
    run(w, "seat_council")
    assert w.g["ffpa_sc_chair_country"] == "peer" and "ffpa_sc_council_2" not in w.g


def collapse():
    for outcome in ("rescue", "dissolve", "timeout"):
        w = World()
        w.g.update(ffpa_sc_founded=1, ffpa_sc_credibility=14, ffpa_sc_chair_country="chair", ffpa_sc_epoch=3)
        w.vars["chair"]["ffpa_sc_council_member"] = 1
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
                w.facts[c].update(ffpa_sc_member=True, is_ai=False, prestige=10, average_sol=12,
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
            for c, side, weight in (("L", 1, 45), ("R", 2, 20)):
                w.vars[c].update({prefix + "_side": side, "ffpa_sc_diplo_weight": weight})
            run(w, "advance_crisis", CRISIS=kind)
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


def sanction_migration():
    for valid in (False, True):
        w = World()
        w.g.update(ffpa_sc_v2_state_ready=1, ffpa_sc_v2_schema=1, ffpa_sc_founded=1, ffpa_sc_epoch=1,
                   ffpa_sc_member_count=2, ffpa_sc_age_months=168, ffpa_sc_credibility_tier=2,
                   ffpa_sc_emergency_ballot_open=1, ffpa_sc_emergency_months_left=2,
                   ffpa_sc_emergency_kind=2 if valid else 1,
                   ffpa_sc_emergency_target="member" if valid else "outside",
                   ffpa_sc_ballot_open=1, ffpa_sc_regular_month=37)
        w.countries = ["outside", "subject", "host", "member", "severe", "orphan"]
        for c in w.countries:
            w.facts[c]["ffpa_sc_eligible"] = c != "subject"
            w.vars[c].update(ffpa_sc_emergency_eligible=1, ffpa_sc_regular_eligible=1)
        w.vars["host"].update(ffpa_sc_target_1="outside", ffpa_sc_target_2="member")
        w.vars["outside"].update(ffpa_sc_sanction_months=30, ffpa_sc_sanction_round=11,
                                 ffpa_sc_sanction_answered=1, ffpa_sc_loan_months=18)
        w.vars["host"].update(ffpa_sc_sanction_months=24, ffpa_sc_hq_breach=1,
                              ffpa_sc_hegemony_active=1, ffpa_sc_severe_sanction=1)
        w.vars["member"].update(ffpa_sc_membership=1, ffpa_sc_sanction_months=41, ffpa_sc_sanction_round=9)
        w.vars["severe"].update(ffpa_sc_membership=1, ffpa_sc_sanction_months=81, ffpa_sc_severe_sanction=1)
        w.mods["outside"][V2 + "sanction_full_normal_modifier"] = 0
        w.mods["host"].update(ffpa_sc_v2_containment_mid_enforced_modifier=0, ffpa_sc_v2_hq_breach_modifier=12)
        w.mods["orphan"][V2 + "sanction_mid_normal_modifier"] = 0
        for tier in ("full", "mid"):
            for mode in ("normal", "enforced"):
                w.mods["subject"][V2 + f"subject_sanction_{tier}_{mode}_modifier"] = 0
        run(w, "initialize")
        assert all(not w.mods[c] for c in ("outside", "subject", "orphan"))
        assert w.mods["host"] == {V2 + "hq_breach_modifier": 12}
        assert w.vars["host"]["ffpa_sc_hegemony_active"] and w.vars["host"]["ffpa_sc_hq_breach"]
        assert not any("sanction" in k and v for c in ("outside", "host") for k, v in w.vars[c].items())
        assert "ffpa_sc_target_1" not in w.vars["host"] and w.vars["host"]["ffpa_sc_target_2"] == "member"
        assert w.vars["outside"]["ffpa_sc_loan_months"] == 18
        assert w.vars["member"]["ffpa_sc_sanction_months"] == 41
        assert w.vars["member"]["ffpa_sc_sanction_clean_months"] == 0
        assert w.vars["severe"]["ffpa_sc_sanction_months"] == 81
        assert w.vars["severe"]["ffpa_sc_severe_sanction"] and "ffpa_sc_sanction_clean_months" not in w.vars["severe"]
        assert ("ffpa_sc_emergency_ballot_open" in w.g) == valid
        assert w.g["ffpa_sc_regular_month"] == 37 and w.g["ffpa_sc_ballot_open"]
        assert w.g["ffpa_sc_age_months"] == 168 and w.g["ffpa_sc_epoch"] == 1
        w.vars["member"]["ffpa_sc_sanction_clean_months"] = 4
        run(w, "initialize")
        assert w.vars["member"]["ffpa_sc_sanction_clean_months"] == 4
        assert w.calls.count((V2 + "migrate_sanctions", None)) == 1
    w = World()
    w.g.update(ffpa_sc_v2_state_ready=1, ffpa_sc_v2_schema=1, ffpa_sc_founding_ready_months=5)
    run(w, "initialize")
    assert w.g["ffpa_sc_founding_ready_months"] == 0 and "ffpa_sc_founded" not in w.g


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
    for scenario in (founding, emergency_review, sanction_targets, sanction_vote_weight,
                     sanctions, sanction_wars, sanction_expiry,
                     council, ballots, ballot_journal, treaty_buyers, ai_relations,
                     headquarters, bank_capacity, finance, charter, compliance_drive, withdrawal, hegemony,
                     collapse, situations, sanction_migration, compatibility):
        scenario()
        print("PASS", scenario.__name__)
