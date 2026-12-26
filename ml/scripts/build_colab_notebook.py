"""Generates ml/notebooks/scamguard_train_v2_colab.ipynb (kept as code so the notebook stays reviewable)."""

import json
from pathlib import Path

cells: list[tuple[str, str]] = []
md = lambda s: cells.append(("markdown", s))  # noqa: E731
code = lambda s: cells.append(("code", s))  # noqa: E731

md("""# ScamGuard v2: language-matched narrative classifier (Colab)

**Why this exists.** In the v1 data ~99% of disinformation rows are *English* text tagged `ro`/`ru`, while benign rows are
genuine Romanian/Russian news. A model can reach ~100% binary accuracy by detecting "is it English?" (see the audit cell).
This notebook (1) proves that, (2) machine-translates the English disinformation rows into their tagged language
(MarianMT) so classes share the same languages, (3) fine-tunes `xlm-roberta-base` with class weights and early stopping,
and (4) reports metrics on the only **honest** test sets: `gold` and the hand-labelled Telegram set.

**Runtime:** Runtime > Change runtime type > GPU (T4 is enough, about 40 to 60 minutes because about 8,000 rows are translated).
**Input:** the 7 files in `ml/colab_upload/files/` (or the zip), built locally with `python ml/scripts/build_v2_dataset.py` then `python ml/scripts/pack_colab_data.py` (upload it when asked).
**Caveat:** translated text is still not real Telegram text. Treat results on `telegram_labeled_400` as the truth.""")

code("""!pip install -q "transformers>=4.40" accelerate sentencepiece sacremoses scikit-learn pyyaml""")

code("""import zipfile, json, os, random, re, time
from collections import Counter
from pathlib import Path
from google.colab import files

if not Path('data/pool_all.jsonl').exists():
    print('Select ALL files from ml/colab_upload/files (7 files, no zip needed).'); up = files.upload()
    Path('data').mkdir(exist_ok=True)
    for name in up:
        if name.endswith('.zip'):
            with zipfile.ZipFile(name) as z: z.extractall('.')
        elif name.endswith('.jsonl'):
            os.replace(name, f'data/{name}')
import sys; sys.path.insert(0, '.')
import audit_language_confound as audit
import metrics_v2

def load(name):
    p = Path('data') / f'{name}.jsonl'
    return [json.loads(l) for l in p.open(encoding='utf-8') if l.strip()] if p.exists() else []

POOL = load('pool_all')                         # v2 pool: every row has split/primary_label/label_quality; some need translation
CACHE = {r['id']: r for r in load('translations')}   # translations already done locally
EVAL = {n: load(n) for n in ['gold', 'telegram_labeled_400', 'telegram_llm_labeled_150']}
print(len(POOL), 'pool rows;', sum(r.get('needs_translation', False) for r in POOL), 'need translation;', len(CACHE), 'cached')""")

md("## 1. Audit (v1 shortcut) and what the v2 pool looks like")
code("""print(Counter((r['split'], r['primary_label']) for r in POOL if r['split'] == 'train'))
print(Counter(r['label_quality'] for r in POOL))
print('Rows by detected language of the *current* text:', Counter(audit.detect_language(r['text']) for r in POOL))""")

