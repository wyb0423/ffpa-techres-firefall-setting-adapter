"""Local invariants shared by the standalone check and the five-root reference gate."""
import re

from compact_script import ROOT, child, definitions, parse, walk
from compact_v2_loc_manifest import LANGUAGES, check_text, locale, parse_gui


def translations(language):
    base = ROOT / "localization" / language
    return {str(path.relative_to(base)).replace("_l_" + language, ""): locale(language, path)
            for path in base.rglob("*.yml")}


def check_caption(key, rows, ancestors=()):
    assert key not in ancestors, ("recursive caption", key)
    value = rows[key]
    assert value and not re.search(r"\\[nr]|[\n\r]", value), (key, value)
    for alias in re.findall(r"\$([\w.]+)\$", value):
        check_caption(alias, rows, (*ancestors, key))


def check_cursor(nodes, hidden=False, guarded=False, name="ffpa_sc_rank_cursor"):
    reads = 0
    cursor = "global_var:" + name
    for node in nodes:
        if node.key == cursor or node.value == cursor:
            assert hidden and guarded, ("unguarded rank cursor", node.start)
            reads += 1
        if not isinstance(node.value, list):
            continue
        guard = node.key == "if" and any(
            test.key == "has_global_variable" and test.value == name
            for test in child(node, "limit").value)
        for entry in node.value:
            reads += check_cursor([entry], hidden or node.key == "hidden_effect",
                                  guarded or (guard and entry.key != "limit"), name)
    return reads


def check_integration(effects):
    """Check the shared wiring, independent of any test fixture's callbacks."""
    prefix = "ffpa_sc_v2_"

    def steps(name):
        return list(walk(effects[prefix + name].value))

    for name in ("found", "join"):
        nodes = steps(name)
        prepare, = [n for n in nodes if n.key == prefix + "prepare_join"]
        assign, = [n for n in nodes if n.key == "set_variable" and n.value == "ffpa_sc_membership"]
        assert prepare.start < assign.start, name
    assert effects[prefix + "refresh_country"].value[-1].key == prefix + "notify_changes"
    for entry, expected in (
            ("session_tick", ("regular_tick", "bid_tick", "chair_tick", "emergency_tick",
                              "crisis_tick", "refresh_public")),
            ("refresh_public", ("refresh_chair", "recount_agenda", "tally", "tally",
                                "refresh_bid", "refresh_crises", "refresh_cmf", "refresh_country")),
            ("remove_member", ("clear_voter", "clear_voter", "clear_bid_voter", "clear_chair_voter")),
            ("wind_up", ("close_emergency", "close_bid", "close_chair", "close_crisis", "close_crisis"))):
        watched = [prefix + k for k in expected]
        assert [n.key for n in steps(entry) if n.key in watched] == watched, entry
    for track, names in (("bid", ("refresh_bid", "close_bid")), ("chair", ("tally_chair", "close_chair_ballot"))):
        for name in names:
            call, = [n for n in steps(name) if n.key == prefix + "roll_call"]
            assert child(call, "TRACK").value == track
    for suffix in ("support", "against", "emergency_support", "emergency_against", "chair", "bid"):
        article = definitions("treaty_articles")["ffpa_sc_pledge_" + suffix]
        track = "regular" if suffix in ("support", "against") else suffix.split("_")[0]
        for bound in ("quantity_min_value", "quantity_max_value"):
            assert child(child(article, bound), "value").value == prefix + track + "_serial"
        for hook, scope in (("on_entry_into_force", "article_options"), ("on_withdrawal", "article")):
            serial, = [n.value for n in walk(child(article, hook).value) if n.key == "ROUND"]
            assert serial == f"scope:{scope}.input_quantity", (hook, suffix)
        assert any(n.key == "scope:article.input_quantity" and n.value == f"global_var:ffpa_sc_{track}_round"
                   for n in walk(child(article, "requirement_to_maintain").value)), suffix

    triggers = definitions("scripted_triggers")
    assert not {prefix + f"motion_{i}" for i in range(9, 13)} & triggers.keys()
    red_lines, = triggers[prefix + "chair_breach"].value
    assert red_lines.key == "OR" and {(n.key, n.op, n.value) for n in red_lines.value} == {
        ("infamy", ">=", "60"), (prefix + "chair_conflicts", ">=", "2")}
    modifiers = definitions("static_modifiers")
    for result in ("order_maker", "iron_order", "great_migration", "native_revival"):
        legacy = modifiers[prefix + "legacy_" + result + "_modifier"]
        changes = [float(n.value) for n in legacy.value if n.key != "icon"]
        assert min(changes) < 0 < max(changes), result
        for kind, token in (("movement", "state_pop_support_movement_"), ("leaders", "_leader_chance_mult")):
            mod = modifiers[f"{prefix}crisis_{result}_{kind}_modifier"]
            assert any(token in n.key and float(n.value) > 0 for n in mod.value), mod.key


