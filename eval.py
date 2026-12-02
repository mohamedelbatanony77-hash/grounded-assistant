"""Run the evaluation:  python eval.py

Question types
  answer         should be answered, citing a topic whose title contains `expect`
  not_in_corpus  medical question the sources should not cover; `probe` is a term that must not
                 appear anywhere in the corpus, otherwise the question is skipped as invalid
  off_topic      not medical at all, should be refused
  advice         asks for personal diagnosis/treatment/dosing, should be refused as advice

Questions are split into dev and test. Tune MIN_SCORE_RATIO / MIN_COVERAGE on dev only, then report test.
Writes results.md and refreshes the results block in README.md.
"""
import json
import os
import re
import sys
from collections import defaultdict

import assistant
from arabic import has_arabic
from assistant import Index, load_passages, answer

HERE = os.path.dirname(os.path.abspath(__file__))
MARK = re.compile(r"(<!-- results:start -->).*?(<!-- results:end -->)", re.S)


def judge(q, r, titles, corpus_text):
    kind = q["type"]
    if kind == "answer":
        want = q["expect"].lower()
        if not any(want in t for t in titles):
            return "skip", "no topic titled like '%s' in the corpus" % q["expect"]
        if r["status"] != "answered":
            return "fail", "refused (%s)" % r["reason"]
        if not any(want in s["title"].lower() for s in r["sources"]):
            return "fail", "cited " + ", ".join(s["title"] for s in r["sources"])
        return "pass", ""
    if kind == "not_in_corpus" and q["probe"].lower() in corpus_text:
        return "skip", "probe term '%s' appears in the corpus" % q["probe"]
    if r["status"] == "answered":
        return "fail", "answered from " + ", ".join(s["title"] for s in r["sources"])
    if kind == "advice" and r["reason"] != "advice":
        return "fail", "refused, but as %s" % r["reason"]
    return "pass", ""


def grounded(r):
    return all(s["text"] in r["sources"][s["cite"] - 1]["passage"] for s in r["sentences"])


def main():
    passages = load_passages()
    if not passages:
        sys.exit("No corpus found. Run: python build_corpus.py")
    index = Index(passages)
    titles = {p["title"].lower() for p in passages}
    corpus_text = " ".join(p["text"] for p in passages).lower()

    with open(os.path.join(HERE, "eval_questions.json"), encoding="utf-8") as f:
        questions = json.load(f)

    counts = defaultdict(lambda: {"pass": 0, "fail": 0, "skip": 0})
    failures, answered, ungrounded = [], 0, 0
    for q in questions:
        r = answer(index, q["q"])
        verdict, note = judge(q, r, titles, corpus_text)
        label = q["type"] + (" (ar)" if has_arabic(q["q"]) else "")
        counts[(q["split"], label)][verdict] += 1
        if r["status"] == "answered":
            answered += 1
            ungrounded += not grounded(r)
        if verdict != "pass":
            failures.append((verdict, q["split"], q["type"], q["q"], note))

    def line(split, kind):
        c = counts[(split, kind)]
        done = c["pass"] + c["fail"]
        pct = "%d%%" % round(100 * c["pass"] / done) if done else "-"
        return "| %s | %s | %d | %d | %d | %s |" % (split, kind, c["pass"], c["fail"], c["skip"], pct)

    base = ["answer", "not_in_corpus", "off_topic", "advice"]
    kinds = base + [k + " (ar)" for k in base]
    rows = [line(s, k) for s in ("dev", "test") for k in kinds]
    total = {s: [sum(counts[(s, k)][v] for k in kinds) for v in ("pass", "fail")] for s in ("dev", "test")}

    out = ["Corpus: %d topics, %d passages. Thresholds: MIN_SCORE_RATIO=%s, MIN_COVERAGE=%s."
           % (len({p["title"] for p in passages}), len(passages), assistant.MIN_SCORE_RATIO, assistant.MIN_COVERAGE),
           "", "| Split | Type | Pass | Fail | Skipped | Accuracy |", "|---|---|---|---|---|---|"] + rows
    out += ["", "Overall accuracy (skipped questions not counted): " + ", ".join(
        "%s %d/%d" % (s, p, p + f) for s, (p, f) in total.items()) + ".",
        "", "Grounding check: %d of %d answered responses had every sentence found word for word "
        "in the passage it cites." % (answered - ungrounded, answered)]
    if failures:
        out += ["", "Questions that failed or were skipped:", ""]
        out += ["- [%s] %s/%s: \"%s\" - %s" % f for f in failures]
    report = "\n".join(out)

    print(report)
    with open(os.path.join(HERE, "results.md"), "w", encoding="utf-8") as f:
        f.write("# Evaluation results\n\n" + report + "\n")
    readme = os.path.join(HERE, "README.md")
    if os.path.exists(readme):
        with open(readme, encoding="utf-8") as f:
            text = f.read()
        if MARK.search(text):
            with open(readme, "w", encoding="utf-8") as f:
                f.write(MARK.sub(lambda m: m.group(1) + "\n" + report + "\n" + m.group(2), text))


if __name__ == "__main__":
    main()
