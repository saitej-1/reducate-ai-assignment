"""Offline question answering over one PDF. Everything talks to Ollama on this machine only."""
import argparse, hashlib, json, math, re, sys, time
import urllib.error, urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).parent
PDF = ROOT / "data" / "aicte-aids-curriculum.pdf"
OLLAMA = "http://127.0.0.1:11434"  # hard-coded loopback: no question or page can leave the laptop
MODEL = "granite4:micro"  # IBM Granite 4 Micro, 3.4B parameters, Apache 2.0
EMBED_MODEL = "nomic-embed-text"  # 137M parameters, Apache 2.0
# Ignore any system proxy: without this, even 127.0.0.1 requests could be routed through another machine.
LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))
REFUSAL = "NOT IN DOCUMENT"
TOP_K = 5
MAX_QUESTION = 1000  # characters

PROMPT = f"""You answer questions about one document using ONLY the numbered passages below.
Rules:
- If the passages do not contain the answer, reply exactly: {REFUSAL}
- Never use outside knowledge and never guess.
- Otherwise answer in one to three short sentences, then end with the passage number you used, like [2]."""


def call(path, body, timeout=300):
    req = urllib.request.Request(OLLAMA + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        with LOCAL.open(req, timeout=timeout) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        sys.exit(f"Ollama error: {e.read().decode()[:300]}\nRun: ollama pull {MODEL} && ollama pull {EMBED_MODEL}")
    except urllib.error.URLError:
        sys.exit("Ollama is not running. Start it with: ollama serve")
    except TimeoutError:
        sys.exit("The model took too long to answer. Close other programs and try again.")


def words(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def chunk_page(text, page, size=180, overlap=40):
    """Split one page into overlapping word windows. Chunks never cross pages, so a citation is always exact."""
    w = text.split()
    if len(w) < 15:  # divider pages carry only the running header
        return []
    out = []
    for i in range(0, len(w), size - overlap):
        out.append({"page": page, "text": " ".join(w[i:i + size])})
        if i + size >= len(w):
            break
    return out


CODE = r"(?:[A-Z]{2,3}\d{3}|XXNNN|HSMC ?\(H-102\))"


def table_chunks(pages):
    """Rewrite each semester table as plain sentences, because small models misread rows of bare numbers.
    shortcut: knows this curriculum's table layout only, write a general table reader before adding other documents."""
    out, totals = [], []
    for n, text in enumerate(pages, 1):
        for name, body, total in re.findall(r"^SEMESTER ([IVX]+) *$(.*?)^TOTAL .*?([\d.]+) *$", text, re.M | re.S):
            rows = re.findall(rf"(?<!\S)\d+ ({CODE} .+?) (?:[-\d.^]+ ){{2,4}}([\d.]+)(?= \d+ {CODE}| ?\^| ?$)", re.sub(r"\s+", " ", body))
            out.append({"table": True, "page": n, "text": f"Semester {name} courses and credits: " + "; ".join(f"{t.strip()}, {c} credits" for t, c in rows)
                        + f". Total for Semester {name}: {total} credits."})
            totals.append((float(total), f"Semester {name}: {total} credits (page {n})"))
    if totals:  # code, not the model, works out the highest and lowest
        out.append({"table": True, "page": out[0]["page"], "text": "Total credits in each semester: " + "; ".join(t for _, t in totals)
                    + f". Most credits: {max(totals)[1]}. Fewest credits: {min(totals)[1]}."})
    return out


def load_chunks(mode="tables", pdf=PDF):
    from pypdf import PdfReader
    pages = [p.extract_text() or "" for p in PdfReader(pdf).pages]
    chunks = []
    for n, page in enumerate(pages, 1):
        text = re.sub(r"\s+", " ", page)
        text = re.sub(r"^\s*AICTE Model Curriculum for UG Degree Course in Computer Science and Engineering "
                      r"\(Artificial Intelligence and Data Science \(AI&DS\)\)\s*\d*\s*", "", text)
        chunks += chunk_page(text, n)
    return chunks + (table_chunks(pages) if mode == "tables" else [])


def bm25_scores(query, docs, k1=1.5, b=0.75):
    toks = [words(d) for d in docs]
    avg = sum(map(len, toks)) / len(toks)
    df = Counter(t for d in toks for t in set(d))
    scores = []
    for d in toks:
        tf, s = Counter(d), 0.0
        for t in set(words(query)):
            if tf[t]:
                idf = math.log(1 + (len(docs) - df[t] + 0.5) / (df[t] + 0.5))
                s += idf * tf[t] * (k1 + 1) / (tf[t] + k1 * (1 - b + b * len(d) / avg))
        scores.append(s)
    return scores


def embed(texts, prefix):
    out = []
    for i in range(0, len(texts), 32):
        out += call("/api/embed", {"model": EMBED_MODEL, "input": [prefix + t for t in texts[i:i + 32]]})["embeddings"]
    return out


def chunk_vectors(chunks):
    """Embed once, then reuse. The key covers the text and model, so a changed PDF re-embeds itself."""
    key = hashlib.sha256((EMBED_MODEL + json.dumps(chunks)).encode()).hexdigest()[:16]
    f = ROOT / ".cache" / f"{key}.json"
    if not f.exists():
        f.parent.mkdir(exist_ok=True)
        f.write_text(json.dumps(embed([c["text"] for c in chunks], "search_document: ")))
    return json.loads(f.read_text())


def ranks(scores):
    order = sorted(range(len(scores)), key=lambda i: -scores[i])
    return {i: r for r, i in enumerate(order)}


def retrieve(question, chunks, mode="tables", k=TOP_K):
    kw = bm25_scores(question, [c["text"] for c in chunks])
    if mode == "keyword":
        fused = kw
    else:
        q = embed([question], "search_query: ")[0]  # nomic vectors are unit length, so dot product = cosine
        sem = [sum(a * b for a, b in zip(q, v)) for v in chunk_vectors(chunks)]
        rk, rs = ranks(kw), ranks(sem)
        fused = [1 / (60 + rk[i]) + 1 / (60 + rs[i]) for i in range(len(chunks))]  # reciprocal rank fusion
    best = [chunks[i] for i in sorted(range(len(chunks)), key=lambda i: -fused[i])]
    plain = [c for c in best if not c.get("table")][:k]
    return [c for c in best if c in plain or (c.get("table") and c in best[:k])]  # tables add to the text passages, never replace them


def cited_ids(answer, passages):
    """Passages the model pointed at. Numbers that match no passage are dropped, never shown as evidence."""
    nums = {int(n) for g in re.findall(r"\[([\d,\s]+)\]", answer) for n in re.findall(r"\d+", g)}
    return sorted(n for n in nums if 1 <= n <= len(passages))


def cited_pages(answer, passages):
    return sorted({passages[n - 1]["page"] for n in cited_ids(answer, passages)})


def excerpt(passage, hint, size=60):
    """The stretch of a passage sharing most words with the question and answer, so the reader sees the evidence."""
    w, want = passage.split(), {t for t in words(hint) if len(t) > 3 or t.isdigit()}
    starts = range(max(1, len(w) - size + 1))
    i = max(starts, key=lambda i: len(want & set(words(" ".join(w[i:i + size])))))
    return ("... " if i else "") + " ".join(w[i:i + size]) + (" ..." if i + size < len(w) else "")


def is_refusal(answer):
    return REFUSAL.lower() in answer.lower()


def ask(question, chunks, mode="tables", model=MODEL):
    if len(question) > MAX_QUESTION:  # longer text would push the rules and passages out of the model's memory
        sys.exit(f"That question is too long. Please keep it under {MAX_QUESTION} characters.")
    t = time.perf_counter()
    passages = retrieve(question, chunks, mode)
    context = "\n\n".join(f"[{i}] (PDF page {p['page']}) {p['text']}" for i, p in enumerate(passages, 1))
    r = call("/api/chat", {
        "model": model, "stream": False, "options": {"temperature": 0, "seed": 7, "num_ctx": 4096, "num_predict": 300},
        "messages": [{"role": "system", "content": PROMPT},
                     {"role": "user", "content": f"Passages:\n{context}\n\nQuestion: {question}"}]})
    answer = r["message"]["content"].strip()
    return {"question": question, "answer": answer, "refused": is_refusal(answer), "pages": cited_pages(answer, passages),
            "passages": passages, "seconds": round(time.perf_counter() - t, 2), "prompt_tokens": r.get("prompt_eval_count")}


def show(r):
    if r["refused"]:
        print("\nThe document does not answer this. I will not guess.")
        print("Closest pages checked:", ", ".join(str(p) for p in sorted({p["page"] for p in r["passages"]})))
    else:
        print("\n" + r["answer"])
        if not r["pages"]:
            print("WARNING: no valid citation. Check the passages below before trusting this.")
        for i in cited_ids(r["answer"], r["passages"]) or range(1, len(r["passages"]) + 1):
            p = r["passages"][i - 1]
            if p.get("table"):  # shown whole: the summary of totals names the page of each one
                print(f"\n  Source [{i}] table starting on PDF page {p['page']}, reworded by this program: {p['text']}")
            else:
                print(f"\n  Source [{i}] PDF page {p['page']}: {excerpt(p['text'], r['question'] + ' ' + r['answer'])}")
    print(f"\n({r['seconds']} s, on this laptop)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("question", nargs="*", help="leave empty for a chat prompt")
    ap.add_argument("--mode", choices=["tables", "hybrid", "keyword"], default="tables",
                    help="tables (best) = hybrid search plus the table reader; the others are the earlier versions we measured")
    a = ap.parse_args()
    chunks = load_chunks(a.mode)
    if a.question:
        show(ask(" ".join(a.question), chunks, a.mode))
    else:
        print("Ask about the AICTE AI & Data Science curriculum. Blank line to quit.")
        try:
            while q := input("\n> ").strip():
                show(ask(q, chunks, a.mode))
        except (EOFError, KeyboardInterrupt):
            print()
