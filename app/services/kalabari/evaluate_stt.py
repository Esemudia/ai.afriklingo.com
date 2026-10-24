import argparse
import pandas as pd
import librosa
import torch
from jiwer import wer, cer
from transformers import WhisperProcessor, WhisperForConditionalGeneration

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--csv", required=True)
    p.add_argument("--model-dir", required=True)
    a=p.parse_args()
    df=pd.read_csv(a.csv)
    device="cuda" if torch.cuda.is_available() else "cpu"
    proc=WhisperProcessor.from_pretrained(a.model_dir)
    model=WhisperForConditionalGeneration.from_pretrained(a.model_dir).to(device).eval()
    refs=[]; hyps=[]
    for _,r in df.iterrows():
        wav,sr=librosa.load(r["audio_path"],sr=16000,mono=True)
        inp=proc(wav,sampling_rate=sr,return_tensors="pt")
        with torch.inference_mode():
            ids=model.generate(inp.input_features.to(device),max_new_tokens=225)
        pred=proc.batch_decode(ids,skip_special_tokens=True)[0].strip()
        refs.append(str(r["text"]).strip()); hyps.append(pred)
        print("REF:",refs[-1],"\nHYP:",pred,"\n")
    print("WER:",wer(refs,hyps))
    print("CER:",cer(refs,hyps))
if __name__=="__main__":
    main()
