"""Inventory historical entry points offline. Output the live graph to TSV if requested."""
import argparse
from collections import defaultdict
from pathlib import Path
import json
import re

from check_history import ROOT, JOURNALS, DECISIONS, sources, tokens, read

REGISTRY = ROOT / "scripts/history_entries.txt"
FOLDERS = ("events", "common/journal_entries", "common/decisions", "common/country_formation",
           "common/on_actions", "common/scripted_buttons", "common/scripted_effects")
EVENT = re.compile(r"[\w-]+\.\d+")
TAGS = ("c:", "STATE_", "s:", "cu:")
MUST_KEEP = {"je_amazonas", "je_indian_famines", "je_brazil_navy", "je_zaibatsu",
             "je_spa_economic_regeneration_master", "je_sagrada_familia", "je_pena_palace",
             "je_gran_teatro", "je_atocha_railway", "je_cristo_redentor", "cholera.1",
             "plague.1", "strike.1", "crime_events.1", "indian_famines.1", "amazonas.1",
             "amazonas.4", "amazonas.5", "amazonas.6", "amazonas.7", "amazonas.8",
             "upgrade_amazon_button_1", "upgrade_amazon_button_2", "caudillo.1"}


def blocks(text):
    # Some event files have anonymous treaty article tuples or repeated on_actions.
    parts = tokens(text)
    depth = 0
    for i, part in enumerate(parts):
        if part == "{":
            if not depth:
                key, start = parts[i - 2], i + 1
            depth += 1
        elif part == "}":
            depth -= 1
            if not depth:
                yield key, parts[start:i]
    assert depth == 0, "unbalanced script"


def index(layers):
    """Resolve equal paths first. Retain appended pulses and both sides of injections."""
    db = {}
    exclusions = {}
    for i, layer in enumerate(layers):
        metadata = layer / ".metadata/metadata.json"
        if metadata.is_file():
            settings = json.loads(read(metadata)).get("game_custom_data", {})
            for path in settings.get("replace_paths", ()):
                exclusions[Path(path)] = i
    for folder in FOLDERS:
        pending = []
        order = {p: i for i, p in enumerate(layers)}
        for rel, p in sorted(sources(layers, folder).items()):
            provider = p.parents[len(rel.parts) - 1]
            if any(order[provider] < exclusions.get(parent, 0) for parent in rel.parents):
                continue
            for raw, body in blocks(read(p)):
                op, _, key = raw.rpartition(":")
                if not op and folder == "events" and not EVENT.fullmatch(key):
                    continue
                pending.append((op, key, body, rel, order[provider]))
        entries = defaultdict(list)
        for op, key, body, rel, order_no in sorted(pending, key=lambda t: (bool(t[0]), t[4], t[3])):
            if op.startswith("TRY_") and key not in entries:
                continue
            if "REPLACE" in op:
                entries[key].clear()
            entries[key].append((rel, order_no, body))
        db[folder] = entries
    return db


def targets(body, ids):
    return sorted(set(body) & ids)


def inventory(db):
    """Record IDs and dispatch sites, including new auto entries in unfamiliar files."""
    rows = defaultdict(set)
    events = set(db["events"])
    entry_ids = events | set(db["common/journal_entries"])
    for folder, entries in db.items():
        for key, copies in entries.items():
            for rel, _, body in copies:
                calls = targets(body, entry_ids)
                if folder in FOLDERS[:4] or calls or "trigger_event" in body or "add_journal_entry" in body:
                    rows[str(rel)].add(key)
                if folder != "events" and calls:
                    rows[str(rel) + " ->"].update(calls)
    return rows


def report(db, path):
    ids = set().union(*(set(table) for table in db.values()))
    with path.open("w", encoding="utf-8") as out:
        print("layer", "file", "entry", "status", "context", "references", sep="\t", file=out)
        for entries in db.values():
            for key, copies in entries.items():
                for rel, layer, body in copies:
                    disabled = "always = no" in " ".join(body[:30]) and (
                        "hidden" in body[:8] or rel in (JOURNALS, DECISIONS))
                    context = set(v for v in body if v.startswith(TAGS) or re.fullmatch(r"\d{4}\.\d+\.\d+", v))
                    status = "retired" if disabled else "preserve" if key in MUST_KEEP else "inspect"
                    print(layer, rel, key, status, " ".join(sorted(context)),
                          " ".join(targets(body, ids)), sep="\t", file=out)


