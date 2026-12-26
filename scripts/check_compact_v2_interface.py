"""Check the Compact's playable entry points against the installed game and dependencies."""
import argparse
import json
import re
from pathlib import Path

from compact_v2_simulation import World
from compact_script import bind, child, definitions, parse, walk
from compact_v2_loc_manifest import ROOT, compact_locale, parse_gui


def check_crisis_visibility(sguis):
    state = World()
    state.g["ffpa_sc_founded"] = 1
    strip = child(sguis["ffpa_sc_v2_ui_crisis_visible"], "is_valid").value
    timer = child(sguis["ffpa_sc_v2_ui_crisis_collapse_visible"], "is_valid").value
    for tier, months, warning, expected in (
        (2, 0, False, (False, False)), (1, 0, True, (True, False)),
        (0, 0, False, (True, True)), (0, 59, False, (True, True)),
        (1, 0, False, (False, False)),
    ):
        state.g.update(ffpa_sc_credibility_tier=tier, ffpa_sc_collapse_months=months)
        state.vars["player"] = {"ffpa_sc_hq_warning": 1} if warning else {}
        assert (state.test(strip, "player"), state.test(timer, "player")) == expected, (tier, months, warning)


def check_sanction_report(sguis):
    w = World()
    c = "player"
    visible = child(sguis["ffpa_sc_v2_show_sanction_report"], "is_shown").value
    loc = definitions("customizable_localization")

    def label(field):
        branches = loc[f"ffpa_sc_v2_sanction_{field}_text"].value
        return next(child(n, "localization_key").value for n in branches
                    if n.key == "text" and w.test(child(n, "trigger").value, c))

    for member, months, severe, reason, clean, expected in (
        (False, 30, False, None, None, None), (True, None, False, None, None, None),
        (True, 0, False, 2, 0, None), (True, 96, True, None, None, ("crisis", "crisis")),
        (True, 18, False, None, None, ("legacy", "legacy")),
        (True, 18, False, None, 0, ("legacy", "regular")),
        *((True, 55, False, i, 5, (str(i), "regular")) for i in range(1, 5)),
    ):
        w.facts[c]["ffpa_sc_member"] = member
        state = w.vars[c] = {}
        for name, value in (("months", months), ("reason", reason), ("clean_months", clean)):
            if value is not None:
                state["ffpa_sc_sanction_" + name] = value
        if severe:
            state["ffpa_sc_severe_sanction"] = 1
        before = state.copy()
        assert w.test(visible, c) == bool(expected)
        for i, field in enumerate(("reason", "term")):
            key = f"{field}_{expected[i]}" if expected else "inactive"
            assert label(field) == "ffpa_sc_v2_sanction_" + key
        assert state == before


def check_conditions(nodes, triggers, protected=False, tooltip=False, chain=()):
    values = definitions("script_values")
    for node in nodes:
        value = node.value if isinstance(node.value, str) else ""
        if re.search(r"\b(?:\w*variable(?:_list)?\b|(?:global_)?var:)", node.key + " " + value):
            assert protected and tooltip, ("exposed condition", chain, node.key, value)
        if isinstance(node.value, list):
            if node.key == "custom_tooltip":
                assert any(x.key == "text" and isinstance(x.value, str) for x in node.value), chain
            check_conditions(node.value, triggers, protected or node.key == "hidden_trigger",
                             tooltip or node.key == "custom_tooltip", chain)
        if node.key in triggers and not (protected and tooltip):
            assert node.key not in chain, ("recursive visible condition", chain, node.key)
            args = {e.key: e.value for e in node.value} if isinstance(node.value, list) else {}
            check_conditions(bind(triggers[node.key].value, args), triggers, protected, tooltip, (*chain, node.key))
        for key in (node.key, value):
            if key in values and isinstance(values[key].value, list) and not (protected and tooltip):
                assert key not in chain, ("recursive visible value", chain, key)
                check_conditions(values[key].value, triggers, protected, tooltip, (*chain, key))


