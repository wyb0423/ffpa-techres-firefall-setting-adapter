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


def check_dashboard():
    details = (ROOT / "gui/ffpa_compact_cmf_details.gui").read_text()
    situations = (ROOT / "gui/ffpa_compact_cmf_situations.gui").read_text()
    for source in (details, situations):
        parse_gui(source)
    assert len(re.findall(r"ffpa_sc_v2_overview_card\s*=\s*\{\s*\}", details)) == 3
    assert 'tooltip = "ffpa_sc_v2_weight_tt"' in details
    for service in ("bank", "academy", "health", "maritime"):
        assert f"GetCustom('ffpa_sc_v2_availability_{service}')" in details
        assert f"GetScriptedGui('ffpa_sc_v2_active_{service}')" in details
    for axis in ("market", "welfare", "migration", "security"):
        assert f"ffpa_sc_v2_diag_{axis}" in details
    for track, slots in (("bid", 3), ("chair", 5)):
        for group in ["undecided"] + [f"supporters_{i}" for i in range(1, slots + 1)]:
            model = f"GetGlobalList('ffpa_sc_{track}_{group}')"
            assert f"DataModelFirst({model}, '(int32)3')" in details
            assert f'datamodel = "[{model}]"' in details
            assert f"Toggle('ffpa_sc_v2_expand_{track}_{group}')" in details
        for status in ("pledge_locked", "forced_neutral"):
            assert f"Var('ffpa_sc_{track}_{status}').IsSet" in details
    for crisis in ("hegemony", "migration"):
        for side in ("left", "right"):
            assert f"GetGlobalList('ffpa_sc_crisis_{crisis}_{side}_supporters')" in situations
            assert f"ffpa_sc_v2_{crisis}_{side}_power" in situations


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
