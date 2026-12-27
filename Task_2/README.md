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
│   └── predictions.json  # Per-program raw outputs, stripped code, and test results
├── eval.py               # Zero-shot & LoRA evaluation harness (ast.parse + Pass@1)
├── generate_dataset.py   # Deterministic dataset generator (random.Random(42))
├── requirements.txt      # ML / LoRA / inference dependencies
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
python Task_2/eval.py --mode lora --adapter Task_2/adapters/qwen-fosslang-lora --load-in-4bit

# Optional smaller model
python Task_2/eval.py --mode zero-shot --model Qwen/Qwen2.5-Coder-0.5B-Instruct
```

Results are saved to `Task_2/results/metrics.json` (preserving both `zero-shot` and `lora` runs under `"runs"`) and `Task_2/results/predictions.json`.

### 4. Translate CLI

```bash
# Inline snippet
python Task_2/translate.py --code "fn add1(x) -> set y := x + 1; give y; end"

# From file with LoRA adapter
python Task_2/translate.py --file sample.fl --adapter Task_2/adapters/qwen-fosslang-lora

# Specify base model explicitly
python Task_2/translate.py --file sample.fl --model Qwen/Qwen2.5-Coder-0.5B-Instruct
```

## Zero-Shot vs. LoRA Comparison

*Populate after running `eval.py` in both modes on the 30 held-out programs in `Task_2/data/test.json`.*

| Metric | Zero-Shot (`Qwen2.5-Coder-1.5B-Instruct`) | LoRA Fine-Tuned | Delta |
| --- | :---: | :---: | :---: |
| Syntax Validity Rate (`ast.parse`) | _TBD_ / 30 (_TBD%_) | _TBD_ / 30 (_TBD%_) | _TBD_ |
| Pass@1 (all unit tests pass) | _TBD_ / 30 (_TBD%_) | _TBD_ / 30 (_TBD%_) | _TBD_ |
| Arithmetic & vars (5) | _TBD_ | _TBD_ | _TBD_ |
| 1-based lists & length (6) | _TBD_ | _TBD_ | _TBD_ |
| Conditionals (6) | _TBD_ | _TBD_ | _TBD_ |
| Inclusive loops (6) | _TBD_ | _TBD_ | _TBD_ |
| Compositional (7) | _TBD_ | _TBD_ | _TBD_ |

## Failure Case Analysis

*Document 2–3 representative failure cases from `Task_2/results/metrics.json` (`failure_samples`) after evaluation.*

### Failure Case 1: _`<fn_name>` — e.g., 1-based indexing off-by-one_
- **Mode:** _Zero-Shot / LoRA_
- **Error type:** _e.g., `AssertionError` / `IndexError`_
- **Root cause:** _Describe why the model failed (e.g., emitted `arr[i]` instead of `arr[i - 1]`)._
- **Fix / takeaway:** _How fine-tuning data or prompting addresses it._

### Failure Case 2: _`<fn_name>` — e.g., exclusive loop bound_
- **Mode:** _Zero-Shot / LoRA_
- **Error type:** _e.g., `AssertionError`_
- **Root cause:** _Describe why the model failed (e.g., emitted `range(a, b)` instead of `range(a, b + 1)`)._
- **Fix / takeaway:** _Note whether LoRA resolved the boundary condition._

### Failure Case 3: _`<fn_name>` — e.g., DSL syntax leak or nested conditional_
- **Mode:** _Zero-Shot / LoRA_
- **Error type:** _e.g., `SyntaxError`_
- **Root cause:** _Describe why the model failed (e.g., left `end` or `:=` token in output)._
- **Fix / takeaway:** _Note post-processing or training-set coverage adjustments._

## Fine-Tuning Hyperparameters

*Record the exact configuration used for your LoRA / QLoRA run.*

| Hyperparameter | Planned / Default Value | Final Value Used |
| --- | --- | --- |
| Base model | `Qwen/Qwen2.5-Coder-1.5B-Instruct` | _TBD_ |
| Quantization | 4-bit NF4 (`bitsandbytes`, double quant, fp16 compute) | _TBD_ |
| LoRA rank (`r`) / alpha | `16` / `32` | _TBD_ |
| LoRA dropout | `0.05` | _TBD_ |
| Target modules | `q_proj, k_proj, v_proj, o_proj, gate_proj, up_proj, down_proj` | _TBD_ |
| Learning rate / scheduler | `2e-4`, cosine, warmup `0.05` | _TBD_ |
| Batch size / grad accum | `4` / `4` (effective `16`) | _TBD_ |
| Epochs | `3` | _TBD_ |
| Max sequence length | `512` | _TBD_ |
| Random seed | `42` | _TBD_ |

## Colab T4 Notes

- **GPU / VRAM:** Google Colab free-tier NVIDIA T4 (15–16 GB VRAM).
- **4-bit QLoRA (`--load-in-4bit`):** Comfortably fits `Qwen/Qwen2.5-Coder-1.5B-Instruct` during both training and evaluation with plenty of headroom; `0.5B-Instruct` runs even faster in fp16 without quantization.
- **Training runtime:** With 400 short examples and 3 epochs on a T4, expect ~2–5 minutes of training.
- **Artifact handling:** Save only the PEFT adapter directory (`model.save_pretrained("Task_2/adapters/qwen-fosslang-lora")` and `tokenizer.save_pretrained(...)`) rather than merging full base weights. Download `Task_2/results/metrics.json` and `predictions.json` back into the repo.
- **Deterministic generation:** `eval.py` and `translate.py` use greedy decoding (`do_sample=False`) for reproducible Pass@1 evaluation.

## AI-Usage Disclosure

- **AI-assisted scaffolding:** Directory setup, `generate_dataset.py`, `eval.py`, `translate.py`, `requirements.txt`, and this starter `README.md` were created with AI assistance.
- **Manual review & execution:** Before submission, update this section to record what you personally reviewed, modified, trained on Colab T4, and verified (dataset checks, zero-shot vs. LoRA numbers, failure analysis, and CLI translation smoke tests).

## 4-Bit QLoRA Fine-Tuning (Qwen/Qwen2.5-Coder-1.5B-Instruct)

- **Notebook:** `Task_2/train_qlora.ipynb` (exported from `fosslang_qlora_t4.ipynb`), trained on a Google Colab T4 for **2 epochs / 50 steps**.
- **Training loss:** `1.192554` → `0.248471`.

### Evaluation Results (`Task_2/results/metrics.json`)

| Run | Syntax Validity (`ast.parse`) | Pass@1 (30 held-out programs) | Failures |
| --- | :---: | :---: | --- |
| Zero-shot baseline (`Qwen/Qwen2.5-Coder-1.5B-Instruct`) | `30/30` (`100.0%`) | `29/30` (`96.7%`) | `test_008` / `endpoint_diff_len` (`IndexError`: emitted `seq[last_idx]` instead of `seq[last_idx - 1]`) |
| 4-bit QLoRA checkpoint eval (`qwen2.5-coder-1.5b-qlora`) | `30/30` (`100.0%`) | `28/30` (`93.3%`) | `test_009` / `list_literal_middle` (`AssertionError: got 40, expected 30`); `test_010` / `weighted_first_three` (`AssertionError: got 13, expected 23`) |

- **Adapter loading note:** The checkpoint evaluation loaded **392 LoRA tensors** (`unexpected: 392`) from `/content/repo/Task_2/adapters/qwen2.5-coder-1.5b-qlora`.
- **Artifact handling:** `trl` saved a checkpoint containing `model.safetensors` (~1.7 GB) instead of PEFT-only `adapter_config.json` files, so `Task_2/adapters/` remains ignored in the root `.gitignore`.
