"""Tkinter user interface.

The window has 4 tabs, each one is its own class:
    IngredientsTab - stock list, add / edit / delete / restock
    RecipesTab     - tech cards with cost breakdown, add / edit / export
    ProductionTab  - "make N portions", subtracts stock, keeps a log
    ReportTab      - cost / margin table and a food-cost bar chart

All tabs talk to one shared Kitchen object. After every change the App saves
the kitchen to JSON and refreshes every tab.
"""

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .errors import KitchenError
from .export import export_cost_report, export_tech_card
from .models import VALID_UNITS, Ingredient, Recipe
from .storage import save_kitchen

GOOD, WARN, BAD = "#2e7d32", "#ef8f00", "#c62828"
TEXT_COLUMNS = {"Date", "Roll", "Unit", "Status"}


def food_cost_color(percent):
    """Green under 30%, orange 30-35%, red above 35% (common restaurant targets)."""
    if percent < 30:
        return GOOD
    if percent <= 35:
        return WARN
    return BAD


class App(tk.Tk):
    def __init__(self, kitchen, data_path):
        super().__init__()
        self.kitchen = kitchen
        self.data_path = data_path
        self.title("Sushi Tech Card Manager")
        self.geometry("1100x680")
        self.minsize(900, 560)

        style = ttk.Style(self)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure("Treeview", rowheight=26)
        style.configure("Title.TLabel", font=("TkDefaultFont", 13, "bold"))

        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True, padx=8, pady=(8, 0))
        self.tabs = [
            IngredientsTab(notebook, self),
            RecipesTab(notebook, self),
            ProductionTab(notebook, self),
            ReportTab(notebook, self),
        ]
        for tab in self.tabs:
            notebook.add(tab, text=tab.TITLE)

        self.status = ttk.Label(self, anchor="w", padding=(10, 4))
        self.status.pack(fill="x")
        self.refresh()

    # Every tab calls this through self.app.run(...)
    def run(self, action, success_message=None):
        """Run an action that changes data; show errors nicely, then save."""
        try:
            result = action()
        except KitchenError as e:
            messagebox.showerror("Error", str(e), parent=self)
            return None
        saved = self.save()
        if saved and success_message:
            self.set_status(success_message)
        return result

    def save(self):
        try:
            save_kitchen(self.kitchen, self.data_path)
        except KitchenError as e:
            messagebox.showerror("Save failed", str(e), parent=self)
            self.refresh()
            return False
        self.refresh()
        return True

    def refresh(self):
        for tab in self.tabs:
            tab.refresh()
        low = self.kitchen.low_stock()
        if low:
            self.set_status(f"⚠ Low stock: {', '.join(i.name for i in low)}")
        else:
            self.set_status("All ingredients are above minimum stock.")

    def set_status(self, text):
        self.status.config(text=text)


def make_tree(parent, columns, widths):
    """Create a Treeview with a scrollbar. Returns the tree."""
    frame = ttk.Frame(parent)
    tree = ttk.Treeview(frame, columns=columns, show="headings", selectmode="browse")
    for col, width in zip(columns, widths):
        tree.heading(col, text=col)
        tree.column(col, width=width, anchor="w" if col in TEXT_COLUMNS or col == columns[0] else "e")
    scroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=scroll.set)
    tree.pack(side="left", fill="both", expand=True)
    scroll.pack(side="right", fill="y")
    frame.pack(fill="both", expand=True)
    return tree


def selected_name(tree):
    selection = tree.selection()
    return tree.item(selection[0], "values")[0] if selection else None


