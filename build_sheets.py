"""Builds the two spreadsheets from the saved results and evidence. python build_sheets.py"""
import json, sys
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT / "universities"))
import universities as u

NAVY, RED, GREEN = (PatternFill("solid", fgColor=c) for c in ("0B1F3A", "FBE3E1", "E6F4EA"))


def sheet(wb, title, header, rows, widths, first=False):
    ws = wb.active if first else wb.create_sheet()
    ws.title = title
    ws.append(header)
    for r in rows:
        ws.append(r)
    for c in ws[1]:
        c.font, c.fill = Font(bold=True, color="FFFFFF"), NAVY
    for row in ws.iter_rows():
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"
    ws.page_setup.orientation, ws.page_setup.fitToHeight = "landscape", 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    return ws


def evaluation():
    load = lambda f: json.loads((ROOT / "eval" / f).read_text())
    qs, rev = load("questions.json"), load("review.json")
    b, a, f = (load(f"results_{m}.json") for m in ("keyword", "hybrid", "tables"))
    wb = Workbook()
    yn = lambda x: "Yes" if x else "No"
    pg = lambda p: ", ".join(map(str, p)) or "-"
    rows = []
    for q, x, y, z in zip(qs, b["rows"], a["rows"], f["rows"]):
        rows.append([q["id"], q["type"], q["question"], q["expected"], pg([p for p, _ in q["evidence"]]),
                     x["answer"], pg(x["pages"]), yn(x["correct"]), yn(q["id"] in rev["made_up"]["keyword"]), x["seconds"],
                     y["answer"], pg(y["pages"]), yn(y["correct"]), yn(q["id"] in rev["made_up"]["hybrid"]), y["seconds"],
                     z["answer"], pg(z["pages"]), yn(z["correct"]), yn(q["id"] in rev["made_up"]["tables"]), z["seconds"],
                     rev["notes"].get(str(q["id"]), "")])
    # Plain values, not formulas: file previews (Google Drive, Quick Look) show uncalculated formulas as blanks.
    B, F, T = (7, 8, 9), (12, 13, 14), (17, 18, 19)  # columns: correct, made up, seconds
    m = lambda label, f: [label, f(*B), f(*F), f(*T)]
    of = lambda t, i: f"{sum(r[1] == t and r[i] == 'Yes' for r in rows)} of {sum(r[1] == t for r in rows)}"
    share = lambda i: f"{sum(r[i] == 'Yes' for r in rows)} of {len(rows)} ({sum(r[i] == 'Yes' for r in rows) / len(rows):.0%})"
    ws = sheet(wb, "Summary", ["Measure", "Before: keyword search", "After: keyword + meaning search", "Later round: + table reader (final version)"], [
        m("Accuracy, all 25 questions", lambda c, *_: share(c)),
        m("Correct: easy", lambda c, *_: of("easy", c)), m("Correct: hard", lambda c, *_: of("hard", c)),
        m("Correctly refused: not in document", lambda c, *_: of("unanswerable", c)),
        m("Made something up, all 25 questions", lambda _, d, __: share(d)),
        m("Made something up when no answer exists", lambda _, d, __: of("unanswerable", d)),
        m("Average response time (seconds)", lambda *c: round(sum(r[c[2]] for r in rows) / len(rows), 2)),
        m("Slowest response (seconds)", lambda *c: max(r[c[2]] for r in rows)),
        ["Memory used (GB: models as reported by Ollama + Python)", b["memory_total_gb"], a["memory_total_gb"], f["memory_total_gb"]],
        [], ["The one change", "Before to after: search method only. Same model, prompt, chunk size, questions and settings."],
        ["The later round", "Adds sentences that code writes from the semester tables. Chosen on 22 separate practice questions (eval/practice_questions.json). But we had already seen the 25-question failures, and changed how tables are added after a first run scored 19, so 20 of 25 is not a blind score."],
        ["Who wrote the questions", "Claude (AI assistant). The brief asks candidates to write them. Sai Tej chose to keep these and say so."],
        ["Model", f"{a['model']} (IBM Granite 4 Micro, 3.4B parameters, Apache 2.0), temperature 0"],
        ["Document", "AICTE Model Curriculum, B.Tech CSE (AI & Data Science), 2021, 157 PDF pages"],
        ["Machine", "Apple M4 laptop, 16 GB RAM, 27 December 2026"],
        ["How it was marked", "A script checked each answer for the required facts, then every answer was read against the PDF. " + rev["reviewer"]],
        ["'Made something up'", "Any answer stating something the document does not say, including wrong answers to answerable questions."],
        ["Read this with care", "25 questions is a small test. Before to after is 3 fixed (Q3, Q11, Q16) and 1 broken (Q14), so 2 net. That is encouraging, not proof."],
        ["Page numbers", "PDF page numbers. The number printed on the page is one lower."],
    ], [46, 48, 48, 48], first=True)
    for r in range(12, 22):
        if ws[f"B{r}"].value:
            ws.merge_cells(f"B{r}:D{r}"); ws.row_dimensions[r].height = 32
    ws = sheet(wb, "Answers", ["#", "Type", "Question", "Expected answer", "Pages with the answer", "BEFORE answer", "Cited page", "Correct?", "Made up?", "Seconds",
                               "AFTER answer", "Cited page", "Correct?", "Made up?", "Seconds",
                               "FINAL answer", "Cited page", "Correct?", "Made up?", "Seconds", "Reviewer note"], rows,
               [5, 13, 38, 38, 12, 44, 8, 9, 9, 9, 44, 8, 9, 9, 9, 44, 8, 9, 9, 9, 40])
    ws.freeze_panes = "D2"
    for row in ws.iter_rows(min_row=2):
        for i in (7, 12, 17):
            row[i].fill = GREEN if row[i].value == "Yes" else RED
    sheet(wb, "Worst failures", ["Rank", "Question", "What it said", "The truth", "Why it matters", "Fix next"], [
        [1, "Q25 Minimum attendance percentage", f["rows"][24]["answer"], "The document gives no percentage (page 21 only mentions an FR grade for attendance shortage).",
         "A student could act on an invented rule. The citation makes it look trustworthy.", "We tried asking the same model to check its own answers. On practice questions it blocked 2 good answers to catch 1 bad one, so we dropped it. Next: a separate small model trained for checking."],
        [2, "Q14 How many more credits do core courses carry?", f["rows"][13]["answer"], "36 more (54 minus 18, page 15).",
         "Simple arithmetic on the right page, and the answer is absurd. Our own changes made it worse.", "Let the model pick the two numbers and let code do the subtraction."],
        [3, "Q19 Is Project II's credit count consistent?", f["rows"][18]["answer"], "No. Page 19 says 7, page 125 says 7.5.",
         "It had both pages and still missed the contradiction, which is what a curriculum office would want flagged.", "Pull every number for the same course code and compare them in code."],
    ], [6, 34, 44, 40, 44, 48])
    wb.save(ROOT / "eval" / "evaluation_sheet.xlsx")


