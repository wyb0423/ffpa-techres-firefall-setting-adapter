"""Offline checks for charter diagnosis, separated votes and native notifications."""
from copy import deepcopy
import re

from compact_script import ROOT, bind, child, definitions, parse, walk
from compact_v2_loc_manifest import LANGUAGES, locale
from compact_v2_simulation import LAW_GROUPS, World, body

V = "ffpa_sc_v2_"
AXES = ("market", "welfare", "migration", "security")
HQ = ("recon_bank", "academy", "health", "maritime")
BUNDLE = V + "charters_notify"


class Session(World):
    """Observe engine sinks. Run scripted branches, including the human-only guard."""

    def __init__(self):
        super().__init__()
        self.notices = []
        self.countries = ["home", "other", "neutral"]
        self.g.update(ffpa_sc_founded=1, ffpa_sc_epoch=2, ffpa_sc_member_count=3,
                      ffpa_sc_credibility=60, ffpa_sc_credibility_tier=1,
                      ffpa_sc_hq_maritime_pm=0, ffpa_sc_regular_round=0, ffpa_sc_emergency_round=0)
        for axis in AXES:
            self.g["ffpa_sc_charter_" + axis] = 0
        for c in self.countries:
            self.facts[c].update(is_ai=False, ffpa_sc_eligible=True, ffpa_sc_v2_major=False,
                                 laws=set(), enactment_phase=0, enacting_any_law=False, is_at_war=False, infamy=0)
            self.vars[c].update(ffpa_sc_membership=1, ffpa_sc_diplo_weight=10,
                                ffpa_sc_v2_initialized=1, ffpa_sc_endorsement=0)
            for axis in AXES:
                self.vars[c][f"ffpa_sc_charter_{axis}_status"] = 0
            for key in ("bank", "academy", "health", "maritime"):
                self.vars[c][f"ffpa_sc_{key}_action_cooldown"] = 0

    def active(self, nodes, country):
        for n in super().active(nodes, country):
            if n.key == "trigger_event" and n.value == "ffpa_sc.111":
                assert "ffpa_sc_emergency_ballot_open" not in self.g
                assert self.scopes["ffpa_sc_event_target"] == country
                assert self.scopes["ffpa_sc_yes_weight"] == self.vars["home"]["ffpa_sc_diplo_weight"]
            if n.key == "post_notification":
                assert n.value in definitions("messages") and not self.facts[country]["is_ai"]
                self.notices.append((country, n.value.removeprefix("ffpa_sc_"), self.scopes.copy()))
            elif n.key == "currently_enacting_law" and isinstance(n.value, list):
                self.execute(n.value, self.facts[country]["currently_enacting_law"])
            else:
                yield n

    def do(self, name, c="home", **args):
        self.run(V + name, c, **args)

    def stub(self, *names):
        self.callbacks.update(V + name for name in names)

    def refresh(self, c="home"):
        self.do("tier")
        self.do("apply_charters", c)
        self.do("apply_sanction", c)
        self.do("notify_changes", c)

    def expect(self, *kinds):
        got = [k for _, k, _ in self.notices]
        assert sorted(got) == sorted(kinds), (got, kinds)
        self.notices.clear()


