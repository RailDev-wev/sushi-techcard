"""Exporting tech cards (TXT) and the cost report (CSV)."""

import csv

from .errors import StorageError


def tech_card_text(kitchen, recipe_name):
    """Build a printable tech card as plain text."""
    recipe = kitchen.get_recipe(recipe_name)
    cur = kitchen.currency
    lines = [
        "=" * 52,
        f"TECH CARD: {recipe.name}".center(52),
        "=" * 52,
        f"Category:   {recipe.category}",
        f"Yield:      1 portion = {recipe.pieces} pcs",
        "",
        f"{'Ingredient':<22}{'Amount':>12}{'Cost':>16}",
        "-" * 52,
    ]
    for name, amount, unit, cost in kitchen.cost_lines(recipe_name):
        lines.append(f"{name:<22}{f'{amount:g} {unit}':>12}{f'{cost:,.0f} {cur}':>16}")
    lines += [
        "-" * 52,
        f"{'Cost per portion:':<32}{f'{kitchen.cost(recipe_name):,.0f} {cur}':>18}",
        f"{'Sale price:':<32}{f'{recipe.sale_price:,.0f} {cur}':>18}",
        f"{'Margin:':<32}{f'{kitchen.margin(recipe_name):,.0f} {cur}':>18}",
        f"{'Food cost:':<32}{f'{kitchen.food_cost_percent(recipe_name):.1f} %':>18}",
        "",
        "STEPS:",
    ]
    lines += [f"  {i}. {step}" for i, step in enumerate(recipe.steps, 1)] or ["  (no steps)"]
    return "\n".join(lines) + "\n"


def export_tech_card(kitchen, recipe_name, path):
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(tech_card_text(kitchen, recipe_name))
    except OSError as e:
        raise StorageError(f"Cannot write {path}: {e}") from e


def export_cost_report(kitchen, path):
    """One row per recipe with cost, price, margin and food-cost %."""
    try:
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["Recipe", "Category", "Cost", "Sale price", "Margin", "Food cost %", "Max portions"])
            for name in sorted(kitchen.recipes):
                r = kitchen.recipes[name]
                writer.writerow([
                    name,
                    r.category,
                    round(kitchen.cost(name)),
                    round(r.sale_price),
                    round(kitchen.margin(name)),
                    round(kitchen.food_cost_percent(name), 1),
                    kitchen.max_portions(name),
                ])
    except OSError as e:
        raise StorageError(f"Cannot write {path}: {e}") from e
