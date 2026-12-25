# FOSSEE OpenFOAM GUI Screening

Submission repository for the FOSSEE OpenFOAM GUI screening tasks, organized so both tasks live cleanly side by side.

## Directory Layout

```text
.
├── .gitignore
├── README.md
├── Task_1/                 # PyQt6 Logic Nodes visual circuit editor
│   ├── evaluator.py        # DFS circuit evaluator with cycle detection
│   ├── main.py             # Main window, menus, tabs, JSON I/O, undo/redo, clipboard, themes
│   ├── node_editor.py      # QGraphicsScene / QGraphicsView canvas, drag-drop, wiring, .txt export
│   ├── nodes.py            # NodeItem & cubic Bezier EdgeItem graphics items
│   ├── requirements.txt    # Pinned PyQt6 dependencies
│   ├── samples/            # Sample circuit files (optional)
│   └── themes.py           # Dark and Light QSS stylesheets
└── Task_2/                 # FossLang translator (placeholder — not started yet)
    └── README.md
```

## Task 1 — Logic Nodes (PyQt6)

### Environment Setup

Verify dependencies match `Task_1/requirements.txt`:

```text
PyQt6==6.12.2
PyQt6-Qt6==6.12.1
PyQt6_sip==13.13.2
```

To set up a fresh virtual environment inside `Task_1/`:

```bash
cd Task_1
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### Run

From inside `Task_1/` (using the venv directly or after activating it):

```bash
./venv/bin/python main.py
```

If your virtual environment is located at the repository root instead:

```bash
./venv/bin/python Task_1/main.py
```

### Key Implemented Features

- **Tabbed editor:** Multiple closable circuit tabs via `QTabWidget` (`File → New`, `Ctrl+N`).
- **Drag-and-drop node palette:** Left dock with `Input`, `AND`, `OR`, `NOT`, `NAND`, `NOR`, `XOR`, `XNOR`, `Output`, and `Write Output` nodes.
- **Cubic Bezier wiring:** Drag from an amber output socket to a blue input socket (`QPainterPath.cubicTo`), blocking self-connections and duplicate incoming wires on the same input pin.
- **Click-to-toggle inputs:** Left-clicking an `Input` node flips its value between `0` and `1` and re-evaluates the circuit.
- **DFS evaluation with cycle detection:** Recursive memoized DFS computes gate outputs in real time and marks cyclic paths with `ERR: LOOP` (and unconnected inputs with `Pin: --`).
- **`Write Output` `.txt` export:** Double-clicking a `Write Output` node opens a save dialog and writes `<node_id> (Write Output): <status>` to a `.txt` file.
- **JSON save/load:** `File → Save` and `File → Open` serialize and restore circuit nodes, positions, values, and edges.
- **Undo/redo:** Per-tab snapshot history accessible from `Edit → Undo` / `Edit → Redo`.
- **Cut / Copy / Paste / Delete:** Selection editing with remapped node IDs on paste (`Edit` menu and standard shortcuts including `Delete`/`Backspace`).
- **Dark / Light theme sync:** `Window → Dark Theme` and `Window → Light Theme` switch QSS stylesheets and synchronize canvas background and grid colors across all open tabs.

## Task 2 — FossLang Translator

Not started yet. See [`Task_2/README.md`](Task_2/README.md).

## AI-Usage Disclosure

- **AI-assisted:** Environment troubleshooting, repository reorganization (`Task_1/` and `Task_2/` layout), `.gitignore`, README documentation drafting, and Git setup assistance.
- **Application code (`Task_1/*.py`):** Developed interactively with AI assistance during drafting/debugging; please update this section before final submission to specify which components were written directly vs. AI-assisted and how you personally reviewed and tested each feature (wiring, cycle detection, JSON save/load, export, theme switching).
- **Manual verification:** `Task_1/requirements.txt` was checked against `pip freeze` in the local `venv`, and `PyQt6.QtWidgets` import and module syntax were verified locally.
