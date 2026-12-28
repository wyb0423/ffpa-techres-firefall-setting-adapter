"""Replay the live weights on opening laws and deterministic political scenarios.

Diplomacy, income, strategies and government are fixtures. No game process or save.
Run with --worlds 50 for a longer distribution sample.
"""
import argparse
from collections import Counter
from copy import deepcopy
import csv
from pathlib import Path
from random import Random
import re
from statistics import mean

from check_compact_v2_voting import AXES, F, delegation, run, test
from compact_script import parse


def rosters(firefall, core):
    common = firefall / "common"
    profiles = {x.key: {n.value for n in x.value if n.key == "activate_law"}
                for x in parse((common / "scripted_effects/tff_country_laws.txt").read_text(encoding="utf-8-sig"))}
    base = [profiles[m[1]] for path in sorted((common / "history/countries").glob("*.txt"))
            for m in re.finditer(r"(?m)^\s*(tff_laws_\d+)\s*=\s*yes", path.read_text(encoding="utf-8-sig"))]
    yield "base", base
    if core:
        with (core / "docs/opening_roster.tsv").open(encoding="utf-8-sig") as src:
            yield "core", [{"law_type:law_" + law for law in list(row.values())[3:]}
                           for row in csv.DictReader(src, delimiter="\t") if not row["profile"].startswith("E")]


def check_roster(laws):
    w = delegation()
    for profile in laws:
        w.facts["c0"]["laws"] = profile
        for axis in AXES:
            both = 0
            for side in ("left", "right"):
                key = f"{axis}_{side}_"
                aligned = test(w, key + "aligned", "c0")
                assert not (aligned and test(w, key + "opposed", "c0"))
                both += aligned
            assert both < 2 or axis == "security"


def setup(rng, laws, scene, period=0):
    w = delegation(16)
    gov = ("intelligentsia", "industrialists", "trade_unions", "rural_folk",
           "armed_forces", "landowners", "petty_bourgeoisie", "devout")
    for i, c in enumerate(w.countries):
        f = w.facts[c]
        f.update(laws=rng.choice(laws), government=set(rng.sample(gov, 3)),
                 scaled_debt=rng.uniform(.03, .52), total_export_value=rng.randrange(5000, 380000),
                 average_sol=rng.uniform(9, 24), infamy=rng.uniform(0, 48))
        f["relations"] = {p: rng.randint(-65, 80) for p in w.countries}
        if i % 4 in (1, 2):
            f["power_bloc.power_bloc_leader"] = w.countries[i-1 if i % 4 == 1 else i-2]
        strategy = rng.choice(["maintain_power_balance", "rules_based_security", "territorial_expansion",
                               "security_state_revisionism", "armed_isolationism", "none", "none", "none"])
        domestic = rng.choice(["reactionary_agenda", "progressive_agenda", "egalitarian_agenda",
                               "nationalist_agenda", "conservative_agenda", "none"])
        f["strategies"] = {"ai_strategy_" + x for x in (strategy, domestic) if x != "none"}
        w.vars[c][F + "diplo_weight"] = (800 if scene == "heavy" and i == 0 else int(160 / (1 + i*.52)))
        if scene in ("liberal", "revision", "turn", "cold"):
            liberal = scene == "liberal" or (scene == "turn" and period < 4) or (scene == "cold" and i < 5)
            f["strategies"] = ({"ai_strategy_progressive_agenda", "ai_strategy_rules_based_security"} if liberal
                               else {"ai_strategy_nationalist_agenda", "ai_strategy_security_state_revisionism"})
            f["government"] = ({"trade_unions", "intelligentsia", "industrialists"} if liberal
                               else {"landowners", "armed_forces", "petty_bourgeoisie"})
        if scene == "industry":
            f["government"].add("industrialists")
            f["strategies"].add("ai_strategy_industrial_expansion")
            f["total_export_value"] *= 3
    return w