def unis():
    wb, top = Workbook(), u.scored()
    header = ["Rank", "University", "City", "State", "Total /100", "Academic strength /20", "AI degree /20", "AI commitment /25", "Open door /25", "Nearby reference /10",
              "NIRF 2025 rank", "NIRF 2025 score", "AI commitment evidence", "Existing AI vendors", "NIRF source", "Degree source", "Commitment source", "Vendor source"]

    def row(i, r, p):
        return [i, r[0], r[1], r[2], round(sum(p), 1), *p, r[3], r[4], r[8], r[11], u.NIRF_LINK, r[6], r[9], r[12] or "none found"]
    widths = [6, 32, 18, 17, 10, 11, 9, 13, 10, 11, 9, 9, 48, 48, 26, 30, 30, 30]

    def ranked(title, items, first=False):
        ws = sheet(wb, title, header, [row(i, r, p) for i, (_, r, p) in enumerate(items, 1)], widths, first)
        ws.freeze_panes = "C2"
        for line in ws.iter_rows(min_row=2, min_col=15, max_col=18):
            for c in line:
                if str(c.value).startswith("http"):
                    c.hyperlink = c.value.replace(" ", "%20"); c.font = Font(color="1155CC", underline="single")
    ranked("Top 25", top[:25], True)
    sheet(wb, "Why the top five", ["Rank", "University", "Why it is here", "Biggest doubt", "First conversation"], [
        [1, "Siksha 'O' Anusandhan (SOA)", "The most complete match: NIRF rank 15, its own AI & ML centre and degree, and only a skills lab with Tech Mahindra. CodingPro already lists a partner in Odisha.",
         "Tech Mahindra may widen its role.", "AI exams and private AI on lab machines, alongside the Tech Mahindra lab."],
        [2, "KIIT", "NIRF rank 17, an AI degree, and an AI centre its own page still calls proposed. We found no AI vendor deal, so the lab decision looks open.",
         "Our search may have missed a deal. Confirm first.", "Offer Planto's Centre of Excellence as the way to make the proposed centre real."],
        [3, "Manipal University Jaipur", "AI centre and data science degree in place, one vendor (Intel), and two CodingPro partners in Rajasthan.",
         "Sister university MAHE has OpenAI, Google and Microsoft; group buying may follow. Its AI & ML degree reportedly stopped direct admission from 2026-27.", "Placement preparation and AI interviews, which Intel does not supply."],
        [4, "Maharishi Markandeshwar (MMDU)", "Has the degree and a lab but no visible AI centre or vendor, so it has the most to gain. CodingPro has a partner in Haryana.",
         "Lowest NIRF score of the five (49.07), and the least public evidence about its AI plans.", "A starter 100-seat coding lab."],
        [5, "Amity University, Noida", "NIRF rank 22, a very active AI centre, and a CodingPro partner in Uttar Pradesh.",
         "Owns NVIDIA supercomputers, so do not sell it compute. Its lead over Symbiosis is 0.4 points, effectively a tie.", "On-device AI for exams and student records, not GPUs."],
    ], [6, 30, 60, 50, 50])
    sens = []
    for i, n in enumerate(["Academic strength", "AI degree", "AI commitment", "Open door", "Nearby reference"]):
        for k, lab in ((0.5, "halved"), (1.5, "raised by half")):
            w = [1] * 5; w[i] = k
            sens.append([f"{n} {lab}", ", ".join(x[1][0] for x in u.scored(w)[:5])])
    ws = sheet(wb, "How we scored", ["Item", "Rule"], [
        ["The idea", "Best fit is not best ranked. The most famous universities already have OpenAI, Google or NVIDIA. The sweet spot is a university that clearly wants AI and has not yet committed to a big vendor."],
        ["Academic strength /20", "(NIRF 2025 University score - 45) / 25 x 20. A credible name helps the next sale."],
        ["AI degree /20", "20 = the university's own site lists an undergraduate AI, ML or Data Science engineering degree. 10 = only postgraduate or joint."],
        ["AI commitment /25", "25 = a named AI centre, school or institute. 15 = one lab, or a proposed centre. 5 = degree only."],
        ["Open door /25", "25 = no AI vendor deal found. 15 = one narrow tie-up or its own modest GPU lab. 5 = flagship GPU facility or overlapping roll-out. 0 = campus-wide deal or two or more large vendors."],
        ["Nearby reference /10", "10 = CodingPro lists a partner university in the same state (" + "; ".join(f"{k}: {v}" for k, v in u.REFERENCE_STATES.items()) + "). Source: " + u.PARTNER_LINK],
        ["Who was considered", "33 private and private-deemed universities with engineering in the NIRF 2025 University top 100. Left out: government, health-focused, government-aided (BIT Mesra, Banasthali, Avinashilingam) and IIIT Hyderabad (public-private)."],
        ["Known gap: outside NIRF top 100", "Good prospects outside the top 100 (for example Galgotias or Bennett) were not scored."],
        ["Known gap: size", "Student numbers are not scored. We found no consistent public figure for all 33. Ask for it on the first call."],
        ["Known gap: vendor deals", "'None found' means our web searches found none. It is not proof."],
        ["NIRF source", f"nirfindia.org blocked automated reading, so scores come from {u.NIRF_LINK}. Several were cross-checked against KPMG's NIRF 2025 report and matched: {u.KPMG_LINK}. Check the top five on nirfindia.org by hand."],
        ["Links", "Checked 27 Dec 2026. A few sites (Careers360, KL University, SRM) block automated checks; open those in a browser."],
        [], ["If the weights change", "Top five"], *sens,
    ], [36, 130])
    ranked("All 33 considered", top)
    wb.save(ROOT / "universities" / "university_scoring_sheet.xlsx")


evaluation()
unis()