# ---------------------------------------------------------------- Ingredients
class IngredientsTab(ttk.Frame):
    TITLE = "  Ingredients  "

    def __init__(self, parent, app):
        super().__init__(parent, padding=10)
        self.app = app
        self.editing = None  # name of ingredient being edited, or None

        left = ttk.Frame(self)
        left.pack(side="left", fill="both", expand=True)
        self.tree = make_tree(left, ("Name", "Unit", "Price / unit", "Stock", "Min stock", "Status"),
                              (200, 60, 110, 100, 100, 90))
        self.tree.tag_configure("low", background="#fde2e1")
        self.tree.bind("<<TreeviewSelect>>", self.on_select)

        form = ttk.LabelFrame(self, text="Ingredient", padding=10)
        form.pack(side="right", fill="y", padx=(10, 0))
        self.vars = {}
        for row, (label, key) in enumerate([("Name", "name"), ("Unit", "unit"), ("Price per unit", "price"),
                                            ("Stock", "stock"), ("Min stock", "min")]):
            ttk.Label(form, text=label).grid(row=row, column=0, sticky="w", pady=3)
            var = tk.StringVar()
            if key == "unit":
                widget = ttk.Combobox(form, textvariable=var, values=VALID_UNITS, state="readonly", width=18)
                var.set("g")
            else:
                widget = ttk.Entry(form, textvariable=var, width=20)
            widget.grid(row=row, column=1, pady=3)
            self.vars[key] = var

        buttons = [("Save", self.save), ("New / clear", self.clear), ("Delete", self.delete)]
        for i, (text, cmd) in enumerate(buttons):
            ttk.Button(form, text=text, command=cmd).grid(row=6 + i, column=0, columnspan=2, sticky="ew", pady=2)

        ttk.Separator(form).grid(row=9, column=0, columnspan=2, sticky="ew", pady=10)
        ttk.Label(form, text="Restock amount").grid(row=10, column=0, sticky="w")
        self.restock_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.restock_var, width=20).grid(row=10, column=1)
        ttk.Button(form, text="Add to stock", command=self.restock).grid(row=11, column=0, columnspan=2,
                                                                       sticky="ew", pady=4)

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        cur = self.app.kitchen.currency
        for ing in sorted(self.app.kitchen.ingredients.values(), key=lambda i: i.name):
            status = "LOW" if ing.is_low() else "OK"
            self.tree.insert("", "end", tags=("low",) if ing.is_low() else (), values=(
                ing.name, ing.unit, f"{ing.price_per_unit:g} {cur}", f"{ing.stock:g}", f"{ing.min_stock:g}", status))

    def on_select(self, _event=None):
        name = selected_name(self.tree)
        if not name:
            return
        ing = self.app.kitchen.ingredients[name]
        self.editing = name
        self.vars["name"].set(ing.name)
        self.vars["unit"].set(ing.unit)
        self.vars["price"].set(f"{ing.price_per_unit:g}")
        self.vars["stock"].set(f"{ing.stock:g}")
        self.vars["min"].set(f"{ing.min_stock:g}")

    def clear(self):
        self.editing = None
        for key, var in self.vars.items():
            var.set("g" if key == "unit" else "")
        self.tree.selection_remove(self.tree.selection())

    def save(self):
        def action():
            v = self.vars
            ing = Ingredient(v["name"].get(), v["unit"].get(), v["price"].get() or 0,
                             v["stock"].get() or 0, v["min"].get() or 0)
            if self.editing:
                self.app.kitchen.update_ingredient(self.editing, ing)
            else:
                self.app.kitchen.add_ingredient(ing)
            return ing
        if self.app.run(action, "Ingredient saved."):
            self.clear()

    def delete(self):
        name = selected_name(self.tree)
        if name and messagebox.askyesno("Delete", f"Delete '{name}'?", parent=self):
            self.app.run(lambda: self.app.kitchen.remove_ingredient(name), f"Deleted {name}.")
            self.clear()

    def restock(self):
        name = selected_name(self.tree)
        if not name:
            messagebox.showinfo("Restock", "Select an ingredient first.", parent=self)
            return
        amount = self.restock_var.get()
        self.app.run(lambda: self.app.kitchen.restock(name, amount), f"Restocked {name} (+{amount}).")
        self.restock_var.set("")


