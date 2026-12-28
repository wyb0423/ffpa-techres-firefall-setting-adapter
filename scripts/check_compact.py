"""Validate Compact references against the effective Victoria 3 installation."""
import argparse
from collections import defaultdict
from functools import lru_cache
from graphlib import TopologicalSorter
import hashlib
import json
from pathlib import Path
import re

from compact_script import ROOT, bind, child, definitions, parse, walk
from compact_v2_loc_manifest import LANGUAGES, compact_locale, parse_gui
from check_compact_v2_guardrails import check as check_guardrails

LAYERS = ("game", "cmf", "techres", "firefall", "compat")
DEPENDENCIES = ("com.github.Victoria-3-Modding-Co-op.Community-Mod-Framework",
                "tech.res", "alter_time_2050_fire_falls", "com.wyb.2050-firefall-v115-compat")
# Approved overrides, including the two society techs moved for Compact founding.
TECH = {"population": "0e66d0add87d6f4f9260ac3ad9ad06c08b1a173b28d469f6a5d1091630e5ec76",
        "society": "820af4b10d8b6c3c96f038793417e4c6106e83a7501afefe9f48d090cbe20059"}
CALLS = ("scripted_effects", "scripted_triggers", "script_values")
FIELDS = {
    "add_technology_researched": "technology/technologies",
    "has_technology_researched": "technology/technologies", "is_building_type": "buildings",
    "building_type": "buildings", "has_building": "buildings", "remove_building": "buildings",
    "building": "buildings", "building_group": "building_groups", "parent_group": "building_groups",
    "production_method": "production_methods", "has_active_production_method": "production_methods",
    "institution": "institutions", "has_type": "treaty_articles", "scripted_button": "scripted_buttons",
    "has_modifier": "static_modifiers", "remove_modifier": "static_modifiers", "add_modifier": "static_modifiers",
    "scripted_progress_bar": "scripted_progress_bars", "add_contextless_journal_entry": "journal_entries",
    "required_construction": "script_values",
}
LISTS = {"unlocking_technologies": "technology/technologies", "production_method_groups": "production_method_groups",
         "production_methods": "production_methods", "on_actions": "on_actions"}
# Only index upstream top-level assignments. Upstream also uses inline macros outside our parser's grammar.
INDEX = re.compile(r'#[^\n]*|"(?:\\.|[^"\\])*"|[{}]|([\w.:-]+)\s*(?==)')


def upstream_names(text):
    depth = 0
    for token in INDEX.finditer(text):
        if token[0] == "{":
            depth += 1
        elif token[0] == "}":
            depth -= 1
        elif not depth and token[1]:
            yield token[1].split(":")[-1]


def technology_tree(paths):
    technologies = {}
    for path in paths:
        for obj in parse(path.read_text(encoding="utf-8-sig")):
            if not isinstance(obj.value, list):
                continue
            operation, _, name = obj.key.rpartition(":")
            fields = {field.key: field.value for field in obj.value
                      if field.key in ("era", "unlocking_technologies")}
            if operation == "INJECT":
                technologies[name].update(fields)
            else:
                assert operation in ("", "REPLACE", "REPLACE_OR_CREATE"), (path, obj.key)
                technologies[name] = fields
    return {name: (int(fields["era"].removeprefix("era_")),
                   tuple(parent.key for parent in fields.get("unlocking_technologies", ())))
            for name, fields in technologies.items()}


def later_prerequisites(tree):
    return {(name, parent) for name, (era, parents) in tree.items()
            for parent in parents if parent in tree and tree[parent][0] > era}


