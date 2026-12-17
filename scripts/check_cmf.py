"""Read-only public directory, country journal, international situations and event-window contract."""
import argparse
import json
from pathlib import Path
import re

from compact_script import ROOT, child, definitions, parse, walk
from compact_v2_loc_manifest import LEGACY_JE, parse_gui
from check_compact_v2_interface import check_conditions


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
    for track, slots in (("bid", 3), ("chair", 5)):
        for key in ["undecided", *(f"supporters_{i}" for i in range(1, slots + 1))]:
            expected.append(f"[GetVariableSystem.Toggle('ffpa_sc_v2_expand_{track}_{key}')]")
    clicks = [n.value.strip('"') for gui in guis.values() for n in walk(gui) if n.key.startswith("onclick")]
    assert sorted(clicks) == sorted(expected)
    assert not any(n.key == "effect" for obj in definitions("scripted_guis").values() for n in obj.value)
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
                f"ffpa_sc.{i}" for i in (101, 112, 114, 116)}
    windows = (cmf / "gui/com_event_windows/com_superevent_event_windows.gui").read_text(encoding="utf-8-sig")
    assert re.search(r'\bname\s*=\s*"' + super_window + '"', windows)
    triggers = definitions("scripted_triggers")
    for obj in (public, national, ballot, *(entries[k] for k in situations)):
        for n in walk(obj.value):
            if n.key in {"trigger", "possible", "should_be_involved", "should_show_when_not_involved",
                         "is_shown_when_inactive"}:
                check_conditions(n.value, triggers, chain=(obj.key,))
    print(f"PASS CMF {metadata['version']}: 3 read-only tabs, 1 national journal, "
          f"{len(buttons)} national buttons, 1 temporary ballot with {len(votes)} votes, "
          "2 situations, 4 super events, guarded journal conditions")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cmf-root", required=True, type=Path)
    check(cli.parse_args().cmf_root)
