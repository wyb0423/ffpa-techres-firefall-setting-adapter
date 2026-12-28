"""Verify the only override to Firefall's peaceful unification and simulate its timer."""
import argparse
import json
from pathlib import Path
import re

from compact_script import ROOT, child, parse
from check_history import read, sources, tokens

ACTION = Path("common/diplomatic_actions/ztr_unify_countries.txt")
MOD = "ztr_unified_country_integration"


def check(techres, firefall, layers):
    original = read(firefall / ACTION)
    final = read(ROOT / ACTION)
    action, = parse(final)
    assert action.key == "ztr_unify_countries"
    accept = child(action, "accept_effect")
    decline = child(action, "decline_effect")
    refresh = child(accept, "hidden_effect")
    assert tokens(final[refresh.start:refresh.end]) == tokens(
        f"hidden_effect = {{ if = {{ limit = {{ has_modifier = {MOD} }} remove_modifier = {MOD} }} }}")
    assert tokens(final[:refresh.start] + final[refresh.end:]) == tokens(original)
    assert [n.key for n in accept.value][-4:] == ["annex", "hidden_effect", "add_modifier", "change_infamy"]
    assert child(accept, "annex").value == "scope:target_country"
    assert child(accept, "change_infamy").value == "5"
    assert child(child(decline, "change_relations"), "value").value == "-25"
    assert child(child(accept, "add_modifier"), "name").value == MOD
    duration = int(child(child(accept, "add_modifier"), "months").value)
    assert duration == 120 and final.count(MOD) == 3
    for folder, key, wanted in (("common/diplomatic_actions", action.key, ROOT / ACTION),
                                ("common/static_modifiers", MOD, techres / "common/static_modifiers/ztr_flavor_modifiers.txt")):
        owners = [f for f in sources(layers, folder).values()
                  if re.search(r"(?m)^\s*(?:\w+:)?" + key + r"\s*=\s*\{", read(f))]
        assert owners == [wanted], owners
    modifier, = [n for n in parse(read(owners[0])) if n.key == MOD]
    assert {n.key: float(n.value) for n in modifier.value if n.key != "icon"} == {
        "country_prestige_mult": -0.10, "country_authority_mult": 0.10,
        "state_tax_waste_add": 0.25, "state_turmoil_effects_mult": 0.15}

    def respond(who, month, result):
        timers = state.setdefault(who, [])
        timers[:] = [expiry for expiry in timers if expiry > month]
        for op in result.value:
            if op.key == "hidden_effect" and timers:
                timers.remove(timers[0])
            elif op.key == "add_modifier":
                timers.append(month + int(child(op, "months").value))
        return timers

    state = {}
    assert respond("A", 0, decline) == []
    assert respond("A", 0, accept) == [120]
    assert respond("A", 0, accept) == [120]
    assert respond("B", 18, accept) == [138]
    assert respond("A", 50, decline) == [120]
    state = json.loads(json.dumps(state))
    assert respond("A", 119, accept) == [239] and state["B"] == [138]
    assert respond("B", 138, decline) == []
    assert respond("A", 240, accept) == [360]
    print("PASS: Firefall action diff, integration values, acceptance, refusal, reload, expiry and two actors")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--firefall-root", type=Path, required=True)
    parser.add_argument("--techres-root", type=Path, required=True)
    parser.add_argument("--game-root", type=Path)
    parser.add_argument("--load-order", type=Path)
    args = parser.parse_args()
    layers = [args.techres_root.resolve(), args.firefall_root.resolve(), ROOT]
    if args.load_order:
        assert args.game_root
        layers = [args.game_root] + [Path(m["path"]).resolve() for m in json.loads(read(args.load_order))["enabledMods"]]
        assert all(r.is_dir() for r in layers)
    check(args.techres_root.resolve(), args.firefall_root.resolve(), layers)