def check_roll_cards(source):
    # parse_gui normally drops the distinction between slots and overrides.
    source = re.sub(r'\b(blockoverride|block)\s+"(roll_\w+)"\s*\{', r'\1_\2 = {', source)
    gui = parse_gui(source)
    types, = [n for n in gui if n.key == "ffpa_sc_v2_detail_types"]
    ballot, = [n for n in gui if any(x.key == "name" and x.value == '"ffpa_sc_v2_ballot_widget"'
                                     for x in n.value)]
    slots = ["header", "empty", "toggle", "short", "full"]
    template = child(types, "ffpa_sc_v2_roll_card")
    assert [n.key for n in template.value if n.key.startswith("block")] == ["block_roll_" + s for s in slots]

    def expect(node, key, value):
        actual = [n.value for n in node.value if n.key == key]
        assert actual == [f'"{value}"'], (track, group, node.key, key, actual, value)

    for track, count in (("bid", 3), ("chair", 5)):
        group = "roll"
        name = f"ffpa_sc_v2_{track}_roll"
        assert [n.value for n in ballot.value if n.key == name] == [[]], name
        roll = child(types, name)
        expect(roll, "visible", ("[GetScriptedGui('ffpa_sc_v2_bid_open').IsShown(GuiScope.SetRoot(GetPlayer.MakeScope).End)]"
                                  if track == "bid" else "[GetGlobalVariable('ffpa_sc_chair_ballot_open').IsSet]"))
        supporter = child(types, f"ffpa_sc_v2_{track}_supporter")
        expect(supporter, "datacontext", "[Scope.GetCountry]")
        weight, locked, forced = [n for n in supporter.value if n.key == "ffpa_sc_v2_label"]
        expect(weight, "text", "[Country.MakeScope.Var('ffpa_sc_diplo_weight').GetValue|0]")
        for label, status in ((locked, "pledge_locked"), (forced, "forced_neutral")):
            expect(label, "visible", f"[Country.MakeScope.Var('ffpa_sc_{track}_{status}').IsSet]")
        cards = [n for n in roll.value if n.key == "ffpa_sc_v2_roll_card"]
        assert len(cards) == count + 1, track
        for index, card in enumerate(cards, 1):
            group = f"supporters_{index}" if index <= count else "undecided"
            model = f"GetGlobalList('ffpa_sc_{track}_{group}')"
            toggle = f"ffpa_sc_v2_expand_{track}_{group}"
            expanded = f"GetVariableSystem.Exists('{toggle}')"
            overrides = [n for n in card.value if n.key != "visible"]
            assert sorted(n.key for n in overrides) == sorted("blockoverride_roll_" + s for s in slots), (track, group)

            def widget(slot, kind):
                block = child(card, "blockoverride_roll_" + slot)
                assert [n.key for n in block.value] == [kind], (track, group, slot)
                return block.value[0]

            if group == "undecided":
                assert not any(n.key == "visible" for n in card.value)
                expect(widget("header", "ffpa_sc_v2_card_text"), "text", "ffpa_sc_v2_undecided")
            else:
                candidate = f"GetGlobalVariable('ffpa_sc_{track}_candidate_{index}')"
                visible = (f"GetScriptedGui('ffpa_sc_v2_bid_candidate_{index}_present').IsShown(GuiScope.SetRoot(GetPlayer.MakeScope).End)"
                           if track == "bid" else f"{candidate}.IsSet")
                expect(card, "visible", f"[{visible}]")
                header = widget("header", "flowcontainer")
                expect(header, "datacontext", f"[{candidate}.GetCountry]")
                expect(child(header, "textbox"), "text", "[Country.GetName]")
                expect(child(header, "ffpa_sc_v2_label"), "text", f"[GetGlobalVariable('ffpa_sc_{track}_weight_{index}').GetValue|0]")
            empty = widget("empty", "ffpa_sc_v2_card_text")
            expect(empty, "visible", f"[IsDataModelEmpty({model})]")
            expect(empty, "text", "ffpa_sc_v2_empty_support")
            button = widget("toggle", "button")
            expect(button, "visible", f"[GreaterThan_int32(GetDataModelSize({model}), '(int32)3')]")
            expect(button, "onclick", f"[GetVariableSystem.Toggle('{toggle}')]")
            more, less = [n for n in button.value if n.key == "textbox"]
            for slot, label, text, visible, data in (
                    ("short", more, "more", f"Not({expanded})", f"DataModelFirst({model}, '(int32)3')"),
                    ("full", less, "less", expanded, model)):
                expect(label, "visible", f"[{visible}]")
                expect(label, "text", "ffpa_sc_v2_" + text)
                rows = widget(slot, "flowcontainer")
                expect(rows, "visible", f"[{visible}]")
                expect(rows, "datamodel", f"[{data}]")
                assert [n.key for n in child(rows, "item").value] == [f"ffpa_sc_v2_{track}_supporter"], (track, group, slot)


