#!/usr/bin/env python3
"""QLoRA fine-tuning for FossLang -> Python 3. Saves only the LoRA adapter.

    python train_lora.py            (needs a CUDA GPU, e.g. a Colab T4)
"""
import argparse
import json
from pathlib import Path

import torch
from datasets import Dataset
from peft import LoraConfig, prepare_model_for_kbit_training
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig, set_seed
from trl import SFTConfig, SFTTrainer

from eval import DEFAULT_MODEL, SCRIPT_DIR, build_messages

DEFAULT_ADAPTER = SCRIPT_DIR / "adapters" / "qwen-fosslang-lora"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--output", type=Path, default=DEFAULT_ADAPTER)
    parser.add_argument("--epochs", type=float, default=3)
    parser.add_argument("--no-4bit", action="store_true", help="for CPU smoke tests")
    args = parser.parse_args()
    set_seed(42)

    tokenizer = AutoTokenizer.from_pretrained(args.model)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    if args.no_4bit:
        model = AutoModelForCausalLM.from_pretrained(args.model)
    else:
        quant = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_use_double_quant=True,
            bnb_4bit_compute_dtype=torch.float16,
        )
        model = AutoModelForCausalLM.from_pretrained(
            args.model, quantization_config=quant, device_map="auto",
            torch_dtype=torch.float16,
        )
        model = prepare_model_for_kbit_training(model)

    # Same prompt as evaluation; loss is computed on the Python completion only.
    rows = json.loads((SCRIPT_DIR / "data" / "train.json").read_text(encoding="utf-8"))
    dataset = Dataset.from_list([
        {
            "prompt": build_messages(r["fosslang"]),
            "completion": [{"role": "assistant", "content": r["python"]}],
        }
        for r in rows
    ])

    trainer = SFTTrainer(
        model=model,
        processing_class=tokenizer,
        train_dataset=dataset,
        peft_config=LoraConfig(
            r=16, lora_alpha=32, lora_dropout=0.05, bias="none", task_type="CAUSAL_LM",
            target_modules=["q_proj", "k_proj", "v_proj", "o_proj",
                            "gate_proj", "up_proj", "down_proj"],
        ),
        args=SFTConfig(
            output_dir=str(SCRIPT_DIR / "adapters" / "checkpoints"),
            num_train_epochs=args.epochs,
            per_device_train_batch_size=4,
            gradient_accumulation_steps=2,
            learning_rate=2e-4,
            lr_scheduler_type="cosine",
            logging_steps=10,
            save_strategy="no",
            fp16=not args.no_4bit,
            bf16=False,
            use_cpu=args.no_4bit,
            report_to="none",
            seed=42,
        ),
    )
    trainer.train()
    trainer.save_model(str(args.output))  # PEFT model: writes adapter files only
    tokenizer.save_pretrained(str(args.output))

    if not (args.output / "adapter_model.safetensors").is_file():
        raise SystemExit("Training finished but no adapter file was written.")
    print(f"Adapter saved to {args.output}")


if __name__ == "__main__":
    main()
