#!/usr/bin/env python3
"""Compare the shipped historical overrides against installed 1.15 data. No game process."""
import argparse
from pathlib import Path
import re

from compact_script import TOKEN, child, parse, walk

ROOT = Path(__file__).resolve().parents[1]
REBUILT = set('GER ITA ARA IDN BHT KAZ ETH AFG'.split())
OLD_FORMATION = set('formation.8 formation.13 formation.14 formation.16 german_unification.4 '
                    'austria_germany.1 italian_unification.1 gg_afghanistan.4'.split())
JOURNALS = Path('common/journal_entries/zzzzzz_ffpa_retired_history.txt')
DECISIONS = Path('common/decisions/zzzzzz_ffpa_retired_history.txt')
EFFECTS = Path('common/scripted_effects/zzzzzz_ffpa_retired_history.txt')


def read(path):
    return path.read_text(encoding='utf-8-sig')


def tokens(text):
    return [m[0] for m in TOKEN.finditer(text) if not m[0].isspace() and not m[0].startswith('#')]


def event_blocks(text):
    # Compare opaque event bodies too. Vanilla permits anonymous position/colour tuples.
    parts = tokens(text)
    blocks = {}
    depth = 0
    for i, token in enumerate(parts):
        if token == '{':
            if depth == 0:
                key = parts[i - 2]
                start = i
            depth += 1
        elif token == '}':
            depth -= 1
            assert depth >= 0
            if depth == 0:
                assert key not in blocks, key
                blocks[key] = parts[start:i + 1]
    assert depth == 0
    return blocks


def sources(layers, folder):
    files = {}
    for root in layers:
        for p in (root / folder).rglob('*.txt'):
            files[p.relative_to(root)] = p
    return files


def script(path):
    return {n.key: n for n in parse(read(path))}


def check_formation(layers, firefall):
    base = sources(layers, 'common/on_actions')
    rel = Path('common/on_actions/00_code_on_actions.txt')
    original, patched = read(base[rel]), read(ROOT / rel)
    # Two other raw native callbacks replay colonial Philippine identity and Serbian succession.
    parsed = {e.key: e for e in parse(original)}
    removals = []
    for callback, marker in [('on_become_independent', 'filipino_mestizo_now_primary_culture'),
                             ('on_character_death', 'SER_mihailo_obrenovic')]:
        match = [n for n in child(parsed[callback], 'effect').value if n.key == 'if'
                 and any(v.value == marker for v in walk(n.value))]
        assert len(match) == 1, callback
        removals.append((match[0].start, match[0].end))
    for start, end in sorted(removals, reverse=True):
        original = original[:start] + original[end:]
    # All other vanilla callbacks must survive this shared-file override.
    expected = [t for t in tokens(original) if t not in OLD_FORMATION]
    actual = [t for t in tokens(patched) if t != 'ffpa_reconstruction.1']
    assert expected == actual and tokens(patched).count('ffpa_reconstruction.1') == 1, rel
    dispatch = [n.key for n in child(script(ROOT / rel)['on_country_formed'], 'events').value]
    for value in ['formation.3', 'formation.6', 'formation.17', 'ffpa_reconstruction.1']:
        assert dispatch.count(value) == 1, value
    vanilla = script(layers[0] / 'events/misc_unifications.txt')
    generic = vanilla['formation.17']
    rebuilt = script(ROOT / 'events/ffpa_reconstruction.txt')['ffpa_reconstruction.1']
    def fields(e):
        return [(n.key, n.op, fields(n) if isinstance(n.value, list) else n.value) for n in e.value]
    assert [v for v in fields(generic) if v[0] != 'trigger'] == [v for v in fields(rebuilt) if v[0] != 'trigger']
    def tags(e):
        return {n.key[2:] for n in walk(child(e, 'trigger').value) if n.key.startswith('c:')}
    assert tags(rebuilt) == REBUILT and REBUILT <= tags(generic)
    formables = set(script(firefall / 'common/country_formation/tff_major_formables.txt'))
    reunion = {'BRZ', 'SAF', 'USA'}
    assert len(formables) == 57 and REBUILT | reunion <= formables
    for tag in formables:
        assert sum([tag in REBUILT, tag in reunion, tag not in tags(generic)]) == 1, tag
    assert 'unification_claims_effect' in tokens(read(ROOT / 'events/ffpa_reconstruction.txt'))
    original_integration = Path('common/on_actions/tff_formation_on_actions.txt')
    assert base[original_integration] == firefall / original_integration and not (ROOT / original_integration).exists()
    return len(formables)


