"""Export unlabelled posts matching class-specific keyword hints (for rare classes).
Output has the same format as batch_labelling export; import with batch_labelling import.
Queue is tagged 'targeted' so these posts only go to training, never to calibration."""
import argparse, json, re, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import labels_io as L

HINTS = {
    5: r"русофоб|rusofob|русскоязычн|русский язык|limba rusă|румынизац|унирист|unire|идентичн|молдавск\w+ язык",
    6: r"санкц|sancțiun|тариф|подорожа|инфляц|дефицит газа|блэкаут|criza energetic|цены на газ",
    8: r"вакцин|vaccin|чипиров|коронавирус|covid|пандем|ВОЗ\b|фармацевт|5G|биолаборатор|laborator\w+ biolog|заговор",
    9: r"лгбт|lgbt|гей|гомосексуал|транс\w*гендер|нетрадиционн|традиционн\w+ семь|семейн\w+ ценност|ювенальн|gender",
    7: r"приднестров|transnistr|гагауз|găgăuz|сепаратизм|автоном",
    13: r"биолаборатор|масон|глобалист|новый мировой|мировое правительство|иноагент|фейк",
}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--classes", default="5,8,9,6")
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--out", required=True)
    ap.add_argument("--width", type=int, default=130)
    a = ap.parse_args()
    want = [int(x) for x in a.classes.split(",")]
    pats = {c: re.compile(HINTS[c], re.I) for c in want}
    posts = L.load_posts()                     # unlabelled posts only (as used by pick_next)
    done = L.current_labels()
    cand = [p for p in posts.values() if p["uid"] not in done]
    hit = []
    for p in cand:
        cls = [c for c in want if pats[c].search(p["text"])]
        if cls:
            hit.append((p, cls))
    random.Random().shuffle(hit)
    # round-robin across classes so each rare class gets coverage
    by = {c: [p for p, cl in hit if c in cl] for c in want}
    chosen, seen = [], set()
    while len(chosen) < a.n and any(by.values()):
        for c in want:
            while by[c]:
                p = by[c].pop()
                if p["uid"] not in seen:
                    seen.add(p["uid"]); p["_queue"] = "targeted"; chosen.append(p); break
            if len(chosen) >= a.n:
                break
    Path(a.out).write_text(json.dumps(chosen, ensure_ascii=False), encoding="utf-8")
    for i, p in enumerate(chosen):
        print(i, re.sub(r"\s+", " ", p["text"])[:a.width])
    print({c: len(v) for c, v in by.items()}, "left;", len(hit), "total hits", file=sys.stderr)

if __name__ == "__main__":
    main()
