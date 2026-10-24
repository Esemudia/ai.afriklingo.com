import argparse
import os
import shutil
import pandas as pd
import torch
from datasets import Dataset, Audio
from transformers import (
    WhisperProcessor,
    WhisperForConditionalGeneration,
    Seq2SeqTrainer,
    Seq2SeqTrainingArguments,
)

def load_ds(csv_path):
    df = pd.read_csv(csv_path)
    if not {"audio_path", "text"}.issubset(df.columns):
        raise ValueError(f"CSV requires 'audio_path' and 'text' columns. Found: {df.columns.tolist()}")
    
    # Verify files exist
    valid_rows = []
    for _, row in df.iterrows():
        if os.path.exists(str(row["audio_path"])):
            valid_rows.append(row)
    
    if len(valid_rows) == 0:
        raise ValueError(f"No valid audio files found in {csv_path}")

    cleaned_df = pd.DataFrame(valid_rows)
    ds = Dataset.from_pandas(
        cleaned_df[["audio_path", "text"]].rename(columns={"audio_path": "audio"}),
        preserve_index=False
    )
    return ds.cast_column("audio", Audio(sampling_rate=16000))

def compute_metrics_builder(processor):
    import evaluate
    try:
        wer_metric = evaluate.load("wer")
    except Exception:
        wer_metric = None

    def compute_metrics(pred):
        pred_ids = pred.predictions
        label_ids = pred.label_ids

        # Replace -100 with pad token id
        label_ids[label_ids == -100] = processor.tokenizer.pad_token_id

        pred_str = processor.tokenizer.batch_decode(pred_ids, skip_special_tokens=True)
        label_str = processor.tokenizer.batch_decode(label_ids, skip_special_tokens=True)

        if wer_metric is not None:
            wer = 100 * wer_metric.compute(predictions=pred_str, references=label_str)
            return {"wer": wer}
        return {}

    return compute_metrics

def export_to_ctranslate2(model_dir: str, ct2_output_dir: str, quantization: str = "int8"):
    """Converts trained Whisper checkpoint to CTranslate2 for ultra-fast Contabo CPU inference."""
    print(f"\n[Export] Converting {model_dir} to CTranslate2 ({quantization}) at {ct2_output_dir}...")
    try:
        import ctranslate2
        converter = ctranslate2.converters.TransformersConverter(model_dir)
        converter.convert(ct2_output_dir, quantization=quantization, force=True)
        print(f"[Export] CTranslate2 model ready for faster-whisper on Contabo VPS: {ct2_output_dir}")
    except Exception as e:
        print(f"[Export Warning] CTranslate2 conversion failed: {e}. PyTorch model remains saved.")

def main():
    p = argparse.ArgumentParser(description="Fine-tune Whisper foundation model for Kalabari Speech-to-Text")
    p.add_argument("--train-csv", required=True, help="Path to train.csv manifest")
    p.add_argument("--validation-csv", required=True, help="Path to validation.csv manifest")
    p.add_argument("--model-name", default="openai/whisper-small", help="Pre-trained foundation model (openai/whisper-tiny, whisper-base, whisper-small)")
    p.add_argument("--output-dir", default="models/kalabari_stt", help="Directory to save fine-tuned model")
    p.add_argument("--epochs", type=int, default=5, help="Number of training epochs")
    p.add_argument("--batch-size", type=int, default=4, help="Batch size per device")
    p.add_argument("--learning-rate", type=float, default=1e-5, help="Learning rate")
    p.add_argument("--use-lora", action="store_true", help="Use PEFT LoRA (much lower RAM/VRAM consumption)")
    p.add_argument("--export-ct2", action="store_true", default=True, help="Export to CTranslate2 int8 for Contabo CPU")
    args = p.parse_args()

    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"--- Kalabari STT Fine-Tuning ---")
    print(f"Base model: {args.model_name}")
    print(f"Hardware: {device.upper()} ({torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'Contabo / System CPU'})")
    print(f"Output directory: {args.output_dir}")

    processor = WhisperProcessor.from_pretrained(args.model_name)
    model = WhisperForConditionalGeneration.from_pretrained(args.model_name)

    # Disable forced language tokens for low-resource languages
    model.config.forced_decoder_ids = None
    model.config.suppress_tokens = []
    model.generation_config.language = None
    model.generation_config.task = "transcribe"

    if args.use_lora:
        try:
            from peft import LoraConfig, get_peft_model
            peft_config = LoraConfig(
                r=32,
                lora_alpha=64,
                target_modules=["q_proj", "v_proj"],
                lora_dropout=0.05,
                bias="none",
            )
            model = get_peft_model(model, peft_config)
            model.print_trainable_parameters()
        except ImportError:
            print("PEFT package not installed. Proceeding with standard fine-tuning.")

    train_ds = load_ds(args.train_csv)
    valid_ds = load_ds(args.validation_csv)

    def prep_batch(ex):
        aud = ex["audio"]
        feat = processor.feature_extractor(aud["array"], sampling_rate=aud["sampling_rate"]).input_features[0]
        labels = processor.tokenizer(ex["text"]).input_ids
        return {"input_features": feat, "labels": labels}

    print("Preprocessing audio datasets...")
    train_ds = train_ds.map(prep_batch, remove_columns=train_ds.column_names)
    valid_ds = valid_ds.map(prep_batch, remove_columns=valid_ds.column_names)

    def collate_fn(items):
        batch = processor.feature_extractor.pad([{"input_features": x["input_features"]} for x in items], return_tensors="pt")
        labs = processor.tokenizer.pad([{"input_ids": x["labels"]} for x in items], return_tensors="pt")
        labels = labs["input_ids"].masked_fill(labs["attention_mask"].ne(1), -100)
        if (labels[:, 0] == processor.tokenizer.bos_token_id).all().item():
            labels = labels[:, 1:]
        batch["labels"] = labels
        return batch

    training_args = Seq2SeqTrainingArguments(
        output_dir=args.output_dir,
        per_device_train_batch_size=args.batch_size,
        per_device_eval_batch_size=args.batch_size,
        gradient_accumulation_steps=4,
        learning_rate=args.learning_rate,
        warmup_steps=50,
        num_train_epochs=args.epochs,
        fp16=torch.cuda.is_available(),
        eval_strategy="epoch",
        save_strategy="epoch",
        logging_steps=10,
        predict_with_generate=True,
        generation_max_length=225,
        save_total_limit=2,
        report_to="none",
        load_best_model_at_end=True,
        metric_for_best_model="eval_loss",
        greater_is_better=False,
    )

    trainer = Seq2SeqTrainer(
        model=model,
        args=training_args,
        train_dataset=train_ds,
        eval_dataset=valid_ds,
        data_collator=collate_fn,
        processing_class=processor,
    )

    print("Starting training...")
    trainer.train()

    print(f"Saving fine-tuned Kalabari STT model to {args.output_dir}...")
    trainer.save_model(args.output_dir)
    processor.save_pretrained(args.output_dir)

    if args.export_ct2:
        ct2_dir = os.path.join(args.output_dir, "ctranslate2_int8")
        export_to_ctranslate2(args.output_dir, ct2_dir, quantization="int8")

    print("\nTraining complete! Your Kalabari STT model is ready for Contabo VPS deployment.")

if __name__ == "__main__":
    main()