def notification_contract():
    messages = {k: v for k, v in definitions("messages").items() if k.startswith("ffpa_sc_")}
    calls, seen = set(), set()

    def collect(nodes):
        for n in walk(nodes):
            if n.key == "post_notification":
                calls.add(n.value)
            if n.key not in definitions("scripted_effects"):
                continue
            args = {f.key: f.value for f in n.value} if isinstance(n.value, list) else {}
            signature = (n.key, tuple(args.items()))
            if signature not in seen:
                seen.add(signature)
                collect(bind(definitions("scripted_effects")[n.key].value, args))

    for name, effect in definitions("scripted_effects").items():
        if name.startswith(V) and "$" not in str(effect.value):
            collect(effect.value)
    # The Compact founding callback now refreshes the Hobart Accord's national log.
    # Keep the complete Compact set and verify all reachable Accord toasts.
    protocol = {k: v for k, v in definitions("messages").items() if k.startswith("ffpa_cp_")}
    assert set(protocol) == {"ffpa_cp_fracture", "ffpa_cp_promoted", "ffpa_cp_reconsider"}
    # Founding must still reach the original UI notifications. Reconsideration
    # is only reachable through the independent monthly Accord clock.
    assert calls == messages.keys() | {"ffpa_cp_fracture", "ffpa_cp_promoted"}
    collect(definitions("scripted_effects")["ffpa_cp_monthly_pulse"].value)
    expected = messages.keys() | protocol.keys()
    assert calls == expected, calls ^ expected
    for lang in LANGUAGES:
        labels = locale(lang, ROOT / "localization" / lang / f"ffpa_cp_l_{lang}.yml")
        for k, msg in protocol.items():
            assert child(msg, "type").value == "country" and child(msg, "notification_type").value == "toast"
            # The five-root interface gate resolves these native textures.
            assert child(msg, "texture").value.strip('"').startswith("gfx/interface/icons/")
            assert labels[f"notification_{k}_name"] and labels[f"notification_{k}_desc"]
    paths = [ROOT / "localization" / lang / f"{BUNDLE}_l_{lang}.yml" for lang in LANGUAGES]
    en, zh = [locale(lang, path) for lang, path in zip(LANGUAGES, paths)]
    assert en.keys() == zh.keys()
    for key in en:
        tokens = r"\[[^\[\]]+\]|\$[^$]+\$"
        assert sorted(re.findall(tokens, en[key])) == sorted(re.findall(tokens, zh[key])), key
        for text in (en[key], zh[key]):
            assert len(re.findall(r"#[a-zA-Z_]+", text)) == text.count("#!"), key
            for ref in re.findall(r"GetCustom\('([^']+)'\)", text):
                assert ref in definitions("customizable_localization"), (key, ref)
            for ref in re.findall(r"GetStaticModifier\('([^']+)'\)", text):
                assert ref in definitions("static_modifiers"), (key, ref)
            for ref in re.findall(r"\$([\w.]+)\$", text):
                assert ref in en, (key, ref)
    for k, msg in messages.items():
        assert child(msg, "type").value == "country"
        assert child(msg, "notification_type").value == "toast"
        assert (ROOT / child(msg, "texture").value.strip('"')).is_file()
        for field in ("name", "desc"):
            assert en[f"notification_{k}_{field}"] and zh[f"notification_{k}_{field}"]
    custom = parse((ROOT / "common/customizable_localization" / (BUNDLE + ".txt")).read_text())
    assert all(n.value in en or n.value in locale("english") for n in walk(custom) if n.key == "localization_key")
    events = parse((ROOT / "events" / (BUNDLE + ".txt")).read_text())
    for event in events:
        if event.key == "namespace":
            continue
        assert 120 <= int(event.key.split(".")[1]) <= 139
        assert (ROOT / child(child(event, "event_image"), "texture").value.strip('"')).is_file()
        for n in walk(event.value):
            if n.key in ("title", "desc", "flavor") or (n.key == "name" and n.value.startswith("ffpa_sc.")):
                assert n.value in en
    for axis in AXES:
        assert V + "diag_" + axis in en
        for side in ("left", "right"):
            rule = en[V + "diag_" + axis + "_" + side]
            for test in ("aligned", "opposed"):
                name = V + axis + "_" + side + "_" + test
                for n in walk(body("scripted_triggers", name)):
                    if n.key == "has_law_or_variant":
                        law = n.value.split(":")[1]
                        assert f"GetLawType('{law}')" in rule and "check_" + law[4:] in rule, name
                if axis == "security" and side == "right" and test == "opposed":
                    continue
                for tier in ("full", "mid"):
                    suffix = f"{axis}_{side}_{test}_{tier}"
                    key = V + "diag_" + suffix
                    assert V + "charter_" + suffix + "_modifier" in en[key], key
    assert len({event.key for event in events}) == len(events)
    print(f"PASS {len(messages)} Compact + {len(protocol)} Hobart Accord toasts, {len(events)-1} events, "
          f"{len(en)} bilingual keys, {len(custom)} selectors")