# -------------------------------------------------------------------- Recipes
class RecipesTab(ttk.Frame):
    TITLE = "  Tech cards  "

    def __init__(self, parent, app):
        super().__init__(parent, padding=10)
        self.app = app

        left = ttk.Frame(self, width=260)
        left.pack(side="left", fill="y")
        self.tree = make_tree(left, ("Roll", "Price"), (150, 90))
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.show_card())
        bar = ttk.Frame(left)
        bar.pack(fill="x", pady=(6, 0))
        for text, cmd in [("New", self.new), ("Edit", self.edit), ("Delete", self.delete), ("Export", self.export)]:
            ttk.Button(bar, text=text, command=cmd, width=7).pack(side="left", padx=1)

        right = ttk.Frame(self)
        right.pack(side="right", fill="both", expand=True, padx=(12, 0))
        self.title_label = ttk.Label(right, style="Title.TLabel")
        self.title_label.pack(anchor="w")
        self.info_label = ttk.Label(right)
        self.info_label.pack(anchor="w", pady=(0, 6))
        self.lines = make_tree(right, ("Ingredient", "Amount", "Price / unit", "Cost", "Share"),
                               (200, 90, 110, 100, 80))
        self.summary = ttk.Label(right, font=("TkDefaultFont", 11, "bold"))
        self.summary.pack(anchor="w", pady=6)
        ttk.Label(right, text="Steps:").pack(anchor="w")
        self.steps = tk.Text(right, height=6, wrap="word", relief="flat", background="#f6f6f4")
        self.steps.pack(fill="x")

    def refresh(self):
        current = selected_name(self.tree)
        self.tree.delete(*self.tree.get_children())
        cur = self.app.kitchen.currency
        for name in sorted(self.app.kitchen.recipes):
            r = self.app.kitchen.recipes[name]
            iid = self.tree.insert("", "end", values=(name, f"{r.sale_price:,.0f} {cur}"))
            if name == current:
                self.tree.selection_set(iid)
        if not self.tree.selection() and self.tree.get_children():
            self.tree.selection_set(self.tree.get_children()[0])
        self.show_card()

    def show_card(self):
        k = self.app.kitchen
        name = selected_name(self.tree)
        self.lines.delete(*self.lines.get_children())
        self.steps.delete("1.0", "end")
        if not name or name not in k.recipes:
            self.title_label.config(text="No recipe selected")
            self.info_label.config(text="")
            self.summary.config(text="")
            return
        r, cur = k.recipes[name], k.currency
        total = k.cost(name)
        self.title_label.config(text=f"Tech card: {name}")
        self.info_label.config(text=f"{r.category}  ·  1 portion = {r.pieces} pcs  ·  "
                                    f"can make now: {k.max_portions(name)} portions")
        for ing_name, amount, unit, cost in k.cost_lines(name):
            price = k.ingredients[ing_name].price_per_unit
            share = cost / total * 100 if total else 0
            self.lines.insert("", "end", values=(ing_name, f"{amount:g} {unit}", f"{price:g} {cur}",
                                                 f"{cost:,.0f} {cur}", f"{share:.0f}%"))
        fc = k.food_cost_percent(name)
        self.summary.config(
            text=f"Cost {total:,.0f} {cur}   |   Price {r.sale_price:,.0f} {cur}   |   "
                 f"Margin {k.margin(name):,.0f} {cur}   |   Food cost {fc:.1f}%",
            foreground=food_cost_color(fc))
        self.steps.insert("1.0", "\n".join(f"{i}. {s}" for i, s in enumerate(r.steps, 1)) or "(no steps)")

    def new(self):
        RecipeDialog(self, self.app, None)

    def edit(self):
        name = selected_name(self.tree)
        if name:
            RecipeDialog(self, self.app, self.app.kitchen.recipes[name])

    def delete(self):
        name = selected_name(self.tree)
        if name and messagebox.askyesno("Delete", f"Delete tech card '{name}'?", parent=self):
            self.app.run(lambda: self.app.kitchen.remove_recipe(name), f"Deleted {name}.")

    def export(self):
        name = selected_name(self.tree)
        if not name:
            return
        path = filedialog.asksaveasfilename(parent=self, defaultextension=".txt",
                                            initialfile=f"{name}_tech_card.txt",
                                            filetypes=[("Text file", "*.txt")])
        if path:
            self.app.run(lambda: export_tech_card(self.app.kitchen, name, path), f"Exported to {path}")