md("""## 2. Translate English rows into their tagged language (MarianMT)
Rows detected as English but tagged `ro`/`ru` become real Romanian/Russian text. Labels and split membership are unchanged,
so there is no leakage. Originals are kept in `text_en`.""")
code("""import torch
from transformers import MarianMTModel, MarianTokenizer
dev = 'cuda' if torch.cuda.is_available() else 'cpu'
MT = {}
def mt(lang):
    if lang not in MT:
        name = {'ro': 'Helsinki-NLP/opus-mt-en-ro', 'ru': 'Helsinki-NLP/opus-mt-en-ru'}[lang]
        MT[lang] = (MarianTokenizer.from_pretrained(name), MarianMTModel.from_pretrained(name).to(dev).eval())
    return MT[lang]

@torch.no_grad()
def translate(texts, lang, bs=24):
    tok, model = mt(lang); out = []
    order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
    res = [None] * len(texts)
    for s in range(0, len(order), bs):
        idx = order[s:s + bs]
        enc = tok([texts[i] for i in idx], return_tensors='pt', padding=True, truncation=True, max_length=256).to(dev)
        gen = model.generate(**enc, num_beams=2, max_new_tokens=256)
        for i, t in zip(idx, tok.batch_decode(gen, skip_special_tokens=True)): res[i] = t
    return res

t0 = time.time()
for r in POOL:                                   # apply cached translations first
    if r.get('needs_translation') and r['id'] in CACHE:
        r['text_en'], r['text'], r['translated'], r['needs_translation'] = r['text'], CACHE[r['id']]['text_tr'], True, False
for lang in ['ro', 'ru']:
    todo = [r for r in POOL if r.get('needs_translation') and r.get('language') == lang]
    print(lang, 'translating', len(todo), 'rows')
    if not todo: continue
    tr = translate([r['text'][:700] for r in todo], lang)
    for r, t in zip(todo, tr):
        r['text_en'], r['text'], r['translated'], r['needs_translation'] = r['text'], t, True, False
    print(lang, f'done ({time.time()-t0:.0f}s)')
SPLITS = {n: [r for r in POOL if r['split'] == n and not r.get('needs_translation')] for n in ['train', 'val', 'test']}
SPLITS.update(EVAL)
for name in ['train', 'val', 'test']:
    r = audit.audit_split(SPLITS[name])
    print(name, len(SPLITS[name]), 'EN-share disinfo after translation:', r['english_share_of_disinformation'], '| is-English rule acc:', r['is_english_rule_binary_accuracy'])
print(SPLITS['train'][0]['text'][:300])""")

md("""## 4. Train `xlm-roberta-base` (class-weighted, early stopping on validation macro-F1)
Classes with fewer than 20 training rows (7, 11, 12 in v1) cannot be learned. They are reported as **unsupported**, not hidden.""")
code("""import numpy as np
from torch import nn
from torch.utils.data import DataLoader
from sklearn.metrics import f1_score, accuracy_score, classification_report
from transformers import AutoTokenizer, AutoModelForSequenceClassification, get_linear_schedule_with_warmup

SEED, MODEL, MAXLEN, BS, EPOCHS, LR = 42, 'FacebookAI/xlm-roberta-base', 160, 32, 6, 2e-5
random.seed(SEED); np.random.seed(SEED); torch.manual_seed(SEED)
def clean_text(t): return re.sub(r'\\s+', ' ', re.sub(r'https?://\\S+|t\\.me/\\S+|@\\w+', ' ', t)).strip()

cnt = Counter(r['primary_label'] for r in SPLITS['train'])
LABELS = sorted(cnt); UNSUPPORTED = [c for c, n in cnt.items() if n < 20]
print('train counts', dict(sorted(cnt.items())), '| too small:', UNSUPPORTED)
l2i = {l: i for i, l in enumerate(LABELS)}
w = np.array([1.0 / np.sqrt(cnt[l]) for l in LABELS]); w = w / w.mean()
tok = AutoTokenizer.from_pretrained(MODEL)

def enc(rows):
    e = tok([clean_text(r['text']) for r in rows], truncation=True, padding='max_length', max_length=MAXLEN, return_tensors='pt')
    y = torch.tensor([l2i.get(r['primary_label'], -1) for r in rows])
    return e['input_ids'], e['attention_mask'], y
def loader(rows, shuffle):
    ids, am, y = enc(rows); ds = list(zip(ids, am, y)); return DataLoader(ds, batch_size=BS, shuffle=shuffle)

model = AutoModelForSequenceClassification.from_pretrained(MODEL, num_labels=len(LABELS)).to(dev)
tl = loader(SPLITS['train'], True)
opt = torch.optim.AdamW(model.parameters(), lr=LR, weight_decay=0.01)
sched = get_linear_schedule_with_warmup(opt, int(0.1 * len(tl) * EPOCHS), len(tl) * EPOCHS)
lossf = nn.CrossEntropyLoss(weight=torch.tensor(w, dtype=torch.float, device=dev))
scaler = torch.cuda.amp.GradScaler(enabled=dev == 'cuda')

@torch.no_grad()
def predict(rows):
    model.eval(); preds = []
    for ids, am, _ in loader(rows, False):
        with torch.autocast(dev, enabled=dev == 'cuda'):
            preds += model(input_ids=ids.to(dev), attention_mask=am.to(dev)).logits.argmax(-1).cpu().tolist()
    return [LABELS[p] for p in preds]

def score(rows):
    if not rows: return {}
    y = [r['primary_label'] for r in rows]; p = predict(rows)
    present = sorted(set(y) & set(LABELS))
    return {'n': len(rows), 'acc': round(accuracy_score(y, p), 4),
            'macro_f1_present_classes': round(f1_score(y, p, labels=present, average='macro', zero_division=0), 4)}

best, bad = -1, 0
for ep in range(EPOCHS):
    model.train()
    for ids, am, y in tl:
        ids, am, y = ids.to(dev), am.to(dev), y.to(dev)
        with torch.autocast(dev, enabled=dev == 'cuda'):
            loss = lossf(model(input_ids=ids, attention_mask=am).logits.float(), y)
        opt.zero_grad(); scaler.scale(loss).backward(); scaler.unscale_(opt)
        nn.utils.clip_grad_norm_(model.parameters(), 1.0); scaler.step(opt); scaler.update(); sched.step()
    v = score(SPLITS['val']); print(f'epoch {ep+1}: val', v)
    if v['macro_f1_present_classes'] > best:
        best, bad = v['macro_f1_present_classes'], 0; model.save_pretrained('best'); tok.save_pretrained('best')
    else:
        bad += 1
        if bad >= 2: print('early stop'); break
model = AutoModelForSequenceClassification.from_pretrained('best').to(dev)""")

