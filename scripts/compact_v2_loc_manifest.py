"""Inventory Compact localization from script fields, GUI text and engine naming conventions."""
import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

from compact_script import parse, walk


ROOT = Path(__file__).resolve().parents[1]
LANGUAGES = ("english", "simp_chinese")
OWN = re.compile(r"(?:ffpa_(?:sc|cp)[._]|(?:je_group|building|bg|pmg|pm)_ffpa_|"
                 r"(?:ai_strategy|identity|principle|principle_group|dyn_c)_ffpa_cp_|FFPA_CP_|CTY$)")
LEGACY_JE = {"ffpa_sc_overview", "ffpa_sc_task_journal"}
TEXT_FIELDS = {
    "text", "raw_text", "tooltip", "custom_tooltip", "desc", "title", "flavor",
    "localization_key", "next_phase_name", "next_phase_icon", "factors",
    "reason", "status_desc", "conclusion_desc", "header", "effect_header",
}
OBJECT_SUFFIXES = {
    "ai_strategies": ("", "_desc"),
    "static_modifiers": ("", "_desc"),
    "decisions": ("", "_desc"),
    "treaty_articles": ("", "_desc", "_article_short_desc", "_effects_desc"),
    "buildings": ("", "_desc"),
    "building_groups": ("", "_desc"),
    "production_method_groups": ("", "_desc"),
    "production_methods": ("", "_desc"),
    "journal_entries": ("", "_reason", "_status"),
    "journal_entry_groups": ("",),
    "power_bloc_identities": ("", "_desc"),
    "power_bloc_principles": ("", "_desc"),
    "power_bloc_principle_groups": ("", "_desc"),
    "country_definitions": ("", "_ADJ"),
}


def parse_gui(source):
    # GUI type and template declarations have names between the keyword and the block.
    source = re.sub(r'\b(?:types|blockoverride|block)\s+("[^"]+"|\w+)\s*\{', r'\1 = {', source)
    source = re.sub(r'\btype\s+(\w+)\s*=\s*\w+\s*\{', r'\1 = {', source)
    return parse(source)


def locale(language, path=None):
    path = path or ROOT / "localization" / language / f"ffpa_survivor_compact_l_{language}.yml"
    data = path.read_bytes()
    assert data.startswith(b"\xef\xbb\xbf"), path
    header, *lines = data.decode("utf-8-sig").splitlines()
    assert header == f"l_{language}:", path
    rows = {}
    for number, line in enumerate(lines, 2):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = re.fullmatch(r'\s*([\w.-]+):\d*\s+"((?:[^"\\]|\\.)*)"\s*(?:#.*)?', line)
        assert match and match[1] not in rows, (path, number, line)
        rows[match[1]] = match[2]
    return rows


def compact_locale(language):
    """Load all Compact bundles, rejecting shadowed keys between domains."""
    rows = {}
    base = ROOT / "localization" / language
    for path in [base / f"ffpa_survivor_compact_l_{language}.yml",
                 *sorted(base.glob(f"ffpa_sc_v2_*_l_{language}.yml")),
                 *sorted(base.glob(f"ffpa_cp*_l_{language}.yml"))]:
        bundle = locale(language, path)
        assert not bundle.keys() & rows.keys(), (path, bundle.keys() & rows.keys())
        rows.update(bundle)
    return rows


def check_text():
    en, zh = (compact_locale(lang) for lang in LANGUAGES)
    assert en.keys() == zh.keys(), en.keys() ^ zh.keys()
    for key in en:
        tokens = r"\[[^\[\]]+\]|\$[^$]+\$"
        assert sorted(re.findall(tokens, en[key])) == sorted(re.findall(tokens, zh[key])), key
        if key.startswith(("ffpa_cp", "notification_ffpa_cp")):
            def numbers(text):
                return sorted(re.findall(r"[+-]?\d+(?:\.\d+)?%?", re.sub(tokens, "", text).replace(",", "")))
            assert numbers(en[key]) == numbers(zh[key]), (key, numbers(en[key]), numbers(zh[key]))
        for lang, value in (("english", en[key]), ("simp_chinese", zh[key])):
            assert not any(ch in re.sub(tokens, "", value) for ch in "[]$"), (lang, key)
            depth = 0
            for tag in re.findall(r"#(?:!|[A-Za-z_][\w.-]*)", value):
                assert not tag.startswith("#ffpa_"), (lang, key, tag)
                depth += -1 if tag == "#!" else 1
                assert depth >= 0, (lang, key)
            assert depth == 0, (lang, key)
        assert not re.search(r"大火|烈火|天火|核浩劫|复归|铁序|铁血新秩序|衙署|俱生怨怼|珠联璧合|道不同不相为谋|出资注血|航运殿堂|科研高地|经研究决定|请予审批|特此批复|呈请审批", zh[key]), key


