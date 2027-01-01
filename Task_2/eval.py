#!/usr/bin/env python3
"""Evaluation harness for FossLang -> Python 3 translation models.

Supports:
  - Zero-shot base model:  python eval.py --mode zero-shot
  - LoRA fine-tuned model: python eval.py --mode lora --adapter adapters/qwen-fosslang-lora

Default base model: Qwen/Qwen2.5-Coder-1.5B-Instruct
(also compatible with Qwen/Qwen2.5-Coder-0.5B-Instruct via --model).

Outputs:
  - Task_2/results/metrics.json      (preserves per-mode runs under "runs")
  - Task_2/results/predictions.json  (per-program predictions and unit-test results)
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_MODEL = "Qwen/Qwen2.5-Coder-1.5B-Instruct"
DEFAULT_TEST_FILE = SCRIPT_DIR / "data" / "test.json"
DEFAULT_OUTPUT_DIR = SCRIPT_DIR / "results"

# Used for zero-shot, training, LoRA evaluation and the CLI. It deliberately contains
# no FossLang grammar, as the task requires for the zero-shot baseline.
SYSTEM_PROMPT = "Translate FossLang programs to Python 3. Output only the Python code."

_FENCE_RE = re.compile(r"```(?:python3?|py)?\s*\n(.*?)```", re.DOTALL | re.IGNORECASE)

_RUNNER_CODE = r"""
import json, sys

payload = json.loads(sys.stdin.read())
code = payload["code"]
fn_name = payload["fn_name"]
tests = payload["tests"]

ns = {}
try:
    exec(code, ns)
except Exception as exc:
    print(json.dumps({
        "passed": False,
        "passed_count": 0,
        "total_count": len(tests),
        "error_type": type(exc).__name__,
        "error": f"Exec error: {exc}",
        "failed_test": None,
    }))
    sys.exit(0)

fn = ns.get(fn_name)
if not callable(fn):
    print(json.dumps({
        "passed": False,
        "passed_count": 0,
        "total_count": len(tests),
        "error_type": "MissingFunction",
        "error": f"Function '{fn_name}' not found",
        "failed_test": None,
    }))
    sys.exit(0)

passed_count = 0
for idx, tc in enumerate(tests):
    args = tc["args"]
    expected = tc["expected"]
    try:
        actual = fn(*args)
    except Exception as exc:
        print(json.dumps({
            "passed": False,
            "passed_count": passed_count,
            "total_count": len(tests),
            "error_type": type(exc).__name__,
            "error": f"Test #{idx} raised {type(exc).__name__}: {exc}",
            "failed_test": {"index": idx, "args": args, "expected": expected},
        }))
        sys.exit(0)

    if actual != expected:
        print(json.dumps({
            "passed": False,
            "passed_count": passed_count,
            "total_count": len(tests),
            "error_type": "AssertionError",
            "error": f"Test #{idx} mismatch for args={args}: expected={expected!r}, got={actual!r}",
            "failed_test": {"index": idx, "args": args, "expected": expected, "actual": actual},
        }))
        sys.exit(0)
    passed_count += 1

