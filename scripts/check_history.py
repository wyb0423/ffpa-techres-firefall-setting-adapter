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


def contents(entries):
    return [(n.key, n.op, contents(n.value) if isinstance(n.value, list) else n.value) for n in entries]


def check_formation(layers, firefall):
    base = sources(layers, 'common/on_actions')
    rel = Path('common/on_actions/00_code_on_actions.txt')
    original, patched = read(base[rel]), read(ROOT / rel)
    marker = '#Abolishing Monarchy\n\t\tif = {\n\t\t\tlimit = {\n\t\t\t\t'
    assert patched.count(marker + 'country_has_monarchy_law = yes') == 1
    patched = patched.replace(marker + 'country_has_monarchy_law = yes', marker + 'has_law = law_type:law_monarchy')
    # Remove only the historical branches of these shared callbacks.
    parsed = {e.key: e for e in parse(original)}
    edits = []
    for callback, scope, marker in [('on_become_independent', 'if', 'filipino_mestizo_now_primary_culture'),
                                    ('on_character_death', 'if', 'SER_mihailo_obrenovic'),
                                    ('on_law_activated', 'owner', 'japan_religion.10')]:
        match = [n for n in child(parsed[callback], 'effect').value if n.key == scope
                 and any(v.value == marker for v in walk(n.value))]
        assert len(match) == 1, callback
        if callback == 'on_law_activated':
            (law_branch,) = match[0].value
            assert [n.key for n in law_branch.value] == ['limit', 'trigger_event']
        edits.append((match[0].start, match[0].end, ''))
    # Keep the compatibility pack's call at the same level and position.
    release = child(parsed['on_country_released_as_company_subject'], 'effect')
    calls = contents(release.value)
    grant = ('firefall_grant_colonial_exploitation', '=', 'yes')
    assert calls.count(grant) == 1, 'Update Firefall 1.15 Compatibility to 1.1.x'
    index = calls.index(grant)
    assert calls[index - 1:index + 2] == [
        ('activate_law', '=', 'law_type:law_extraction_economy'), grant,
        ('activate_law', '=', 'law_type:law_no_schools')]
    for start, end, replacement in sorted(edits, reverse=True):
        original = original[:start] + replacement + original[end:]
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
    assert [v for v in contents(generic.value) if v[0] != 'trigger'] == [
        v for v in contents(rebuilt.value) if v[0] != 'trigger']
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


