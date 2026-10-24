import argparse
import os
import pandas as pd
import torch
from datasets import Dataset
from transformers import (
    AutoTokenizer,
    AutoModelForSeq2SeqLM,
    Seq2SeqTrainer,
    Seq2SeqTrainingArguments,
    DataCollatorForSeq2Seq,
)

def load_parallel_dataset(csv_path: str):
    df = pd.read_csv(csv_path)
    # Support multiple column conventions
    col_map = {}
    if "en" in df.columns and "kbo" in df.columns:
        col_map = {"en": "source", "kbo": "target"}
    elif "source_text" in df.columns and "target_text" in df.columns:
        col_map = {"source_text": "source", "target_text": "target"}
    elif "english" in df.columns and "kalabari" in df.columns:
        col_map = {"english": "source", "kalabari": "target"}
    else:
        raise ValueError(f"Parallel CSV requires ('en', 'kbo') or ('source_text', 'target_text'). Found: {df.columns.tolist()}")

    df = df.rename(columns=col_map).dropna(subset=["source", "target"])
    df["source"] = df["source"].astype(str).str.strip()
    df["target"] = df["target"].astype(str).str.strip()
    df = df[df["source"].ne("") & df["target"].ne("")]
    return Dataset.from_pandas(df[["source", "target"]], preserve_index=False)

def main():
    p = argparse.ArgumentParser(description="Fine-tune NLLB-200 for English <-> Kalabari Translation")
    p.add_argument("--train-csv", required=True, help="Parallel CSV for training")
    p.add_argument("--validation-csv", required=True, help="Parallel CSV for validation")
    p.add_argument("--base-model", default="facebook/nllb-200-distilled-600M", help="Base NLLB model")
    p.add_argument("--output-dir", default="models/kalabari_translation", help="Directory to save fine-tuned model")
    p.add_argument("--epochs", type=int, default=10, help="Training epochs")
    p.add_argument("--batch-size", type=int, default=8, help="Batch size")
    p.add_argument("--learning-rate", type=float, default=5e-5, help="Learning rate")
    p.add_argument("--src-lang", default="eng_Latn", help="NLLB source language code")
    p.add_argument("--tgt-lang", default="kbo_Latn", help="NLLB target language code")
    args = p.parse_args()

    print(f"--- Kalabari NMT Translation Fine-Tuning ---")
    print(f"Base: {args.base_model} | Output: {args.output_dir}")

    tokenizer = AutoTokenizer.from_pretrained(args.base_model, src_lang=args.src_lang, tgt_lang=args.tgt_lang)
    model = AutoModelForSeq2SeqLM.from_pretrained(args.base_model)

    train_ds = load_parallel_dataset(args.train_csv)
    valid_ds = load_parallel_dataset(args.validation_csv)

    def preprocess(examples):
        inputs = [text for text in examples["source"]]
        targets = [text for text in examples["target"]]
        model_inputs = tokenizer(inputs, max_length=128, truncation=True)
        labels = tokenizer(text_target=targets, max_length=128, truncation=True)
        model_inputs["labels"] = labels["input_ids"]
        return model_inputs

    train_tokenized = train_ds.map(preprocess, batched=True, remove_columns=train_ds.column_names)
    valid_tokenized = valid_ds.map(preprocess, batched=True, remove_columns=valid_ds.column_names)

    collator = DataCollatorForSeq2Seq(tokenizer, model=model)

    training_args = Seq2SeqTrainingArguments(
        output_dir=args.output_dir,
        per_device_train_batch_size=args.batch_size,
        per_device_eval_batch_size=args.batch_size,
        gradient_accumulation_steps=2,
        learning_rate=args.learning_rate,
        num_train_epochs=args.epochs,
        fp16=torch.cuda.is_available(),
        eval_strategy="epoch",
        save_strategy="epoch",
        logging_steps=10,
        save_total_limit=2,
        load_best_model_at_end=True,
        metric_for_best_model="eval_loss",
        greater_is_better=False,
        report_to="none",
    )

    trainer = Seq2SeqTrainer(
        model=model,
        args=training_args,
        train_dataset=train_tokenized,
        eval_dataset=valid_tokenized,
        data_collator=collator,
        tokenizer=tokenizer,
    )

    print("Training NLLB model on Kalabari dataset...")
    trainer.train()

    print(f"Saving fine-tuned Kalabari translation model to {args.output_dir}...")
    trainer.save_model(args.output_dir)
    tokenizer.save_pretrained(args.output_dir)
    print("Kalabari translation model fine-tuning complete!")

if __name__ == "__main__":
    main()
