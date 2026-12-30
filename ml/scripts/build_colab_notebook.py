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
keeping the version that does best on real Telegram posts from channels left out of training,
and (4) reports metrics on the only **honest** test sets: `gold` and the hand-labelled Telegram set.

**Runtime:** Runtime > Change runtime type > GPU (T4 is enough, about 40 to 60 minutes because about 8,000 rows are translated).
**How to run it:** choose the GPU first, then Runtime > Run all. When the second code cell asks for a file, upload `scamguard_ml_data.zip` from `ml/colab_upload/`. Keep the tab open. At the end the browser downloads `transformer_v2.zip`, which is the trained model.
**Caveat:** translated text is still not real Telegram text. Trust the Telegram results, not `val` and `test`.""")

code("""!pip install -q "transformers>=4.40" accelerate sentencepiece sacremoses scikit-learn pyyaml""")

code("""import zipfile, json, os, random, re, time
import torch
assert torch.cuda.is_available(), 'No GPU: Runtime > Change runtime type > T4 GPU, then Run all again.'
from collections import Counter
from pathlib import Path
from google.colab import files

if not Path('data/pool_all.jsonl').exists():
    print('Select scamguard_ml_data.zip (from ml/colab_upload).'); up = files.upload()
    Path('data').mkdir(exist_ok=True)
    for name in up:
        if name.endswith('.zip'):
            with zipfile.ZipFile(name) as z: z.extractall('.')
        elif name.endswith('.jsonl'):
            os.replace(name, f'data/{name}')
import sys; sys.path.insert(0, '.')
import audit_language_confound as audit
import metrics_v2
from text_clean import clean_telegram_text

def load(name):
    p = Path('data') / f'{name}.jsonl'
    return [json.loads(l) for l in p.open(encoding='utf-8') if l.strip()] if p.exists() else []

POOL = load('pool_all')                         # v2 pool: every row has split/primary_label/label_quality; some need translation
CACHE = {r['id']: r for r in load('translations')}   # translations already done locally
EVAL = {n: load(n) for n in ['gold', 'telegram_llm_labeled_150']}
TG_TRAIN = load('telegram_extra_train')   # 538 real posts, my labels (about 98% benign): hard negatives in the right style
TG_CALIB = load('telegram_extra_calib')   # 232 real posts: only used to pick the alert threshold
TG_TRAIN += load('telegram_collected_train')   # posts gathered and labelled with ml/tools (empty if you have not run them)
TG_CALIB += load('telegram_collected_calib')
TG_CHOICE = load('telegram_model_choice')   # whole channels kept out of training: they decide which version of the model is kept
assert TG_CHOICE, 'telegram_model_choice.jsonl is missing: upload the newest scamguard_ml_data.zip'
for rows in [TG_TRAIN, TG_CALIB, TG_CHOICE, EVAL['telegram_llm_labeled_150']]:
    for r in rows: r['text'] = clean_telegram_text(r['text'])   # same cleaning at train and test time

# Binary-first design: the model's main job is "narrative-pushing vs. neutral" (flag = 1 - P(benign)).
# The 13 classes are too thin for a reliable fine-grained head (most have <35 real posts), so they are merged into 3 hint groups.
GROUP_OF = {10: 10,                      # benign / neutral
            1: 1, 5: 1, 12: 1,           # war, Russia, mobilisation, Russophobia/identity
            2: 2, 3: 2,                  # EU, NATO and the West
            4: 4,                        # government and election delegitimisation
            6: 13, 7: 13, 8: 13, 9: 13, 11: 13, 13: 13}   # everything else
GROUP_NAME = {10: 'benign', 1: 'war_russia_mobilisation', 2: 'eu_nato_west', 4: 'gov_election_delegitimisation', 13: 'other_narrative'}
for rows in [POOL, TG_TRAIN, TG_CALIB, TG_CHOICE, EVAL['gold'], EVAL['telegram_llm_labeled_150']]:
    for r in rows:
        r.setdefault('original_label', r['primary_label'])
        r['primary_label'] = GROUP_OF[r['original_label']]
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
once = {}   # every text once, also when two posts only differ in links or emoji; the real Telegram post wins
for r in TG_TRAIN + SPLITS['train']: once.setdefault(' '.join(r['text'].lower().split()), r)
print('repeated texts removed:', len(TG_TRAIN) + len(SPLITS['train']) - len(once))
SPLITS['train'] = list(once.values())
SPLITS['telegram_calib'] = TG_CALIB
SPLITS['telegram_model_choice'] = TG_CHOICE
ids = {r['id'] for r in SPLITS['train']}
assert len(ids) == len(SPLITS['train']), 'a training post appears more than once'
assert not ids & {r['id'] for r in TG_CALIB + TG_CHOICE}, 'a post used for checking is also in training'
print('train rows incl. Telegram:', len(SPLITS['train']))
for name in ['train', 'val', 'test']:
    r = audit.audit_split(SPLITS[name])
    print(name, len(SPLITS[name]), 'EN-share disinfo after translation:', r['english_share_of_disinformation'], '| is-English rule acc:', r['is_english_rule_binary_accuracy'])