class RecipeDialog(tk.Toplevel):
    """Window for creating or editing a tech card."""

    def __init__(self, parent, app, recipe):
        super().__init__(parent)
        self.app = app
        self.original_name = recipe.name if recipe else None
        self.items = dict(recipe.items) if recipe else {}
        self.title("Edit tech card" if recipe else "New tech card")
        self.geometry("580x680")
        self.transient(parent)

        top = ttk.Frame(self, padding=10)
        top.pack(fill="x")
        self.vars = {}
        fields = [("Name", "name", recipe.name if recipe else ""),
                  ("Category", "category", recipe.category if recipe else "Uramaki"),
                  ("Sale price", "price", f"{recipe.sale_price:g}" if recipe else ""),
                  ("Pieces", "pieces", str(recipe.pieces) if recipe else "8")]
        for row, (label, key, value) in enumerate(fields):
            ttk.Label(top, text=label).grid(row=row, column=0, sticky="w", pady=2)
            self.vars[key] = tk.StringVar(value=value)
            ttk.Entry(top, textvariable=self.vars[key], width=30).grid(row=row, column=1, sticky="w", pady=2)

        mid = ttk.LabelFrame(self, text="Ingredients per portion", padding=8)
        mid.pack(fill="both", expand=True, padx=10)
        add = ttk.Frame(mid)
        add.pack(fill="x")
        self.ing_var, self.amount_var = tk.StringVar(), tk.StringVar()
        ttk.Combobox(add, textvariable=self.ing_var, state="readonly", width=24,
                     values=sorted(app.kitchen.ingredients)).pack(side="left")
        ttk.Entry(add, textvariable=self.amount_var, width=8).pack(side="left", padx=4)
        ttk.Button(add, text="Add / update", command=self.add_item).pack(side="left")
        ttk.Button(add, text="Remove", command=self.remove_item).pack(side="left", padx=4)
        self.tree = make_tree(mid, ("Ingredient", "Amount"), (260, 120))
        self.tree.configure(height=8)

        ttk.Label(self, text="Steps (one per line):").pack(anchor="w", padx=10, pady=(6, 0))
        self.steps = tk.Text(self, height=6, wrap="word")
        self.steps.pack(fill="x", padx=10)
        if recipe:
            self.steps.insert("1.0", "\n".join(recipe.steps))
        ttk.Button(self, text="Save tech card", command=self.save).pack(pady=8)
        self.refresh_items()
        self.grab_set()

    def refresh_items(self):
        self.tree.delete(*self.tree.get_children())
        for name, amount in self.items.items():
            unit = self.app.kitchen.ingredients[name].unit if name in self.app.kitchen.ingredients else ""
            self.tree.insert("", "end", values=(name, f"{amount:g} {unit}"))

    def add_item(self):
        name = self.ing_var.get()
        try:
            amount = float(self.amount_var.get())
            if not name or amount <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Error", "Choose an ingredient and enter an amount > 0", parent=self)
            return
        self.items[name] = amount
        self.amount_var.set("")
        self.refresh_items()

    def remove_item(self):
        name = selected_name(self.tree)
        if name:
            self.items.pop(name, None)
            self.refresh_items()

    def save(self):
        steps = self.steps.get("1.0", "end").splitlines()
        kitchen = self.app.kitchen

        def action():
            v = self.vars
            recipe = Recipe(v["name"].get(), v["category"].get(), v["price"].get() or 0,
                            v["pieces"].get(), self.items, steps)
            if self.original_name and self.original_name != recipe.name:
                kitchen.add_recipe(recipe)  # raises if the new name is taken
                kitchen.remove_recipe(self.original_name)
            else:
                kitchen.add_recipe(recipe, replace=bool(self.original_name))
            return recipe

        if self.app.run(action, "Tech card saved."):
            self.destroy()


# ----------------------------------------------------------------- Production
class ProductionTab(ttk.Frame):
    TITLE = "  Production  "

    def __init__(self, parent, app):
        super().__init__(parent, padding=10)
        self.app = app

        form = ttk.LabelFrame(self, text="Make rolls", padding=10)
        form.pack(fill="x")
        ttk.Label(form, text="Roll").grid(row=0, column=0, sticky="w")
        self.recipe_var = tk.StringVar()
        self.combo = ttk.Combobox(form, textvariable=self.recipe_var, state="readonly", width=28)
        self.combo.grid(row=0, column=1, padx=6)
        self.combo.bind("<<ComboboxSelected>>", lambda e: self.update_hint())
        ttk.Label(form, text="Portions").grid(row=0, column=2, sticky="w", padx=(12, 0))
        self.portions_var = tk.StringVar(value="1")
        ttk.Spinbox(form, from_=1, to=999, textvariable=self.portions_var, width=6).grid(row=0, column=3, padx=6)
        ttk.Button(form, text="Produce", command=self.produce).grid(row=0, column=4, padx=6)
        self.hint = ttk.Label(form, foreground="#555")
        self.hint.grid(row=1, column=0, columnspan=5, sticky="w", pady=(8, 0))

        ttk.Label(self, text="Production log", style="Title.TLabel").pack(anchor="w", pady=(12, 4))
        self.log = make_tree(self, ("Date", "Roll", "Portions", "Ingredient cost"), (160, 220, 90, 140))

    def refresh(self):
        names = sorted(self.app.kitchen.recipes)
        self.combo["values"] = names
        if self.recipe_var.get() not in names:
            self.recipe_var.set(names[0] if names else "")
        self.update_hint()
        self.log.delete(*self.log.get_children())
        cur = self.app.kitchen.currency
        for e in reversed(self.app.kitchen.production_log):
            self.log.insert("", "end", values=(e["date"], e["recipe"], e["portions"], f"{e['cost']:,.0f} {cur}"))

    def update_hint(self):
        name = self.recipe_var.get()
        if name in self.app.kitchen.recipes:
            self.hint.config(text=f"With current stock you can make up to "
                                  f"{self.app.kitchen.max_portions(name)} portions of {name}.")
        else:
            self.hint.config(text="")

    def produce(self):
        name, portions = self.recipe_var.get(), self.portions_var.get()
        entry = self.app.run(lambda: self.app.kitchen.produce(name, portions))
        if entry:
            self.app.set_status(f"Made {entry['portions']} × {name}. Stock updated.")