print(json.dumps({
    "passed": True,
    "passed_count": passed_count,
    "total_count": len(tests),
    "error_type": None,
    "error": None,
    "failed_test": None,
}))
"""


def strip_code_fences(text: str) -> str:
    """Extract Python code from markdown fences if present, otherwise trim cleanly."""
    cleaned = text.strip()
    match = _FENCE_RE.search(cleaned)
    if match:
        return match.group(1).strip()
    # Handle truncated/unclosed leading or trailing fences
    cleaned = re.sub(r"^```(?:python3?|py)?\s*\n?", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\n?```\s*$", "", cleaned)
    return cleaned.strip()


def check_syntax(python_code: str) -> tuple[bool, str | None]:
    """Check Python 3 syntax validity via ast.parse."""
    try:
        ast.parse(python_code)
        return True, None
    except SyntaxError as exc:
        return False, f"SyntaxError (line {exc.lineno}): {exc.msg}"


def run_unit_tests(
    python_code: str,
    fn_name: str,
    tests: list[dict[str, Any]],
    timeout: float = 2.0,
) -> dict[str, Any]:
    """Execute candidate Python code against all unit tests in an isolated subprocess."""
    payload = json.dumps({"code": python_code, "fn_name": fn_name, "tests": tests})
    try:
        proc = subprocess.run(
            [sys.executable, "-c", _RUNNER_CODE],
            input=payload,
            text=True,
            capture_output=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return {
            "passed": False,
            "passed_count": 0,
            "total_count": len(tests),
            "error_type": "TimeoutError",
            "error": f"Execution exceeded {timeout:.1f}s timeout",
            "failed_test": None,
        }

    if proc.returncode != 0 or not proc.stdout.strip():
        err_msg = (proc.stderr or proc.stdout or "Unknown subprocess failure").strip()
        return {
            "passed": False,
            "passed_count": 0,
            "total_count": len(tests),
            "error_type": "SubprocessError",
            "error": err_msg[:500],
            "failed_test": None,
        }

    try:
        return json.loads(proc.stdout.strip().splitlines()[-1])
    except json.JSONDecodeError as exc:
        return {
            "passed": False,
            "passed_count": 0,
            "total_count": len(tests),
            "error_type": "HarnessParseError",
            "error": f"Failed to parse runner output: {exc}",
            "failed_test": None,
        }


def build_messages(fosslang_code: str) -> list[dict[str, str]]:
    """Build chat messages for translation."""
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": f"Translate this FossLang program to Python 3:\n\n{fosslang_code.strip()}",
        },
    ]


def load_model_and_tokenizer(
    model_id: str,
    adapter_path: str | None = None,
    load_in_4bit: bool = False,
) -> tuple[Any, Any]:
    """Lazily load Hugging Face model/tokenizer and optional PEFT LoRA adapter."""
    try:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
    except ImportError as exc:
        raise RuntimeError(
            "Missing ML dependencies. Install Task_2/requirements.txt first "
            "(e.g. `pip install -r Task_2/requirements.txt`)."
        ) from exc

    tokenizer = AutoTokenizer.from_pretrained(model_id, trust_remote_code=False)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    model_kwargs: dict[str, Any] = {"trust_remote_code": False}
    if load_in_4bit:
        from transformers import BitsAndBytesConfig

        model_kwargs["quantization_config"] = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_use_double_quant=True,
            bnb_4bit_compute_dtype=torch.float16,
        )
        model_kwargs["device_map"] = "auto"
    elif torch.cuda.is_available():
        model_kwargs["torch_dtype"] = torch.float16
        model_kwargs["device_map"] = "auto"
    else:
        model_kwargs["torch_dtype"] = torch.float32

    model = AutoModelForCausalLM.from_pretrained(model_id, **model_kwargs)

    if adapter_path:
        try:
            from peft import PeftModel
        except ImportError as exc:
            raise RuntimeError(
                "Loading a LoRA adapter requires `peft`. Install Task_2/requirements.txt."
            ) from exc
        adapter_dir = Path(adapter_path)
        if not adapter_dir.exists():
            raise FileNotFoundError(f"Adapter path not found: {adapter_dir}")
        if not (adapter_dir / "adapter_config.json").is_file():
            raise FileNotFoundError(f"No adapter_config.json in {adapter_dir}: not a LoRA adapter")
        print(f"Loading LoRA adapter from {adapter_dir}...", file=sys.stderr)
        model = PeftModel.from_pretrained(model, str(adapter_dir))
        # LoRA B matrices start at zero. All zeros means no trained weights were loaded.
        lora_b = [p for n, p in model.named_parameters() if "lora_B" in n]
        if not any(p.abs().sum().item() > 0 for p in lora_b):
            raise RuntimeError("Adapter weights did not load (all LoRA B matrices are zero).")

    model.eval()
    return model, tokenizer


def generate_translation(
    model: Any,
    tokenizer: Any,
    fosslang_code: str,
    max_new_tokens: int = 256,
) -> str:
    """Generate raw Python translation for a single FossLang snippet."""
    import torch

    messages = build_messages(fosslang_code)
    if hasattr(tokenizer, "apply_chat_template") and tokenizer.chat_template:
        prompt_text = tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True,
        )
    else:
        prompt_text = (
            f"{SYSTEM_PROMPT}\n\n"
            f"FossLang:\n{fosslang_code.strip()}\n\nPython 3:\n"
        )

    inputs = tokenizer(prompt_text, return_tensors="pt")
    device = next(model.parameters()).device
    inputs = {k: v.to(device) for k, v in inputs.items()}
    prompt_len = inputs["input_ids"].shape[1]

    with torch.no_grad():
        output_ids = model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            do_sample=False,
            pad_token_id=tokenizer.pad_token_id,
            eos_token_id=tokenizer.eos_token_id,
        )

    generated_ids = output_ids[0][prompt_len:]
    return tokenizer.decode(generated_ids, skip_special_tokens=True)


def evaluate_predictions(
    test_items: list[dict[str, Any]],
    raw_outputs: list[str],
    timeout: float = 2.0,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Score stripped predictions for Syntax Validity Rate and Pass@1."""
    predictions: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []
    by_category: dict[str, dict[str, int]] = {}

    syntax_valid_total = 0
    pass_at_1_total = 0

    for item, raw_out in zip(test_items, raw_outputs):
        cleaned = strip_code_fences(raw_out)
        syntax_ok, syntax_err = check_syntax(cleaned)
        cat = item.get("category", "uncategorized")
        cat_stats = by_category.setdefault(cat, {"total": 0, "syntax_valid": 0, "pass_at_1": 0})
        cat_stats["total"] += 1

        if syntax_ok:
            syntax_valid_total += 1
            cat_stats["syntax_valid"] += 1
            test_result = run_unit_tests(
                python_code=cleaned,
                fn_name=item["fn_name"],
                tests=item["tests"],
                timeout=timeout,
            )
        else:
            test_result = {
                "passed": False,
                "passed_count": 0,
                "total_count": len(item["tests"]),
                "error_type": "SyntaxError",
                "error": syntax_err,
                "failed_test": None,
            }

        passed = bool(test_result["passed"])
        if passed:
            pass_at_1_total += 1
            cat_stats["pass_at_1"] += 1

        record = {
            "id": item.get("id", item["fn_name"]),
            "category": cat,
            "fn_name": item["fn_name"],
            "syntax_valid": syntax_ok,
            "passed": passed,
            "passed_tests": test_result["passed_count"],
            "total_tests": test_result["total_count"],
            "error_type": test_result["error_type"],
            "error": test_result["error"],
            "failed_test": test_result.get("failed_test"),
            "raw_output": raw_out,
            "predicted_python": cleaned,
        }
        predictions.append(record)

        if not passed:
            failures.append(
                {
                    "id": record["id"],
                    "category": cat,
                    "fn_name": item["fn_name"],
                    "syntax_valid": syntax_ok,
                    "error_type": record["error_type"],
                    "error": record["error"],
                    "failed_test": record["failed_test"],
                    "fosslang": item["fosslang"],
                    "reference_python": item["python"],
                    "predicted_python": cleaned,
                }
            )

    total = len(test_items)
    summary = {
        "total_programs": total,
        "syntax_valid_count": syntax_valid_total,
        "syntax_validity_rate": round(syntax_valid_total / total, 4) if total else 0.0,
        "pass_at_1_count": pass_at_1_total,
        "pass_at_1_rate": round(pass_at_1_total / total, 4) if total else 0.0,
        "by_category": by_category,
        "failure_samples": failures,
    }
    return summary, predictions


