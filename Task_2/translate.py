#!/usr/bin/env python3
"""CLI translator for converting FossLang code to Python 3.

Examples:
  python translate.py --code "fn add1(x) -> set y := x + 1; give y; end"
  python translate.py --file example.fl --adapter adapters/qwen-fosslang-lora
  python translate.py --file example.fl --model Qwen/Qwen2.5-Coder-0.5B-Instruct
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from eval import (
    DEFAULT_MODEL,
    generate_translation,
    load_model_and_tokenizer,
    strip_code_fences,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Translate FossLang source to Python 3.")
    input_group = parser.add_mutually_exclusive_group(required=True)
    input_group.add_argument(
        "--file",
        type=Path,
        help="Path to a file containing FossLang source code.",
    )
    input_group.add_argument(
        "--code",
        type=str,
        help="Inline FossLang snippet to translate.",
    )
    parser.add_argument(
        "--adapter",
        type=str,
        default=None,
        help="Optional path to a PEFT LoRA adapter directory.",
    )
    parser.add_argument(
        "--model",
        type=str,
        default=DEFAULT_MODEL,
        help=f"Hugging Face base model ID (default: {DEFAULT_MODEL}).",
    )
    parser.add_argument(
        "--max-new-tokens",
        type=int,
        default=256,
        help="Maximum tokens to generate (default: 256).",
    )
    parser.add_argument(
        "--load-in-4bit",
        action="store_true",
        help="Load base model in 4-bit NF4 quantization (for GPUs with limited VRAM).",
    )
    parser.add_argument(
        "--raw",
        action="store_true",
        help="Print raw model output without stripping markdown code fences.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.file is not None:
        if not args.file.exists():
            raise SystemExit(f"Error: input file not found: {args.file}")
        source = args.file.read_text(encoding="utf-8")
    else:
        source = args.code

    if not source.strip():
        raise SystemExit("Error: FossLang input is empty.")

    model, tokenizer = load_model_and_tokenizer(
        model_id=args.model,
        adapter_path=args.adapter,
        load_in_4bit=args.load_in_4bit,
    )
    raw_output = generate_translation(
        model=model,
        tokenizer=tokenizer,
        fosslang_code=source,
        max_new_tokens=args.max_new_tokens,
    )
    output = raw_output.strip() if args.raw else strip_code_fences(raw_output)
    print(output)


if __name__ == "__main__":
    main()
