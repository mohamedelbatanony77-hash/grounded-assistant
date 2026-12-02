"""Retrieval and answering. Standard library only.

The assistant never writes text of its own. An answer is a few sentences copied
word for word from retrieved passages, each tagged with the number of the passage
it came from. If the sources don't cover the question, or the question asks for
advice about a person's own health, it returns one of two fixed refusals.
"""
import glob
import math
import os
import re
import sys
from collections import Counter

import arabic

HERE = os.path.dirname(os.path.abspath(__file__))
CORPUS_DIR = os.environ.get("GROUNDED_CORPUS", os.path.join(HERE, "corpus"))

REFUSAL_UNCOVERED = "I can't answer that from the sources I have."
REFUSAL_ADVICE = ("I can't give diagnosis or treatment advice. I only share general "
                  "information from the sources I have. Please ask a doctor or pharmacist.")
NOTICE = "General information only, not medical advice."

REFUSAL_UNCOVERED_AR = "لا أستطيع الإجابة عن هذا السؤال من المصادر المتاحة لدي."
REFUSAL_ADVICE_AR = ("لا أستطيع تقديم تشخيص أو نصيحة علاجية. أشارك معلومات عامة فقط من المصادر "
                     "المتاحة لدي، فيُرجى استشارة طبيب أو صيدلي.")
NOTICE_AR = "معلومات عامة فقط وليست نصيحة طبية. الإجابة بالإنجليزية لأنها منقولة حرفيًا من المصدر."

# Refusal thresholds. Tune them on the "dev" questions in eval_questions.json only.
MIN_SCORE_RATIO = 0.25  # best BM25 score as a share of the best score the question could earn
MIN_COVERAGE = 0.6    # share of the question's (idf-weighted) terms the best passage must contain
TITLE_BOOST = 0.5     # bonus for passages whose topic title contains words from the question
EXTRA_PASSAGE_RATIO = 0.85   # other passages are quoted only if they score this close to the best one

STOP = set("""a an the and or of to in on for with is are was were be been it this that these those
what which who whom how why when where do does did can could should would i my me you your we our
at by from as about into than then so if not no any have has had there their they them its
tell please explain describe give know between difference also""".split())

# Questions about the asker's own health, doses, or "should I" decisions.
ADVICE = [re.compile(p, re.I) for p in (
    r"\b(do|did|could|might|may) i have\b",
    r"\bam i (having|going|likely|at risk)\b",
    r"\bshould i\b",
    r"\bcan i (take|use|stop|skip|drink|eat|give|mix)\b",
    r"\b(my|our) (child|son|daughter|baby|kid|mother|father|mom|dad|wife|husband|doctor|symptoms?)\b",
    r"\bi (have|am having|feel|keep getting)\b",
    r"\bdos(e|es|age|ing)\b",
    r"\bwhat should i do\b",
    r"\bdiagnos(e|is) (me|my|for me)\b",
    r"\bprescri(be|ption) (me|my|for me)\b",
    r"\bis it safe (for me|to take|if i)\b",
)]


def tokens(s):
    return [w for w in re.findall(r"[a-z0-9]+", s.lower())
            if w not in STOP and (len(w) > 1 or w.isdigit())]


def stem(w):
    """Light suffix stripping. What matters is that both forms of a word land on the same stem."""
    if len(w) > 4 and w.endswith("ies"):
        w = w[:-3] + "y"
    elif len(w) > 5 and w.endswith("ing"):
        w = w[:-3]
    elif len(w) > 4 and w.endswith("ed"):
        w = w[:-2]
    elif len(w) > 4 and w.endswith("es"):
        w = w[:-2]
    elif len(w) > 3 and w.endswith("s") and not w.endswith(("ss", "us", "is")):
        w = w[:-1]
    if len(w) > 3 and w.endswith("e"):
        w = w[:-1]
    if len(w) > 3 and w.endswith("y"):
        w = w[:-1] + "i"
    return w


def terms(s):
    return [stem(w) for w in tokens(s)]


def split_sentences(text):
    return re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(])", text.strip())


def load_passages(corpus_dir=None, size=3):
    """One passage = `size` consecutive sentences of a topic, keeping title and URL."""
    corpus_dir = corpus_dir or CORPUS_DIR
    passages = []
    for path in sorted(glob.glob(os.path.join(corpus_dir, "*.txt"))):
        with open(path, encoding="utf-8") as f:
            raw = f.read()
        t = re.search(r"^TITLE: (.*)$", raw, re.M)
        u = re.search(r"^URL: (.*)$", raw, re.M)
        if not (t and u and "\n\n" in raw):
            continue
        name = os.path.splitext(os.path.basename(path))[0]
        sents = split_sentences(raw.split("\n\n", 1)[1])
        for i in range(0, len(sents), size):
            chunk = sents[i:i + size]
            text = " ".join(chunk)
            if len(text) > 40:
                passages.append({"id": f"{name}#p{i // size + 1}", "title": t.group(1),
                                 "url": u.group(1), "text": text, "sents": chunk})
    return passages