md("""## 5. Honest evaluation
`val`/`test` are now translated text and **still synthetic**. `gold` and `telegram_labeled_400` are what matter.
Do not compare these numbers to the v1 reports: those measured "is it English?".""")
code("""RESULTS = {}
for k in ['val', 'test', 'gold', 'telegram_labeled_400', 'telegram_llm_labeled_150']:
    rows = SPLITS[k]
    if not rows: continue
    p = predict(rows); y = [r['primary_label'] for r in rows]
    RESULTS[k] = metrics_v2.report(y, p, [r['text'] for r in rows], [bool(r.get('is_disinformation')) for r in rows], k)
    m = RESULTS[k]; print(f"{k:22s} macroF1={m['macro_f1_present']} CI={m['macro_f1_95ci']} acc={m['accuracy']} majority={m['majority_baseline_acc']} is-English-rule(bal.acc)={m['is_english_rule_balanced_acc']} trustworthy={m['split_is_trustworthy']}")
print('Merged into class 13 because <50 training rows:', [7, 11, 12])""")

md("## 6. Export (download and place in `ml/models/transformer_v2/`)")
code("""json.dump({'labels': LABELS, 'merged_into_13': [7, 11, 12], 'unsupported': UNSUPPORTED, 'base_model': MODEL, 'max_len': MAXLEN, 'seed': SEED,
           'metrics': RESULTS, 'train_counts': {str(k): v for k, v in cnt.items()},
           'note': 'English disinformation rows were machine-translated (MarianMT). Telegram metrics are the honest ones.'},
          open('best/scamguard_meta.json', 'w'), indent=2)
!zip -qr transformer_v2.zip best
files.download('transformer_v2.zip')""")

nb = {
    "nbformat": 4,
    "nbformat_minor": 5,
    "metadata": {"accelerator": "GPU", "colab": {"provenance": []}, "kernelspec": {"name": "python3", "display_name": "Python 3"}},
    "cells": [
        {"cell_type": t, "metadata": {}, "source": s.splitlines(keepends=True),
         **({"outputs": [], "execution_count": None} if t == "code" else {}), "id": f"c{i:02d}"}
        for i, (t, s) in enumerate(cells)
    ],
}
out = Path(__file__).resolve().parents[1] / "notebooks" / "scamguard_train_v2_colab.ipynb"
out.write_text(json.dumps(nb, indent=1, ensure_ascii=False), encoding="utf-8")
print("wrote", out)
