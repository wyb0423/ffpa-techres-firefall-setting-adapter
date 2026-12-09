"""Validate Compact references against the effective Victoria 3 installation."""
import argparse
from collections import defaultdict
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re

from compact_script import ROOT, bind, child, definitions, parse, walk
from compact_v2_loc_manifest import LANGUAGES, locale, parse_gui

LAYERS = ("game", "cmf", "techres", "firefall", "compat")
DEPENDENCIES = ("com.github.Victoria-3-Modding-Co-op.Community-Mod-Framework",
                "tech.res", "alter_time_2050_fire_falls", "com.wyb.2050-firefall-v115-compat")
# Protected Wave 0 content, including all population effects and original prerequisites.
TECH = {"population": "45df827af5effe0c77c843ce3e619b940468de11b942cea632df940516056d2a",
        "society": "178fe79f4b663e16887af625502dc39bcb95aad148ce2d4a2ee527160d0638ca"}
CALLS = ("scripted_effects", "scripted_triggers", "script_values")
FIELDS = {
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


def check(roots):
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
    def files_in(folder):
        effective = {}
        for layer in layers:
            for prefix in replacements.get(layer, ()):
                base = Path(prefix)
                effective = {rel: path for rel, path in effective.items() if not rel.is_relative_to(base)}
            for p in (layer / "common" / folder).rglob("*.txt"):
                effective[p.relative_to(layer)] = p
        return effective

    @lru_cache(None)
    def database(folder):
        return {key for p in files_in(folder).values() for key in upstream_names(p.read_text(encoding="utf-8-sig"))}

    profiles = files_in("scripted_effects")[Path("common/scripted_effects/tff_country_techs.txt")]
    initial = {e.key for e in parse(profiles.read_text(encoding="utf-8-sig"))
               if any(n.key == "add_technology_researched" and n.value == "international_organizations" for n in walk(e.value))}
    starters = set()
    for p in files_in("history/countries").values():
        source = p.read_text(encoding="utf-8-sig")
        if any(profile in source for profile in initial):
            for n in walk(parse(source)):
                if n.key.startswith("c:") and isinstance(n.value, list) and any(x.key in initial and x.value == "yes" for x in n.value):
                    starters.add(n.key)
    assert len(starters) == 12, sorted(starters)

    checked = defaultdict(set)
    def require(folder, key, owner):
        assert key in database(folder), (owner, folder, key)
        checked[folder].add(key)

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
        assert hashlib.sha256(file.read_bytes()).hexdigest() == digest, file
    assert len(definitions("technology/technologies")) == 14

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
            if n.op and k.startswith(("ffpa_sc_", "com_")):
                folder = next((f for f in CALLS if k in database(f)), None)
                assert folder, (owner, "unknown script", k)
                require(folder, k, owner)
            if (parent in ("level_scaled", "workforce_scaled", "unscaled", "static_modifiers") or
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
            if v.startswith("ffpa_sc_") and (k in {"value", "add", "subtract", "multiply", "order_by", "progress_value"} or n.op in ("<", ">", "<=", ">=")):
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
        bindings.extend(locale(lang).values())
    for getter, key in re.findall(r"(GetGlobalVariable|Var)\('([^']+)'\)", "\n".join(bindings)):
        if key.startswith("ffpa_sc_"):
            assert key in writes[getter], ("retired display variable", getter, key)
    print(f"PASS {len(files)} script/GUI files, 14 protected technologies, {len(starters)} opening tech holders, 4 dependencies, "
          f"{len(seen)} script instantiations; " + ", ".join(f"{k}={len(v)}" for k, v in sorted(checked.items())))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for layer in LAYERS:
        cli.add_argument(f"--{layer}-root", type=Path, required=True)
    args = cli.parse_args()
    check([getattr(args, f"{layer}_root") for layer in LAYERS])