def check_political_movements(layers, mixed):
    folder = 'common/political_movements'
    patches = script(ROOT / folder / 'zzzzzz_ffpa_history.txt')
    assert set(patches) == {'REPLACE:movement_communist'}
    movement = patches['REPLACE:movement_communist']
    # These singleton triggers cannot be appended by INJECT. Keep the rest of CMF intact.
    upstream = []
    for path in sources(layers, folder).values():
        text = read(path)
        if re.search(r'(?m)^\s*(?:(?:REPLACE|INJECT):)?movement_communist\s*=', text):
            upstream.extend(n for n in parse(text) if n.key.split(':')[-1] == 'movement_communist')
    cmf, = [obj for obj in upstream if obj.key == movement.key]
    def unaffected(obj):
        return contents([n for n in obj.value if n.key not in ('creation_trigger', 'disband_trigger')])
    assert unaffected(movement) == unaffected(cmf)
    assert all(sum(n.key == key for n in movement.value) == 1
               for key in ('creation_trigger', 'disband_trigger'))
    history_gate = 'global_var:reform_or_revolution_conclusion'
    for definition in upstream:
        creation = child(definition, 'creation_trigger')
        domestic = [n for n in creation.value if n.key != history_gate]
        assert len(creation.value) == len(domestic) + 1
        assert contents(child(movement, 'creation_trigger').value) == contents(domestic)
        alternatives = child(child(definition, 'disband_trigger'), 'OR').value
        assert len(alternatives) == 2 and all(n.key == 'NOT' and len(n.value) == 1 for n in alternatives)
        assert {n.value[0].key for n in alternatives} == {'has_technology_researched', history_gate}
        assert contents(child(movement, 'disband_trigger').value) == contents(
            [n for n in alternatives if n.value[0].key == 'has_technology_researched'])

    journals = sources(layers, 'common/journal_entries')
    nihilists = script(journals[Path('common/journal_entries/01_nihilism.txt')])['je_nihilist_movement']
    pool = child(child(nihilists, 'on_monthly_pulse'), 'random_events')
    assert {n.value for n in pool.value} >= {'nihilism.4', 'nihilism.7', 'nihilism.8', 'nihilism.10'}
    events = script(ROOT / 'events/nihilism.txt')
    opening = child(child(events['nihilism.1'], 'immediate'), 'create_character')
    assert child(opening, 'is_agitator').value == 'yes' and child(opening, 'ideology').value == 'ideology_nihilist'
    book = mixed['nihilism.4']
    original_book = script(sources(layers, 'events')[Path('events/nihilism.txt')])[book.key]
    assert contents(child(book, 'trigger').value) == contents(child(original_book, 'trigger').value)
    assert [child(n, 'name').value for n in book.value if n.key == 'option'] == ['nihilism.4.a', 'nihilism.4.b']
    assert child(child(child(book, 'immediate'), 'set_variable'), 'name').value == 'nihilism_level_one'
    for i in range(5, 12):
        stage = 'nihilism_level_one' if i <= 8 else 'nihilism_level_two'
        assert child(child(events[f'nihilism.{i}'], 'trigger'), 'has_variable').value == stage
    for i in (7, 8):
        assert any(n.key == 'set_variable' and child(n, 'name').value == 'nihilism_level_two'
                   for n in walk(child(events[f'nihilism.{i}'], 'immediate').value))

    rel = Path('events/russia_events/ip5_communism_events.txt')
    councils = mixed['factory_councils.2']
    original = script(sources(layers, 'events')[rel])[councils.key]
    assert contents([n for n in original.value if n.key == 'option']) == contents(
        [n for n in councils.value if n.key == 'option'])
    assert 'ffpa_workers_revolution_dispatch' in {n.value for n in walk(child(councils, 'desc').value) if n.key == 'desc'}
    assert not {'character_marx_is_alive', 'c:PRC', 'c:FRA'} & {n.key for n in walk(child(councils, 'immediate').value)}


