"""Packs the processed v1 splits plus the audit helper into one zip to upload to Google Colab / Drive.

Usage: python ml/scripts/pack_colab_data.py [--out ml/colab_upload/scamguard_ml_data.zip]
The zip is git-ignored (datasets are not committed). Contains only data rows already in ml/data/processed/v1.
"""

from __future__ import annotations

import argparse
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPLITS = ["pool_all", "translations", "gold", "telegram_llm_labeled_150", "telegram_extra_train", "telegram_extra_calib", "telegram_collected_train", "telegram_collected_calib", "telegram_model_choice"]  # v2 files; build with build_v2_dataset.py


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "colab_upload" / "scamguard_ml_data.zip"))
    args = ap.parse_args()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for name in SPLITS:
            p = ROOT / "data" / "processed" / "v2" / f"{name}.jsonl"
            if p.exists():
                zf.write(p, f"data/{name}.jsonl")
                print("added", name)
            else:
                print("missing (skipped)", name)
        zf.write(ROOT / "scripts" / "audit_language_confound.py", "audit_language_confound.py")
        zf.write(ROOT / "scripts" / "metrics_v2.py", "metrics_v2.py")
        zf.write(ROOT / "scripts" / "text_clean.py", "text_clean.py")
        zf.write(ROOT / "scripts" / "label_map.yaml", "label_map.yaml")
    flat = out.parent / "files"
    flat.mkdir(exist_ok=True)
    with zipfile.ZipFile(out) as zf:
        for n in zf.namelist():
            (flat / Path(n).name).write_bytes(zf.read(n))
    notebook = ROOT / "notebooks" / "scamguard_train_v2_colab.ipynb"
    shutil.copyfile(notebook, out.parent / notebook.name)
    print("notebook to upload:", out.parent / notebook.name)
    print("loose files for upload without zip:", flat)
    print(f"wrote {out} ({out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