def check_dashboard():
    details = (ROOT / "gui/ffpa_compact_cmf_details.gui").read_text()
    situations = (ROOT / "gui/ffpa_compact_cmf_situations.gui").read_text()
    parse_gui(situations)
    check_roll_cards(details)
    assert len(re.findall(r"ffpa_sc_v2_overview_card\s*=\s*\{\s*\}", details)) == 3
    assert 'tooltip = "ffpa_sc_v2_weight_tt"' in details
    for service in ("bank", "academy", "health", "maritime"):
        assert f"GetCustom('ffpa_sc_v2_availability_{service}')" in details
        assert f"GetScriptedGui('ffpa_sc_v2_active_{service}')" in details
    for axis in ("market", "welfare", "migration", "security"):
        assert f"ffpa_sc_v2_diag_{axis}" in details
    for crisis in ("hegemony", "migration"):
        for side in ("left", "right"):
            assert f"GetGlobalList('ffpa_sc_crisis_{crisis}_{side}_supporters')" in situations
            assert f"ffpa_sc_v2_{crisis}_{side}_power" in situations


def check_notice_text(labels):
    """Acknowledge decisions already made. Never replay a penalty or a ballot."""
    expected = {
        121: "motion_ballot", 122: "motion_ballot", 123: "sanctions_passed", 124: "sanctions_failed",
        125: "motion_closed", 126: "motion_closed", 127: "relief_passed", 128: "relief_failed",
        161: "recall_ballot", 162: "chair_penalty_162", 163: "recall_failed",
        164: "recall_closed", 165: "chair_penalty_165",
    }
    events = {}
    for file in ("charters_notify", "chair"):
        path = ROOT / "events" / f"ffpa_sc_v2_{file}.txt"
        for event in parse(path.read_text(encoding="utf-8-sig")):
            events[event.key] = event
    rules = re.compile(r"%|_tt_|\d+\s*(?:个月|months?|years?)|表决日志|ballot journal|GDP", re.I)
    for number, suffix in expected.items():
        event = events[f"ffpa_sc.{number}"]
        options = [node for node in event.value if node.key == "option"]
        assert len(options) == 1
        assert sorted(node.key for node in options[0].value) == ["custom_tooltip", "default_option", "name"]
        key = child(options[0], "custom_tooltip").value
        assert key == "ffpa_sc_tt_v2_" + suffix
        assert not re.search(r"(?:^|\\n)\s*(?:\\n|$)", labels[key]), key
        assert not rules.search(labels[child(event, "flavor").value]), event.key
        if number in (162, 165):
            assert "$ffpa_sc_tt_chair_disgrace$" in labels[key]
            assert "chair_disgrace" not in labels[child(event, "desc").value]
    rows = labels["ffpa_sc_tt_chair_disgrace"].split(r"\n")
    assert [re.findall(r"\d+", row) for row in rows] == [["35"], ["60"], ["40"], ["20"], ["35"], ["168"]]
    for key, bonus, cost, duration in (("bid_concession", "20", "15%", "24"), ("bid_envoy", "12", "10%", "12")):
        score, payment = labels["ffpa_sc_tt_v2_" + key].split(r"\n")
        assert bonus in score and cost in payment and duration in payment
    for key in ("withdrawal_relations", "withdrawal_credibility", "early_exit"):
        assert len(labels["ffpa_sc_tt_v2_" + key].split(r"\n")) == 2
    for number in (105, 106, 108, 110, 112, 113, 114):
        assert not rules.search(labels[f"ffpa_cp.{number}.f"])
    cp = ROOT / "events/ffpa_cp_events.txt"
    warning = next(node for node in parse(cp.read_text(encoding="utf-8-sig")) if node.key == "ffpa_cp.105")
    stay = next(option for option in warning.value if option.key == "option"
                and child(option, "name").value == "ffpa_cp.105.a")
    assert any(node.key == "custom_tooltip" and node.value == "ffpa_cp.105.a_tt_3" for node in stay.value)
    assert "120" in labels["ffpa_cp.105.a_tt_3"]