def verify(db):
    je = db["common/journal_entries"]
    events = db["events"]
    for key in MUST_KEEP:
        folder = "common/journal_entries" if key.startswith("je_") else (
            "events" if "." in key else "common/scripted_buttons")
        copies = db[folder].get(key, [])
        assert copies and all(rel != JOURNALS and "trigger = { always = no }" not in " ".join(body[:16])
                              for rel, _, body in copies), key
    for key in ("je_american_west_migration", "je_central_america_migration", "je_south_america_migration",
                "je_india_railway", "je_trans_siberian_railway", "je_canada_pacific_railway",
                "je_trans_continental_railway", "je_the_eastern_border", "je_tsarpoints_master", "je_acre_dispute"):
        assert [rel for rel, _, _ in je[key]] == [JOURNALS], key
    for prefix, numbers in (("sa_migration", (1, 2, 3, 5)), ("sweden_migration", (1,)),
                            ("major_railways", range(1, 4)), ("india_railway", range(1, 6)), ("amazonas", (2, 3))):
        for n in numbers:
            key = f"{prefix}.{n}"
            (_, _, body), = events[key]
            assert " ".join(body) == "type = country_event hidden = yes trigger = { always = no } immediate = { }", key
    assert "game_date <= 1860.1.1" in " ".join(je["je_the_hungry_forties"][0][2])
    for i in range(1, 6):
        (_, _, body), = events[f"princely_state_creation.{i}"]
        assert "c:BIC ?= this is_subject = yes" in " ".join(body)
    for key, copies in je.items():
        for _, _, body in copies:
            assert not {"amazon_border_treaty_button_1", "amazon_border_treaty_button_2",
                        "acre_dispute_button", "southamerica_migration_button"} & set(body), key
    assert {"upgrade_amazon_button_1", "upgrade_amazon_button_2"} <= set(je["je_amazonas"][0][2])
    assert "BIC" not in db["common/country_formation"]
    assert {"modern_sewerage", "pharmaceuticals"} <= set(events["cholera.1"][0][2])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for dep in ("game", "cmf", "techres", "firefall", "compat"):
        parser.add_argument("--" + dep + "-root", type=Path, required=True)
    parser.add_argument("--load-order", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--write-inventory", action="store_true", help="After reviewing upstream changes only")
    args = parser.parse_args()
    base = [args.game_root, args.cmf_root, args.techres_root, args.firefall_root, args.compat_root]
    assert all(p.is_dir() for p in base)
    rows = inventory(index(base))
    if args.write_inventory:
        REGISTRY.write_text("".join(f"{rel}\t{' '.join(sorted(keys))}\n"
                                    for rel, keys in sorted(rows.items())), encoding="utf-8")
    expected = {rel: set(ids.split()) for rel, ids in
                (line.split("\t") for line in REGISTRY.read_text(encoding="utf-8").splitlines())}
    errors = []
    for rel in sorted(set(expected) | set(rows)):
        before, now = expected.get(rel, set()), rows.get(rel, set())
        if before != now:
            errors.append(f"{rel} unclassified={sorted(now-before)} removed={sorted(before-now)}")
    layers = base + [ROOT]
    if args.load_order:
        layers = [args.game_root] + [Path(m["path"]).resolve()
                                    for m in json.loads(read(args.load_order))["enabledMods"]]
        assert all(p.is_dir() for p in layers) and layers.count(ROOT) == 1
        positions = [layers.index(p.resolve()) for p in base + [ROOT]]
        assert sorted(positions) == positions
    db = index(layers)
    if args.report:
        report(db, args.report)
    verify(db)
    assert not errors, "\n".join(errors)
    print("PASS: historical entry inventory,", len(layers)-1, "mods,",
          ", ".join(f"{len(v)} {k.split('/')[-1]}" for k, v in db.items()))


if __name__ == "__main__":
    main()