def check_national_registration(national):
    refresh = definitions("scripted_effects")["ffpa_sc_v2_refresh_country"]
    add, sync = [n for n in refresh.value if n.key == "if"]
    assert child(child(add, "add_journal_entry"), "type").value == national.key
    assert child(national, "can_deactivate").value == "yes"
    for node in walk(refresh.value):
        if node.key in ("has_journal_entry", "has_inactive_journal_entry"):
            assert node.value == national.key
    model = World()
    for member in (True, False):
        for state in ("missing", "inactive", "active"):
            model.facts["player"].update(ffpa_sc_member=member, has_journal_entry=state == "active",
                                         has_inactive_journal_entry=state == "inactive")
            for key in ("is_shown_when_inactive", "possible"):
                assert model.test(child(national, key).value, "player") == member
            assert model.test(child(add, "limit").value, "player") == (member and state == "missing")
            assert model.test(child(sync, "limit").value, "player") == (member and state == "active")


def check_principle_art(roots, art):
    groups = definitions("power_bloc_principle_groups")
    principles = definitions("power_bloc_principles")
    expected = {f"ffpa_cp_principle_{name}" for name in ("reclamation", "convergence")}
    assert set(art["principle_icons"]) == expected
    for stem in expected:
        name = stem.removeprefix("ffpa_cp_principle_")
        path = f"gfx/interface/icons/principles_icons/{stem}.dds"
        assert [r for r in roots if (r / path).is_file()] == [ROOT], path
        levels = child(groups[f"principle_group_ffpa_cp_{name}"], "levels")
        assert [n.key for n in levels.value] == [f"principle_ffpa_cp_{name}_{i}" for i in (1, 2, 3)]
        for level in levels.value:
            icons = [n.value.strip('"') for n in principles[level.key].value if n.key == "icon"]
            assert icons == [path], (level.key, icons)

    for root in roots:
        if root == ROOT:
            continue
        for folder in ("power_bloc_principle_groups", "power_bloc_principles"):
            for file in (root / "common" / folder).glob("*.txt"):
                assert not (ROOT / "common" / folder / file.name).exists(), file
                text = file.read_text(encoding="utf-8-sig")
                if "ffpa_cp_" in text:
                    assert not any(n.key.split(":")[-1] in definitions(folder) for n in parse(text)), file


