"""Preserve upstream bloc actions and amend each single-read trigger exactly once."""
import argparse
from pathlib import Path

from compact_script import ROOT, parse


def overlay(folder, upstream, action, gate):
    template = ROOT / 'scripts/bloc_entry' / (folder + '.txt')
    patch, = [n for n in parse(template.read_text(encoding='utf-8-sig')) if n.key == 'INJECT:' + action]
    guard, = patch.value
    assert guard.key == gate
    source = upstream.read_text(encoding='utf-8-sig')
    original, = parse(source)
    assert original.key == ('REPLACE:' if folder == 'diplomatic_actions' else '') + action
    block, = [n for n in original.value if n.key == gate]
    # Fail closed if a dependency adds a restriction not covered by our template.
    def added(n):
        if folder == 'war_goal_types':
            return (n.key == 'scope:target_country' and isinstance(n.value, list)
                    and len(n.value) == 1 and n.value[0].key == 'ffpa_cp_external_entry_allowed')
        return n.key == 'ffpa_cp_external_entry_allowed'

    def tree(items):
        return [(n.key, n.op, tree(n.value) if isinstance(n.value, list) else n.value)
                for n in items if not added(n)]
    assert tree([block]) == tree([guard]), (upstream, 'review changed upstream trigger')
    raw = template.read_text(encoding='utf-8-sig')
    new_gate = raw[guard.start:guard.end].replace('\n    ', '\n\t')
    result = source[:block.start] + new_gate + source[block.end:]
    assert tree(parse(result)) == tree([original])
    assert result.count('ffpa_cp_external_entry_allowed = yes') == 1
    return '\n'.join(line.rstrip() for line in result.splitlines()).rstrip() + '\n'


def generate(game, techres, check):
    for base, folder, file, action, gate in [
        (techres, 'diplomatic_actions', 'ztr_join_power_bloc', 'join_power_bloc', 'potential'),
        (techres, 'diplomatic_actions', 'ztr_invite_to_power_bloc', 'invite_to_power_bloc', 'potential'),
        (game, 'war_goal_types', '11_join_power_bloc', 'join_power_bloc', 'valid'),
    ]:
        rel = Path('common') / folder / (file + '.txt')
        result = overlay(folder, base / rel, action, gate)
        dest = ROOT / rel
        if check:
            assert dest.read_text(encoding='utf-8-sig') == result, dest
        else:
            dest.write_bytes(result.encode('utf-8-sig'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game-root', type=Path, required=True)
    parser.add_argument('--techres-root', type=Path, required=True)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    generate(args.game_root, args.techres_root, args.check)
