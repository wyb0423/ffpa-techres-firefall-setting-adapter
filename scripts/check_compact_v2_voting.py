"""Exercise the third-design rules via actual Compact effects. No game writes."""
from itertools import product
from copy import deepcopy

from compact_script import child, definitions
from check_compact_v2_model import World, run, stub, test
from check_compact_v2_charters_notify import Session, AXES, V
F = "ffpa_sc_"


def check_lift(clean, months, severe=False):
    w = World()
    w.countries = ["pro", "target"]
    w.g.update(ffpa_sc_founded=1, ffpa_sc_member_count=2, ffpa_sc_credibility=70,
               ffpa_sc_credibility_tier=2, ffpa_sc_charter_security=0)
    for c in w.countries:
        w.facts[c].update(ffpa_sc_eligible=True, ffpa_sc_v2_major=True, infamy=0, is_ai=False, is_at_war=False)
        w.vars[c].update(ffpa_sc_membership=1, ffpa_sc_diplo_weight=10)
    w.vars["pro"].update(ffpa_sc_council_member=1, ffpa_sc_emergency_cooldown=0)
    stub(w, "ai_vote_emergency", "membership_changed", "refresh_country")
    v = w.vars["target"]
    v["ffpa_sc_sanction_months"] = months
    if severe:
        v["ffpa_sc_severe_sanction"] = 1
    else:
        v["ffpa_sc_sanction_clean_months"] = clean
    run(w, "start_emergency", "pro", KIND="2", TARGET="target")
    assert w.vars["pro"]["ffpa_sc_emergency_cooldown"] == 48
    for _ in range(3):
        run(w, "tick_sanction", "target")
        if "ffpa_sc_emergency_ballot_open" in w.g:
            run(w, "emergency_tick")
    result = w.g["ffpa_sc_last_emergency_result"]
    natural = months if severe else min(months, 6 - clean)
    assert result == (1 if natural > 3 else 2)
    assert w.g["ffpa_sc_credibility"] == 70
    return max(0, natural - 3)


def crisis(axis, origin, step, delta):
    w = Session()
    key = "ffpa_sc_charter_" + axis
    event = "migration" if axis == "migration" else "hegemony"
    motion = (5 if axis == "migration" else 7) + int(step == 1)
    w.g.update(ffpa_sc_regular_month=35, ffpa_sc_regular_months_left=1, ffpa_sc_chair_term_months=0)
    w.g[key] = origin
    w.stub("ai_vote_regular", "rebuild_ranks", "seat_council", "verify_regular_articles",
           "record_legacy", "crisis_dispatch", "close_crisis", "membership_changed")
    for c in w.countries:
        w.vars[c]["ffpa_sc_endorsement"] = motion
        w.do("capture_signature", c)
    w.do("regular_tick")
    assert w.g["ffpa_sc_regular_motion"] == motion and "ffpa_sc_ballot_open" in w.g
    for c in w.countries:
        w.vars[c]["ffpa_sc_regular_vote"] = 1
    w.g["ffpa_sc_crisis_" + event + "_score"] = 70 if delta == -1 else 30
    w.g["ffpa_sc_crisis_" + event + "_right"] = "other"
    w.facts["other"]["ffpa_sc_v2_crisis_participant_hegemony"] = True
    w.do("finish_" + event)
    shifted = w.g[key]
    assert shifted == max(-1, min(1, origin + delta))
    credibility = w.g["ffpa_sc_credibility"]
    cancel = shifted != origin
    assert ("ffpa_sc_ballot_open" not in w.g) == cancel
    assert w.g["ffpa_sc_regular_month"] == 36
    if cancel:
        assert w.g["ffpa_sc_last_regular_result"] == 2 and w.g["ffpa_sc_regular_total_weight"] == 0
        assert all(("ffpa_sc_regular_eligible" not in w.vars[c] for c in w.countries))
    for _ in range(6):
        w.do("regular_tick")
    assert w.g["ffpa_sc_regular_month"] == 0 and "ffpa_sc_ballot_open" not in w.g
    assert w.g["ffpa_sc_credibility"] == credibility + (0 if cancel else 4)
    assert w.g[key] == (shifted if cancel else shifted + step)
    assert abs(w.g[key]) <= 1


def lifecycle():
    for (a, (o, s), delta) in product(("migration", "security"), [(0, 1), (0, -1), (1, -1), (-1, 1)], (-1, 1)):
        crisis(a, o, s, delta)
    for months in (3, 4, 24):
        for clean in range(1, 6):
            check_lift(clean, months)
    assert check_lift(0, 96, True) == 93