def check(roots, load_order=None):
    game, cmf = roots[:2]
    gui_files = {p.relative_to(ROOT).as_posix(): p.read_text() for p in (ROOT / "gui").glob("*.gui")}
    gui = "\n".join(gui_files.values())
    refs = {
        method: set(re.findall(rf"{method}\('([^']+)'\)", gui))
        for method in ("GetCustom", "GetScriptedGui", "GetTimedModifier", "ScriptValue")
    }
    definitions_sgui = definitions("scripted_guis")
    check_crisis_visibility(definitions_sgui)
    check_sanction_report(definitions_sgui)
    for lang in ("english", "simp_chinese"):
        rows = compact_locale(lang)
        text = "\n".join(rows.values())
        custom = refs["GetCustom"] | set(re.findall(r"GetCustom\('(ffpa_(?:sc|cp)_[^']+)'\)", text))
        selectors = definitions("customizable_localization").keys()
        assert custom == selectors, (lang, custom ^ selectors)
        for method in ("ScriptValue", "GetTimedModifier", "GetScriptedGui"):
            refs[method].update(re.findall(rf"{method}\('(ffpa_(?:sc|cp)_[^']+)'\)", text))
    assert refs["GetScriptedGui"] == definitions_sgui.keys()
    assert refs["GetTimedModifier"] <= definitions("static_modifiers").keys()
    values = definitions("script_values")
    assert refs["ScriptValue"] <= values.keys()
    for name, method in re.findall(r"GetScriptedGui\('([^']+)'\)\.(IsValid|IsShown)", gui):
        child(definitions_sgui[name], {"IsShown": "is_shown", "IsValid": "is_valid"}[method])

    journals = definitions("journal_entries")
    buttons = definitions("scripted_buttons")
    bars = definitions("scripted_progress_bars")
    national, public = journals["ffpa_sc_national"], journals["ffpa_sc_cmf_organization"]
    check_national_registration(national)
    credibility, collapse = "ffpa_sc_v2_credibility_bar", "ffpa_sc_v2_collapse_bar"
    assert {credibility, collapse} <= bars.keys()
    for journal in (public, national):
        assert [e.value for e in journal.value if e.key == "scripted_progress_bar"] == [credibility]
        initial = child(journal, "immediate")
        assert any(e.key == "set_bar_progress" and child(e, "name").value == credibility for e in walk(initial.value))
    widgets = {}
    containers = (cmf / "gui/com_gui_journal_entry.gui").read_text(encoding="utf-8-sig")
    for key, journal in journals.items():
        if not key.startswith(("ffpa_sc_", "ffpa_cp_")):
            continue
        for prop in journal.value:
            if prop.key == "scripted_button":
                assert prop.value in buttons, (key, prop.value)
            if prop.key != "widget":
                continue
            path, name, slot = (child(prop, field).value.strip('"') for field in ("gui", "name", "container"))
            instances = [child(e, "name").value.strip('"') for e in parse_gui(gui_files[path])
                         if any(c.key == "name" for c in e.value)]
            assert instances.count(name) == 1, (key, path, name)
            assert f'name = "{slot}"' in containers
            assert (slot == "com_custom_widget_container_scripted_progress_bars") == (
                (key, name) == ("ffpa_cp_cmf_organization", "ffpa_cp_cmf_details_widget"))
            widgets[key, name] = slot
    assert widgets["ffpa_cp_cmf_organization", "ffpa_cp_cmf_organization_widget"] == "custom_widget_container_je_icon"
    assert widgets["ffpa_cp_cmf_organization", "ffpa_cp_cmf_details_widget"] == "com_custom_widget_container_scripted_progress_bars"
    assert widgets[national.key, "ffpa_sc_v2_national_header_widget"] == "custom_widget_container_je_icon"
    assert widgets[national.key, "ffpa_sc_v2_national_crisis_widget"] == "custom_widget_container_4"
    assert (national.key, "ffpa_sc_v2_service_widget") in widgets
    assert ("ffpa_sc_ballot", "ffpa_sc_v2_ballot_widget") in widgets
    for track in ("regular", "emergency"):
        assert f"GetCustom('ffpa_sc_v2_{track}_vote_text')" in gui
        for vote in ("support", "against", "neutral", "total"):
            assert f"GetGlobalVariable('ffpa_sc_{track}_{vote}_weight')" in gui
    for slot in (1, 2, 3):
        assert f"GetGlobalVariable('ffpa_sc_bid_weight_{slot}')" in gui
    for crisis in ("hegemony", "migration"):
        assert widgets[f"ffpa_sc_cmf_crisis_{crisis}", f"ffpa_sc_v2_situation_{crisis}_widget"] == "custom_widget_container_je_icon"
        for field in ("left", "right", "months", "score"):
            assert f"GetGlobalVariable('ffpa_sc_crisis_{crisis}_{field}')" in gui_files["gui/ffpa_compact_cmf_situations.gui"]
    crisis_gui = gui_files["gui/ffpa_compact_cmf.gui"].split("type ffpa_sc_v2_national_crisis_widget =", 1)[1]
    assert f'name = "{collapse}"' in crisis_gui and "ffpa_sc_v2_ui_crisis_collapse_visible" in crisis_gui
    assert "ffpa_sc_v2_ui_crisis_visible" in crisis_gui and "ffpa_sc_collapse_months" in crisis_gui

    triggers = definitions("scripted_triggers")
    effects_by_name = definitions("scripted_effects")
    modifiers = definitions("static_modifiers")
    fields = {"visible", "is_shown", "possible", "should_be_involved", "should_show_when_not_involved",
              "is_shown_when_inactive", "potential", "allow", "is_valid", "complete", "invalid", "trigger", "show_as_unavailable"}
    checked = 0
    event_text = "\n".join(p.read_text(encoding="utf-8-sig") for p in sorted((ROOT / "events").glob("ffpa*.txt")))
    parsed = parse(event_text)
    events = {e.key: e for e in parsed if e.key.startswith("ffpa_sc.")}
    protocol_events = {e.key: e for e in parsed if e.key.startswith("ffpa_cp.")}
    for obj in (*definitions_sgui.values(), *definitions("customizable_localization").values(), *events.values()):
        for node in walk(obj.value):
            if node.key.startswith("ffpa_sc_"):
                assert node.key in triggers or node.key in values or (obj.key in events and node.key in effects_by_name), (obj.key, node.key)
            if node.key == "has_modifier" and node.value.startswith("ffpa_sc_"):
                assert node.value in modifiers, (obj.key, node.value)
    for definitions_in_folder in (journals, buttons, definitions("decisions"), definitions("treaty_articles"), events):
        for key, obj in definitions_in_folder.items():
            if not key.startswith(("ffpa_sc_", "ffpa_sc.")):
                continue
            for node in walk(obj.value):
                if node.key in fields and isinstance(node.value, list):
                    check_conditions(node.value, triggers, chain=(key,))
                    checked += 1
            if key in events:
                for option in (n for n in obj.value if n.key == "option"):
                    for branch in (n for n in walk(option.value) if n.key == "limit"):
                        check_conditions(branch.value, triggers, chain=(key, "option"))
                        checked += 1
    for key in ("ztr_is_un_member", "ztr_decolonization_age_active"):
        assert triggers[key].key == "REPLACE:" + key
    check_conditions(triggers["ztr_is_un_member"].value, triggers)
    speaking = {key for key, obj in events.items() if not any(e.key == "hidden" and e.value == "yes" for e in obj.value)}
    effects = "\n".join(p.read_text() for p in (ROOT / "common/scripted_effects").glob("ffpa_sc_v2_*.txt"))
    assert effects.count("add_contextless_journal_entry = ffpa_sc_cmf_organization") == 1
    assert "com_add_interorg_journal_entry" not in effects
    posted = set()
    milestones = {f"ffpa_sc.{i}" for i in (101, 112, 114, 116)}
    for call in walk(parse(effects)):
        if call.key != "trigger_event":
            continue
        fields = {f.key: f.value for f in call.value} if isinstance(call.value, list) else {}
        event_id = fields.get("id", call.value)
        if event_id.startswith("ffpa_sc."):
            posted.add(event_id)
            if event_id in milestones:
                assert fields.get("popup") == "yes", ("missing milestone popup", event_id)
            if event_id == "ffpa_sc.117":
                assert fields.get("popup") != "yes"
    expected = {f"ffpa_sc.{i}" for span in (range(101, 118), range(120, 129), range(130, 133),
                                            (140,), range(160, 166), range(180, 190)) for i in span}
    assert speaking == posted == expected, (speaking ^ posted, expected ^ speaking)
    opened = {key: e.value.strip('"') for key, obj in events.items() for e in obj.value if e.key == "on_opened_soundeffect"}
    tracks = {"101": "political", "112": "dramatic", "114": "civil", "116": "sadness"}
    assert opened == {"ffpa_sc." + key: "event:/MUSIC/Stingers/events/" + track for key, track in tracks.items()}
    guids = {line.rsplit(maxsplit=1)[-1] for line in (game / "sound/GUIDs.txt").read_text().splitlines() if line.strip()}
    assert set(re.findall(r'"(event:/[^"]+)"', event_text)) <= guids
    art = json.loads((ROOT / "scripts/ffpa_art_crops.json").read_text())
    providers = [*roots, ROOT]
    if load_order:
        mods = json.loads(load_order.read_text(encoding="utf-8-sig"))["enabledMods"]
        providers = [game, *(Path(m["path"]).resolve() for m in mods)]
    check_principle_art(providers, art)
    scene_dir = ROOT / "gfx/event_pictures/ffsc"
    shipped = {p.relative_to(ROOT).as_posix() for p in scene_dir.glob("ffsc_scene_*.dds")}
    declared = {row["output"] for row in art["outputs"] if row["source"].startswith("scenes/")}
    assert shipped == declared, shipped ^ declared
    covered = set()
    for art_file in art["outputs"]:
        if art_file["window"] in ("event_window", "event_window_superevent_modern"):
            assert art_file["events"] or art_file.get("protocol_events"), art_file["output"]
        for key in art_file["events"]:
            evt = events[key]
            assert key not in covered and child(child(evt, "event_image"), "texture").value.strip('"') == art_file["output"]
            window = next((n.value for n in evt.value if n.key == "gui_window"), "event_window")
            assert window == art_file["window"]
            covered.add(key)
    assert covered == speaking
    protocol_art = {}
    for entry in art["outputs"]:
        for key in entry.get("protocol_events", []):
            assert key not in protocol_art, key
            evt = protocol_events[key]
            window = next((n.value for n in evt.value if n.key == "gui_window"), "event_window")
            texture = child(child(evt, "event_image"), "texture").value.strip('"')
            assert (texture, window) == (entry["output"], entry["window"]), key
            protocol_art[key] = Path(texture).stem
    assert set(protocol_art) == set(protocol_events)
    assert protocol_art["ffpa_cp.101"] == "ffsc_scene_relay_depot_event"
    assert protocol_art["ffpa_cp.107"] == "ffsc_scene_relay_depot_event"
    orders = child(child(events["ffpa_sc.104"], "event_image"), "texture").value.strip('"')
    assert orders == "gfx/event_pictures/ffsc/ffsc_scene_reconstruction_orders_event.dds"
    for key in ("ffpa_cp.110", "ffpa_cp.112", "ffpa_cp.113"):
        assert protocol_art[key] == "ffsc_scene_secretariat_correspondence_event", key
    for key, scene in (("ffpa_sc.117", "secretariat_correspondence"),
                       ("ffpa_sc.109", "headquarters_mailroom"),
                       ("ffpa_sc.110", "headquarters_mailroom")):
        texture = child(child(events[key], "event_image"), "texture").value.strip('"')
        assert texture == f"gfx/event_pictures/ffsc/ffsc_scene_{scene}_event.dds", key
    assert protocol_art["ffpa_cp.200"] == "ffsc_scene_compact_founding_milestone"
    for key in ("ffpa_sc.112", "ffpa_sc.116"):
        assert child(child(events[key], "event_image"), "texture").value.endswith('crisis_hegemony_milestone.dds"')
    assert art["windows"]["event_window_superevent_modern"]["panel_start"] == 730
    assert art["windows"]["situation_banner"]["size"] == [992, 376]
    banners = {e["output"] for e in art["outputs"] if e["window"] == "situation_banner"}
    layouts = parse_gui(gui_files["gui/ffpa_compact_cmf_situations.gui"])
    for crisis in ("hegemony", "migration"):
        name = f"ffpa_sc_v2_situation_{crisis}_widget"
        widget = next(o for o in layouts if any(t.key == "name" and t.value.strip('"') == name for t in o.value))
        frame = child(widget, "widget")
        image = child(frame, "icon")
        assert [n.key for n in child(image, "size").value] == ["496", "188"]
        assert [n.key for n in child(child(frame, "widget"), "size").value] == ["496", "40"]
        path = f"gfx/event_pictures/ffsc/ffsc_scene_crisis_{crisis}_banner.dds"
        assert child(image, "texture").value.strip('"') == path and path in banners, name
    paths = set()
    for node in walk(definitions("coat_of_arms/coat_of_arms")["CTY"].value):
        if node.key in ("texture", "pattern"):
            folder = "patterns" if node.key == "pattern" else "colored_emblems"
            paths.add("gfx/coat_of_arms/" + folder + "/" + node.value.strip('"'))
    for path in [*(ROOT / "common").rglob("*.txt"), *(ROOT / "events").rglob("*.txt"), *(ROOT / "gui").glob("*.gui")]:
        source = path.read_text(encoding="utf-8-sig")
        assert set(re.findall(r'"(event:/[^"]+)"', source)) <= guids, path
        paths.update(re.findall(r'\b(g(?:fx|ui)/[^\s"{}]+\.(?:dds|gui))\b', source))
    for path in paths:
        for root in (ROOT, *reversed(roots)):
            if not (root / path).is_file():
                continue
            directory = root
            for part in Path(path).parts:
                assert part in {item.name for item in directory.iterdir()}, path
                directory = directory / part
            break
        else:
            raise AssertionError(path)
    print(f"{len(widgets)} widgets, {len(refs['GetScriptedGui'])} scripted GUIs, {len(selectors)} custom locs, "
          f"{checked} condition blocks, {len(speaking)} Compact and {len(protocol_art)} Hobart Accord events, {len(opened)} FMOD hooks, {len(paths)} asset paths OK")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for layer in ("game", "cmf", "techres", "firefall", "compat"):
        cli.add_argument(f"--{layer}-root", required=True, type=Path)
    cli.add_argument("--load-order", type=Path, help="check Accord principle providers in content_load.json")
    args = cli.parse_args()
    check([args.game_root, args.cmf_root, args.techres_root, args.firefall_root, args.compat_root], args.load_order)
