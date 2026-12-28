"""Build the optional high-welfare charter rules with or without Core Balance."""
import argparse
import json
from pathlib import Path
import re

from compact_script import ROOT, child, parse

PENSION = "old_age_pension"
SUPPORT = "ffpa_income_support"
CORE_ID = "com.wyb.2050-firefall-core-balance"
CHARTERS = "common/scripted_triggers/ffpa_sc_v2_charters.txt"
AI = "common/scripted_triggers/ffpa_sc_v2_ai.txt"
CUSTOM = "common/customizable_localization/ffpa_sc_v2_charters_notify.txt"
LOCALES = {f"localization/{lang}/ffpa_sc_v2_charters_notify_l_{lang}.yml": sep
           for lang, sep in (("english", ", "), ("simp_chinese", "、"))}


def verify_core(root):
    assert json.loads((root / ".metadata/metadata.json").read_text(encoding="utf-8-sig"))["id"] == CORE_ID
    laws = parse((root / "common/laws/ffpa_p13_laws.txt").read_text(encoding="utf-8-sig"))
    law, = [entry for entry in laws if entry.key == "law_" + SUPPORT]
    assert child(law, "group").value == "lawgroup_welfare"


def render(path, source, enabled):
    # Derive the optional fragments from the existing pension clauses. Refuse
    # unexpected edits instead of replacing entire files with stale templates.
    if path in LOCALES:
        anchor = "[GetPlayer.GetCustom('ffpa_sc_v2_check_old_age_pension')][GetLawType('law_old_age_pension').GetName]"
        count = 2
    elif path == CUSTOM:
        anchor, = re.findall(r"(?ms)^ffpa_sc_v2_check_old_age_pension = \{.*?^\}", source)
        count = 1
    else:
        anchor = "has_law_or_variant = law_type:law_old_age_pension"
        count = 3 if path == CHARTERS else 1
    assert source.count(anchor) == count, path
    extra = anchor.replace(PENSION, SUPPORT)
    if path == CHARTERS:
        single = re.sub(r"(?m)^ +" + re.escape(extra) + r"\n", "", source)
        both = re.sub(r"(?m)^( +)" + re.escape(anchor) + "$", r"\g<0>\n\1" + extra, single)
    else:
        combined = ("OR = { " + anchor + " " + extra + " }" if path == AI
                    else anchor + LOCALES.get(path, "\n\n") + extra)
        single = source.replace(combined, anchor)
        both = single.replace(anchor, combined)
    assert SUPPORT not in single and both.count(extra) == count and source in (single, both), path
    return both if enabled else single


def generate(enabled, check=True):
    for name in (CHARTERS, AI, CUSTOM, *LOCALES):
        path = ROOT / name
        source = path.read_text()
        output = render(name, source, enabled)
        assert render(name, render(name, output, not enabled), enabled) == output
        if check:
            assert output == source, f"{name}: regenerate with generate_reform_compat.py"
        elif output != source:
            path.write_text(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--without-core", action="store_true")
    mode.add_argument("--core-root", type=Path)
    mode.add_argument("--load-order", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    core = args.core_root
    if args.load_order:
        mods = json.loads(args.load_order.read_text(encoding="utf-8-sig"))["enabledMods"]
        paths = [Path(m["path"]).resolve() for m in mods]
        assert ROOT.resolve() in paths, "Adapter not in load order"
        for path in paths:
            meta = json.loads((path / ".metadata/metadata.json").read_text(encoding="utf-8-sig"))
            if meta["id"] == CORE_ID:
                assert core is None
                core = path
    if core:
        verify_core(core)
    generate(bool(core), args.check)
    print("PASS welfare charters", "with Core" if core else "standalone")


if __name__ == "__main__":
    main()