def delegation(n=8):
    w = World()
    w.countries = [f"c{i}" for i in range(n)]
    w.g.update(ffpa_sc_founded=1, ffpa_sc_member_count=n, ffpa_sc_epoch=1,
               ffpa_sc_credibility=70, ffpa_sc_credibility_tier=2, ffpa_sc_regular_round=0,
               ffpa_sc_emergency_round=0, ffpa_sc_regular_month=0, ffpa_sc_regular_months_left=36)
    for axis in AXES:
        w.g[F + "charter_" + axis] = 0
    for i, c in enumerate(w.countries):
        w.facts[c].update(is_ai=True, ffpa_sc_member=True, ffpa_sc_v2_major=i < 5,
                          is_at_war=False, infamy=0, average_sol=15, enacting_any_law=False,
                          government=set(), laws=set(), gdp=10**8, scaled_debt=.2, total_export_value=200000,
                          relations={p: 0 for p in w.countries}, ideology={p: 0 for p in w.countries})
        w.vars[c].update(ffpa_sc_diplo_weight=20, ffpa_sc_endorsement=0, ffpa_sc_emergency_cooldown=0)
        if i < 5:
            w.vars[c]["ffpa_sc_council_member"] = 1
    # Engine sinks and unrelated effects. All decisions and vote counting run the actual script.
    stub(w, "refresh_ballot", "rebuild_ranks", "seat_council", "charter_debate", "regular_receipt",
         "membership_changed", "refresh_country")
    run(w, "draw_order")
    return w


def volunteers():
    # No pressure from a hypothetical sponsor. A hostile junior can volunteer before a friendly senior.
    for volunteer in [None, *range(5)]:
        w = delegation()
        w.facts["c7"]["infamy"] = 60
        for i in range(5):
            w.facts[f"c{i}"]["relations"]["c7"] = -30 if volunteer == i else 85
        run(w, "seek_emergency")
        if volunteer is None:
            assert F + "emergency_ballot_open" not in w.g
            assert all(w.vars[c][F + "emergency_cooldown"] == 0 for c in w.countries)
            w.facts["c0"]["is_ai"] = False
            assert test(w, "can_emergency", "c0", TARGET="c7", KIND="1")
            run(w, "start_emergency", "c0", TARGET="c7", KIND="1")
            run(w, "vote", "c0", TRACK="emergency", CHOICE="-1")
            assert w.vars["c0"][F + "emergency_effective_vote"] == -1
        else:
            pro = f"c{volunteer}"
            assert w.g[F + "emergency_proposer"] == pro
            assert w.vars[pro][F + "emergency_cooldown"] == 48
            assert w.vars[pro][F + "emergency_alignment"] == w.vars[pro][F + "emergency_vote"] == 1
            assert w.vars["c7"][F + "emergency_vote"] == -1
            assert w.g[F + "emergency_total_weight"] == 160
            run(w, "seek_emergency")
            assert w.g[F + "emergency_round"] == 1
    for clean, months, severe, urgent, expected in (
            (1, 10, False, False, 2), (2, 10, False, False, 2), (3, 10, False, False, 0),
            (1, 3, False, False, 0), (0, 96, True, False, 2), (0, 3, True, False, 0),
            (1, 8, False, True, 1), (0, 96, True, True, 1)):
        w = delegation()
        w.vars["c6"].update(ffpa_sc_sanction_months=months)
        if severe:
            w.vars["c6"][F + "severe_sanction"] = 1
        else:
            w.vars["c6"][F + "sanction_clean_months"] = clean
        w.facts["c0"]["relations"].update(c6=90, c7=-50)
        if urgent:
            w.facts["c7"]["infamy"] = 64
        w.g[F + "emergency_settled_this_month"] = 1
        run(w, "seek_emergency")
        assert not w.g.get(F + "emergency_round")
        del w.g[F + "emergency_settled_this_month"]
        run(w, "seek_emergency")
        assert w.g.get(F + "emergency_kind", 0) == expected
        if expected:
            assert w.g[F + "emergency_target"] == ("c6" if expected == 2 else "c7")


