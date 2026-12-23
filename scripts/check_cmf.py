"""Read-only public directory, country journal, international situations and event-window contract."""
import argparse
import json
from pathlib import Path
import re

from compact_script import ROOT, child, definitions, parse, walk
from compact_v2_loc_manifest import LEGACY_JE, LANGUAGES, compact_locale, parse_gui
from check_compact_v2_interface import check_conditions
from compact_v2_simulation import World


def check_protocol(entries, guis, events):
    public = entries["ffpa_cp_cmf_organization"]
    national = entries["ffpa_cp_national"]
    assert {k for k in entries if k.startswith("ffpa_cp_")} == {public.key, national.key}
    group = child(public, "group").value
    assert group == "je_group_ffpa_cp_cmf"
    definition = definitions("journal_entry_groups")[group]
    assert child(definition, "context").value == "none" and child(definition, "themed").value == "yes"
    assert not any(n.key in {"scripted_button", "on_monthly_pulse"} for n in public.value)
    assert child(national, "should_be_pinned_by_default_uninvolved_or_context").value == "yes"
    assert child(national, "can_deactivate").value == "yes"
    bars = ["ffpa_cp_" + key + "_bar" for key in ("integrity", "awakening", "convergence")]
    for journal, expected in ((public, bars), (national, bars[:2])):
        assert [n.value for n in journal.value if n.key == "scripted_progress_bar"] == expected
        assert [child(n, "name").value for n in walk(child(journal, "immediate").value)
                if n.key == "set_bar_progress"] == expected
    for bar in bars:
        keys = {n.key for n in definitions("scripted_progress_bars")[bar].value}
        assert len(keys & {"default_green", "default"}) == 1
        assert keys <= {"name", "desc", "default_green", "default", "start_value", "min_value", "max_value"}
    w = World()
    for member in (True, False):
        w.facts["player"]["ffpa_cp_member"] = member
        for je, field in ((national, "is_shown_when_inactive"), (national, "possible"), (public, "should_be_involved")):
            assert w.test(child(je, field).value, "player") == member
    for phase in range(5):
        if phase:
            w.g.update(ffpa_cp_initialized=1, ffpa_cp_phase=phase)
        assert w.test(child(public, "should_show_when_not_involved").value, "player") == (0 < phase < 4)
    details = list(walk(guis["ffpa_cp_cmf_details.gui"]))
    for tab in ("protocol", "command"):
        panel, = [n for n in details if n.key == "flowcontainer" and
                  any(x.key == "name" and x.value == f'"ffpa_cp_{tab}_panel"' for x in n.value)]
        assert f"HasValue('ffpa_cp_public_tab', '{tab}')" in child(panel, "visible").value
    placed = [n.value for n in national.value if n.key == "scripted_button"]
    buttons = {k: v for k, v in definitions("scripted_buttons").items() if k.startswith("ffpa_cp_")}
    assert len(placed) == 9 and sorted(placed) == sorted(buttons)
    triggers = definitions("scripted_triggers")
    for key, button in buttons.items():
        for field in ("visible", "possible"):
            check_conditions(child(button, field).value, triggers, chain=(key, field))
        assert child(child(button, "effect"), "hidden_effect").value
    for key, gui in definitions("scripted_guis").items():
        if key.startswith("ffpa_cp_"):
            check_conditions(gui.value, triggers, chain=(key,))
    decisions = [e for e in events if e.key.startswith("ffpa_cp.")]
    calls = [n for obj in (*definitions("scripted_effects").values(), *buttons.values())
             for n in walk(obj.value) if n.key == "trigger_event" and isinstance(n.value, list)
             and child(n, "id").value.startswith("ffpa_cp.")]
    assert sorted(child(n, "id").value for n in calls) == sorted(e.key for e in decisions)
    assert all(child(n, "popup").value == "yes" for n in calls)
    for lang, minimum in zip(LANGUAGES, (75, 25)):
        rows = compact_locale(lang)
        for button in buttons.values():
            desc = rows[child(button, "desc").value]
            branches = re.findall(r"'(ffpa_cp_\w+_desc)'", desc)
            assert all("#lore " in value for value in ([rows[k] for k in branches] or [desc])), button.key
        for event in decisions:
            assert len([n for n in event.value if n.key == "option"]) >= 2, event.key
            captions = [n.value for n in walk([child(event, "desc")]) if n.key == "desc" and isinstance(n.value, str)]
            assert captions and all(len(rows[k]) >= minimum for k in captions), (lang, event.key)
    return public, national