def focus(w, rng, draw):
    # Supply independent choices for the next session draw on the settlement tick.
    def shuffle():
        return [draw.randrange(size) for size in (8, 7, 6, 5, 4, 3, 2, 4)]
    if w.g[F + "regular_round"] == 0:
        w.facts[None]["draws"] = shuffle()
        run(w, "draw_order")
    w.facts[None]["draws"] = shuffle()
    assert sorted(w.g[F + f"order_{i}"] for i in range(1, 9)) == list(range(1, 9))
    run(w, "measure_sol")
    run(w, "prepare_policy")
    for c in w.countries:
        w.facts[c]["draw"] = rng.randrange(8)
        run(w, "ai_endorse", c)
        n = int(w.vars[c][F + "endorsement"])
        if n:
            assert test(w, "motion_" + str(n))
    run(w, "recount_agenda")


def tally(w, track):
    def weight(name):
        return w.g[f"ffpa_sc_{track}_{name}_weight"]
    total = weight("total")
    assert total == sum(w.vars[c][F + "diplo_weight"] for c in w.countries)
    assert weight("support") + weight("against") + weight("neutral") == total
    return (abs(weight("support") - weight("against")) / total, weight("neutral") / total,
            test(w, "passed", TRACK=track))


def regular(laws, scene, seed, count, sessions=None):
    results, states, picked, adopted, withdrawn = [], set(), Counter(), Counter(), Counter()
    tradable = contested = swing = 0
    for game in range(count):
        rng = Random(seed + 31*game)
        draw = Random(seed*17 + game)
        if sessions:
            frames = sessions(laws, scene, seed + game)
        else:
            w = setup(rng, laws, scene)
        for term in range(8):
            if sessions:
                w = next(frames)
            elif term and scene != "early":
                changed = setup(rng, laws, scene, term)
                for c in w.countries:
                    if scene == "turn" or rng.random() < .25:
                        w.facts[c] = changed.facts[c]
            focus(w, rng, draw)
            w.g.update(ffpa_sc_regular_month=35, ffpa_sc_regular_months_left=1)
            run(w, "regular_tick")
            n = int(w.g[F + "regular_motion"])
            if n:
                assert w.g[F + "regular_target"] in (-1, 0, 1)
                opening = w.g[F + "regular_origin"] == 0
                if opening:
                    picked[n] += 1
                result = tally(w, "regular")
                results.append(result)
                yes, no, free, total = (w.g[F + f"regular_{field}_weight"]
                                        for field in ("support", "against", "free", "total"))
                contested += min(yes, no) > 0
                swing += (no + free >= yes if result[2] else yes + free > no and yes + free >= .35*total)
                if result[0] <= .25:
                    for buyer in w.countries:
                        if not w.facts[buyer]["ffpa_sc_v2_major"] and F + "council_member" not in w.vars[buyer]:
                            continue
                        w.scopes["other_country"] = buyer
                        if any(test(w, "can_pledge", c, TRACK="regular", BUYER="scope:other_country", CHOICE=d)
                               for d in ("support", "against") for c in w.countries
                               if c != buyer and not w.vars[c][F + "regular_effective_vote"]):
                            tradable += 1
                            break
            # Skip months with no changes to the fixtures, replay the final recheck and actual ruling.
            w.g.update(ffpa_sc_regular_month=41, ffpa_sc_regular_months_left=1)
            run(w, "regular_tick")
            if n:
                assert (w.g[F + "last_regular_result"] == 1) == result[2]
                if result[2]:
                    (adopted if opening else withdrawn)[n] += 1
        states.add(tuple(w.g[F + "charter_" + a] for a in AXES))
    assert results
    def counts(x):
        return "/".join(str(x[n]) for n in range(1, 9))
    print(scene, f"n={len(results)}/{count*8}", summary(results), f"pairs={tradable} states={len(states)} contested={contested} swing={swing}",
          f"new={counts(picked)} pass={counts(adopted)} repeal={counts(withdrawn)}", flush=True)


def summary(results):
    return " ".join(f"{label}={100*mean(values):.2f}%" for label, values in [
        ("close", [a <= .25 for a, _, _ in results]), ("landslide", [a >= .60 for a, _, _ in results]),
        ("neutral", [b for _, b, _ in results]), ("pass", [c for _, _, c in results])])