def agenda():
    w = delegation()
    for i, (weight, proposal) in enumerate([(40, 1), (20, 2), (20, 2)]):
        w.vars[f"c{i}"].update(ffpa_sc_endorsement=proposal, ffpa_sc_diplo_weight=weight)
        run(w, "capture_signature", f"c{i}")
    run(w, "recount_agenda")
    assert w.g[F + "agenda_leader"] == 2
    w.vars["c1"]["ffpa_sc_diplo_weight"] = 40
    w.vars["c2"]["ffpa_sc_endorsement"] = 0
    run(w, "recount_agenda")
    winner = max((1, 2), key=lambda n: w.g[F + f"order_{n}"])
    assert w.g[F + "agenda_leader"] == winner
    for n in (1, 2):
        assert w.number(V + f"queue_rank_{n}", "c0") == (1 if n == winner else 2)
    before = deepcopy(w.g)
    run(w, "recount_agenda")
    assert w.g == before
    for origin in (0, 1):
        w = delegation()
        w.g.update(ffpa_sc_charter_migration=origin, ffpa_sc_regular_month=35)
        w.vars["c0"][F + "endorsement"] = 5
        run(w, "capture_signature", "c0")
        run(w, "regular_tick")
        assert w.g[F + "regular_origin"] == origin and w.g[F + "regular_target"] == origin - 1
        assert w.g[F + "regular_total_weight"] == 160
        for c in w.countries:
            w.vars[c][F + "regular_base"] = -50
        for _ in range(6):
            run(w, "regular_tick")
        assert w.g[F + "last_regular_result"] == -1
        for _ in range(2):
            assert not test(w, "motion_5")
            w.g[F + "charter_migration"] = 1-origin
            assert test(w, "motion_5")
            w.g[F + "charter_migration"] = origin
            w.g[F + "regular_month"] = 35
            run(w, "regular_tick")
            assert w.g[F + "empty_reason"] == 3 and F + "ballot_open" not in w.g
            for _ in range(6):
                run(w, "regular_tick")
        assert test(w, "motion_5")
    w = delegation()
    w.g.update(ffpa_sc_chair_priority=6, ffpa_sc_chair_priority_used=1, ffpa_sc_chair_country="c0")
    w.vars["c0"][F + "endorsement"] = 8
    w.vars["c1"][F + "endorsement"] = 6
    for c in ("c0", "c1"):
        run(w, "capture_signature", c)
    run(w, "crisis_step", AXIS="migration", N="3", L="5", R="6", DIR="1")
    assert F + "chair_priority" not in w.g and w.g[F + "chair_priority_used"]
    assert w.vars["c0"][F + "endorsement"] == 8 and w.vars["c1"][F + "endorsement"] == 0
    w.g[F + "regular_month"] = 35
    run(w, "regular_tick")
    w.g.update(ffpa_sc_charter_security=1, ffpa_sc_regular_month=41)
    run(w, "regular_tick")
    assert w.g[F + "last_regular_result"] == 2 and w.g[F + "charter_security"] == 1


def signals():
    w = delegation()
    w.g.update(ffpa_sc_ballot_open=1, ffpa_sc_regular_motion=2, ffpa_sc_regular_round=1)
    for i, c in enumerate(w.countries):
        w.vars[c].update(ffpa_sc_regular_eligible=1, ffpa_sc_regular_round=1, ffpa_sc_regular_base=0,
                         ffpa_sc_regular_vote=0, ffpa_sc_regular_purchases=0)
        if i:
            w.facts[c]["power_bloc.power_bloc_leader"] = "c" + str(i-1)
    w.facts["c0"]["is_ai"] = False
    for vote in (1, -1, 1, 0, 1):
        run(w, "vote", "c0", TRACK="regular", CHOICE=str(vote))
        assert w.vars["c1"][F + "regular_vote"] == vote
        assert w.vars["c2"][F + "regular_vote"] == 0
    w.vars["c3"][F + "regular_base"] = -40
    run(w, "respond", TRACK="regular")
    args = dict(TRACK="regular", ROUND="global_var:ffpa_sc_regular_round")
    run(w, "register_pledge", "c1", BUYER="c0", CHOICE="support", **args)
    assert w.vars["c2"][F + "regular_vote"] == 1
    assert not test(w, "can_pledge", "c1", TRACK="regular", CHOICE="against", BUYER="c3")
    run(w, "register_pledge", "c1", BUYER="c3", CHOICE="against", **args)
    assert w.g[F + "regular_forced_weight"] == 20 and w.vars["c2"][F + "regular_vote"] == 0
    assert w.g[F + "regular_free_weight"] + 20 == w.g[F + "regular_neutral_weight"]
    assert w.g[F + "regular_floor"] == 56
    run(w, "unregister_pledge", "c1", BUYER="c0", CHOICE="support", **args)
    assert w.vars["c2"][F + "regular_vote"] == -1
    w.vars["c3"][F + "regular_round"] = 0
    run(w, "respond", TRACK="regular")
    assert w.vars["c1"][F + "regular_effective_vote"] == 1 and w.vars["c2"][F + "regular_vote"] == 0