def inventory():
    locales = {lang: compact_locale(lang) for lang in LANGUAGES}
    existing = set().union(*(set(rows) for rows in locales.values()))
    sources = defaultdict(set)
    categories = {}
    legacy, optional = set(), set()

    def require(key, category, location):
        sources[key].add(location)
        categories.setdefault(key, category)

    for area, extension in (("common", "*.txt"), ("events", "*.txt"), ("gui", "*.gui")):
        for path in sorted((ROOT / area).rglob(extension)):
            relative = path.relative_to(ROOT)
            category = relative.parts[1] if area == "common" else area
            source = path.read_text(encoding="utf-8-sig")
            entries = parse_gui(source) if area == "gui" else parse(source)
            for obj in entries:
                if not isinstance(obj.value, list):
                    continue
                key = obj.key.split(":")[-1]
                location = f"{relative}#{key}"
                if key in LEGACY_JE or (category == "static_modifiers" and path.name == "zzzz_ffpa_survivor_compact.txt"):
                    legacy.update(key + suffix for suffix in ("", "_reason", "_goal", "_status", "_desc")
                                  if key + suffix in existing)
                    continue
                if OWN.match(key):
                    for suffix in OBJECT_SUFFIXES.get(category, ()):
                        require(key + suffix, category, location)
                        categories[key + suffix] = category
                    if category == "messages":
                        for suffix in ("_name", "_desc"):
                            require("notification_" + key + suffix, category, location)
                    if category == "buildings":
                        optional.add(key + "_lens_option")
                labels = [e for e in walk(obj.value) if e.key in TEXT_FIELDS]
                if category == "dynamic_country_names" and key == "CTY":
                    labels.extend(e for e in walk(obj.value) if e.key in ("name", "adjective"))
                if category == "scripted_effects":
                    labels.extend(e for e in walk(obj.value) if e.key == "name"
                                  and isinstance(e.value, str) and e.value.startswith("FFPA_CP_BLOC_"))
                if category in ("scripted_buttons", "scripted_progress_bars"):
                    labels.extend(e for e in obj.value if e.key == "name")
                if category == "events":
                    for option in (e for e in obj.value if e.key == "option"):
                        labels.extend(e for e in option.value if e.key == "name")
                for field in labels:
                    if not isinstance(field.value, str):
                        continue
                    value = field.value.strip('"')
                    if not OWN.match(value):
                        continue
                    group = "condition_tooltips" if value.startswith(("ffpa_sc_tt_", "ffpa_cp_tt_")) else category
                    require(value, group, location)

    # Wave 2B may share text between PMs or several denominations of the same modifier.
    queue = list(categories)
    while queue:
        key = queue.pop()
        for lang, rows in locales.items():
            text = rows.get(key, "")
            aliases = re.findall(r"\$([\w.]+)(?:\|[^$]*)?\$", text)
            for pair in re.findall(r"SelectLocalization\([^\]]*?,\s*'(ffpa_cp_\w+)',\s*'(ffpa_cp_\w+)'\)", text):
                aliases.extend(pair)
            aliases.extend(re.findall(r"#tooltip:[^,]+,(ffpa_(?:cp|sc)_\w+)", text))
            for alias in aliases:
                if alias not in existing and not OWN.match(alias):
                    continue
                if alias not in categories:
                    queue.append(alias)
                require(alias, "localization_aliases", f"localization/{lang}#{key}")
                legacy.discard(alias)
    required = set(categories)
    missing = {lang: sorted(required - rows.keys()) for lang, rows in locales.items()}
    missing_union = set().union(*missing.values())
    by_category = {
        group: sorted(k for k in missing_union if categories[k] == group)
        for group in sorted(set(categories.values()))
    }
    obsolete = existing - required - legacy - optional
    # Keep the localizations of retired objects distinct from text containing retired bindings.
    live_symbols = {
        func: {node.key for path in (ROOT / "common" / folder).glob("*.txt")
               for node in parse(path.read_text(encoding="utf-8-sig"))}
        for func, folder in (("GetCustom", "customizable_localization"), ("ScriptValue", "script_values"))
    }
    stale = {}
    for lang, rows in locales.items():
        stale[lang] = {
            key: sorted({name for func, name in re.findall(r"(GetCustom|ScriptValue)\('([^']+)'\)", rows[key])
                         if OWN.match(name) and name not in live_symbols[func]})
            for key in sorted((required | legacy) & rows.keys())
        }
        stale[lang] = {key: names for key, names in stale[lang].items() if names}
    assert not required & legacy and not required & optional
    assert len(missing_union) == sum(map(len, by_category.values()))
    return {
        "required_total": len(required), "missing_total": len(missing_union),
        "missing_counts": {group: len(keys) for group, keys in by_category.items()},
        "missing_by_category": by_category, "missing_by_language": missing,
        "existing_required": sorted(required & existing),
        "keep_for_legacy": sorted(legacy), "obsolete": sorted(obsolete),
        "optional": sorted(optional), "existing_text_with_retired_bindings": stale,
        "required_sources": {key: sorted(sources[key]) for key in sorted(required)},
        "notes": [
            "Counts are distinct keys across both languages. Sources use file#object.",
            "Treaty article names use the bare object ID. Building, group, PMG, PM and modifier descriptions are included in the approved translation scope.",
            "JE names, reason and status are native defaults. The national collapse timer is rendered only in the crisis widget.",
            "Preserve existing text while its journal or modifier binding is still shipped.",
        ],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, nargs="?")
    args = parser.parse_args()
    manifest = inventory()
    if args.output:
        args.output.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    check_text()
    assert not manifest["missing_total"], manifest["missing_by_language"]
    assert not manifest["obsolete"], manifest["obsolete"]
    assert not any(manifest["existing_text_with_retired_bindings"].values()), manifest["existing_text_with_retired_bindings"]
    print(f"PASS {manifest['required_total']} required, {len(manifest['keep_for_legacy'])} legacy, "
          "0 missing, obsolete or retired bindings; bilingual tokens, tags and BOM OK")