def _save_results(
    output_dir: Path,
    mode: str,
    model_id: str,
    adapter_path: str | None,
    test_file: Path,
    summary: dict[str, Any],
    predictions: list[dict[str, Any]],
    predictions_out: Path | None,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    metrics_path = output_dir / "metrics.json"

    existing: dict[str, Any] = {}
    if metrics_path.exists():
        try:
            existing = json.loads(metrics_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            existing = {}

    runs = existing.get("runs", {}) if isinstance(existing.get("runs"), dict) else {}
    run_payload = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "mode": mode,
        "model": model_id,
        "adapter": adapter_path,
        "test_file": test_file.name,
        **summary,
    }
    runs[mode] = run_payload

    metrics_doc = {
        "latest_mode": mode,
        "runs": runs,
    }
    metrics_path.write_text(json.dumps(metrics_doc, indent=2) + "\n", encoding="utf-8")

    pred_path = predictions_out or (output_dir / f"predictions_{mode}.json")
    pred_doc = {
        "mode": mode,
        "model": model_id,
        "adapter": adapter_path,
        "predictions": predictions,
    }
    pred_path.write_text(json.dumps(pred_doc, indent=2) + "\n", encoding="utf-8")

    print(f"Saved metrics -> {metrics_path}")
    print(f"Saved predictions -> {pred_path}")

    if {"zero-shot", "lora"} <= runs.keys():
        print("\n| Metric | Zero-shot | LoRA |\n| --- | --- | --- |")
        for label, key in (("Syntax validity", "syntax_valid"), ("Pass@1", "pass_at_1")):
            cells = [
                f"{r[key + '_count']}/{r['total_programs']}"
                for r in (runs["zero-shot"], runs["lora"])
            ]
            print(f"| {label} | {cells[0]} | {cells[1]} |")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate FossLang -> Python 3 translation models.")
    parser.add_argument(
        "--mode",
        choices=["zero-shot", "lora"],
        required=True,
        help="Evaluation mode: base model zero-shot or LoRA adapter.",
    )
    parser.add_argument(
        "--adapter",
        type=str,
        default=None,
        help="Path to PEFT LoRA adapter directory (required when --mode lora).",
    )
    parser.add_argument(
        "--model",
        type=str,
        default=DEFAULT_MODEL,
        help=f"Hugging Face model ID (default: {DEFAULT_MODEL}).",
    )
    parser.add_argument(
        "--test-file",
        type=Path,
        default=DEFAULT_TEST_FILE,
        help=f"Path to held-out test JSON (default: {DEFAULT_TEST_FILE}).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help=f"Directory for metrics.json and predictions.json (default: {DEFAULT_OUTPUT_DIR}).",
    )
    parser.add_argument(
        "--predictions-out",
        type=Path,
        default=None,
        help="Optional custom output path for predictions JSON.",
    )
    parser.add_argument(
        "--max-new-tokens",
        type=int,
        default=256,
        help="Maximum tokens to generate per program (default: 256).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=2.0,
        help="Per-program test execution timeout in seconds (default: 2.0).",
    )
    parser.add_argument(
        "--load-in-4bit",
        action="store_true",
        help="Load base model in 4-bit NF4 quantization (recommended on Colab T4).",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Optional limit on number of test programs to evaluate.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.mode == "lora" and not args.adapter:
        raise SystemExit("Error: --adapter <path> is required when --mode lora.")

    test_items = json.loads(args.test_file.read_text(encoding="utf-8"))
    if args.limit is not None:
        test_items = test_items[: args.limit]

    print(f"Loaded {len(test_items)} test programs from {args.test_file}")
    print(f"Mode: {args.mode} | Model: {args.model} | Adapter: {args.adapter or 'None'}")

    model, tokenizer = load_model_and_tokenizer(
        model_id=args.model,
        adapter_path=args.adapter if args.mode == "lora" else None,
        load_in_4bit=args.load_in_4bit,
    )

    raw_outputs: list[str] = []
    for idx, item in enumerate(test_items, start=1):
        print(f"[{idx}/{len(test_items)}] Translating {item['fn_name']}...", file=sys.stderr)
        raw_out = generate_translation(
            model=model,
            tokenizer=tokenizer,
            fosslang_code=item["fosslang"],
            max_new_tokens=args.max_new_tokens,
        )
        raw_outputs.append(raw_out)

    summary, predictions = evaluate_predictions(
        test_items=test_items,
        raw_outputs=raw_outputs,
        timeout=args.timeout,
    )

    print(
        f"\nResults ({args.mode}):\n"
        f"  Syntax Validity: {summary['syntax_valid_count']}/{summary['total_programs']} "
        f"({summary['syntax_validity_rate'] * 100:.1f}%)\n"
        f"  Pass@1:          {summary['pass_at_1_count']}/{summary['total_programs']} "
        f"({summary['pass_at_1_rate'] * 100:.1f}%)\n"
        f"  Failures:        {len(summary['failure_samples'])}"
    )

    _save_results(
        output_dir=args.output_dir,
        mode=args.mode,
        model_id=args.model,
        adapter_path=args.adapter if args.mode == "lora" else None,
        test_file=args.test_file,
        summary=summary,
        predictions=predictions,
        predictions_out=args.predictions_out,
    )


if __name__ == "__main__":
    main()