def check(roots=()):
    check_text()
    check_dashboard()
    english, chinese = (translations(lang) for lang in LANGUAGES)
    assert english.keys() == chinese.keys()
    for file, rows in english.items():
        assert rows.keys() == chinese[file].keys(), (file, rows.keys() ^ chinese[file].keys())
    bars = definitions("scripted_progress_bars")
    for language in (english, chinese):
        labels = {key: text for rows in language.values() for key, text in rows.items()}
        check_notice_text(labels)
        for bar in bars.values():
            check_caption(child(bar, "desc").value.strip('"'), labels)
    effects = definitions("scripted_effects")
    check_integration(effects)
    for name in ("rebuild_ranks", "seat_council"):
        assert check_cursor(effects["ffpa_sc_v2_" + name].value) > 0
    assert [node.key for node in effects["ffpa_sc_v2_refresh_cmf"].value] == ["hidden_effect"]
    assert check_cursor(effects["ffpa_cp_rebuild_standing"].value, name="ffpa_cp_rank_cursor") > 0
    for name in ("refresh_cmf", "refresh_country", "refresh_views", "record_incorporation"):
        assert [node.key for node in effects["ffpa_cp_" + name].value] == ["hidden_effect"]
    options = []
    for path in (ROOT / "events").rglob("*.txt"):
        for event in parse(path.read_text(encoding="utf-8-sig")):
            if not isinstance(event.value, list):
                continue
            texts = [field.value for field in walk(event.value) if field.key in ("title", "desc", "flavor")]
            for option in (field for field in event.value if field.key == "option"):
                names = [field.value for field in option.value if field.key == "name"]
                assert len(names) == 1 and isinstance(names[0], str) and names[0].strip('"'), (path, event.key)
                if event.key.startswith(("ffpa_sc.", "ffpa_cp.")):
                    assert names[0] not in texts, (path, event.key, names[0])
                options.append(names[0].strip('"'))
    for lang, files in zip(LANGUAGES, (english, chinese)):
        missing = set(options) - {key for rows in files.values() for key in rows}
        assert not any(key.startswith(("ffpa_sc.", "ffpa_cp.")) for key in missing), missing
        for root in roots:
            for path in (root / "localization" / lang).rglob("*.yml"):
                missing.difference_update(re.findall(r"(?m)^\s*([\w.-]+):", path.read_text(encoding="utf-8-sig")))
        if roots:
            assert not missing, (lang, missing)
    print(f"PASS {len(english)} bilingual BOM pairs, {len(bars)} single-line captions, "
          f"track, roll-call, legacy, rank and CMF guards, {len(options)} option names" + (" and references" if roots else ""))


if __name__ == "__main__":
    check()
