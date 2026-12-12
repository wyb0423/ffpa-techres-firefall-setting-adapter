"""Local invariants shared by the standalone check and the five-root reference gate."""
import re

from compact_script import ROOT, child, definitions, parse
from compact_v2_loc_manifest import LANGUAGES, locale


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


def check_cursor(nodes, hidden=False, guarded=False):
    reads = 0
    cursor = "global_var:ffpa_sc_rank_cursor"
    for node in nodes:
        if node.key == cursor or node.value == cursor:
            assert hidden and guarded, ("unguarded rank cursor", node.start)
            reads += 1
        if not isinstance(node.value, list):
            continue
        guard = node.key == "if" and any(
            test.key == "has_global_variable" and test.value == "ffpa_sc_rank_cursor"
            for test in child(node, "limit").value)
        for entry in node.value:
            reads += check_cursor([entry], hidden or node.key == "hidden_effect",
                                  guarded or (guard and entry.key != "limit"))
    return reads


def check(roots=()):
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
    for name in ("rebuild_ranks", "seat_council"):
        assert check_cursor(effects["ffpa_sc_v2_" + name].value) > 0
    assert [node.key for node in effects["ffpa_sc_v2_refresh_cmf"].value] == ["hidden_effect"]
    options = []
    for path in (ROOT / "events").rglob("*.txt"):
        for event in parse(path.read_text(encoding="utf-8-sig")):
            if not isinstance(event.value, list):
                continue
            texts = [field.value for field in event.value if field.key in ("title", "desc", "flavor")]
            for option in (field for field in event.value if field.key == "option"):
                names = [field.value for field in option.value if field.key == "name"]
                assert len(names) == 1 and isinstance(names[0], str) and names[0].strip('"'), (path, event.key)
                if event.key.startswith("ffpa_sc."):
                    assert names[0] not in texts, (path, event.key, names[0])
                options.append(names[0].strip('"'))
    for lang, files in zip(LANGUAGES, (english, chinese)):
        missing = set(options) - {key for rows in files.values() for key in rows}
        assert not any(key.startswith("ffpa_sc.") for key in missing), missing
        for root in roots:
            for path in (root / "localization" / lang).rglob("*.yml"):
                missing.difference_update(re.findall(r"(?m)^\s*([\w.-]+):", path.read_text(encoding="utf-8-sig")))
        if roots:
            assert not missing, (lang, missing)
    print(f"PASS {len(english)} bilingual BOM pairs, {len(bars)} single-line captions, "
          f"rank and CMF guards, {len(options)} option names" + (" and references" if roots else ""))


if __name__ == "__main__":
    check()