def transitions():
    w = Session()
    c = w.vars["home"]
    w.refresh()
    w.refresh()
    w.expect()
    c.pop("ffpa_sc_membership")
    w.refresh()
    w.expect("disqualified")
    w = Session()
    c = w.vars["home"]
    w.do("prepare_join")
    c.update(ffpa_sc_membership=1, ffpa_sc_council_member=1)
    w.g["ffpa_sc_chair_country"] = "home"
    w.refresh()
    w.expect("member_joined", "council_seated", "chair_seated")
    w = deepcopy(w)
    w.refresh()
    w.expect()
    del w.vars["home"]["ffpa_sc_council_member"]
    w.g["ffpa_sc_chair_country"] = "other"
    w.refresh()
    w.expect("chair_lost", "council_lost", "chair_changed")
    del w.g["ffpa_sc_chair_country"]
    w.refresh()
    w.expect("chair_vacant")
    for score, expected in ((70, ["up_70"]), (14.99, ["down_70", "down_35", "down_15"]),
                            (15, ["up_15"]), (35, ["up_35"]), (69.99, [])):
        w.g["ffpa_sc_credibility"] = score
        w.refresh()
        w.refresh()
        w.expect(*expected)
    for hq in HQ:
        key = f"ffpa_sc_hq_{hq}_host"
        w.g[key] = "other"
        w.refresh()
        w.expect(hq + "_opened")
        w.g[key] = "neutral"
        w.refresh()
        saved = w.notices[-1][2]
        assert saved["ffpa_sc_new_host"] == "neutral" and saved["ffpa_sc_old_host"] == "other"
        w.refresh()
        w.expect(hq + "_transfer")
        del w.g[key]
        w.refresh()
        w.expect(hq + "_lost")
    w.facts["other"]["is_ai"] = True
    w.do("prepare_join", "other")
    w.refresh("other")
    w.do("notify", "other", KIND="member_joined")
    w.expect()
    w.vars["home"].update(ffpa_sc_leave_cooldown_months=60, ffpa_sc_sanction_months=10)
    w.refresh()
    w.expect("sanctioned")
    del w.vars["home"]["ffpa_sc_membership"]
    w.do("reset_sanction")
    w.refresh()
    w.refresh()
    w.expect("withdrew", "sanction_exit")


def charters():
    w = Session()
    f, v = w.facts["home"], w.vars["home"]
    w.refresh()
    w.g["ffpa_sc_charter_security"] = 1
    f.update(enacting_any_law=True, currently_enacting_law="bill",
             **{"currently_enacting_law.type": "law_type:law_professional_army"})
    for major, law, expected in ((False, "peasant_levies", 0), (True, "peasant_levies", 0),
                                 (False, "mass_conscription", 1), (False, "professional_army", 1)):
        f.update(ffpa_sc_v2_major=major, laws={"law_type:law_" + law})
        w.refresh()
        assert v["ffpa_sc_charter_security_status"] == expected
        assert not w.test(body("scripted_triggers", V + "can_reform"), "home")
        assert (V + "charter_security_right_aligned_mid_modifier" in w.mods["home"]) == bool(expected)
    w.expect("security_aligned")
    w.g["ffpa_sc_charter_security"] = -1
    for infamy, status in ((25, 0), (24.99, 0), (19.99, 1), (20, 0), (34.99, 0), (35, -1)):
        f["infamy"] = infamy
        w.refresh()
        assert v["ffpa_sc_charter_security_status"] == status and not w.events
    w.expect("security_lost", "security_aligned", "security_lost", "security_opposed")
    w.g["ffpa_sc_charter_market"] = -1
    f["laws"] = {"law_type:law_isolationism", "law_type:law_laissez_faire"}
    for bill, status in (("canton_system", -1), ("sakoku", -1), ("free_trade", 2)):
        f["currently_enacting_law.type"] = "law_type:law_" + bill
        w.refresh()
        assert v["ffpa_sc_charter_market_status"] == status
    w.refresh()
    w.expect("market_opposed", "market_waived")
    assert w.events == [("ffpa_sc.106", "home")]
    w.do("reform")
    w.do("charter_debate")
    w.do("charter_debate")
    assert w.events.count(("ffpa_sc.132", "home")) == 1
    assert w.test(body("scripted_triggers", V + "same_debate_law"), "home")
    f["currently_enacting_law"] = "replacement"
    assert not w.test(body("scripted_triggers", V + "same_debate_law"), "home")
    for status, event in ((-1, 130), (1, 131)):
        w = Session()
        w.g.update(ffpa_sc_charter_market=-1, ffpa_sc_regular_month=12)
        w.facts["home"]["laws"] = {"law_type:law_" + ("isolationism" if status < 0 else "free_trade")}
        w.refresh()
        for _ in range(2):
            w.do("charter_debate")
        assert w.events == [(f"ffpa_sc.{event}", "home")]
        rule = body("scripted_triggers", V + "still_debating", (("STATUS", str(status)),))
        assert w.test(rule, "home")
        w.g["ffpa_sc_epoch"] += 1
        assert not w.test(rule, "home")