def check(roots):
    from generate_bloc_entry import generate
    generate(roots[0], roots[2], check=True)
    check_guardrails(roots)
    metadata = json.loads((ROOT / ".metadata/metadata.json").read_text())
    assert metadata["id"] == "com.wyb.ffpa-techres-firefall-setting-adapter"
    assert metadata["supported_game_version"] == "1.15.*" and "replace_path" not in str(metadata)
    ids = [r["id"] for r in metadata["relationships"] if r["rel_type"] == "dependency"]
    assert ids == list(DEPENDENCIES)
    replacements = {}
    for root, dep in zip(roots[1:], ids):
        info = json.loads((root / ".metadata/metadata.json").read_text(encoding="utf-8-sig"))
        assert info["id"] == dep
        replacements[root] = info.get("game_custom_data", {}).get("replace_paths", [])
    layers = [*roots, ROOT]

    @lru_cache(None)
    def files_in(folder, include_adapter=True):
        effective = {}
        for layer in layers if include_adapter else roots:
            for prefix in replacements.get(layer, ()):
                base = Path(prefix)
                effective = {rel: path for rel, path in effective.items() if not rel.is_relative_to(base)}
            for p in (layer / "common" / folder).rglob("*.txt"):
                effective[p.relative_to(layer)] = p
        return effective

    @lru_cache(None)
    def database(folder):
        return {key for p in files_in(folder).values() for key in upstream_names(p.read_text(encoding="utf-8-sig"))}

    from generate_reform_compat import CHARTERS, SUPPORT, generate as check_compat, verify_core
    enabled = SUPPORT in (ROOT / CHARTERS).read_text()
    check_compat(enabled)
    if enabled:
        verify_core(ROOT.parent / "2050-firefall-core-balance")
        database("laws").add("law_" + SUPPORT)

    profiles_file = files_in("scripted_effects", False)[Path("common/scripted_effects/tff_country_techs.txt")]
    profiles = {profile.key: profile.value for profile in parse(profiles_file.read_text(encoding="utf-8-sig"))}
    advanced = "tff_tech_advanced"
    withheld = ("add_technology_researched", "=", "neoimperialism")
    original = [(entry.key, entry.op, entry.value) for entry in profiles[advanced]]
    effects = definitions("scripted_effects")
    replacement = effects[advanced]
    assert original.count(withheld) == 1
    assert replacement.key == "REPLACE:" + advanced
    assert [(entry.key, entry.op, entry.value) for entry in replacement.value] == [
        grant for grant in original if grant != withheld], "advanced starting profile changed other grants or their order"
    profiles[advanced] = replacement.value
    assert not any((node.key, node.op, node.value) == withheld for entries in profiles.values() for node in walk(entries))
    initial = {name for name, entries in profiles.items() if any(
        node.key == "add_technology_researched" and node.value == "international_organizations" for node in walk(entries))}
    starters, advanced_starters = set(), set()
    for p in files_in("history/countries").values():
        source = p.read_text(encoding="utf-8-sig")
        if advanced in source or "neoimperialism" in source or any(profile in source for profile in initial):
            for n in walk(parse(source)):
                assert (n.key, n.op, n.value) != withheld, (p, "direct opening neoimperialism grant")
                if n.key.startswith("c:") and isinstance(n.value, list):
                    assigned = {entry.key for entry in n.value if entry.key in profiles and entry.value == "yes"}
                    if assigned & initial:
                        starters.add(n.key)
                    if advanced in assigned:
                        advanced_starters.add(n.key)
    assert len(starters) == 12, sorted(starters)

    checked = defaultdict(set)
    def require(folder, key, owner):
        assert key in database(folder), (owner, folder, key)
        checked[folder].add(key)

    federation = definitions("country_definitions")["CTY"]
    for culture in child(federation, "cultures").value:
        require("cultures", culture.key, "CTY")
    require("religions", child(federation, "religion").value, "CTY")
    require("coat_of_arms/coat_of_arms", child(child(definitions("flag_definitions")["CTY"],
                                                    "flag_definition"), "coa").value, "CTY")
    for group in definitions("power_bloc_principle_groups").values():
        for level in child(group, "levels").value:
            require("power_bloc_principles", level.key, group.key)

    scripts = {key: (folder, obj) for folder in CALLS for key, obj in definitions(folder).items()}
    seen = set()
    writes = defaultdict(set)
    files = [*(ROOT / "common").rglob("*.txt"), *(ROOT / "events").rglob("*.txt"), *(ROOT / "gui").glob("*.gui")]
    unique = set()
    objects = []
    for p in files:
        rel = p.relative_to(ROOT)
        source = p.read_text(encoding="utf-8-sig")
        folder = "/".join(rel.parts[1:-1]) if rel.parts[0] == "common" else rel.parts[0]
        try:
            entries = parse_gui(source) if folder == "gui" else parse(source)
        except ValueError as error:
            raise ValueError(f"{rel}: {error}") from error
        local = set()
        if folder == "gui":
            for name in re.findall(r"^\s*type\s+(\w+)\s*=", source, re.M):
                assert (folder, name) not in unique, (rel, "duplicate GUI type", name)
                unique.add((folder, name))
        for obj in entries:
            assert obj.op == "=", (rel, obj.key)
            if folder == "gui":
                continue  # GUI instances may repeat their type; interface gate checks names and slots.
            key = obj.key.split(":")[-1]
            assert key == "namespace" or key not in local, (rel, "duplicate", key)
            local.add(key)
            if key != "namespace" and not (folder == "on_actions" and key.startswith("on_")):
                assert (folder, obj.key) not in unique, (rel, "duplicate", key)
                unique.add((folder, obj.key))
            if isinstance(obj.value, list):
                objects.append((folder, key, obj))
    for suffix, digest in TECH.items():
        file = ROOT / f"common/technology/technologies/zzzz_ffpa_techres_firefall_{suffix}.txt"
        assert hashlib.sha256(file.read_bytes().replace(b'\r\n', b'\n')).hexdigest() == digest, file
        assert all(obj.key.startswith("REPLACE:") for obj in parse(file.read_text(encoding="utf-8-sig"))), file
    assert len(definitions("technology/technologies")) == 14

    def technology_paths(include_adapter):
        paths = sorted(files_in("technology/technologies", include_adapter).values())
        return (path for layer in layers for path in paths if path.is_relative_to(layer))

    upstream = technology_tree(technology_paths(False))
    tree = technology_tree(technology_paths(True))
    assert tree["international_organizations"] == (4, ("multilateral_alliances", "organized_sports"))
    assert tree["neoimperialism"] == (5, ("mass_surveillance", "international_organizations"))
    graph = {name: parents for name, (_, parents) in tree.items()}
    missing = {(name, parent) for name, parents in graph.items() for parent in parents if parent not in graph}
    assert not missing, sorted(missing)
    assert len(tuple(TopologicalSorter(graph).static_order())) == len(graph)
    inversions = later_prerequisites(tree) - later_prerequisites(upstream)
    assert not inversions, ("new later-era prerequisites", sorted(inversions))

    def inspect(owner, nodes, parent=""):
        for n in nodes:
            k, v = n.key, n.value
            if k in ("set_variable", "change_variable", "set_global_variable", "change_global_variable"):
                writes["GetGlobalVariable" if "global" in k else "Var"].add(child(n, "name").value if isinstance(v, list) else v)
            if k in scripts:
                folder, obj = scripts[k]
                require(folder, k, owner)
                args = {a.key: a.value for a in v} if isinstance(v, list) else {}
                signature = (k, tuple(sorted(args.items())))
                if signature not in seen:
                    seen.add(signature)
                    if isinstance(obj.value, list):
                        inspect(k, bind(obj.value, args))
                continue
            if n.op and k.startswith(("ffpa_sc_", "ffpa_cp_", "com_")):
                folder = next((f for f in CALLS if k in database(f)), None)
                assert folder, (owner, "unknown script", k)
                require(folder, k, owner)
            if (parent in ("level_scaled", "workforce_scaled", "unscaled", "static_modifiers",
                           "power_bloc_modifier", "leader_modifier", "participant_modifier") or
                (parent == "modifier" and owner in definitions("technology/technologies"))) and k != "icon":
                require("modifier_type_definitions", k, owner)
                goods = re.fullmatch(r"goods_(?:input|output)_(.+)_(?:add|mult)", k)
                if goods:
                    require("goods", goods[1], owner)
            if isinstance(v, list):
                if k == "add_modifier":
                    require("static_modifiers", child(n, "name").value, owner)
                if k in ("add_journal_entry", "com_add_interorg_journal_entry"):
                    require("journal_entries", child(n, "type").value, owner)
                if k in LISTS:
                    for item in v:
                        if item.op is None:
                            require(LISTS[k], item.key, owner)
                inspect(owner, v, k)
                continue
            if not v:
                continue
            if k in FIELDS:
                require(FIELDS[k], v, owner)
            if v.startswith("law_type:"):
                require("laws", v.split(":")[1], owner)
            if v.startswith("rank_value:"):
                require("country_ranks", v.split(":")[1], owner)
            if k in ("identity", "primary_for_identity", "unlocking_identity", "has_identity"):
                require("power_bloc_identities", v.split(":")[-1], owner)
            if k in ("principle", "has_principle"):
                require("power_bloc_principles", v.split(":")[-1], owner)
            if k == "is_diplomatic_play_type" and owner.startswith("ffpa_cp_"):
                require("diplomatic_plays", v, owner)
            if v.startswith(("ffpa_sc_", "ffpa_cp_")) and (k in {"value", "add", "subtract", "multiply", "order_by", "progress_value"} or n.op in ("<", ">", "<=", ">=")):
                require("script_values", v, owner)
    for folder, key, obj in objects:
        # Templates are inspected with correlated arguments from every calling site.
        if key in scripts and re.search(r"\$[A-Z_]+\$", str(obj.value)):
            continue
        inspect(key, obj.value, folder)
    assert all(any(signature[0] == key for signature in seen)
               for key, (_, obj) in scripts.items() if re.search(r"\$[A-Z_]+\$", str(obj.value))), "uncalled macro"
    bindings = [p.read_text() for p in (ROOT / "gui").glob("*.gui")]
    for lang in LANGUAGES:
        bindings.extend(compact_locale(lang).values())
    for getter, key in re.findall(r"(GetGlobalVariable|Var)\('([^']+)'\)", "\n".join(bindings)):
        if key.startswith(("ffpa_sc_", "ffpa_cp_")):
            assert key in writes[getter], ("retired display variable", getter, key)
    print(f"PASS {len(files)} script/GUI files, 14 approved technology overrides, {len(tree)} technology nodes, "
          f"{len(starters)} opening Compact tech holders, {len(advanced_starters)} advanced starts without neoimperialism, "
          "4 dependencies, "
          f"{len(seen)} script instantiations; " + ", ".join(f"{k}={len(v)}" for k, v in sorted(checked.items())))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for layer in LAYERS:
        cli.add_argument(f"--{layer}-root", type=Path, required=True)
    args = cli.parse_args()
    check([getattr(args, f"{layer}_root") for layer in LAYERS])