def check_history(layers, flavor):
    upstream = sources(layers, 'events')
    local = sources([ROOT], 'events')
    changed = {'oscar_wilde_events.1', 'psychology_events.5', 'caste_conflict.1', 'caste_conflict.5', 'positivism.1', 'paraguay.12'}
    retired = set()
    for rel, patch in local.items():
        if rel.parts[1] in ('decolonization', 'international_organizations') or rel.name in (
                'ffpa_survivor_compact.txt', 'ffpa_reconstruction.txt'):
            continue
        if rel.name.startswith('zzzz_ffpa_global_ig_compat_'):
            assert not tokens(read(patch)), rel
            continue
        before = read(upstream[rel])
        if not before.strip():
            assert rel.name in {'austria_germany_events.txt', 'french_pretenders.txt'}, rel
            before = read(layers[0] / rel)
        before = event_blocks(before)
        after = script(patch)
        assert before.keys() == after.keys() - {'namespace'}, rel
        actual = event_blocks(read(patch))
        for key, e in after.items():
            if key == 'namespace' or key in changed:
                continue
            if before[key] == actual[key]:
                continue
            assert {n.key for n in e.value} == {'type', 'hidden', 'trigger', 'immediate'}, key
            assert child(e, 'hidden').value == 'yes' and not child(e, 'immediate').value, key
            assert [(n.key, n.value) for n in child(e, 'trigger').value] == [('always', 'no')], key
            assert child(e, 'type').value == before[key][before[key].index('type') + 2], key
            retired.add(key)
    for key in ('dreyfus.1', 'italian_unification.1', 'german_unification.4', 'gg_afghanistan.4',
                'manifest_destiny.1', 'manifest_destiny.2', 'historical_events.1', 'ep2_meiji.1',
                'marx_events.1', 'historical_agitators.1', 'crime_events.10', 'krakatoa.1', 'tunguska.1',
                'peoples_springtime.1', 'opium_wars.1', 'paris_commune.1', 'ip5_historical_agitators.1'):
        assert key in retired, key
    assert not retired.intersection('greece.1 greece.4 greece.5 1848.1 1848.2 1848.3 1848.6 1848.10 1848.11 1848.12 central_america.1 coffee_with_milk.2 crime_events.1 crime_events.2 plague.1 strike.1'.split())
    for folder in ('common/country_formation', 'common/country_definitions', 'common/production_methods'):
        assert not (ROOT / folder).exists(), folder

    for rel in (JOURNALS, DECISIONS, EFFECTS):
        definitions = {key.removeprefix('REPLACE:'): e for key, e in script(ROOT / rel).items()}
        source_text = '\n'.join(read(p) for p in sources(layers, str(rel.parent)).values())
        for key, e in definitions.items():
            assert re.search(r'(?m)^\s*(?:REPLACE:)?' + re.escape(key) + r'\s*=', source_text), key
            if rel == JOURNALS:
                assert child(child(e, 'possible'), 'always').value == 'no'
                assert child(child(e, 'is_shown_when_inactive'), 'always').value == 'no'
                outcome = child(e, 'outcome')
                assert {n.key for n in child(outcome, 'flags').value} == {'hidden', 'invalid_outcome'}
                assert child(child(outcome, 'trigger'), 'always').value == 'yes'
                assert not {'immediate','on_monthly_pulse','scripted_button','trigger_event','add_claim'} & {n.key for n in walk(e.value)}, key
            elif rel == DECISIONS:
                assert all(child(child(e, k), 'always').value == 'no' for k in ('is_shown','possible'))
                assert not child(e, 'when_taken').value and child(child(e,'ai_chance'),'value').value == '0'
    journals = script(ROOT / JOURNALS)
    for name in ('je_forest_of_bayonets','je_springtime_of_the_peoples'):
        assert child(journals['REPLACE:'+name], 'group').value == 'je_group_global_international_situations'
    assert 'set_global_variable = peoples_springtime_happening' not in read(ROOT / EFFECTS)
    orphan = script(ROOT / 'common/on_actions/ffpa_history_cleanup.txt')
    branch = child(orphan['ffpa_history_clear_orphaned_springtime'], 'trigger')
    assert child(branch, 'has_global_variable').value == 'peoples_springtime_happening'
    for key in ('manifest_destiny','revive_olympic_games_decision'):
        assert 'REPLACE:'+key in script(ROOT / DECISIONS)
    special = Path('common/character_templates/zzzzzz_ffpa_history.txt')
    philippine = script(ROOT / special)['REPLACE:PHI_emilio_aguinaldo']
    usages = [n for n in philippine.value if n.key == 'commander_usage']
    assert len(usages) == 1 and child(usages[0], 'latest_usage_date').value == '2049.12.31'
    for language in ('english','simp_chinese'):
        loc = read(ROOT / f'localization/{language}/replace/ffpa_reconstruction_l_{language}.yml')
        for key in ('titanic.1.t','titanic.2.d','titanic.3.d'):
            assert f'{key}: "${key}2$"' in loc, (language, key)
        assert 'formation.6.f3:' in loc and 'custom_titanic:' in loc
    mixed = {key: e for p in local.values() for key, e in script(p).items() if key in changed}
    for event, e in mixed.items():
        assert not any(n.key == 'template' for n in walk(e.value)), event
    assert child(child(mixed['positivism.1'], 'immediate'), 'set_global_variable').value == 'positivism_invented'
    assert 'add_journal_entry' not in {n.key for n in walk(mixed['paraguay.12'].value)}
    assert len(mixed) == len(changed)
    if flavor:
        for p in (flavor / 'events').glob('zzzz_ffpa_global_ig_compat_*.txt'):
            keys = set(event_blocks(read(p)))
            shadow = ROOT / p.relative_to(flavor)
            if keys & retired:
                assert keys <= retired and shadow.exists() and not tokens(read(shadow)), p
            else:
                assert not shadow.exists(), p
        for name in ('ffpa_eastern_mediterranean_on_actions.txt', 'ffpa_north_american_on_actions.txt'):
            rel = Path('common/on_actions') / name
            assert 'on_country_formed' in script(flavor / rel) and not (ROOT / rel).exists()
        greek = Path('common/journal_entries/zzzz_ffpa_greek_nationalism_override.txt')
        assert not (ROOT / greek).exists() and 'REPLACE:je_greek_nationalism' not in script(ROOT / JOURNALS)
        assert 'greece.1' in tokens(read(flavor / greek))
        assert not (ROOT / 'events/ffpa_formation_overrides.txt').exists()
        assert 'formation.3' in script(flavor / 'events/ffpa_formation_overrides.txt')
        cleanup = script(ROOT / JOURNALS)['REPLACE:je_ottoman_empire_collapse']
        optional = script(flavor / 'common/scripted_effects/ffpa_turkish_flavor_effects.txt')['ffpa_clear_tur_ztr_collapse_runtime_v1']
        assert {n.value for n in optional.value if n.key == 'remove_variable'} <= {
            n.value for n in walk(cleanup.value) if n.key == 'remove_variable'}
    return len(retired)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('game','techres','firefall','compat'):
        parser.add_argument('--'+arg+'-root', type=Path, required=True)
    parser.add_argument('--core-root', type=Path)
    parser.add_argument('--flavor-root', type=Path)
    args = parser.parse_args()
    layers = [p for p in (args.game_root,args.techres_root,args.firefall_root,args.compat_root,args.core_root) if p]
    if args.flavor_root:
        layers.append(args.flavor_root)
    assert all(p.is_dir() for p in layers)
    formables = check_formation(layers, args.firefall_root)
    retired = check_history(layers, args.flavor_root)
    print(f'PASS: {formables} formations, {retired} retired events, mixed files, journal/decision gates and upstream callbacks')