def postwar_charters():
    # Simulate engine law groups. The Compact can also run without Core Balance.
    prefix = "law_type:law_"
    ration = prefix + "ffpa_emergency_rationing"
    clinic = prefix + "ffpa_primary_care_clinics"
    banned = prefix + "slavery_banned"
    other = [prefix + "ffpa_" + name for name in
             ("provisional_council", "in_kind_requisition", "provisional_tenure", "local_defense_corps")]
    hooks = parse((ROOT / "common/on_actions/ffpa_survivor_compact.txt").read_text())
    ending = child(next(n for n in hooks if n.key == V + "law_ending"), "effect").value
    for axis, direction, conflict, proposal, enacted in (
        ("market", -1, "command_economy", ration, 0),
        ("market", 1, "laissez_faire", ration, 0),
        ("welfare", -1, "no_health_system", clinic, 0),
    ):
        w = Session()
        f, state = w.facts["home"], w.vars["home"]
        key = f"ffpa_sc_charter_{axis}"
        w.g[key] = direction
        f.update(laws={banned, prefix + conflict}, enacting_any_law=True, currently_enacting_law="bill")
        trigger = V + axis + ("_left" if direction < 0 else "_right") + "_reforming"
        group = "economic_system" if axis == "market" else "health_system"
        for bill in [*LAW_GROUPS, *other, prefix + "free_trade"]:
            f["currently_enacting_law.type"] = bill
            expected = LAW_GROUPS.get(bill) == group and bill != prefix + conflict
            assert w.test(body("scripted_triggers", trigger), "home") == expected, (trigger, bill)

        f["currently_enacting_law.type"] = proposal
        f["enacting_any_law"] = False
        w.refresh()
        status = key + "_status"
        assert state[status] == -1
        for score in (34, 35, 70):
            w.g["ffpa_sc_credibility"] = score
            f["enacting_any_law"] = True
            w.refresh()
            assert state[status] == 2
            assert w.test(body("scripted_triggers", V + "can_reform"), "home") == (score >= 35)
            assert not any(m.startswith(V + "charter_" + axis) for m in w.mods["home"])
        w.do("reform")
        assert state["ffpa_sc_compliance_drive_active"] == "bill"
        # During on_law_enactment_ended the cancelled bill may still be visible.
        w.execute(ending, "home")
        assert state[status] == -1 and "ffpa_sc_compliance_drive_active" not in state
        assert V + "reform_modifier" not in w.mods["home"]
        assert any(m.endswith("_opposed_full_modifier") for m in w.mods["home"])
        f.update(laws={banned, proposal}, enacting_any_law=False)
        w.refresh()
        assert state[status] == enacted
        assert not any(m.endswith("_opposed_full_modifier") for m in w.mods["home"])

    # Trade and labour are independent conditions even after changing the other law.
    w = Session()
    w.g.update(ffpa_sc_charter_market=-1, ffpa_sc_charter_welfare=-1,
               ffpa_sc_charter_migration=-1, ffpa_sc_charter_security=1)
    f, state = w.facts["home"], w.vars["home"]
    baseline = {banned, *other, prefix + "isolationism", prefix + "child_labor_allowed", prefix + "closed_borders"}
    f.update(laws=baseline | {prefix + "command_economy", prefix + "no_health_system"},
             enacting_any_law=True, currently_enacting_law="bill")
    for bill, expected in ((ration, [2, -1, -1, 0]), (clinic, [-1, 2, -1, 0])):
        f["currently_enacting_law.type"] = bill
        w.refresh()
        assert [state[f"ffpa_sc_charter_{a}_status"] for a in AXES] == expected
    f["laws"] = baseline | {ration, clinic}
    for bill in (ration, clinic, *other):
        f["currently_enacting_law.type"] = bill
        w.refresh()
        assert [state[f"ffpa_sc_charter_{a}_status"] for a in AXES] == [-1, -1, -1, 0]
        assert not w.test(body("scripted_triggers", V + "can_reform"), "home")
    f.update(laws={banned, ration, clinic, *other, prefix + "free_trade"}, enacting_any_law=False)
    w.refresh()
    assert [state[f"ffpa_sc_charter_{a}_status"] for a in AXES] == [1, 0, 0, 0]
    f["laws"].add(prefix + "worker_protections")
    w.refresh()
    assert [state[f"ffpa_sc_charter_{a}_status"] for a in AXES] == [1, 1, 0, 0]