class Index:
    """BM25 over passages. The topic title is indexed with each passage so topic names match."""

    def __init__(self, passages, k1=1.5, b=0.75):
        if not passages:
            raise ValueError("no passages loaded - run build_corpus.py first")
        self.p, self.k1, self.b = passages, k1, b
        docs = [terms(p["title"] + " " + p["text"]) for p in passages]
        self.sets = [set(d) for d in docs]
        self.titles = [set(terms(p["title"])) for p in passages]
        self.tf = [Counter(d) for d in docs]
        self.len = [len(d) for d in docs]
        self.avg = sum(self.len) / len(self.len)
        n = len(docs)
        df = Counter(t for d in self.sets for t in d)
        self.idf = {t: math.log(1 + (n - c + .5) / (c + .5)) for t, c in df.items()}
        self.max_idf = math.log(1 + (n + .5) / .5)   # weight of a word the corpus has never seen

    def score(self, q, i):
        s = 0.0
        for t in q:
            f = self.tf[i].get(t, 0)
            if f:
                norm = self.k1 * (1 - self.b + self.b * self.len[i] / self.avg)
                s += self.idf[t] * f * (self.k1 + 1) / (f + norm)
        # A question that names a topic should prefer that topic's own passages over
        # passages of other topics that merely repeat the same words.
        s += TITLE_BOOST * sum(self.idf.get(t, 0) for t in set(q) if t in self.titles[i])
        return s

    def search(self, query, k=3):
        q = terms(query)
        ranked = sorted(((self.score(q, i), i) for i in range(len(self.p))), reverse=True)[:k]
        return ranked, q

    def ceiling(self, q):
        """Rough upper bound on a passage's score for this question, so scores compare across corpus sizes."""
        return sum(self.idf.get(t, self.max_idf) for t in set(q)) * (self.k1 + 1)

    def coverage(self, q, i):
        """Weighted share of the question's words found in passage i. Unknown words weigh the most."""
        total = got = 0.0
        for t in set(q):
            w = self.idf.get(t, self.max_idf)
            total += w
            if t in self.sets[i]:
                got += w
        return got / total if total else 0.0


# Section headings in the source ("What is glaucoma?") and sentences that start with a pronoun
# ("This type causes...") make poor answers on their own, so they are used only as a last resort.
DANGLING = re.compile(r"^(this|these|those|it|they|its|that|such)\b", re.I)


def usable(sentence):
    return not sentence.rstrip().endswith("?") and not DANGLING.match(sentence)


def is_advice_request(question):
    return any(p.search(question) for p in ADVICE)


def refusal(reason, lang="en"):
    texts = {("advice", "en"): REFUSAL_ADVICE, ("not_covered", "en"): REFUSAL_UNCOVERED,
             ("advice", "ar"): REFUSAL_ADVICE_AR, ("not_covered", "ar"): REFUSAL_UNCOVERED_AR}
    return {"status": "refused", "reason": reason, "lang": lang, "text": texts[(reason, lang)],
            "sentences": [], "sources": [], "notice": None, "interpreted": None}


def answer(index, question):
    question = question.strip()
    lang = "ar" if arabic.has_arabic(question) else "en"
    query, interpreted = question, None
    if lang == "ar":
        if arabic.is_advice(question) or is_advice_request(question):
            return refusal("advice", lang)
        query, found_topic = arabic.to_english(question)
        interpreted = query
        if not found_topic:
            return refusal("not_covered", lang)
    elif is_advice_request(question):
        return refusal("advice", lang)

    hits, q = index.search(query)
    if not hits or not q:
        return refusal("not_covered", lang)
    best_score, best_i = hits[0]
    if best_score < MIN_SCORE_RATIO * index.ceiling(q) or index.coverage(q, best_i) < MIN_COVERAGE:
        return refusal("not_covered", lang)

    qset = set(q)
    picked = []                       # (passage index, position in passage, sentence)
    for rank, (score, i) in enumerate(hits):
        if rank > 0 and score < best_score * EXTRA_PASSAGE_RATIO:
            continue
        scored = [(len(qset & set(terms(s))), pos, s) for pos, s in enumerate(index.p[i]["sents"])]
        scored = [x for x in scored if x[0] > 0]
        pool = [x for x in scored if usable(x[2])] or scored
        pool.sort(key=lambda x: (-x[0], x[1]))
        picked += [(i, pos, s) for _, pos, s in pool[:2 if rank == 0 else 1]]
    order = {i: r for r, (_, i) in enumerate(hits)}
    picked.sort(key=lambda x: (order[x[0]], x[1]))   # best-scoring passage first, then reading order
    if not picked:
        return refusal("not_covered", lang)

    number, sources, sentences = {}, [], []
    for i, _, s in picked:
        if i not in number:
            p = index.p[i]
            number[i] = len(sources) + 1
            sources.append({"n": number[i], "id": p["id"], "title": p["title"], "url": p["url"],
                            "passage": p["text"], "score": round(dict(hits_by_i(hits))[i], 2)})
        sentences.append({"text": s, "cite": number[i]})

    notice = NOTICE_AR if lang == "ar" else NOTICE
    body = " ".join(f"{s['text']} [{s['cite']}]" for s in sentences)
    refs = "\n".join(f"[{s['n']}] {s['title']} ({s['id']}) - {s['url']}" for s in sources)
    return {"status": "answered", "reason": None, "lang": lang,
            "text": f"{body}\n\nSources:\n{refs}\n\n{notice}",
            "sentences": sentences, "sources": sources, "notice": notice, "interpreted": interpreted}


def hits_by_i(hits):
    return [(i, s) for s, i in hits]


def main():
    index = Index(load_passages())
    if len(sys.argv) > 1:
        print(answer(index, " ".join(sys.argv[1:]))["text"])
        return
    print("Ask a medical question (empty line to quit).")
    while True:
        q = input("> ").strip()
        if not q:
            break
        print(answer(index, q)["text"], "\n")


if __name__ == "__main__":
    main()
