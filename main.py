"""Entry point.

    python main.py              -> open the GUI
    python main.py --card NAME  -> print one tech card in the terminal
    python main.py --report     -> print the cost report in the terminal
"""

import argparse
import os
import sys

from sushi_manager.errors import KitchenError
from sushi_manager.export import tech_card_text
from sushi_manager.storage import load_kitchen

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join(BASE_DIR, "data", "kitchen.json")
SAMPLE_PATH = os.path.join(BASE_DIR, "data", "sample_kitchen.json")


def print_report(kitchen):
    cur = kitchen.currency
    print(f"{'Roll':<16}{'Cost':>10}{'Price':>10}{'Margin':>10}{'Food cost':>11}{'Can make':>10}")
    print("-" * 67)
    for name in sorted(kitchen.recipes, key=kitchen.food_cost_percent, reverse=True):
        r = kitchen.recipes[name]
        print(f"{name:<16}{kitchen.cost(name):>10,.0f}{r.sale_price:>10,.0f}{kitchen.margin(name):>10,.0f}"
              f"{kitchen.food_cost_percent(name):>10.1f}%{kitchen.max_portions(name):>10}")
    print(f"(amounts in {cur})")
    low = kitchen.low_stock()
    if low:
        print("\nLow stock:", ", ".join(f"{i.name} ({i.stock:g}{i.unit})" for i in low))


def main():
    parser = argparse.ArgumentParser(description="Sushi Tech Card Manager")
    parser.add_argument("--card", metavar="NAME", help="print a tech card and exit")
    parser.add_argument("--report", action="store_true", help="print the cost report and exit")
    parser.add_argument("--data", default=DATA_PATH, help="path to the JSON data file")
    args = parser.parse_args()

    try:
        kitchen = load_kitchen(args.data, SAMPLE_PATH)
        if args.card:
            print(tech_card_text(kitchen, args.card))
            return
        if args.report:
            print_report(kitchen)
            return
    except KitchenError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    from sushi_manager.gui import App  # imported here so CLI mode works without a display

    App(kitchen, args.data).mainloop()


if __name__ == "__main__":
    main()
