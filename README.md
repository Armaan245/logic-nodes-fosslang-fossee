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
└── Task_2/                 # FossLang-to-Python translator (4-bit QLoRA fine-tuning)
    ├── README.md
    ├── train_qlora.ipynb   # Colab T4 QLoRA training & evaluation notebook
    ├── results/            # Evaluation metrics and predictions
    └── adapters/           # Ignored in Git; full checkpoint shards from trl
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

Fine-tuned `Qwen/Qwen2.5-Coder-1.5B-Instruct` using **4-bit QLoRA** on a Google Colab T4 GPU (**2 epochs / 50 steps**; training loss `1.192554` → `0.248471`). See [`Task_2/README.md`](Task_2/README.md) for full details, scripts, and reproduction steps.

| Run | Syntax Valid | Pass@1 | Failures / Notes |
| --- | :---: | :---: | --- |
| Zero-shot baseline | `30/30 (100.0%)` | `29/30 (96.7%)` | 1 failure: `test_008` (`endpoint_diff_len`, `IndexError`) |
| 4-bit QLoRA checkpoint eval | `30/30 (100.0%)` | `28/30 (93.3%)` | 2 failures: `test_009`, `test_010` (392 LoRA tensors loaded, `unexpected: 392`) |

> **Artifact note:** `trl` emitted full checkpoint shards (`model.safetensors`, ~1.7 GB) rather than PEFT-only `adapter_config.json` files, so `Task_2/adapters/` remains ignored in Git via `.gitignore`.

## AI-Usage Disclosure

- **AI-assisted:** Environment troubleshooting, repository reorganization (`Task_1/` and `Task_2/` layout), `.gitignore`, README documentation drafting, Git setup assistance, and Colab QLoRA debugging/evaluation and drafting for `Task_2/train_qlora.ipynb`.
- **Application code (`Task_1/*.py`):** Developed interactively with AI assistance during drafting/debugging; please update this section before final submission to specify which components were written directly vs. AI-assisted and how you personally reviewed and tested each feature (wiring, cycle detection, JSON save/load, export, theme switching).
- **Manual verification:** `Task_1/requirements.txt` was checked against `pip freeze` in the local `venv`, and `PyQt6.QtWidgets` import and module syntax were verified locally. For `Task_2`, `Task_2/results/metrics.json`, `Task_2/results/predictions.json`, and `Task_2/train_qlora.ipynb` were manually verified as synced and present in the repo.