def expanded_charters():
    from generate_reform_compat import CHARTERS, SUPPORT, generate
    enabled = SUPPORT in (ROOT / CHARTERS).read_text()
    generate(enabled)
    w = Session()
    f = w.facts["home"]

    def passed(name):
        return w.test(body("scripted_triggers", V + name), "home")

    for law, high in (("old_age_pension", True), (SUPPORT, enabled), ("ffpa_food_relief", False)):
        f["laws"] = {"law_type:law_slavery_banned", "law_type:law_" + law}
        assert passed("welfare_left_aligned") == high
        assert passed("welfare_right_opposed") == high
        assert not passed("welfare_right_aligned")
        f.update(enacting_any_law=True, currently_enacting_law="bill")
        for bill in ("poor_laws", "chiefs_distribute_aid", "no_social_security", "wage_subsidies"):
            f["currently_enacting_law.type"] = "law_type:law_" + bill
            assert passed("welfare_right_reforming") == (high and bill != "wage_subsidies")
        f["laws"].add("law_type:law_child_labor_allowed")
        assert not passed("welfare_left_aligned")
    f["laws"] = {"law_type:law_ffpa_settler_recruitment", "law_type:law_racial_segregation"}
    assert not passed("migration_right_aligned") and not passed("migration_right_opposed")
    f["laws"].add("law_type:law_national_supremacy")
    assert passed("migration_right_aligned")


def diagnostic_matrix():
    scenarios = (
        ("market", -1, "free_trade", "isolationism laissez_faire", "mercantilism"),
        ("market", 1, "command_economy", "laissez_faire", "interventionism"),
        ("welfare", -1, "slavery_banned worker_protections", "child_labor_allowed no_health_system", "restricted_child_labor"),
        ("welfare", 1, "no_social_security regulatory_bodies", "worker_protections old_age_pension", "chiefs_distribute_aid"),
        ("migration", -1, "no_migration_controls multicultural", "ethnostate closed_borders", "multicultural"),
        ("migration", 1, "migration_controls racial_segregation", "no_migration_controls multicultural", "migration_controls"),
    )
    for axis, direction, alignment, conflict, bill in scenarios:
        for score, grade in ((70, "full"), (35, "mid"), (34, None)):
            w = Session()
            w.g.update(ffpa_sc_credibility=score)
            w.g["ffpa_sc_charter_" + axis] = direction
            w.refresh()
            f = w.facts["home"]
            for laws, expected in ((alignment, 1), (conflict, -1), (conflict, 2)):
                f["laws"] = {"law_type:law_" + law for law in laws.split()}
                if expected == 2:
                    f.update(enacting_any_law=True, currently_enacting_law="bill",
                             **{"currently_enacting_law.type": "law_type:law_" + bill})
                w.refresh()
                w.refresh()
                assert w.vars["home"][f"ffpa_sc_charter_{axis}_status"] == expected
                mode = {1: "aligned", -1: "opposed", 2: "waived"}[expected]
                w.expect(axis + "_" + mode)
                side = "left" if direction < 0 else "right"
                modifier = f"{V}charter_{axis}_{side}_{mode}_{grade}_modifier"
                active = {m for m in w.mods["home"] if m.startswith(f"{V}charter_{axis}_")}
                assert active == ({modifier} if grade and expected != 2 else set())
                selector = definitions("customizable_localization")[V + "diag_" + axis + "_actual"]
                key = next(child(n, "localization_key").value for n in selector.value
                           if n.key == "text" and w.test(child(n, "trigger").value, "home"))
                if expected == 2:
                    assert key == V + "axis_waived"
                elif grade:
                    assert key == f"{V}diag_{axis}_{side}_{mode}_{grade}"
                else:
                    assert key == V + "axis_paused"
            assert len(w.events) == int(grade is not None)
            w.scopes["ffpa_sc_event_axis"] = 4
            w.do("reform_observer")
            assert V + "observer_modifier" not in w.mods["home"]


