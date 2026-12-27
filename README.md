# Ask the Curriculum: a document assistant that never leaves your laptop

Ask a question about a 157-page document in plain English. A small AI model on your own laptop answers, shows the page and passage it used, and says "the document does not answer this" when it finds nothing.

No paid API, no cloud model, no account. Once set up, it works with the internet off.

**The document:** [AICTE Model Curriculum, B.Tech CSE (AI & Data Science), 2021](https://aicte.gov.in/sites/default/files/CS%20(AIDS).pdf), saved in `data/`.
**The model:** IBM Granite 4 Micro, 3.4 billion parameters, open source (Apache 2.0).

## Results

25 questions: 10 easy, 10 hard, 5 with no answer in the document. **The brief asks candidates to write these themselves. These were written by Claude, an AI assistant, and Sai Tej chose to keep them.** "Before" and "After" differ by one change, the search method. The last column is a later improvement round, and is the version you get by default.

| | Before: word search | After: word + meaning search | Final: + table reader |
|---|---|---|---|
| Correct | 17 of 25 (68%) | 19 of 25 (76%) | **20 of 25 (80%)** |
| Easy / hard, out of 10 each | 9 / 4 | 10 / 5 | 10 / 6 |
| Correctly refused | 4 of 5 | 4 of 5 | 4 of 5 |
| Made something up | 6 of 25 (24%) | 6 of 25 (24%) | **4 of 25 (16%)** |
| Average answer time | 3.11 s | 3.13 s | 3.25 s |
| Memory used | 2.56 GB | 2.88 GB | 2.91 GB |

Measured on an Apple M4 laptop with 16 GB of memory on 27 December 2026.

**What this means:** it is useful for looking things up. It is not safe for decisions without a person checking the page.

**How far to trust 20 of 25:** not as a blind score. We chose the last change on 22 separate practice questions, but we had already seen where the 25 failed. New questions would be a fairer test.

All questions, answers and scores: [eval/evaluation_sheet.xlsx](eval/evaluation_sheet.xlsx)

### What we tried in the improvement round

| Idea | Practice score, out of 22 | Kept? |
|---|---|---|
| Starting point | 16 | |
| Keep line breaks when splitting pages | 15 | No |
| Bigger passages | 16, and slower | No |
| Rewrite semester tables as sentences | 18 | Yes |
| Also let code find the highest and lowest semester | 19 | Yes |
| Stricter instructions | 19 | No, no gain |
| Make it quote before answering | 18 | No |
| Ask the model to check its own answer | Blocked 2 good answers to catch 1 bad one | No |

On the real test the kept version first scored 19, because table rows pushed out useful text. We made tables an addition instead of a replacement, scored 20, and stopped there.

## Set it up (under 10 minutes on a normal connection)

You need Python 3.10 or newer, 8 GB of memory (16 GB is better) and about 3 GB of free disk space.

1. Install Ollama, the free program that runs the model: <https://ollama.com/download>. Open it.
2. Download the two models (about 2.4 GB, the slowest step):

   ```bash
   ollama pull granite4:micro
   ollama pull nomic-embed-text
   ```

3. In this folder, install the two Python packages.

   Mac or Linux:

   ```bash
   python3 -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt
   ```

   Windows:

   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```

4. Ask something:

   ```bash
   python assistant.py "How long should the first summer internship be?"
   ```

The first question takes longer, because it reads the whole document once. Run `python assistant.py` with no question to keep chatting.

Only tested on a Mac with Python 3.11. The Windows and Linux steps are standard but untested. On Windows the memory figure leaves out Python itself, which is about 0.06 GB.

### Try these

| Question | What you should see |
|---|---|
| How long should the first summer internship be? | 3 to 4 weeks, page 110 |
| What is the annual tuition fee for this B.Tech programme? | A refusal, because the document does not say |
| What minimum attendance percentage must a student maintain? | A **wrong** answer, 40%. This is a known failure |

### Check it works offline

Turn Wi-Fi off and ask again. We tested this with every outside connection blocked for both Ollama and the assistant, and it still answered with its source.

## How it works

1. **Read.** The PDF is split into 276 short passages. A passage never crosses a page, so its page number is exact. The one summary of semester totals covers pages 25 to 27 and names the page of each total.
2. **Search.** Two searches run: one matches words, one matches meaning. Their rankings are combined and the best five passages are kept, plus any semester table that ranks as highly. Code rewrites those eight tables as sentences first, and a test checks that they add up to the printed totals.
3. **Answer.** The model sees only those passages. It must answer from them, name the one it used, or refuse.
4. **Check.** A citation to a passage that does not exist is thrown away and a warning is shown.

Page numbers are PDF page numbers. The number printed on the page is one lower.

## The three worst failures

| Question | It said | The truth | Fix next |
|---|---|---|---|
| Minimum attendance? | 40%, citing page 21 | The document gives no number. 40% is the pass mark | Asking the same model to check itself did not work. Try a separate small model made for checking |
| How many more credits do core courses carry than electives? | 145 | 36 (54 minus 18, page 15) | Let the model pick the numbers and let code do the sum |
| Do the pages agree on Project II's credits? | Yes | No. Page 19 says 7, page 125 says 7.5 | Compare numbers by course code in ordinary code |

The first is the most dangerous, because a real page number makes a wrong answer look trustworthy.

## The 25 universities

[universities/university_scoring_sheet.xlsx](universities/university_scoring_sheet.xlsx) scores 33 private universities on public data and keeps the best 25, with a source link for each judgement.

The main idea: **the best fit is not the best ranked.** The most famous universities often already have a deal with a large AI company. The best prospects clearly want AI and have not committed yet.

Top five: Siksha 'O' Anusandhan (84.5), KIIT (84.3), Manipal University Jaipur (75.3), Maharishi Markandeshwar (73.3), Amity Noida (71.7).

We changed each weight up and down by half, ten versions in all. The first three stayed in the top five every time. Places four and five changed, and Amity leads Symbiosis by only 0.4 points.

Limits: only NIRF's top 100 universities were considered, student numbers are not scored, and "no AI deal found" means our searches found none.

## Run the checks yourself

```bash
python -m unittest discover tests   # 12 tests, no model needed
python evaluate.py keyword          # "before", about 90 seconds
python evaluate.py hybrid           # "after", about 90 seconds
python evaluate.py tables           # final version, about 90 seconds
python build_sheets.py              # rebuilds both spreadsheets
```

A script marks each answer by looking for the required facts. It records whether the cited page is one we listed, but that does not change the mark. The "made something up" marks are in `eval/review.json` and are judgements made by reading each answer, not automatic. If you re-run the evaluation and answers change, review those marks again.

## What is where

| File | What it does |
|---|---|
| `assistant.py` | The assistant |
| `evaluate.py`, `eval/` | The test, questions, answers and scores |
| `universities/` | University evidence, scoring and sheet |
| `docs/` | One-page note, pitch slides and script |
| `tests/` | Automatic checks |

The table reader only knows this curriculum's layout. A different document would still work, but without that help.

## Tools and AI help

Ollama, IBM Granite 4 Micro, nomic-embed-text, pypdf and openpyxl. The code, questions, marking, university research and documents were drafted by Claude (Opus 5.6, in Claude Code). The full account is in the [one-page note](docs/one-page-note.pdf).

The curriculum belongs to AICTE and is included only so this can be run.
