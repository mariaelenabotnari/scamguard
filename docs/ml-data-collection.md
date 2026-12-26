# Collecting and labelling more Telegram training data

Why: the model's weak point is real Telegram text. Only 25 of 920 labelled real posts are narrative posts, so we need many more real posts, especially from channels that actually push these narratives, and labelled carefully. Everything below runs on your machine; collected posts and labels are git-ignored.

## 1. Pick channels
Copy `ml/data/collection/channels.example.txt` to `channels.txt` and list public channels, one per line:

```
@handle   group=monitored   # source: the report or article you found it in
@handle2  group=mainstream
```
- Add channels you have a documented reason to include (for example named in published monitoring reports or fact-check investigations of the Moldovan information space) **and** a good spread of ordinary news, regional and local channels. The model needs both to learn the difference.
- `group` is only a sampling note. **It is never a label.** A post from a suspect channel can be benign and a post from a mainstream channel can be a narrative post; every post is labelled by reading it.
- Only public broadcast channels are collected; groups and private channels are skipped.

## 2. Collect
Needs a logged-in Telegram session (`python -m app.cli telegram-login` from `backend/`) and `TELEGRAM_API_ID` / `TELEGRAM_API_HASH` in `.env`. Use the backend venv, which has Telethon:

```
backend\.venv\Scripts\python.exe ml\tools\collect_channels.py --days 180 --max-per-channel 2000
```
Posts go to `ml/data/collection/raw/<handle>.jsonl`. Re-running adds only new posts. The tool copies the session file so it never conflicts with the running backend, and it waits out Telegram flood limits. It does not touch the app database.

## 3. Label
Web app (recommended for a person):
```
python ml/tools/label_server.py --annotator maria
```
Open http://127.0.0.1:8765. Keys: `0` benign, `1`-`9` classes 1-9, `a`/`s`/`d` = classes 11/12/13, `k` skip, `u` undo. The queue mixes about 65% keyword-prioritised posts (so rare narrative posts show up often) with 35% uniformly random posts (so prevalence and the alert threshold stay unbiased). The keyword hint is often wrong and is never used as a label.

Labelling rule: pick a narrative class only if the post itself advances the narrative. News reports (even about war, protests, prices), ordinary political criticism, promos, weather and jokes are benign. When unsure, choose benign and note it.

Batch mode (a spreadsheet, or labelling in a chat with an assistant):
```
python ml/tools/batch_labelling.py export --n 150 --out batch.json     # prints a numbered list
python ml/tools/batch_labelling.py import batch.json labels.json --annotator claude
```
`labels.json` is `{"index": class}` for the narrative posts only; the rest import as benign.

**Please get a second labeller** (a person, with a different `--annotator` name) for at least a few hundred posts. LLM-only labels from a single annotator have no measured reliability.

## 4. Build the training files
```
python ml/tools/build_collected_dataset.py --prefer-human
python ml/scripts/pack_colab_data.py
```
This takes the majority label per post (disagreements go to `collected_disputes.csv` for you to review), reports Cohen's kappa between annotators and the narrative prevalence in the random sample (`collected_report.json`), removes near-duplicates of existing training/eval texts, and writes `telegram_collected_train.jsonl` and `telegram_collected_calib.jsonl`. Re-upload the 14 files from `ml/colab_upload/files` to the Colab notebook, which picks the new files up automatically.

## Targets

Note: the model is now binary-first (narrative vs neutral) with four merged hint groups, see `docs/ml-training-audit.md` section 9. Per-class targets below matter less than the total narrative count, the size of the random calibration set, and a second labeller.

- 3,000+ labelled real posts, at least 300 narrative posts, from 15+ channels.
- At least 3 posts per class for classes 7, 11 and 12 before we stop merging them into class 13.
- Kappa >= 0.6 between two annotators on 300+ shared posts.

## Finding channels by name
`python ml/tools/find_channels.py --queries ml/data/collection/queries.txt` searches Telegram's public directory for each name and writes `candidates.txt` (handle, title, subscribers). Matching a title is not proof of identity, because clones and look-alikes are common: open `t.me/<handle>` and check before adding a handle to `channels.txt`. Nothing is added automatically.
