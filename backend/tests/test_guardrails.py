from types import SimpleNamespace
import pytest
from app.guardrails import ALLERGENS, DIET_RULES, needs_reconfirmation, violations
from app.seed import load

DISHES = [SimpleNamespace(**d) for d in load("dishes")]

@pytest.mark.parametrize("diet", DIET_RULES)
@pytest.mark.parametrize("allergen", sorted(ALLERGENS))
def test_no_leaks(diet, allergen):
    allowed = [d for d in DISHES if not violations(d, diet, [allergen])]
    assert all(allergen not in d.allergens for d in allowed)
    if diet in ("veg", "jain"):
        assert all(d.veg_type == "veg" for d in allowed)
    if diet == "jain":
        assert all(d.jain_friendly for d in allowed)
    if diet == "eggetarian":
        assert all(d.veg_type != "nonveg" for d in allowed)

def test_fails_closed():
    assert violations(DISHES[0], "vegan", [])
    assert violations(DISHES[0], "nonveg", ["sesame"])

def test_limit():
    assert not needs_reconfirmation(2000)
    assert needs_reconfirmation(2001)