print(SPLITS['train'][0]['text'][:300])""")

md("""## 4. Train `xlm-roberta-base` (class-weighted, best version picked on real Telegram posts)
Twice per epoch the model is tested on `telegram_model_choice`: Moldovan channels it never trains on. The version that best separates
disinformation from ordinary posts there is kept (average precision of the flag), and training stops after 3 checks without a better one.
Label smoothing keeps the model from being 100% sure of everything.

Five outputs: benign plus four narrative *groups* (see the merge table above). The **flag** is the binary decision `1 - P(benign) > threshold`;
the group is only a hint. Groups with fewer than 20 training rows would be reported as **unsupported**, not hidden.""")
code("""import numpy as np
from torch import nn
from torch.utils.data import DataLoader
import torch.nn.functional as F
from sklearn.metrics import average_precision_score, roc_auc_score
from transformers import AutoTokenizer, AutoModelForSequenceClassification, get_linear_schedule_with_warmup

SEED, MODEL, MAXLEN, BS, EPOCHS, LR = 42, 'FacebookAI/xlm-roberta-base', 160, 32, 4, 2e-5
CHECKS_PER_EPOCH, PATIENCE, SMOOTHING = 2, 3, 0.05
random.seed(SEED); np.random.seed(SEED); torch.manual_seed(SEED)
def clean_text(t): return re.sub(r'\\s+', ' ', re.sub(r'https?://\\S+|t\\.me/\\S+|@\\w+', ' ', t)).strip()

cnt = Counter(r['primary_label'] for r in SPLITS['train'])
LABELS = sorted(cnt); UNSUPPORTED = [c for c, n in cnt.items() if n < 20]
print('train counts', dict(sorted(cnt.items())), '| too small:', UNSUPPORTED)
l2i = {l: i for i, l in enumerate(LABELS)}
w = np.array([1.0 / (cnt[l] ** 0.3) for l in LABELS]); w = w / w.mean()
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
lossf = nn.CrossEntropyLoss(weight=torch.tensor(w, dtype=torch.float, device=dev), label_smoothing=SMOOTHING)
scaler = torch.cuda.amp.GradScaler(enabled=dev == 'cuda')

BEN = LABELS.index(10)

@torch.no_grad()
def predict_proba(rows):
    model.eval(); out = []
    for ids, am, _ in loader(rows, False):
        with torch.autocast(dev, enabled=dev == 'cuda'):
            out.append(F.softmax(model(input_ids=ids.to(dev), attention_mask=am.to(dev)).logits.float(), -1).cpu())
    return torch.cat(out).numpy()

def flag_quality(rows):
    y = np.array([r['primary_label'] != 10 for r in rows]); s = 1 - predict_proba(rows)[:, BEN]
    return {'n': len(rows), 'disinformation': int(y.sum()), 'avg_precision': round(float(average_precision_score(y, s)), 4), 'auroc': round(float(roc_auc_score(y, s)), 4)}

