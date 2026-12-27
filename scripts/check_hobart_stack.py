"""Exercise Core Balance and FFCS eligibility against the actual Hobart state machine."""
import argparse
from copy import deepcopy
from math import isclose
from pathlib import Path

from check_continuity_protocol_model import CP, Protocol
from compact_script import child, definitions, parse

SPONSOR = "ffcs_settlement_sponsor_v1"
FACTOR = "ffcs_hobart_growth_factor"


class SettlementWorld(Protocol):
    def condition(self, n, c):
        # A project can reside on a state still held by its original owner.
        if n.key == "var:" + SPONSOR:
            assert n.op == "?="
            previous, self.prev = self.prev, c
            try:
                return self.exists(n.key, c) and self.test(n.value, self.number(n.key, c))
            finally:
                self.prev = previous
        if n.key == "has_game_rule":
            return n.value == self.speed_rule
        return super().condition(n, c)

    def number(self, value, c):
        if value == FACTOR:
            return super().number(self.factor, c)
        return super().number(value, c)


def check(core, settlement):
    reclaim, = parse((core / "common/ai_strategies/uw_homeland_strategies.txt").read_text())
    defence = definitions("ai_strategies")["ai_strategy_ffpa_cp_armed_defence"]
    values = {n.key: n.value for n in parse(
        (settlement / "common/script_values/ffcs_settlement_values.txt").read_text())}
    w = SettlementWorld()
    w.factor = values[FACTOR]
    monthly = values["ffcs_monthly_settlement_progress_value"]
    # A gain of zero exercises the actual minimum, speed rules and final multiplier.
    tail = monthly[next(i for i, n in enumerate(monthly) if n.key == "min"):]
    assert [n.value for n in monthly if n.key == "multiply" and n.value == FACTOR] == [FACTOR]
    sponsor = "WTS"
    for c in (sponsor, "outside0"):
        w.facts[c].update(is_ai=True, ffpa_has_unowned_claimed_state=True,
                          ffpa_has_unowned_settled_homeland=False)
    home = w.state("outside0", "VICTORIA", False)
    away = w.state("outside0", "OUTER", False)
    native = w.state(sponsor, "OUTER")
    for state in (home, away):
        w.vars[state][SPONSOR] = sponsor
    for phase in (1, 2):
        w.g[CP + "phase"] = phase
        for c in (sponsor, "outside0"):
            assert w.test(child(reclaim, "possible").value, c) == (c != sponsor)
            assert w.test(child(defence, "possible").value, c) == (c == sponsor)
        for integrity in (0, 34, 35, 64, 65, 85, 100):
            w.g[CP + "integrity"] = integrity
            w.run(CP + "sync_colony_state", native)
            modifier, = w.mods[native]
            rate = float(child(definitions("static_modifiers")[modifier], "state_colony_growth_speed_mult").value)
            assert isclose(w.number(FACTOR, away), 1 + rate)
            assert w.number(FACTOR, home) == 1
            for rule, speed in (("half", 0.5), ("standard", 1), ("double", 2), ("triple", 3)):
                w.speed_rule = "ffcs_settlement_speed_" + rule
                base = 0.25 * 2.5 * speed / 3
                assert isclose(w.number(tail, home), base)
                assert isclose(w.number(tail, away), base * (1 + rate))
    for route in (1, 2, 3):
        resolved = deepcopy(w)
        resolved.summit(route)
        assert resolved.test(child(reclaim, "possible").value, sponsor)
        assert resolved.number(FACTOR, away) == 1
    restored = deepcopy(w)
    restored.hook("game_started")
    assert restored.number(FACTOR, away) == 0.40
    restored.run(CP + "remove_membership", sponsor)
    assert restored.number(FACTOR, away) == 1
    assert restored.test(child(reclaim, "possible").value, sponsor)
    collapsed = deepcopy(w)
    collapsed.run(CP + "dissolve_collapse")
    assert collapsed.number(FACTOR, away) == 1
    assert collapsed.test(child(reclaim, "possible").value, sponsor)
    assert not collapsed.test(child(defence, "possible").value, sponsor)
    w.vars[away][SPONSOR] = "outside0"
    w.facts[away]["owner"] = sponsor
    assert w.number(FACTOR, away) == 1
    w.g.clear()
    w.vars[sponsor].clear()
    assert w.number(FACTOR, home) == 1 and w.test(child(reclaim, "possible").value, sponsor)
    print("PASS Hobart strategy gates and FFCS monthly progress across 2 phases, 7 integrity levels, "
          "4 rules, 3 resolutions, exit, collapse, reload, sponsor change and absent Accord")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--core-balance-root", type=Path, required=True)
    parser.add_argument("--settlement-root", type=Path, required=True)
    args = parser.parse_args()
    check(args.core_balance_root, args.settlement_root)
