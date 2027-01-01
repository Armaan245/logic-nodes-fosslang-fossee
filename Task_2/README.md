# Task 2 — FossLang to Python 3 Translator

Screening submission workspace for **Task 2**: fine-tuning and evaluating a compact instruction-tuned code LLM (`Qwen/Qwen2.5-Coder-1.5B-Instruct` or `Qwen/Qwen2.5-Coder-0.5B-Instruct`) to translate **FossLang** programs into executable **Python 3**.

## Directory Structure

```text
Task_2/
├── adapters/             # Saved PEFT LoRA adapter checkpoints (ignored in .gitignore)
├── data/
│   ├── train.json        # 400 deterministic paired (fosslang, python) examples
│   └── test.json         # 30 held-out programs with unit tests (zero train overlap)
├── results/
│   ├── metrics.json      # Per-mode Syntax Validity & Pass@1 + failure samples
│   └── predictions_<mode>.json  # Per-program raw outputs, stripped code, and test results
├── eval.py               # Zero-shot & LoRA evaluation harness (ast.parse + Pass@1)
├── generate_dataset.py   # Deterministic dataset generator (random.Random(42))
├── requirements.txt      # ML / LoRA / inference dependencies
├── train_lora.py         # QLoRA training, saves the adapter only
├── train_qlora.ipynb     # Colab notebook that runs the whole pipeline
├── translate.py          # CLI translator (--file / --code, optional --adapter / --model)
└── README.md
```

> **Note on `adapters/`:** `Task_2/adapters/` is excluded via the root `.gitignore` to prevent committing large checkpoints or `*.safetensors` / `*.bin` weights. If you choose to publish only the lightweight LoRA adapter config/weights later, upload them via Hugging Face Hub or selectively un-ignore just the small adapter folder (`adapter_config.json`, `adapter_model.safetensors`, tokenizer files).

## FossLang Grammar Covered

| Construct | FossLang Syntax | Python 3 Translation |
| --- | --- | --- |
| Variables & arithmetic | `set x := a * 2 + b % 3;` | `x = a * 2 + b % 3` |
| Division | `set r := x / 2;` | `r = x / 2` |
| List literal | `list a := [10, 20, 30];` | `a = [10, 20, 30]` |
| 1-based indexing | `a@1`, `a@i`, `a@len(a)` | `a[0]`, `a[i - 1]`, `a[len(a) - 1]` |
| Length | `len(a)` | `len(a)` |
| Conditionals | `when (cond) do ... otherwise ... end` | `if cond: ... else: ...` |
| Inclusive loop | `loop i from a to b do ... end` | `for i in range(a, b + 1):` |
| Functions & return | `fn name(p1, p2) -> ... give expr; end` | `def name(p1, p2): ... return expr` |

## Quickstart

### 1. Generate & Verify Dataset (No GPU required)

```bash
python Task_2/generate_dataset.py
```

Uses `random.Random(42)` to deterministically generate:
- `Task_2/data/train.json` — 400 paired programs (`arithmetic_vars`, `lists_1based`, `conditionals`, `loops_functions`, `compositional`)
- `Task_2/data/test.json` — 30 held-out programs with `fn_name`, `fosslang`, `python`, and `tests: [{"args": [...], "expected": ...}]`

### 2. Install ML Dependencies (Colab T4 / GPU environment)

```bash
pip install -r Task_2/requirements.txt
```

### 3. Evaluate Zero-Shot vs. LoRA

```bash
# Zero-shot baseline (default: Qwen/Qwen2.5-Coder-1.5B-Instruct)
python Task_2/eval.py --mode zero-shot --load-in-4bit

# LoRA fine-tuned model
python Task_2/train_lora.py
python Task_2/eval.py --mode lora --adapter Task_2/adapters/qwen-fosslang-lora --load-in-4bit

# Optional smaller model
python Task_2/eval.py --mode zero-shot --model Qwen/Qwen2.5-Coder-0.5B-Instruct
```

Results are saved to `Task_2/results/metrics.json` (preserving both `zero-shot` and `lora` runs under `"runs"`) and `Task_2/results/predictions_<mode>.json`.

### 4. Translate CLI

```bash
# Inline snippet
python Task_2/translate.py --code "fn add1(x) -> set y := x + 1; give y; end"

# From file with LoRA adapter
python Task_2/translate.py --file sample.fl --adapter Task_2/adapters/qwen-fosslang-lora

# Specify base model explicitly
python Task_2/translate.py --file sample.fl --model Qwen/Qwen2.5-Coder-0.5B-Instruct
```

## Approach (Option A: QLoRA)

The same short prompt, with no FossLang grammar, is used for the zero-shot baseline, training, evaluation and the CLI, so the only difference between the two runs is the adapter.

| Setting | Value |
| --- | --- |
| Base model | `Qwen/Qwen2.5-Coder-1.5B-Instruct` |
| Quantization | 4-bit NF4, double quant, fp16 compute |
| LoRA r / alpha / dropout | 16 / 32 / 0.05 |
| Target modules | q, k, v, o, gate, up, down projections |
| Learning rate / scheduler | 2e-4, cosine |
| Batch size / grad accumulation | 4 / 2 |
| Epochs / seed | 3 / 42 |

## Zero-Shot vs. Taught Model

_Fill in from the table printed by `eval.py` after both runs._

## Failure Cases

_Fill in 2-3 cases from `failure_samples` in `results/metrics.json`._

## AI-Usage Disclosure

- The directory setup, `generate_dataset.py`, `eval.py`, `translate.py`, `requirements.txt` and the starter README were created with AI assistance.
- `train_lora.py`, `train_qlora.ipynb`, and the prompt, adapter-loading and results-saving changes in `eval.py` were written by Claude.
- _Add what you reviewed, ran and changed yourself._