best, bad, HISTORY = -1, 0, []
check_every = max(1, len(tl) // CHECKS_PER_EPOCH)
for ep in range(EPOCHS):
    for step, (ids, am, y) in enumerate(tl, 1):
        model.train()
        ids, am, y = ids.to(dev), am.to(dev), y.to(dev)
        with torch.autocast(dev, enabled=dev == 'cuda'):
            loss = lossf(model(input_ids=ids, attention_mask=am).logits.float(), y)
        opt.zero_grad(); scaler.scale(loss).backward(); scaler.unscale_(opt)
        nn.utils.clip_grad_norm_(model.parameters(), 1.0); scaler.step(opt); scaler.update(); sched.step()
        if step % check_every or step // check_every > CHECKS_PER_EPOCH: continue
        v = {'epoch': round(ep + step / len(tl), 2), **flag_quality(SPLITS['telegram_model_choice'])}; HISTORY.append(v)
        better = v['avg_precision'] > best
        print(v, '<- best so far' if better else '')
        if better:
            best, bad = v['avg_precision'], 0; model.save_pretrained('best'); tok.save_pretrained('best')
        else:
            bad += 1
            if bad >= PATIENCE: break
    if bad >= PATIENCE: print('no improvement in the last', PATIENCE, 'checks, stopping'); break
model = AutoModelForSequenceClassification.from_pretrained('best').to(dev)""")

md("""### 5a. Alert threshold from real Telegram posts
Real prevalence of narrative posts is about 3 to 6%, so plain argmax over-flags. We only flag a post when
P(not benign) exceeds a threshold chosen so that at most 5% of *benign* calibration posts (`telegram_extra_calib`, never trained on)
are flagged. The 150-post blind set is untouched until the final evaluation.""")
code("""def decide(probs, t):
    flag = (1 - probs[:, BEN]) > t
    masked = probs.copy(); masked[:, BEN] = -1
    return [LABELS[masked[i].argmax()] if flag[i] else 10 for i in range(len(probs))]

cal = SPLITS['telegram_calib']; pc = predict_proba(cal)
benign_scores = np.array([1 - pc[i, BEN] for i, r in enumerate(cal) if r['primary_label'] == 10])
THRESH = float(np.percentile(benign_scores, 95))
cal_pred = decide(pc, THRESH)
print(f'threshold={THRESH:.3f}; calib benign flagged={np.mean([p != 10 for p, r in zip(cal_pred, cal) if r["primary_label"] == 10]):.3f}',
      f'narrative caught={sum(p != 10 and r["primary_label"] != 10 for p, r in zip(cal_pred, cal))}/{sum(r["primary_label"] != 10 for r in cal)}')""")

md("""## 5. Honest evaluation
`val`/`test` are translated claims and **still synthetic**. `gold` and the two Telegram sets are what matter. The Telegram rows are scored
with the alert threshold; the other sets use plain argmax. `flag_precision` / `flag_recall` treat every non-benign label as "narrative" (the main result);
`auroc` / `avg_precision` score the raw flag signal `1 - P(benign)` independent of the threshold; `group_hint_acc` is how often the group hint is right on
true narrative posts that were flagged. `macro_f1_present` is the 5-way score and is secondary.""")
code("""RESULTS = {}
for k in ['val', 'test', 'gold', 'telegram_llm_labeled_150']:
    rows = SPLITS[k]
    if not rows: continue
    pr = predict_proba(rows)
    p = decide(pr, THRESH) if k.startswith('telegram') else [LABELS[i] for i in pr.argmax(1)]
    y = [r['primary_label'] for r in rows]
    RESULTS[k] = metrics_v2.report(y, p, [r['text'] for r in rows], [bool(r.get('is_disinformation')) for r in rows], k)
    tp = sum(a != 10 and b != 10 for a, b in zip(y, p)); fl = sum(b != 10 for b in p); po = sum(a != 10 for a in y)
    yb = np.array([a != 10 for a in y]); sc = 1 - pr[:, BEN]
    auroc = round(float(roc_auc_score(yb, sc)), 4) if 0 < yb.sum() < len(yb) else None
    ap = round(float(average_precision_score(yb, sc)), 4) if yb.sum() else None
    hit = [(a == b) for a, b in zip(y, p) if a != 10 and b != 10]
    RESULTS[k].update(flag_precision=round(tp / max(fl, 1), 3), flag_recall=round(tp / max(po, 1), 3), flagged=fl, positives=po,
                      auroc=auroc, avg_precision=ap, group_hint_acc=round(sum(hit) / len(hit), 3) if hit else None,
                      threshold=THRESH if k.startswith('telegram') else None)
    m = RESULTS[k]; print(f"{k:26s} macroF1={m['macro_f1_present']} CI={m['macro_f1_95ci']} acc={m['accuracy']} majority={m['majority_baseline_acc']} | FLAG: {fl}/{len(rows)} flagged, {po} positives, precision={m['flag_precision']} recall={m['flag_recall']} auroc={m['auroc']} ap={m['avg_precision']} group_hint_acc={m['group_hint_acc']} | trustworthy={m['split_is_trustworthy']}")
print('Groups:', GROUP_NAME)""")

md("## 6. Export (download and place in `ml/models/transformer_v2/`)")
code("""json.dump({'labels': LABELS, 'group_of_original_class': GROUP_OF, 'group_names': GROUP_NAME, 'unsupported': UNSUPPORTED, 'base_model': MODEL, 'max_len': MAXLEN, 'seed': SEED,
           'alert_threshold': THRESH, 'metrics': RESULTS, 'model_choice_history': HISTORY, 'train_counts': {str(k): v for k, v in cnt.items()},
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