def check(cmf):
    metadata = json.loads((cmf / ".metadata/metadata.json").read_text(encoding="utf-8-sig"))
    assert metadata["id"] == "com.github.Victoria-3-Modding-Co-op.Community-Mod-Framework"
    entries = definitions("journal_entries")
    situations = {"ffpa_sc_cmf_crisis_" + k for k in ("hegemony", "migration")}
    national, public = entries["ffpa_sc_national"], entries["ffpa_sc_cmf_organization"]
    ballot = entries["ffpa_sc_ballot"]
    assert {k for k in entries if k.startswith("ffpa_sc_")} - LEGACY_JE == situations | {national.key, ballot.key, public.key}
    for journal in (national, ballot):
        assert child(journal, "should_be_pinned_by_default_uninvolved_or_context").value == "yes"
    for key in LEGACY_JE:
        assert child(child(entries[key], "possible"), "always").value == "no"
        assert child(child(child(entries[key], "outcome"), "trigger"), "always").value == "yes"
    group = child(public, "group").value
    assert child(definitions("journal_entry_groups")[group], "context").value == "none"
    assert not any(n.key in {"scripted_button", "on_monthly_pulse"} for n in public.value)
    group_name = "je_group_global_international_situations"
    cmf_groups = {e.key.split(":")[-1] for p in (cmf / "common/journal_entry_groups").glob("*.txt")
                  for e in parse(p.read_text(encoding="utf-8-sig"))}
    assert group_name in cmf_groups
    tabs = ("council", "charter", "institutions")
    guis = {p.name: parse_gui(p.read_text()) for p in (ROOT / "gui").glob("*.gui")}
    details = list(walk(guis["ffpa_compact_cmf_details.gui"]))
    for tab in tabs:
        panel = next(n for n in details if n.key == "flowcontainer" and
                     any(x.key == "name" and x.value == f'"ffpa_sc_v2_{tab}_panel"' for x in n.value))
        assert f"HasValue('ffpa_sc_v2_public_tab', '{tab}')" in child(panel, "visible").value
    expected = [f"[GetVariableSystem.Set('ffpa_sc_v2_public_tab', '{t}')]" for t in tabs]
    expected.extend(["[InformationPanelBar.OpenJournalEntryPanel(JournalEntry.AccessSelf)]"] * 3)
    expected.extend(f"[GetVariableSystem.Set('ffpa_cp_public_tab', '{tab}')]" for tab in ("protocol", "command"))
    expected.append("[InformationPanelBar.OpenJournalEntryPanel(JournalEntry.AccessSelf)]")
    for track, slots in (("bid", 3), ("chair", 5)):
        for key in ["undecided", *(f"supporters_{i}" for i in range(1, slots + 1))]:
            expected.append(f"[GetVariableSystem.Toggle('ffpa_sc_v2_expand_{track}_{key}')]")
    clicks = [n.value.strip('"') for gui in guis.values() for n in walk(gui) if n.key.startswith("onclick")]
    assert sorted(clicks) == sorted(expected)
    assert not any(n.key == "effect" for obj in definitions("scripted_guis").values() for n in walk(obj.value))
    buttons = [n.value for n in national.value if n.key == "scripted_button"]
    votes = [n.value for n in ballot.value if n.key == "scripted_button"]
    all_buttons = {key for key in definitions("scripted_buttons") if key.startswith("ffpa_sc_v2_")}
    assert set(votes) == {key for key in all_buttons if key.startswith("ffpa_sc_v2_vote_")}
    assert len(votes) == 19
    placed = buttons + votes
    for entry in situations:
        assert child(entries[entry], "group").value == group_name
        assert child(entries[entry], "should_be_pinned_by_default_involved").value == "yes"
        assert child(entries[entry], "should_be_pinned_by_default_uninvolved_or_context").value == "no"
        placed.extend(n.value for n in entries[entry].value if n.key == "scripted_button")
        crisis = entry.rsplit("_", 1)[1]
        assert {n.value for n in entries[entry].value if n.key == "scripted_button"} == {
            *(f"ffpa_sc_v2_choose_side_button_{crisis}_{i}" for i in (0, 1, 2)),
            *(f"ffpa_sc_v2_contribute_button_{crisis}_{i}" for i in (1, 2)),
            *(f"ffpa_sc_v2_crisis_{action}_button" for action in
              (("lobby", "deterrence") if crisis == "hegemony" else ("quota",)))}
    assert sorted(placed) == sorted(all_buttons)
    events = [e for path in (ROOT / "events").glob("ffpa*.txt") for e in parse(path.read_text(encoding="utf-8-sig"))]
    # Event responses cannot place a second vote outside the live journal.
    assert not any(n.key in {"ffpa_sc_v2_vote", "ffpa_sc_v2_vote_bid", "ffpa_sc_v2_vote_chair",
                             "ffpa_sc_v2_abstain_chair", "ffpa_sc_v2_vote_recall"}
                   for n in walk(events))
    super_window = "event_window_superevent_modern"
    assert {e.key for e in events if isinstance(e.value, list) and
            any(n.key == "gui_window" and n.value == super_window for n in e.value)} == {
                f"ffpa_sc.{i}" for i in (101, 112, 114, 116)} | {"ffpa_cp.100", "ffpa_cp.200"}
    windows = (cmf / "gui/com_event_windows/com_superevent_event_windows.gui").read_text(encoding="utf-8-sig")
    assert re.search(r'\bname\s*=\s*"' + super_window + '"', windows)
    triggers = definitions("scripted_triggers")
    protocol = check_protocol(entries, guis, events)
    for obj in (public, national, ballot, *(entries[k] for k in situations), *protocol):
        for n in walk(obj.value):
            if n.key in {"trigger", "possible", "should_be_involved", "should_show_when_not_involved",
                         "is_shown_when_inactive"}:
                check_conditions(n.value, triggers, chain=(obj.key,))
    print(f"PASS CMF {metadata['version']}: Compact 3 read-only tabs, 1 national journal, "
          f"{len(buttons)} national buttons, 1 temporary ballot with {len(votes)} votes, "
          "2 situations, Hobart Accord 2 tabs + 9 national buttons, 6 super events, guarded journal conditions")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cmf-root", required=True, type=Path)
    check(cli.parse_args().cmf_root)