def check_history(layers, flavor):
    upstream = sources(layers, 'events')
    local = sources([ROOT], 'events')
    hooks = {
        '1848.txt': ('remove_paternalistic', 'remove_ideology = ideology_paternalistic', 1),
        'dei_breakup.txt': ('add_laissez_faire', 'add_ideology = ideology_laissez_faire', 1),
        'red_scare_events.txt': ('has_paternalistic', 'has_ideology = ideology:ideology_paternalistic', 2),
    }
    changed = {'oscar_wilde_events.1', 'psychology_events.5', 'caste_conflict.1', 'caste_conflict.5',
               'positivism.1', 'paraguay.12', 'nihilism.1', 'nihilism.4', 'nihilism.10', 'factory_councils.2'}
    # Current ideology patches use the original mixed-event paths. An extra file
    # can register the same event twice even when both main definitions agree.
    for root in (ROOT, flavor):
        if root:
            leftovers = sorted((root / 'events').glob('zzzz_ffpa_global_ig_compat_*.txt'))
            assert not leftovers, f'Obsolete event overlays: {leftovers}'
    retired = set()
    # Only allocated Compact and Hobart Accord events may lack historical originals.
    # Check their paths and allocated IDs so a history overlay cannot hide here.
    compact_domains = {
        Path('events/ffpa_sc_v2_charters_notify.txt'): range(120, 140),
        Path('events/ffpa_sc_v2_bid.txt'): range(140, 160),
        Path('events/ffpa_sc_v2_chair.txt'): range(160, 180),
        Path('events/ffpa_sc_v2_crises.txt'): range(180, 200),
    }
    assert compact_domains.keys() <= local.keys()
    protocol = Path('events/ffpa_cp_events.txt')
    assert protocol in local and protocol not in upstream
    for rel, patch in local.items():
        if rel == protocol:
            entries = script(patch)
            assert entries.pop('namespace').value == 'ffpa_cp'
            assert entries.keys() == {f'ffpa_cp.{i}' for i in (*range(100, 115), 200)}
            continue
        if rel in compact_domains:
            assert rel not in upstream, rel
            entries = script(patch)
            assert entries.pop('namespace').value == 'ffpa_sc' and entries, rel
            assert entries.keys() <= {f'ffpa_sc.{i}' for i in compact_domains[rel]}, rel
            continue
        if rel.parts[1] in ('decolonization', 'international_organizations') or rel.name in (
                'ffpa_survivor_compact.txt', 'ffpa_reconstruction.txt'):
            continue
        before = read(upstream[rel])
        if not before.strip():
            assert rel.name in {'austria_germany_events.txt', 'french_pretenders.txt'}, rel
            before = read(layers[0] / rel)
        actual_text = read(patch)
        if rel.name == 'nihilism.txt':
            # Core shadows the vanilla file when Setting is absent. Check both
            # copies independently against the game, even with Core loaded.
            hook = 'firefall_event_nihilist_front = yes'
            native = 'add_ideology = ideology_anti_clerical'
            defaults = Path('common/scripted_effects/firefall_compat_event_ideologies.txt')
            base = sources(layers, 'common/scripted_effects')[defaults]
            assert event_blocks(read(base))['firefall_event_nihilist_front'] == tokens('{ ' + native + ' }')
            assert actual_text.count(hook) == 2
            actual_text = actual_text.replace(hook, native)
            if hook in before:
                assert before.count(hook) == 2
                before = before.replace(hook, native)
                assert event_blocks(before) == event_blocks(read(layers[0] / rel))
        before = event_blocks(before)
        after = script(patch)
        assert before.keys() == after.keys() - {'namespace'}, rel
        if rel.name == '1848.txt':
            hook = 'firefall_event_after_abolition'
            base = sources(layers, 'common/scripted_effects')[Path('common/scripted_effects/firefall_compat_event_ideologies.txt')]
            assert event_blocks(read(base))[hook] == tokens('{ }')
            call = 'hidden_effect = { ' + hook + ' = yes }'
            assert actual_text.count(call) == actual_text.count('country_has_monarchy_law = yes') == 1
            assert actual_text.index('country_has_monarchy_law = yes') < actual_text.index('name = 1848.1.a')
            assert actual_text.index('set_variable = monarchy_stamped_out_var') < actual_text.index(call) < actual_text.index('name = 1848.2.b')
            actual_text = actual_text.replace(call, '').replace('country_has_monarchy_law = yes', 'has_law = law_type:law_monarchy')
        if rel.name in hooks:
            key, command, count = hooks[rel.name]
            folder = 'common/scripted_triggers' if key.startswith('has_') else 'common/scripted_effects'
            base = sources(layers, folder)[Path(folder) / 'firefall_compat_event_ideologies.txt']
            hook = 'firefall_event_' + key
            assert event_blocks(read(base))[hook] == tokens('{ ' + command + ' }')
            assert actual_text.count(hook + ' = yes') == count
            if flavor:
                # Core owns the event dispatch. Flavor adapts its destination.
                port = flavor / folder / 'zzzzzz_ffpa15_national.txt'
                target = 'ffpa15_event_' + key
                assert 'REPLACE:' + hook not in event_blocks(read(flavor / folder / 'zzzz_ffpa_global_ig_compat.txt'))
                bridge = sources(layers, folder)[Path(folder) / 'zzzzz_ffpa15_groups.txt']
                assert event_blocks(read(bridge))['REPLACE:' + hook] == tokens('{ ' + target + ' = yes }')
                dispatch = event_blocks(read(port))['REPLACE:' + target]
                if key.startswith('has_'):
                    assert 'ideology:ideology_paternalistic' in dispatch and 'ideology:ideology_ffpa15_royal' in dispatch
                    assert 'ideology:ideology_republican_paternalistic' not in dispatch
                else:
                    assert dispatch == tokens('{ ffpa_global_ig_' + key + ' = yes }')
                assert not (flavor / rel).exists(), rel
            actual_text = actual_text.replace(hook + ' = yes', command)
        actual = event_blocks(actual_text)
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
    for prefix, ids in (("sa_migration", (1, 2, 3, 5)), ("sweden_migration", (1,)),
                        ("major_railways", range(1, 4)), ("india_railway", range(1, 6)), ("amazonas", (2, 3))):
        required = {f"{prefix}.{i}" for i in ids}
        assert required <= retired, required - retired
    assert not retired.intersection({"amazonas.1", "amazonas.4", "amazonas.5", "amazonas.6",
                                     "amazonas.7", "amazonas.8", "indian_famines.1", "cholera.1"})
    amazon = Path("common/journal_entries/02_amazonas.txt")
    before = read(sources(layers, str(amazon.parent))[amazon])
    expected = re.sub(r"(?m)^\s*scripted_button = (?:amazon_border_treaty_button_[12]|acre_dispute_button)\n", "", before)
    assert tokens(read(ROOT / amazon.parent / "zzzzzz_ffpa_amazonas.txt")) == tokens("REPLACE:" + expected)
    assert not retired.intersection('greece.1 greece.4 greece.5 1848.1 1848.2 1848.3 1848.6 1848.10 1848.11 1848.12 central_america.1 coffee_with_milk.2 crime_events.1 crime_events.2 plague.1 strike.1'.split())
    assert {f'japan_events.{i}' for i in range(1, 6)} <= retired
    assert {f'japan_religion.{i}' for i in range(1, 14)} <= retired
    assert 'spain_politics.101' in retired
    yearly = sources(layers + [ROOT], 'common/on_actions')[Path('common/on_actions/00_on_actions_yearly.txt')]
    pool = child(script(yearly)['japan_yearly_events'], 'random_events')
    regional = {f'japan_events.{i}' for i in range(32, 36)}
    assert {n.value for n in pool.value} >= regional and retired.isdisjoint(regional)
    assert not (ROOT / 'common/country_formation').exists()
    # CTY exists only for the Hobart Accord's change_tag. No upstream tag edits.
    countries = ROOT / 'common/country_definitions'
    country_file = countries / 'ffpa_cp_countries.txt'
    assert {p for p in countries.rglob('*') if p.is_file()} == {country_file}
    assert set(script(country_file)) == {'CTY'}
    for path in sources(layers, 'common/country_definitions').values():
        assert not re.search(r'(?m)^\s*(?:\w+:)?CTY\s*=', read(path)), path
    pm = ROOT / 'common/production_methods'
    assert {p.relative_to(pm).as_posix() for p in pm.rglob('*') if p.is_file()} == {'ffpa_sc_v2_headquarters.txt'}
    approved = {
        'bank': ('sovereign_credit', 'capital_hub', 'clearing_reserve'),
        'academy': ('frontier', 'applied', 'open_net'),
        'health': ('recovery', 'resettlement', 'public_assim'),
        'maritime': ('freeport', 'escort', 'arbitration'),
    }
    assert set(script(pm / 'ffpa_sc_v2_headquarters.txt')) == {
        f'pm_ffpa_{kind}_{mode}' for kind, modes in approved.items() for mode in modes}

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
    for name in ("je_india_railway", "je_trans_continental_railway", "je_canada_pacific_railway",
                 "je_trans_siberian_railway", "je_american_west_migration", "je_central_america_migration",
                 "je_south_america_migration"):
        entry = journals["REPLACE:" + name]
        assert child(child(entry, "activation_description"), "always").value == "no"
        if name.endswith("_migration") or name == "je_india_railway":
            cleanup = child(child(entry, "outcome"), "effect")
            assert contents(cleanup.value) == [(name + "_cleanup", "=", "yes")]
    assert not {"REPLACE:je_indian_famines", "REPLACE:je_brazil_navy", "REPLACE:je_zaibatsu",
                "REPLACE:je_cristo_redentor", "REPLACE:je_spa_economic_regeneration_master"} & set(journals)
    for name in ('je_forest_of_bayonets','je_springtime_of_the_peoples'):
        assert child(journals['REPLACE:'+name], 'group').value == 'je_group_global_international_situations'
    assert 'set_global_variable = peoples_springtime_happening' not in read(ROOT / EFFECTS)
    orphan = script(ROOT / 'common/on_actions/ffpa_history_cleanup.txt')
    branch = child(orphan['ffpa_history_clear_orphaned_springtime'], 'trigger')
    assert child(branch, 'has_global_variable').value == 'peoples_springtime_happening'
    for key in ('manifest_destiny','revive_olympic_games_decision', 'elevate_buddhism_decision',
                'shinto_decision', 'shinbutsu_bunri_decision'):
        assert 'REPLACE:'+key in script(ROOT / DECISIONS)
    special = Path('common/character_templates/zzzzzz_ffpa_history.txt')
    philippine = script(ROOT / special)['REPLACE:PHI_emilio_aguinaldo']
    usages = [n for n in philippine.value if n.key == 'commander_usage']
    assert len(usages) == 1 and child(usages[0], 'latest_usage_date').value == '2049.12.31'
    localized = []
    for language in ('english','simp_chinese'):
        loc = read(ROOT / f'localization/{language}/replace/ffpa_reconstruction_l_{language}.yml')
        from compact_v2_loc_manifest import locale
        rows = locale(language, ROOT / f'localization/{language}/replace/ffpa_reconstruction_l_{language}.yml')
        localized.append(rows)
        assert rows["cholera.1.d1"] == "$cholera.1.d2$"
        for key in ("cholera.1.d2", "cholera.1.f", "cholera.1.c", "caudillo.1.d", "amazonas.1.d",
                    "belle_epoque_events.16.d2", "belle_epoque_events.16.a", "belle_epoque_events.16.b"):
            assert not re.search(r"John Snow|约翰|伦敦|London|十九世纪|二十世纪|19th|20th", rows[key]), key
        for key in ('titanic.1.t','titanic.2.d','titanic.3.d'):
            assert f'{key}: "${key}2$"' in loc, (language, key)
        brief = rows["titanic.3.d2"]
        assert "GetCustom('dynamic_titanic')" in brief and "sState('titanic_state').GetName" in brief
        assert "#O " in brief and brief != rows["titanic.3.f"]
        assert 'formation.6.f3:' in loc and 'custom_titanic:' in loc
        for key in ('nihilism.4.t', 'nihilism.4.d', 'nihilism.4.f', 'nihilism.5.t', 'nihilism.5.f',
                    'factory_councils.2.f', 'ffpa_workers_revolution_dispatch'):
            assert f' {key}: "' in loc, (language, key)
    en, zh = localized
    assert en.keys() == zh.keys()
    for key in en:
        if key.startswith(("cholera.", "amazonas.", "belle_epoque", "caudillo.", "sagrada_familia.",
                           "gran_teatro.", "pena_palace.", "atocha_railway.", "cristo_redentor.")):
            dynamic = r"\[[^\]]+\]|\$[^$]+\$|#(?:yellow|O|!)"
            assert sorted(re.findall(dynamic, en[key])) == sorted(re.findall(dynamic, zh[key])), key
            for text in (en[key], zh[key]):
                assert not re.search("#(?:O |yellow |!)", re.sub(r"#(?:O|yellow) [^#]+#!", "", text)), key
    mixed = {key: e for p in local.values() for key, e in script(p).items() if key in changed}
    for event, e in mixed.items():
        assert not any(n.key == 'template' for n in walk(e.value)), event
    assert child(child(mixed['positivism.1'], 'immediate'), 'set_global_variable').value == 'positivism_invented'
    assert 'add_journal_entry' not in {n.key for n in walk(mixed['paraguay.12'].value)}
    assert len(mixed) == len(changed)
    check_political_movements(layers, mixed)
    heirs = script(sources(layers, 'common/scripted_effects')[Path('common/scripted_effects/00_victoria_heir_generation.txt')])
    overrides = script(ROOT / EFFECTS)
    for country in ('britain', 'france', 'japan', 'portugal', 'spain'):
        key = country + '_generate_scripted_heirs'
        assert not overrides['REPLACE:' + key].value
        births = [n for n in walk(heirs[key].value) if n.key == 'create_character' or
                  (isinstance(n.value, list) and any(c.key == 'TEMPLATE' for c in n.value))]
        assert births and all(any(c.key.lower() == 'template' for c in n.value) for n in births), key
    if flavor:
        # Setting owns every shared historical event path. Compare against the
        # native upstream file above, independent of Flavor's script bridges.
        assert not sources([flavor], 'events').keys() & local.keys()
        for name in hooks:
            rel = Path('events') / name
            assert sources(layers + [ROOT], 'events')[rel] == ROOT / rel
        final_journals = sources(layers + [ROOT], 'common/journal_entries')
        for name in ('ffpa_byzantine_restoration_campaigns', 'ffpa_turkish_reconstruction_programs',
                     'ffpa_usa_politics_v2', 'ffpa_usa_economy_tech_v2',
                     'ffpa_usa_union_mandate_v2', 'ffpa_usa_regional_works'):
            rel = Path('common/journal_entries') / (name + '.txt')
            assert final_journals[rel] == flavor / rel
            for key in script(flavor / rel):
                assert 'REPLACE:' + key not in journals, key
        for name in ('ffpa_eastern_mediterranean_on_actions.txt', 'ffpa_north_american_on_actions.txt'):
            rel = Path('common/on_actions') / name
            assert 'on_country_formed' in script(flavor / rel) and not (ROOT / rel).exists()
        greek = Path('common/journal_entries/00_greek_nationalism.txt')
        assert final_journals[greek] == ROOT / greek
        assert not (flavor / greek).exists()
        journal = script(ROOT / greek)['je_greek_nationalism']
        for gate in ('possible', 'is_shown_when_inactive', 'activation_description'):
            assert contents(child(journal, gate).value) == [('always', '=', 'no')]
        assert contents(child(child(journal, 'outcome'), 'trigger').value) == [('always', '=', 'yes')]
        assert 'greece.' not in read(ROOT / greek)
        assert not (ROOT / 'events/ffpa_formation_overrides.txt').exists()
        rel = Path('events/misc_unifications.txt')
        assert sources(layers + [ROOT], 'events')[rel] == flavor / rel
        assert 'formation.3' in script(flavor / rel)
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
    parser.add_argument('--cmf-root', type=Path, help='Defaults to the CMF Workshop folder alongside Tech & Res.')
    parser.add_argument('--flavor-root', type=Path)
    args = parser.parse_args()
    cmf = args.cmf_root or args.techres_root.parent / '3385002128'
    if not cmf.is_dir():
        parser.error('CMF not found; pass --cmf-root pointing to the installed mod.')
    if args.flavor_root and not args.core_root:
        args.core_root = args.flavor_root.parent / '2050-firefall-core-balance'
    layers = [p for p in (args.game_root,cmf,args.techres_root,args.firefall_root,args.compat_root,args.core_root) if p]
    if args.flavor_root:
        layers.append(args.flavor_root)
    assert all(p.is_dir() for p in layers)
    formables = check_formation(layers, args.firefall_root)
    retired = check_history(layers, args.flavor_root)
    print(f'PASS: {formables} formations, {retired} retired events, mixed files, journal/decision gates and upstream callbacks')