# --------------------------------------------------------------------- Report
class ReportTab(ttk.Frame):
    TITLE = "  Cost report  "

    def __init__(self, parent, app):
        super().__init__(parent, padding=10)
        self.app = app
        top = ttk.Frame(self)
        top.pack(fill="x")
        ttk.Label(top, text="Cost & margin per roll", style="Title.TLabel").pack(side="left")
        ttk.Button(top, text="Export CSV", command=self.export).pack(side="right")

        table = ttk.Frame(self, height=220)
        table.pack(fill="x", pady=6)
        table.pack_propagate(False)
        self.tree = make_tree(table, ("Roll", "Cost", "Price", "Margin", "Food cost %", "Max portions"),
                              (200, 110, 110, 110, 110, 110))

        ttk.Label(self, text="Food cost % (green < 30%, orange 30–35%, red > 35%)").pack(anchor="w", pady=(6, 0))
        self.canvas = tk.Canvas(self, background="white", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda e: self.draw_chart())

    def refresh(self):
        k, cur = self.app.kitchen, self.app.kitchen.currency
        self.tree.delete(*self.tree.get_children())
        for name in sorted(k.recipes, key=k.food_cost_percent, reverse=True):
            self.tree.insert("", "end", values=(
                name, f"{k.cost(name):,.0f} {cur}", f"{k.recipes[name].sale_price:,.0f} {cur}",
                f"{k.margin(name):,.0f} {cur}", f"{k.food_cost_percent(name):.1f}%", k.max_portions(name)))
        self.draw_chart()

    def draw_chart(self):
        """Simple horizontal bar chart drawn directly on a Tk canvas."""
        c, k = self.canvas, self.app.kitchen
        c.delete("all")
        names = sorted(k.recipes, key=k.food_cost_percent, reverse=True)
        if not names:
            return
        width, height = c.winfo_width(), c.winfo_height()
        left, right, top = 140, 60, 30
        bar_h = min(28, (height - 2 * top) / len(names) - 6)
        max_pct = max(50, max(k.food_cost_percent(n) for n in names))
        scale = (width - left - right) / max_pct

        x30 = left + 30 * scale
        c.create_line(x30, top - 5, x30, top + len(names) * (bar_h + 6), dash=(4, 3), fill="#999")
        c.create_text(x30, top - 8, text="30%", fill="#777", anchor="s")

        for i, name in enumerate(names):
            pct = k.food_cost_percent(name)
            y = top + i * (bar_h + 6)
            c.create_text(left - 8, y + bar_h / 2, text=name, anchor="e")
            c.create_rectangle(left, y, left + pct * scale, y + bar_h, fill=food_cost_color(pct), width=0)
            c.create_text(left + pct * scale + 6, y + bar_h / 2, text=f"{pct:.1f}%", anchor="w")

    def export(self):
        path = filedialog.asksaveasfilename(parent=self, defaultextension=".csv", initialfile="cost_report.csv",
                                            filetypes=[("CSV file", "*.csv")])
        if path:
            self.app.run(lambda: export_cost_report(self.app.kitchen, path), f"Report exported to {path}")