def appointments():
    from check_compact_v2_bid import Ballot
    from check_compact_v2_chair import Chamber
    w = Chamber()
    w.facts["G"].update(is_ai=True)
    w.facts["G"]["relations"].update(A=50, B=50)
    w.tick()
    assert w.vars["G"][F + "chair_choice"] == 0
    w.facts["G"]["relations"]["B"] = 70
    w.tick()
    assert w.vars["G"][F + "chair_choice"] == 2
    w.facts["G"]["rivalry"] = {"B"}
    w.tick()
    assert w.vars["G"][F + "chair_choice"] == 1
    for hq in range(1, 5):
        w = Ballot(slots=4, hq=hq)
        w.vars["A"][F + "hq_kind"] = hq
        w.vars["D"][F + "diplo_weight"] = 1
        w.facts["D"].update(scaled_debt=.09)
        w.tick()
        assert w.g[F + "bid_candidate_1"] == "A"
        assert w.g[F + "bid_candidate_2"] == ("D" if hq == 1 else "B")
        assert w.vars["D"][F + "hq_bid_rank"] == (2 if hq == 1 else 0)
        assert F + "bank_specialist" not in w.g


def policy():
    w = delegation()
    f = w.facts["c0"]
    f.update(government={"trade_unions"}, laws={"law_type:law_regulatory_bodies", "law_type:law_slavery_banned"})
    for extra, bonus in [(set(), 8), ({"no_health_system"}, -14), ({"worker_protections"}, 13),
                         ({"no_health_system", "child_labor_allowed"}, -21)]:
        f["laws"] = {"law_type:law_" + x for x in extra | {"slavery_banned", "restricted_child_labor"}}
        run(w, "raw_policy", "c0", AXIS="welfare", L="3", R="4")
        assert w.vars["c0"][F + "value_3"] - w.vars["c0"][F + "policy_welfare"] == bonus
    f.update(is_at_war=True, any_diplomatic_play=["war"])
    w.facts["war"].update(prev="c0", initiator="c1", is_war=True)
    assert test(w, "security_left_aligned", "c0")
    w.facts["war"]["initiator"] = "c0"
    assert not test(w, "security_left_aligned", "c0")
    for c in w.countries:
        w.facts[c]["government"] = {"industrialists"}
    run(w, "prepare_policy")
    for c in w.countries:
        run(w, "ai_endorse", c)
        before = w.vars[c].copy()
        w.facts[c]["draw"] = 7
        run(w, "ai_endorse", c)
        assert w.vars[c] == before
    first = w.vars["c0"][F + "utility_1"]
    w.g[F + "charter_market"] = -1
    run(w, "prepare_policy")
    assert w.vars["c0"][F + "utility_2"] == -first


def monthly_cases():
    # One willing councillor against a persistent offender. The other four oppose the case.
    w = delegation()
    for i, c in enumerate(w.countries):
        w.facts[c]["relations"]["c7"] = -65 if not i else 80
        w.vars[c]["ffpa_sc_invited_epoch"] = 1
    w.facts["c7"]["infamy"] = 70
    stub(w, "inspect_hqs", "fill_vacancies", "ai_quarter", "annual_credibility", "regular_tick",
         "bid_tick", "chair_tick", "crisis_tick", "refresh_public", "collapse_tick", "loan_tick")
    starts, closed, waiting = [], [], []
    for month in range(1, 53):
        w.date = month
        w.g.pop(F + "emergency_settled_this_month", None)
        for c in w.countries:
            run(w, "country_tick", c)
        run(w, "session_tick")
        if w.g.get(F + "emergency_start_stamp") == month:
            starts.append(month)
            assert w.g[F + "emergency_months_left"] == 3
        if F + "emergency_settled_this_month" in w.g:
            closed.append(month)
            assert w.g[F + "last_emergency_result"] == -1
        elif F + "emergency_ballot_open" not in w.g:
            waiting.append(month)
    assert starts == [1, 49] and closed == [4, 52]
    assert waiting == list(range(5, 49))

    # The same case should not be initiated twice by a different councillor on the closing pulse.
    assert w.g[F + "emergency_round"] == 2
    w.facts["c1"]["relations"]["c7"] = -90
    run(w, "seek_emergency")
    assert w.g[F + "emergency_round"] == 2


