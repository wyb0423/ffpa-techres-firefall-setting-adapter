"""Focused runner for the actual Compact script. Fixtures supply engine facts and named callbacks."""
from collections import defaultdict
from functools import lru_cache
from math import floor
import operator

from compact_script import bind, child, definitions

COMPARE = {"=": operator.eq, "?=": operator.eq, "!=": operator.ne, ">=": operator.ge,
           "<=": operator.le, ">": operator.gt, "<": operator.lt}

# Engine fixtures for the two single-law charter conflicts. Other groups
# (notably trade policy) must never count as replacements for these laws.
LAW_GROUPS = {
    "law_type:law_" + law: group
    for group, names in {
        "economic_system": ("traditionalism interventionism agrarianism industry_banned extraction_economy "
                            "laissez_faire cooperative_ownership command_economy ffpa_emergency_rationing"),
        "health_system": ("no_health_system charitable_health_system private_health_insurance "
                          "public_health_insurance ffpa_primary_care_clinics"),
    }.items()
    for law in names.split()
}


@lru_cache(None)
def body(folder, name, args=()):
    value = definitions(folder)[name].value
    return bind(value, dict(args)) if args else value


def arguments(value):
    return tuple((p.key, p.value) for p in value) if isinstance(value, list) else ()


class World:
    def __init__(self):
        self.g = {}
        self.vars = defaultdict(dict)
        self.facts = defaultdict(dict)
        self.mods = defaultdict(dict)
        self.lists = defaultdict(set)
        self.global_lists = defaultdict(list)
        self.involved = defaultdict(set)
        self.buildings = defaultdict(set)
        self.countries = []
        self.states = []
        self.callbacks = set()
        self.events = []
        self.notifications = []
        self.prev = None
        self.calls = []
        self.scopes = {}
        self.date = 1

    def number(self, value, country):
        if isinstance(value, list):
            result = 0
            for n in self.active(value, country):
                if n.key == "floor":
                    result = floor(result)
                elif n.key == "round":
                    result = round(result)
                elif n.key == "every_direct_subject":
                    for subject in self.facts[country]["subjects"]:
                        result += self.number(n.value, subject)
                else:
                    operand = self.number(n.value, country)
                    if n.key == "value": result = operand
                    elif n.key == "add": result += operand
                    elif n.key == "subtract": result -= operand
                    elif n.key == "multiply": result *= operand
                    elif n.key == "divide": result /= operand
                    elif n.key == "min": result = max(result, operand)
                    elif n.key == "max": result = min(result, operand)
                    else: raise ValueError(("unsupported arithmetic", n.key))
            return result
        if value.startswith('"relations(scope:') and value.endswith(')"'):
            target = self.scopes[value[len('"relations(scope:'):-2]]
            return self.facts[country]["relations"][target]
        if value.startswith('"ai_ideological_opinion(scope:'):
            return self.facts[country]["ideology"][self.scopes[value.split(":")[1][:-2]]]
        if value.startswith(("scope:", "global_var:", "prev.")) and "." in value:
            owner, key = value.split(".", 1)
            if key.startswith(("var:", "ffpa_sc_v2_")) or key in ("infamy", "prestige"):
                return self.number(key, self.number(owner, country))
        if value == "relations_threshold:hostile": return -80
        if value == "relations_threshold:amicable": return self.facts[country].get(value, 50)
        if value == "this": return country
        if value == "prev": return self.facts[country].get("prev", self.prev)
        if value.startswith("je:"): return value[3:]
        if value == "game_date": return self.date
        if value.startswith("global_var:"): return self.g.get(value[11:], 0)
        if value.startswith("var:"): return self.vars[country].get(value[4:], 0)
        if value.startswith("scope:"): return self.scopes.get(value[6:], 0)
        if value == "input_quantity": return self.facts[country].get(value, 0)
        if value in self.facts[country]: return self.facts[country][value]
        if value in definitions("script_values"): return self.number(body("script_values", value), country)
        if value in self.countries or value.startswith(("law_type:", "rank_value:")): return value
        return float(value)

    def exists(self, value, country):
        if value == "power_bloc.power_bloc_leader": return value in self.facts[country]
        if value.startswith("global_var:"): return value[11:] in self.g
        if value.startswith("var:"): return value[4:] in self.vars[country]
        return bool(self.number(value, country))

    def test(self, nodes, country=None):
        return all(self.condition(n, country) for n in nodes)

    def condition(self, n, c):
        k, v = n.key, n.value
        if k == "OR": return any(self.condition(x, c) for x in v)
        if k in ("AND", "hidden_trigger"): return self.test(v, c)
        if k == "custom_tooltip": return self.test([x for x in v if x.key != "text"], c)
        if k == "NOT": return not self.test(v, c)
        if k == "NOR": return not any(self.condition(x, c) for x in v)
        if k == "trigger_if":
            return not self.test(child(n, "limit").value, c) or self.test([x for x in v if x.key != "limit"], c)
        if k == "save_temporary_scope_as":
            self.scopes[v] = c
            return True
        if k in ("any_scope_treaty", "any_scope_article", "any_diplomatic_play"):
            return any(self.test(v, obj) for obj in self.facts[c].get(k, ()))
        if k == "has_strategy": return v in self.facts[c].get("strategies", ())
        if k.startswith("ig:ig_"):
            assert len(v) == 1 and v[0].key == "is_in_government"
            return (k[6:] in self.facts[c]["government"]) == (v[0].value == "yes")
        if k in ("has_war_with", "is_in_same_power_bloc") and not isinstance(self.facts[c].get(k), bool):
            return self.number(v, c) in self.facts[c].get(k, ())
        if k in ("has_diplomatic_pact", "has_attitude"):
            other = self.number(child(n, "who").value, c)
            typ = child(n, "type" if k == "has_diplomatic_pact" else "attitude").value
            return other in self.facts[c].get(typ, ())
        if k == "power_bloc.power_bloc_leader" and isinstance(v, list):
            return self.test(v, self.number(k, c))
        if k == "has_type": return self.facts[c]["has_type"] == v
        if k == "binds": return self.number(v, c) in self.facts[c]["parties"]
        if k == "always": return v == "yes"
        if k == "exists": return self.exists(v, c)
        if k == "has_variable_list": return bool(self.lists[c, v])
        if k == "has_variable": return v in self.vars[c]
        if k == "has_global_variable": return v in self.g
        if k == "has_modifier": return v in self.mods[c]
        if k == "is_involved_in_journal_entry": return c in self.involved[v]
        if k == "is_target_in_global_variable_list":
            return child(n, "target").value in self.global_lists[child(n, "name").value]
        if k in ("has_journal_entry", "has_inactive_journal_entry") and k not in self.facts[c]:
            return v in self.facts[c].get("journals" if k == "has_journal_entry" else "inactive", ())
        if k == "has_building": return v in self.buildings[c]
        if k == "is_building_type":
            assert isinstance(c, tuple) and len(c) == 2, ("expected (state, building)", c)
            return c[1] == v
        if k == "has_active_production_method": return self.facts[c].get("active_pm") == v
        if k == "has_law_or_variant": return v in self.facts[c]["laws"]
        if k.startswith("law_type:") and isinstance(v, list):
            check, = v
            assert check.key == "is_same_law_group_as" and check.value == "prev.currently_enacting_law.type"
            return LAW_GROUPS[k] == LAW_GROUPS.get(self.facts[c].get("currently_enacting_law.type"))
        if k == "is_target_in_variable_list":
            return self.number(child(n, "target").value, c) in self.lists[c, child(n, "name").value]
        if k in ("any_in_list", "any_country", "any_state"):
            if k == "any_in_list": candidates = self.lists[c, child(n, "variable").value]
            else: candidates = self.countries if k == "any_country" else self.states
            predicate = [x for x in v if x.key not in ("variable", "count")]
            count = sum(self.test(predicate, item) for item in candidates)
            return all(COMPARE[x.op](count, float(x.value)) for x in v if x.key == "count") if any(x.key == "count" for x in v) else count > 0
        if k in self.facts[c] and isinstance(self.facts[c][k], bool):
            return self.facts[c][k] == (v != "no")
        if k in definitions("scripted_triggers"):
            return self.test(body("scripted_triggers", k, arguments(v)), c) == (v != "no")
        if n.op == "?=" and not self.exists(k, c): return False
        if isinstance(v, list) and (k in self.countries or k in ("capital", "target") or k.startswith(("var:", "global_var:", "scope:"))) and not any(x.key == "value" for x in v):
            return self.test(v, self.number(k, c))
        return COMPARE[n.op](self.number(k, c), self.number(v, c))

    def active(self, nodes, country):
        taken = False
        for n in nodes:
            if n.key not in ("if", "else_if", "else"):
                yield n
                continue
            if n.key == "if": taken = False
            if not taken and (n.key == "else" or self.test(child(n, "limit").value, country)):
                yield from self.active([x for x in n.value if x.key != "limit"], country)
                taken = True

    def run(self, name, country=None, **args):
        self.calls.append((name, country))
        if name not in self.callbacks:
            self.execute(body("scripted_effects", name, tuple(args.items())), country)

    def execute(self, nodes, c):
        for n in self.active(nodes, c):
            k, v = n.key, n.value
            fields = {e.key: e.value for e in v} if isinstance(v, list) else {}
            if k in ("set_variable", "set_global_variable", "change_variable", "change_global_variable"):
                dest = self.g if "global" in k else self.vars[c]
                name = fields["name"] if fields else v
                if k.startswith("set_"):
                    dest[name] = self.number(fields.get("value", "1"), c)
                else:
                    assert fields.keys() == {"name", "add"}, fields
                    dest[name] = dest.get(name, 0) + self.number(fields["add"], c)
            elif k in ("remove_variable", "remove_global_variable"):
                (self.g if "global" in k else self.vars[c]).pop(v, None)
            elif k == "add_modifier":
                assert not fields.keys() - {"name", "months", "years"}, fields
                self.mods[c][fields.get("name", v if not fields else None)] = int(fields.get("months", 0)) + 12 * int(fields.get("years", 0))
            elif k == "remove_modifier": self.mods[c].pop(v, None)
            elif k == "hidden_effect": self.execute(v, c)
            elif k in ("custom_tooltip", "show_as_tooltip"): continue
            elif k == "set_bar_progress":
                self.vars[c][fields["name"]] = self.number(fields["value"], c)
            elif k == "add_journal_entry":
                journal = fields["type"]
                active = self.facts[c].setdefault("journals", set())
                assert journal not in active and journal not in self.facts[c].get("inactive", ())
                active.add(journal)
            elif k == "change_relations":
                other = self.number(fields["country"], c)
                relations = self.facts[c].setdefault("relations", {})
                relations[other] = relations.get(other, 0) + self.number(fields["value"], c)
            elif k in ("add_radicals", "add_radicals_in_state"):
                assert (c in self.states) == (k == "add_radicals_in_state"), (k, c)
                self.events.append((k, c, fields["value"], fields["strata"]))
            elif k == "add_treasury": self.vars[c]["cash"] = self.vars[c].get("cash", 0) + self.number(v, c)
            elif k == "save_scope_as": self.scopes[v] = c
            elif k == "save_scope_value_as": self.scopes[fields["name"]] = self.number(fields["value"], c)
            elif k == "trigger_event": self.events.append((fields.get("id", v), c))
            elif k in ("add_involved_country", "remove_involved_country"):
                actor = self.number(v, c)
                assert actor in self.countries and c in definitions("journal_entries"), (k, c, actor)
                if k == "add_involved_country":
                    assert actor not in self.involved[c], ("duplicate addition", c, actor)
                    self.involved[c].add(actor)
                else:
                    self.involved[c].remove(actor)
            elif k == "create_building": self.buildings[c].add(fields["building"])
            elif k == "remove_building": self.buildings[c].remove(v)
            elif k == "post_notification":
                assert v in definitions("messages") and not self.facts[c]["is_ai"]
                self.notifications.append((v, c))
            elif k == "every_in_list":
                members = tuple(self.lists[c, fields["variable"]])
                for actor in members:
                    if self.test(fields.get("limit", []), actor):
                        self.execute([x for x in v if x.key not in ("limit", "variable")], actor)
            elif k == "clear_variable_list": self.lists[c, v].clear()
            elif k == "clear_global_variable_list": self.global_lists[v].clear()
            elif k == "add_to_global_variable_list":
                self.global_lists[fields["name"]].append(self.number(fields["target"], c))
            elif k in ("add_to_variable_list", "remove_list_variable"):
                members = self.lists[c, fields["name"]]
                target = self.number(fields["target"], c)
                if k == "add_to_variable_list": members.add(target)
                else: members.discard(target)
            elif k in ("every_country", "ordered_country"):
                selected = [p for p in self.countries if self.test(fields.get("limit", []), p)]
                if k == "ordered_country":
                    selected.sort(key=lambda p: self.number(fields["order_by"], p), reverse=True)
                    if "position" in fields:
                        index = int(fields["position"])
                        selected = selected[index:index + 1]
                    if "max" in fields: selected = selected[:int(fields["max"])]
                commands = [x for x in v if x.key not in ("limit", "order_by", "max", "position", "check_range_bounds")]
                for p in selected: self.execute(commands, p)
            elif k == "random_list":
                assert all(x.key == "1" for x in v)
                draws = self.facts[c].get("draws")
                index = draws.pop(0) if draws else self.facts[c].get("draw", 0) % len(v)
                self.execute(v[index].value, c)
            elif k == "random":
                if self.facts[c]["roll"] < float(fields["chance"]):
                    self.execute([x for x in v if x.key != "chance"], c)
            elif k == "every_scope_treaty":
                for obj in self.facts[c].get("any_scope_treaty", ()):
                    if self.test(fields.get("limit", []), obj):
                        self.execute([x for x in v if x.key != "limit"], obj)
            elif k in ("first_country", "second_country"):
                self.execute(v, self.facts[c][k])
            elif k == "every_interest_group":
                for group in self.facts[c]["interest_groups"]: self.execute(v, group)
            elif k == "every_scope_state":
                for state in self.facts[c]["states"]: self.execute(v, state)
            elif k == "every_scope_building":
                for building in self.buildings[c]:
                    scope = (c, building)
                    if self.test(fields.get("limit", []), scope):
                        self.execute([x for x in v if x.key != "limit"], scope)
            elif k == "add_contextless_journal_entry": self.events.append(("JE", v))
            elif k in definitions("scripted_effects"): self.run(k, c, **fields)
            elif k in self.countries or k == "capital" or k.startswith(("var:", "global_var:", "scope:")):
                if n.op != "?=" or self.exists(k, c):
                    target = self.number(k, c)
                    previous, self.prev = self.prev, c
                    self.execute(v, target)
                    self.prev = previous
            else: raise ValueError(("unsupported effect", k, c))