def ballots():
    for motion in range(1, 9):
        w = Session()
        w.g.update(ffpa_sc_regular_month=35, ffpa_sc_regular_months_left=1,
                   ffpa_sc_bid_ballot_open=1, ffpa_sc_bid_candidate_1="other",
                   ffpa_sc_bid_weight_1=49, ffpa_sc_emergency_ballot_open=1)
        w.stub("ai_vote_regular", "verify_regular_articles", "seat_council", "rebuild_ranks")
        for c in w.countries:
            w.vars[c].update(ffpa_sc_endorsement=motion, ffpa_sc_bid_choice=1,
                             ffpa_sc_emergency_vote=1, ffpa_sc_bid_effective_choice=1)
            w.do("capture_signature", c)
        w.do("regular_tick")
        assert w.g["ffpa_sc_regular_motion"] == motion and w.g["ffpa_sc_regular_months_left"] == 6
        w.scopes.clear()
        w.vars["home"]["ffpa_sc_diplo_weight"] = 25
        w.do("vote", TRACK="regular", CHOICE="1")
        assert w.g["ffpa_sc_regular_total_weight"] == 45
        w.vars["neutral"]["ffpa_sc_regular_round"] = 0
        w.do("tally", TRACK="regular")
        assert w.g["ffpa_sc_regular_total_weight"] == 35
        for _ in range(6):
            w.do("regular_tick")
        assert w.g["ffpa_sc_last_regular_result"] == 1 and w.g["ffpa_sc_regular_month"] == 0
        assert w.g["ffpa_sc_charter_" + AXES[(motion-1)//2]] == (-1 if motion % 2 else 1)
        assert w.g["ffpa_sc_bid_candidate_1"] == "other" and w.g["ffpa_sc_bid_weight_1"] == 49
        assert w.g["ffpa_sc_regular_total_weight"] == 0
        for c in w.countries:
            assert w.vars[c]["ffpa_sc_bid_choice"] == w.vars[c]["ffpa_sc_bid_effective_choice"] == 1
            assert w.vars[c]["ffpa_sc_emergency_vote"] == 1
            assert w.test(body("scripted_triggers", V + "has_ballot"), c)
            assert sum((event, c) in w.events for event in ("ffpa_sc.103", "ffpa_sc.120")) == 1
        if motion == 1:
            assert ("ffpa_sc.120", "neutral") in w.events
    w = Session()
    for c in w.countries:
        w.vars[c]["ffpa_sc_endorsement"] = 9
    w.do("recount_agenda")
    assert w.g["ffpa_sc_agenda_leader"] == 0
    for folder in ("scripted_triggers", "scripted_effects", "script_values"):
        for name in ("assembly", "ai"):
            source = (ROOT / "common" / folder / f"{V}{name}.txt").read_text()
            assert not re.search(r"_(motion|util|agenda|agenda_count|agenda_weight)_(9|1[012])\b", source)
            assert not re.search(r"(_bid_|_slot_|nominate|award_bid|ffpa_sc\.108)", source.replace(
                "has_global_variable = ffpa_sc_bid_ballot_open", ""))


def emergency():
    for kind, result in ((1, "pass"), (1, "reject"), (1, "cancel"), (2, "pass"), (2, "reject"), (2, "missing")):
        w = Session()
        w.stub("ai_vote_emergency", "verify_emergency_articles", "membership_changed")
        w.vars["home"].update(ffpa_sc_council_member=1, ffpa_sc_emergency_cooldown=0,
                              ffpa_sc_diplo_weight=20, ffpa_sc_regular_vote=1)
        w.facts["other"]["infamy"] = 60
        if kind == 2:
            w.vars["other"]["ffpa_sc_sanction_months"] = 30
        w.refresh("other")
        w.do("start_emergency", KIND=str(kind), TARGET="other")
        assert w.events == [(f"ffpa_sc.{120+kind}", c) for c in w.countries]
        if result == "reject":
            w.vars["other"].update(ffpa_sc_emergency_vote=-1, ffpa_sc_diplo_weight=21)
        if result == "cancel":
            w.facts["other"]["infamy"] = 10
        if result == "missing":
            del w.g["ffpa_sc_emergency_target"]
        for _ in range(3):
            if "ffpa_sc_emergency_ballot_open" in w.g:
                w.do("emergency_tick")
        event = {"pass": (123, 127), "reject": (124, 128), "cancel": (125, 125),
                 "missing": (126, 126)}[result][kind-1]
        assert ("ffpa_sc." + str(event), "neutral") in w.events
        assert w.events.count(("ffpa_sc.111", "other")) == int(kind == 1 and result == "pass")
        assert w.g["ffpa_sc_last_emergency_result"] == {"pass": 1, "reject": -1}.get(result, 2)
        assert w.g["ffpa_sc_credibility"] == (75 if kind == 1 and result == "pass" else 60)
        assert w.vars["home"]["ffpa_sc_regular_vote"] == 1
        w.refresh("other")
        w.refresh("other")
        expected = {("pass", 1): ("up_70", "sanctioned"), ("pass", 2): ("voted_release",)}
        w.expect(*expected.get((result, kind), ()))
    w = Session()
    w.refresh()
    w.do("begin_sanction")
    w.refresh()
    w.expect("sanctioned")
    for _ in range(6):
        w.do("tick_sanction")
        w.refresh()
    w.expect("clean_release")
    w.vars["home"].update(ffpa_sc_sanction_months=96, ffpa_sc_severe_sanction=1)
    w.refresh()
    w.expect("containment")
    for _ in range(6):
        w.do("tick_sanction")
    assert w.vars["home"]["ffpa_sc_sanction_months"] == 90
    w.vars["home"]["ffpa_sc_sanction_months"] = 1
    w.do("tick_sanction")
    w.refresh()
    w.refresh()
    w.expect("expired")


def finance():
    for tier, weekly in enumerate((4, 20, 80, 240, 800, 2400), 1):
        w = Session()
        w.g["ffpa_sc_hq_recon_bank_host"] = "other"
        w.facts["home"].update(ffpa_sc_v2_can_borrow=True, ffpa_sc_v2_gdp_tier=tier)
        w.refresh()
        w.do("borrow")
        w.do("reconcile_loans")
        assert w.vars["other"]["ffpa_sc_notice_income"] == weekly
        w.expect("interest", "borrowed")
        w.g["ffpa_sc_hq_recon_bank_host"] = "neutral"
        del w.vars["other"]["ffpa_sc_membership"]
        for _ in range(60):
            w.do("loan_tick")
        w.do("reconcile_loans")
        w.do("reconcile_loans")
        assert w.notices[0][2]["ffpa_sc_signing_bank"] == "other"
        assert w.notices[-1][0] == "other" and w.notices[-1][2]["ffpa_sc_income"] == 0
        w.expect("repaid", "interest")
        w.vars["home"]["ffpa_sc_bank_action_cooldown"] = 0
        w.refresh()
        w.expect("bank_ready", "recon_bank_transfer")
    for service, clock, mod in (("certify", "academy", "certify_production"), ("recover", "health", "recovery"),
                                ("escort", "maritime", "escort")):
        w = Session()
        w.facts["home"][V + "can_" + service] = True
        w.facts["home"]["gdp"] = 100000
        w.refresh()
        w.do(service, **({"CATEGORY": "1"} if service == "certify" else {}))
        w.refresh()
        w.expect(mod + "_begun")
        w.mods["home"].clear()
        w.refresh()
        w.expect(mod + "_ended")
        w.vars["home"][f"ffpa_sc_{clock}_action_cooldown"] = 0
        w.refresh()
        w.refresh()
        w.expect(clock + "_ready")


if __name__ == "__main__":
    notification_contract()
    for scenario in (transitions, charters, postwar_charters, expanded_charters, diagnostic_matrix, ballots, emergency, finance):
        scenario()
        print("PASS", scenario.__name__)
