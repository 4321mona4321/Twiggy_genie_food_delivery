"""Hard safety rules. Pure functions; anything unknown is blocked."""
ALLERGENS = frozenset({"dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"})
RECONFIRM_ABOVE = 2000
DIET_RULES = {
    "veg": lambda d: d.veg_type == "veg",
    "jain": lambda d: d.veg_type == "veg" and d.jain_friendly,
    "eggetarian": lambda d: d.veg_type in ("veg", "egg"),
    "nonveg": lambda d: d.veg_type in ("veg", "egg", "nonveg"),
}

def violations(dish, diet: str, allergens) -> list[str]:
    found = []
    rule = DIET_RULES.get(diet)
    if rule is None or not rule(dish):
        found.append(f"diet:{diet}")
    wanted = set(allergens)
    found += [f"unknown_allergen:{a}" for a in sorted(wanted - ALLERGENS)]
    present = set(dish.allergens)
    if "egg" == dish.veg_type:
        present.add("egg")
    found += [f"allergen:{a}" for a in sorted(wanted & present)]
    return found

def needs_reconfirmation(total: float) -> bool:
    return total > RECONFIRM_ABOVE
