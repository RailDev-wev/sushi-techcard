"""Data models and main kitchen operations."""

from datetime import datetime
from math import isfinite

from .errors import (
    DuplicateError,
    InsufficientStockError,
    InUseError,
    NotFoundError,
    ValidationError,
)

VALID_UNITS = ("g", "ml", "pcs")


def clean_name(name):
    name = (name or "").strip()
    if not name:
        raise ValidationError("Name cannot be empty")
    return name


def number(value, field):
    try:
        value = float(value)
    except (TypeError, ValueError):
        raise ValidationError(f"{field} must be a number") from None
    if not isfinite(value) or value < 0:
        raise ValidationError(f"{field} must be a finite, non-negative number")
    return value


def whole_number(value, field):
    value = number(value, field)
    if not value.is_integer():
        raise ValidationError(f"{field} must be a whole number")
    return int(value)


class Ingredient:
    def __init__(self, name, unit, price_per_unit, stock=0, min_stock=0):
        self.name = clean_name(name)
        if unit not in VALID_UNITS:
            raise ValidationError(f"Unit must be one of {', '.join(VALID_UNITS)}")
        self.unit = unit
        self.price_per_unit = number(price_per_unit, "Price")
        self.stock = number(stock, "Stock")
        self.min_stock = number(min_stock, "Minimum stock")

    def is_low(self):
        return self.stock <= self.min_stock

    def to_dict(self):
        return {
            "name": self.name,
            "unit": self.unit,
            "price_per_unit": self.price_per_unit,
            "stock": self.stock,
            "min_stock": self.min_stock,
        }

    @classmethod
    def from_dict(cls, data):
        return cls(
            data["name"], data["unit"], data["price_per_unit"],
            data.get("stock", 0), data.get("min_stock", 0)
        )


class Recipe:
    def __init__(self, name, category, sale_price, pieces, items, steps=None):
        self.name = clean_name(name)
        self.category = (category or "Other").strip() or "Other"
        self.sale_price = number(sale_price, "Sale price")
        self.pieces = whole_number(pieces, "Pieces")
        if self.pieces < 1:
            raise ValidationError("Pieces must be at least 1")
        if not items:
            raise ValidationError("A recipe needs at least one ingredient")

        self.items = {}
        for name, amount in items.items():
            name = clean_name(name)
            amount = number(amount, f"Amount of {name}")
            if amount == 0:
                raise ValidationError(f"Amount of {name} must be greater than 0")
            self.items[name] = amount

        self.steps = [step.strip() for step in (steps or []) if step.strip()]

    def to_dict(self):
        return {
            "name": self.name,
            "category": self.category,
            "sale_price": self.sale_price,
            "pieces": self.pieces,
            "items": dict(self.items),
            "steps": list(self.steps),
        }

    @classmethod
    def from_dict(cls, data):
        return cls(
            data["name"], data.get("category", "Other"), data["sale_price"],
            data.get("pieces", 8), data["items"], data.get("steps", [])
        )


class Kitchen:
    def __init__(self, currency="₩"):
        self.currency = currency
        self.ingredients = {}
        self.recipes = {}
        self.production_log = []

    def add_ingredient(self, ingredient):
        if ingredient.name in self.ingredients:
            raise DuplicateError(f"Ingredient '{ingredient.name}' already exists")
        self.ingredients[ingredient.name] = ingredient

    def get_ingredient(self, name):
        if name not in self.ingredients:
            raise NotFoundError(f"Ingredient '{name}' not found")
        return self.ingredients[name]

    def update_ingredient(self, old_name, ingredient):
        self.get_ingredient(old_name)
        if ingredient.name != old_name and ingredient.name in self.ingredients:
            raise DuplicateError(f"Ingredient '{ingredient.name}' already exists")

        del self.ingredients[old_name]
        self.ingredients[ingredient.name] = ingredient
        if ingredient.name != old_name:
            for recipe in self.recipes.values():
                if old_name in recipe.items:
                    recipe.items[ingredient.name] = recipe.items.pop(old_name)

    def remove_ingredient(self, name):
        self.get_ingredient(name)
        used_in = [recipe.name for recipe in self.recipes.values() if name in recipe.items]
        if used_in:
            raise InUseError(f"'{name}' is used in: {', '.join(used_in)}")
        del self.ingredients[name]

    def restock(self, name, amount):
        self.get_ingredient(name).stock += number(amount, "Restock amount")

    def low_stock(self):
        return sorted(
            (item for item in self.ingredients.values() if item.is_low()),
            key=lambda item: item.name
        )

    def add_recipe(self, recipe, replace=False):
        if recipe.name in self.recipes and not replace:
            raise DuplicateError(f"Recipe '{recipe.name}' already exists")
        missing = [name for name in recipe.items if name not in self.ingredients]
        if missing:
            raise NotFoundError(f"Unknown ingredients: {', '.join(missing)}")
        self.recipes[recipe.name] = recipe

    def get_recipe(self, name):
        if name not in self.recipes:
            raise NotFoundError(f"Recipe '{name}' not found")
        return self.recipes[name]

    def remove_recipe(self, name):
        self.get_recipe(name)
        del self.recipes[name]

    def cost_lines(self, recipe_name):
        lines = []
        for name, amount in self.get_recipe(recipe_name).items.items():
            ingredient = self.get_ingredient(name)
            lines.append((name, amount, ingredient.unit, amount * ingredient.price_per_unit))
        return lines

    def cost(self, recipe_name):
        return sum(line[3] for line in self.cost_lines(recipe_name))

    def margin(self, recipe_name):
        return self.get_recipe(recipe_name).sale_price - self.cost(recipe_name)

    def food_cost_percent(self, recipe_name):
        price = self.get_recipe(recipe_name).sale_price
        return self.cost(recipe_name) / price * 100 if price else 0

    def max_portions(self, recipe_name):
        recipe = self.get_recipe(recipe_name)
        return int(min(
            self.get_ingredient(name).stock // amount
            for name, amount in recipe.items.items()
        ))

    def produce(self, recipe_name, portions):
        recipe = self.get_recipe(recipe_name)
        portions = whole_number(portions, "Portions")
        if portions < 1:
            raise ValidationError("Portions must be at least 1")

        shortages = {}
        for name, amount in recipe.items.items():
            needed = amount * portions
            available = self.get_ingredient(name).stock
            if available < needed:
                shortages[name] = needed - available
        if shortages:
            raise InsufficientStockError(shortages)

        total_cost = self.cost(recipe_name) * portions
        for name, amount in recipe.items.items():
            self.ingredients[name].stock -= amount * portions

        entry = {
            "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "recipe": recipe_name,
            "portions": portions,
            "cost": round(total_cost, 2),
        }
        self.production_log.append(entry)
        return entry

    def to_dict(self):
        return {
            "currency": self.currency,
            "ingredients": [item.to_dict() for item in self.ingredients.values()],
            "recipes": [recipe.to_dict() for recipe in self.recipes.values()],
            "production_log": list(self.production_log),
        }

    @classmethod
    def from_dict(cls, data):
        kitchen = cls(data.get("currency", "₩"))
        for item in data.get("ingredients", []):
            kitchen.add_ingredient(Ingredient.from_dict(item))
        for recipe in data.get("recipes", []):
            kitchen.add_recipe(Recipe.from_dict(recipe))
        kitchen.production_log = list(data.get("production_log", []))
        return kitchen
