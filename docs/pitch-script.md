# Three-minute pitch: script and demo guide

To: a university Vice Chancellor. Slides: open `pitch-slides.html` in a browser and use the arrow keys.

Say it in your own words. Times are from the rehearsal draft; stop at 3:00.

## 1. Title (0:00 to 0:21)

Good morning, Vice Chancellor. Think about what your staff and students type into AI tools every day. Marks. Medical leave. Draft exam papers. The popular tools send those words to a company's computers somewhere else. After that, you are relying on their promises.

## 2. The idea (0:21 to 0:34)

This works the other way round. The AI lives on the laptop. The question, the document and the answer all stay there. We cut off its internet access, and it still answered.

## 3. Demo 1: it shows its source (0:34 to 0:53)

Here is a hundred and fifty seven page curriculum from AICTE. I ask, how long should the first summer internship be? Three to four weeks. And here is the important part. It shows me page one hundred and ten, so I can check it myself.

## 4. Demo 2: it applies a rule (0:53 to 1:09)

A harder one. A student scores seventy percent in internal assessment, but only thirty five in the final exam. Do they pass? No. The rule needs forty percent in each, and it points me to page twenty one.

## 5. Demo 3: it says no (1:09 to 1:20)

Now something the document does not cover. What is the tuition fee? It says, the document does not answer this. I will not guess.

## 6. Demo 4: where it fails (1:20 to 1:39)

It is not perfect, and you should know that before you buy anything. I asked for the minimum attendance. It said forty percent. That is wrong. It mixed up attendance with the pass mark. So every answer shows its page, and a person checks before anyone acts on it.

## 7. The score (1:39 to 2:00)

In a test of twenty five questions, it got twenty right. All ten easy ones, six of the ten hard ones, and it refused four of the five that had no answer. Each took about three seconds on a laptop. So today it is ready for looking things up, not for making decisions.

## 8. Why it matters (2:00 to 2:20)

Why does this matter for a university? Privacy: student records stay on your machines. Exams: a lab can run with the internet off, and students still get the help you allow. And cost: you pay for the machines, but not for every question a student asks.

## 9. The ask (2:20 to 2:44)

My suggestion is small. One department, one lab, and one document, such as your exam rules, for thirty days. Your staff write the questions, and you see the full score, right and wrong. If it earns your trust, we grow it. If not, you have lost a month, and none of your data. Thank you.

## Show it live

The reviewers want a demo, so record the real program for slides 3 to 6. Before recording, run each question once so the model is loaded. Make the text large. Turn Wi-Fi off on camera if you can.

```bash
python assistant.py "How long should the first summer internship be?"
python assistant.py "A student scores 70% in internal assessment but only 35% in the end semester exam of a theory course. Does the student pass, and why?"
python assistant.py "What is the annual tuition fee for this B.Tech programme?"
python assistant.py "What minimum attendance percentage must a student maintain?"
```