def paired_sponsors(w):
    # Keep both councillors' votes. Only the nominated seat is off cooldown.
    results = []
    for seat in ("c0", "c4"):
        trial = deepcopy(w)
        for c in trial.countries[:5]:
            trial.vars[c][F + "emergency_cooldown"] = 0 if c == seat else 1
        run(trial, "seek_emergency")
        if not trial.g.get(F + "emergency_kind"):
            return None
        assert trial.g[F + "emergency_proposer"] == seat
        assert trial.g[F + "emergency_target"] == "c15"
        results.append(tally(trial, "emergency")[2])
    return tuple(results)


def emergencies(laws, seed, count):
    # Each case is a new monthly opportunity, with 0 to 5 available AI councillors.
    stats, outcomes, by_seat = Counter(), {1: [], 2: []}, Counter()
    sanctions, passed = Counter(), Counter()
    matched = Counter()
    for i in range(count):
        rng = Random(seed + i)
        w = setup(rng, laws, "multi")
        for c in w.countries:
            w.facts[c]["infamy"] *= .7
        eligible = rng.sample(w.countries[:5], i % 6)
        for c in w.countries[:5]:
            if c not in eligible:
                w.vars[c][F + "emergency_cooldown"] = rng.randint(1, 48)
        case = (i // 6) % 6
        f, v = w.facts["c15"], w.vars["c15"]
        if case == 0:
            f["infamy"] = rng.uniform(60, 95)
        elif case == 1:
            w.g[F + "charter_security"] = -1
            f["infamy"] = rng.uniform(45, 59.99)
        elif case == 2:
            f.update(infamy=rng.uniform(35, 59.99), is_at_war=True, any_diplomatic_play=["war"])
            w.facts["war"].update(initiator="c15", prev="c15", target="c7", is_war=True)
        elif case == 3:
            v[F + "hq_breach"] = 1
        elif case == 4:
            v.update(ffpa_sc_sanction_months=12, ffpa_sc_sanction_clean_months=rng.randint(1, 2))
        else:
            v.update(ffpa_sc_sanction_months=80, ffpa_sc_severe_sanction=1)
        if case < 4:
            pair = paired_sponsors(w)
            if pair is not None:
                matched[pair] += 1
        run(w, "seek_emergency")
        kind = w.g.get(F + "emergency_kind")
        if kind:
            assert kind == 1 + (case >= 4) and w.g[F + "emergency_target"] == "c15"
            sponsor = w.g[F + "emergency_proposer"]
            assert sponsor in eligible
            by_seat[sponsor] += 1
            stats[f"opened_{case}"] += 1
            result = tally(w, "emergency")
            outcomes[kind].append(result)
            if kind == 1:
                sanctions[sponsor] += 1
                passed[sponsor] += int(result[2])
        else:
            stats["unwilling" if eligible else "all_cooling"] += 1
    assert sum(stats.values()) == count and len(by_seat) == 5
    assert sum(sanctions.values()) == len(outcomes[1])
    print("opportunities", dict(sorted(stats.items())), "by_seat", dict(sorted(by_seat.items())))
    print("sanction passing at opening by sponsor",
          " ".join(f"{c}={passed[c]}/{sanctions[c]}" for c in sorted(by_seat)))
    print("both willing (c0 passes, c4 passes)", dict(sorted(matched.items())))
    for k, rows in outcomes.items():
        print("sanction" if k == 1 else "lift", len(rows), summary(rows), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--firefall-root", type=Path, required=True)
    parser.add_argument("--core-root", type=Path)
    parser.add_argument("--worlds", type=int, default=3)
    parser.add_argument("--seed", type=int, default=20291228)
    args = parser.parse_args()
    for label, laws in rosters(args.firefall_root, args.core_root):
        check_roster(laws)
        print(label, len(laws), "opening profiles", flush=True)
        emergencies(laws, args.seed, max(180, args.worlds * 36))
        for scene in ("multi", "early", "industry", "liberal", "revision", "cold", "turn", "heavy"):
            regular(laws, scene, args.seed, args.worlds if scene == "multi" else min(5, args.worlds))


if __name__ == "__main__":
    main()
