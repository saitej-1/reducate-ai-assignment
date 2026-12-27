"""Run the 25 questions through one retrieval mode and save every answer. python evaluate.py keyword|hybrid|tables"""
import json, os, statistics, subprocess, sys, time
from pathlib import Path
import assistant as a

ROOT = Path(__file__).parent


def load_questions():
    return json.loads((ROOT / "eval" / "questions.json").read_text())


def norm(s):
    return " " + " ".join(a.words(s)) + " "


def grade(q, r):
    """Mechanical first pass. A person or reviewer still reads every answer: see review.json."""
    if q["type"] == "unanswerable":
        return {"correct": r["refused"], "made_up": not r["refused"], "page_hit": None}
    text = norm(r["answer"])
    ok = not r["refused"] and all(any(norm(alt) in text for alt in group) for group in q["must"])
    gold = {p for p, _ in q["evidence"]}
    return {"correct": ok, "made_up": False, "page_hit": bool(gold & set(r["pages"]))}


def model_memory():
    """Bytes Ollama reports for each loaded model (weights + context), plus this Python process."""
    with a.LOCAL.open(a.OLLAMA + "/api/ps") as f:
        return {m["name"]: m["size"] for m in json.load(f)["models"]}


def main(mode):
    qs, chunks = load_questions(), a.load_chunks(mode)
    # Unload first: Ollama caches prompts it has seen, which made a repeat run look 3x faster than a real first ask.
    a.call("/api/generate", {"model": a.MODEL, "keep_alive": 0})
    a.ask("warm up", chunks, mode)  # then load, so question 1 is not charged for a cold start
    rows, peak = [], {}
    for q in qs:
        r = a.ask(q["question"], chunks, mode)
        for k, v in model_memory().items():
            peak[k] = max(v, peak.get(k, 0))
        gold = {p for p, _ in q["evidence"]}
        rows.append({**{k: r[k] for k in ("answer", "refused", "pages", "seconds", "prompt_tokens")}, "id": q["id"],
                     "retrieved_pages": [p["page"] for p in r["passages"]],
                     "retrieval_hit": bool(gold & {p["page"] for p in r["passages"]}) if gold else None, **grade(q, r)})
        print(q["id"], "OK  " if rows[-1]["correct"] else "MISS", r["seconds"], "s", r["pages"], r["answer"][:110].replace("\n", " "), flush=True)
    try:
        rss = int(subprocess.check_output(["ps", "-o", "rss=", "-p", str(os.getpid())])) * 1024
    except FileNotFoundError:  # Windows has no ps; the models are over 95% of the total
        rss = 0
    used = {k: v for k, v in peak.items() if k.split(":")[0] in (a.MODEL.split(":")[0], a.EMBED_MODEL)}
    if mode == "keyword":
        used.pop(next((k for k in used if k.startswith(a.EMBED_MODEL)), None), None)
    out = {"mode": mode, "model": a.MODEL, "chunks": len(chunks), "top_k": a.TOP_K, "date": time.strftime("%Y-%m-%d %H:%M"),
           "auto_correct": sum(r["correct"] for r in rows), "avg_seconds": round(statistics.mean(r["seconds"] for r in rows), 2),
           "max_seconds": max(r["seconds"] for r in rows), "memory_bytes": {**used, "python": rss},
           "memory_total_gb": round((sum(used.values()) + rss) / 1e9, 2), "rows": rows}
    (ROOT / "eval" / f"results_{mode}.json").write_text(json.dumps(out, indent=1))
    print({k: v for k, v in out.items() if k != "rows"})


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "tables"
    if mode not in ("keyword", "hybrid", "tables"):
        sys.exit(__doc__)
    main(mode)
