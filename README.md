# 🍣 Sushi Tech Card Manager

A desktop application for a small sushi bar. It keeps **tech cards** (recipe cards with exact ingredient amounts) for every roll, calculates the **cost and margin** of each roll, tracks **ingredient stock**, and subtracts stock automatically when rolls are produced.

Built in Python with Tkinter as the final project for *Computer Programming* at Korea University (Fall 2026).

![Tech card screen](docs/screenshots/02_tech_card.png)

## The problem

In a small family sushi bar, recipes, prices and stock usually live in a notebook or in someone's head. That causes three problems:

1. **Nobody knows the real cost of a roll.** When salmon gets more expensive, the menu price stays the same and the margin quietly disappears.
2. **Rolls come out different every time**, because there is no single written standard for how much of each ingredient goes in.
3. **Ingredients run out during service**, because nobody tracks how much is used.

This app solves all three in one place.

## Features

| Feature | What it does |
|---|---|
| Ingredients | Add, edit, delete ingredients with unit (g / ml / pcs), price per unit, stock and minimum stock. Low-stock rows are highlighted red. |
| Tech cards | Each roll has ingredients per portion, number of pieces, sale price and preparation steps. The app shows the cost of every line and its share of the total. |
| Cost & margin | Cost per portion, margin and **food cost %** (cost ÷ price). Colour-coded: green < 30 %, orange 30–35 %, red > 35 %. |
| Production | "Make N portions": checks stock first, then subtracts all ingredients at once (all-or-nothing). Shows how many portions you can make right now. Keeps a production log. |
| Cost report | Table of all rolls sorted by food cost + a bar chart drawn on a Tk canvas. Export to CSV (opens in Excel). |
| Export | Print-ready tech card as a `.txt` file. |
| Safe storage | All data is saved to `data/kitchen.json` after every change, using a temp file + atomic replace so the file is never half-written. |
| Terminal mode | `--report` and `--card NAME` print results without opening the window. |

## Installation

Requires **Python 3.9+** with Tkinter (included in the standard Python installer on Windows and macOS).
No external libraries are needed.

```bash
git clone https://github.com/<your-username>/sushi-techcard.git
cd sushi-techcard
pip install -r requirements.txt   # nothing to install, kept for completeness
```

On Linux, if Tkinter is missing: `sudo apt install python3-tk`.

## Running

```bash
python main.py                      # open the app
python main.py --report             # print the cost report in the terminal
python main.py --card "California"  # print one tech card
python -m unittest -v               # run the 16 unit tests
```

On first start the app copies `data/sample_kitchen.json` (15 ingredients, 6 rolls) to `data/kitchen.json`. Delete `data/kitchen.json` to reset to the demo data.

## Project structure

```
sushi-techcard/
├── main.py                    # entry point (GUI or terminal mode)
├── sushi_manager/
│   ├── models.py              # Ingredient, Recipe, Kitchen classes + business logic
│   ├── errors.py              # custom exception hierarchy
│   ├── storage.py             # JSON load / save with error handling
│   ├── export.py              # TXT tech card and CSV report export
│   └── gui.py                 # Tkinter interface (4 tabs + recipe dialog)
├── data/sample_kitchen.json   # sample dataset
├── tests/test_models.py       # unit tests (unittest)
└── docs/
    ├── screenshots/           # screenshots of every screen
    └── sample_output/         # example exported files
```

### How the parts connect

```
 GUI (gui.py)  ──calls──▶  Kitchen (models.py)  ──uses──▶  Ingredient, Recipe
      │                          │
      │ on every change          │ raises KitchenError subclasses
      ▼                          ▼
 storage.py ──▶ kitchen.json   GUI catches them and shows a message box
```

The GUI never does calculations itself. All rules (cost, stock checks, validation) live in `models.py`, which is why they can be tested without opening a window.

## Course concepts used

| Concept | Where |
|---|---|
| Object-oriented programming | `Ingredient`, `Recipe`, `Kitchen` classes; each GUI tab is a class inheriting from `ttk.Frame`; `App` inherits from `tk.Tk` |
| Data structures | dicts for fast lookup by name (`kitchen.ingredients`, `recipe.items`), lists for steps and the production log |
| Functions & modules | code split into 5 modules inside the `sushi_manager` package |
| File handling | JSON read/write, TXT and CSV export, atomic save with `os.replace` |
| Exception handling | custom hierarchy in `errors.py` (`ValidationError`, `InsufficientStockError`, `StorageError`, …), caught in one place in the GUI (`App.run`) |
| Testing | 16 unit tests with `unittest` |

## Screenshots

| | |
|---|---|
| ![Ingredients](docs/screenshots/01_ingredients.png) | ![Production](docs/screenshots/03_production.png) |
| ![Cost report](docs/screenshots/04_cost_report.png) | ![Edit dialog](docs/screenshots/05_edit_dialog.png) |

## Acknowledgements

- Python standard library only: `tkinter`, `json`, `csv`, `argparse`, `unittest`.
- Ingredient prices in the sample data are approximate and for demonstration only.
- The 25–35 % food-cost target is a common restaurant industry rule of thumb.
- AI assistant (Claude, Anthropic) was used to help draft structure and documentation; all code was reviewed, drafter, tested and understood by the author.

## Author

Chase — solo project.