def bargaining():
    for track in ("regular", "emergency"):
        w = delegation()
        prefix = F + track + "_"
        w.g.update(ffpa_sc_ballot_open=1, ffpa_sc_regular_month=39, ffpa_sc_regular_motion=2,
                   ffpa_sc_emergency_ballot_open=1)
        w.g[prefix + "round"] = 3
        w.scopes["other_country"] = "c0"
        for i, c in enumerate(w.countries):
            w.vars[c].update({prefix+"eligible": 1, prefix+"round": 3, prefix+"purchases": 0,
                              prefix+"vote": 1 if i == 0 else 0, prefix+"base": 30 if i == 0 else 0})
        run(w, "tally", TRACK=track)
        key = "ffpa_sc_pledge_" + ("emergency_" if track == "emergency" else "")
        w.scopes["other_country"] = "c7"
        w.g[prefix + "support_weight"] = 40
        w.g[prefix + "against_weight"] = 30
        w.g[prefix + "gap"] = 10
        for direction in ("support", "against"):
            ai = child(definitions("treaty_articles")[key + direction], "ai")
            weight = child(ai, "proposal_weight").value
            assert w.number(weight, "c0") == (4 if direction == "support" else 2)
            w.g[prefix + "support_weight"] = 60
            w.g[prefix + "against_weight"] = 50
            assert w.number(weight, "c0") == (4 if direction == "against" else 2)
            w.g[prefix + "support_weight"] = 40
            w.g[prefix + "against_weight"] = 30
        run(w, "tally", TRACK=track)
        w.scopes["other_country"] = "c0"
        args = dict(TRACK=track, CHOICE="support", BUYER="scope:other_country")
        seller = w.vars["c7"]
        for weight, wanted in [(15, False), (16, True)]:
            seller[F + "diplo_weight"] = weight
            assert test(w, "can_pledge", "c7", **args) == wanted
        seller[prefix + "base"] = -12
        assert not test(w, "can_pledge", "c7", **args)
        seller[prefix + "base"] = 0
        w.facts["c7"]["rivalry"] = {"c0"}
        assert not test(w, "can_pledge", "c7", **args)
        w.facts["c7"]["rivalry"] = set()
        w.g[F + "regular_month"] = 40
        assert test(w, "can_pledge", "c7", **args) == (track == "emergency")
        w.g[F + "regular_month"] = 39
        w.g[prefix + "support_weight"] = w.g[prefix + "total_weight"] / 4
        assert test(w, "can_pledge", "c7", **args)
        w.g[prefix + "support_weight"] += 1
        assert not test(w, "can_pledge", "c7", **args)
        run(w, "tally", TRACK=track)
        for c in ("c7", "c7", "c6", "c5"):
            run(w, "register_pledge", c, ROUND="global_var:" + prefix + "round", **args)
        assert w.vars["c0"][prefix + "purchases"] == 2
        assert w.vars["c6"][prefix + "effective_vote"] == 1
        assert w.vars["c5"][prefix + "effective_vote"] == 0


def independent_sides():
    from check_compact_v2_crises import CrisisWorld, prefix
    for kind in ("hegemony", "migration"):
        w = CrisisWorld()
        for c in ("active", "quiet", "neutral"):
            w.facts[c].update(is_ai=True, roll=99)
        w.facts["active"].update(strategies={"ai_strategy_rules_based_security", "ai_strategy_progressive_agenda"})
        w.facts["quiet"].update(strategies={"ai_strategy_security_state_revisionism", "ai_strategy_nationalist_agenda"})
        w.start(kind)
        side = prefix(kind) + "side"
        assert [w.vars[c][side] for c in w.countries] == [1, 2, 1, 2, 0]
        choices = [i for i, (name, _) in enumerate(w.calls) if name == V + "choose_" + kind]
        investments = [i for i, (name, _) in enumerate(w.calls) if name == V + "contribute"]
        assert max(choices) < min(investments)
        w.g[F + "quarter"] = 0
        w.facts["neutral"]["strategies"] = w.facts["active"]["strategies"]
        w.run(V + "advance_crisis", CRISIS=kind)
        assert w.vars["neutral"][side] == 1


if __name__ == "__main__":
    for case in (lifecycle, volunteers, monthly_cases, agenda, signals, bargaining, appointments, policy, independent_sides):
        case()
        print("PASS", case.__name__)
