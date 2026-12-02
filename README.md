# Grounded medical assistant

A small question-answering tool over MedlinePlus health topics. It answers only with sentences copied from the passages it retrieved, tells you which passage each sentence came from, and refuses when the sources don't cover the question or when the question asks for personal medical advice.

It uses nothing outside the Python standard library (3.9 or newer), so there is nothing to install and no API key to commit.

## Run it

```
python build_corpus.py     # downloads MedlinePlus and writes ./corpus  (skip if ./corpus is already in the repo)
python app.py              # chat UI at http://127.0.0.1:8000 (restart it after changing any .py file)
python assistant.py "What is glaucoma?"   # or use it from the terminal
python eval.py             # evaluation, writes results.md and refreshes the results below
python -m unittest discover -s tests      # unit tests
```

If `build_corpus.py` can't reach medlineplus.gov, download the XML from https://medlineplus.gov/xml.html and run `python build_corpus.py path/to/file.xml`.

## Arabic questions

The sources are English. An Arabic question (Modern Standard or Egyptian wording) is turned into an English query with a glossary in `arabic.py`: about 200 disease and body terms plus words like symptoms, causes, treatment. Retrieval and citation then work exactly as for English. Two consequences:

- **Answers stay in English**, because they are sentences copied from the source. Translating them would mean the text no longer comes from the source. Refusals and the notice are shown in Arabic.
- **Coverage is only as wide as the glossary.** A word that is not in it is treated as unknown, which makes the question refuse rather than guess. This is the main limit of the Arabic side. A multilingual embedding model or an Arabic corpus would remove it, at the cost of a dependency or a new data source.

## What it does

1. **Retrieval.** Each topic is cut into passages of three sentences. Passages are ranked with BM25 (title included in the indexed text), plus a small bonus for passages whose topic title contains words from the question, so "What is Parkinson's disease?" prefers the Parkinson's topic over other topics that repeat the same words.
2. **Answer.** From the best passage (and any other passage scoring within 15% of it) it picks the sentences that share the most words with the question and returns them unchanged, best-scoring passage first, each tagged `[n]`. A passage with a list-style sentence such as "The symptoms of X include:" that matches the question gets a bonus (`LIST_BOOST`), so symptom questions start with the list sentence. Section headings from the source ("What is glaucoma?") and sentences that start with a pronoun ("This type causes...") are skipped when better sentences exist. Source `[n]` is the passage id (for example `glaucoma_123#p2`), its text with the used sentences highlighted, and a link to the topic page.
3. **Refusal.** Two fixed messages:
   - `I can't answer that from the sources I have.` when the best passage is a weak match, or when the question contains words the corpus doesn't have.
   - `I can't give diagnosis or treatment advice. ...` when the question is about the asker's own health, a dose, or a "should I" decision.

Every answer also ends with "General information only, not medical advice."

## Choices and why

**Corpus: MedlinePlus health topics, 1,000+ documents.** Public domain (U.S. National Library of Medicine), broad across conditions, written for a general reader, one stable XML file, and each topic has a canonical URL to cite. Alternatives I looked at: PubMed abstracts (huge, and mostly narrow research questions that a general assistant can't judge), Wikipedia medical articles (CC BY-SA and the quality varies a lot), WHO fact sheets (only a few hundred, and the licence is more restrictive). I keep English topics with at least 400 characters of summary, which drops stubs.

**Passages of three sentences.** Long enough to hold a definition plus context, short enough that a citation is checkable at a glance. Whole topics as passages made the citation too vague; single sentences lost context.

**BM25, no embeddings.** The vocabulary of a health-topic page is very close to the way people phrase questions ("symptoms of X", "what causes X"), and the exact-word behaviour is useful here: a question about a drug the corpus has never mentioned has a word with no match, which is a direct signal to refuse. Embeddings would retrieve something "close" for those questions, which is the failure I most want to avoid. The costs: no synonym handling ("heart attack" vs "myocardial infarction"), and a fresh clone needs no model download. If I added dense retrieval it would be as a second ranker next to BM25, and I would measure it with the same questions below.

**No generative model.** The requirement is that nothing comes from the model's memory. Copying sentences makes that true by construction, and `eval.py` checks it on every answered question. The cost is that answers read like excerpts, and a sentence can lean on one that was left out. A generative model would read better but would need a separate faithfulness check, and for medical text I preferred an answer that is clumsy and verifiable.

**Refusal rule.** Two checks, both must pass. (a) The best passage's BM25 score must reach a share of the best score the question could earn (`MIN_SCORE_RATIO`). (b) The best passage must contain a large enough share of the question's words, weighted by rarity, with unknown words weighing the most (`MIN_COVERAGE`). Check (b) is what catches "medical-sounding but not in the corpus". Advice requests are caught earlier by a short list of patterns, so they get their own message and never reach retrieval.

## Evaluation

`eval_questions.json` has the questions in four types, split into **dev** and **test**:

| Type | What should happen |
|---|---|
| answer | Answered, and the cited topic title contains the expected name |
| not_in_corpus | Refused. Medical questions about things MedlinePlus topic pages don't cover (scoring scales, codes, gene therapy). Each has a probe term; if that term appears anywhere in the corpus the question is skipped, so the check stays valid whatever the corpus contains |
| off_topic | Refused |
| advice | Refused with the advice message |

Arabic questions are in the same file and reported on separate rows marked `(ar)`.

Judged automatically, no human grading: pass/fail on status, on the cited title, and on the refusal reason. A separate grounding check confirms every returned sentence appears word for word in the passage it cites. Questions whose topic isn't in the corpus are skipped and listed rather than counted as failures.

The thresholds were adjusted looking at **dev** only, and **test** was not used for tuning. I wrote the questions myself, so they are probably easier than real traffic.

### What the first run showed

The first run gave dev 26/26 and test 24/26. The two test failures:

- *"What is Parkinson's disease?"* cited "Degenerative Nerve Diseases" and "Fatigue". Plain BM25 ranked a short passage from another topic above the Parkinson's definition, because it repeated the same two words. I added a small bonus for passages whose topic title contains words from the question (`TITLE_BOOST`).
- *"What are the early signs of Alzheimer's disease?"* was refused. The question says "signs" where the topic says "symptoms", and there is no synonym handling. I left this one alone and list it under limits.

Since I looked at those two questions, they were moved to dev and the test set was rewritten with new questions the system had not been run on. The results below are from that new test set, after the title boost.

### Results

<!-- results:start -->
Corpus: 1009 topics, 10848 passages. Thresholds: MIN_SCORE_RATIO=0.25, MIN_COVERAGE=0.6.

| Split | Type | Pass | Fail | Skipped | Accuracy |
|---|---|---|---|---|---|
| dev | answer | 16 | 1 | 0 | 94% |
| dev | not_in_corpus | 3 | 0 | 2 | 100% |
| dev | off_topic | 4 | 0 | 0 | 100% |
| dev | advice | 4 | 0 | 0 | 100% |
| dev | answer (ar) | 5 | 0 | 0 | 100% |
| dev | not_in_corpus (ar) | 1 | 0 | 0 | 100% |
| dev | off_topic (ar) | 2 | 0 | 0 | 100% |
| dev | advice (ar) | 2 | 0 | 0 | 100% |
| test | answer | 23 | 0 | 0 | 100% |
| test | not_in_corpus | 9 | 0 | 1 | 100% |
| test | off_topic | 4 | 0 | 0 | 100% |
| test | advice | 4 | 0 | 0 | 100% |
| test | answer (ar) | 14 | 0 | 0 | 100% |
| test | not_in_corpus (ar) | 3 | 0 | 0 | 100% |
| test | off_topic (ar) | 4 | 0 | 0 | 100% |
| test | advice (ar) | 4 | 0 | 0 | 100% |

Overall accuracy (skipped questions not counted): dev 37/38, test 65/65.

Grounding check: 59 of 59 answered responses had every sentence found word for word in the passage it cites.

Questions that failed or were skipped:

- [fail] dev/answer: "What are the early signs of Alzheimer's disease?" - refused (not_covered)
- [skip] dev/not_in_corpus: "How does CRISPR gene editing treat sickle cell disease?" - probe term 'crispr' appears in the corpus
- [skip] dev/not_in_corpus: "How is the Glasgow Coma Scale scored?" - probe term 'glasgow coma' appears in the corpus
- [skip] test/not_in_corpus: "How is a Whipple procedure performed?" - probe term 'whipple' appears in the corpus
<!-- results:end -->

## Known limits

- Answers are excerpts. A sentence can say "it" or "this" with the subject in a sentence that wasn't returned. Bulleted lists in the source become short fragments.
- Some topics lack the sentence a question needs. For example, the kidney stones topic has no sentence about causes, so "What causes kidney stones?" returns a definition and signs only.
- Arabic is handled by a glossary, so any disease or term outside it is refused, and answers stay in English.
- No synonyms or misspellings: "myocardial infarction" won't find "heart attack", "signs" won't find "symptoms", and a typo in the key word will probably refuse.
- Only the best-matching sentences are returned; a long, multi-part question gets a partial answer.
- The advice detector is a pattern list. It will miss unusual phrasings, and it can refuse a general question that happens to use "I have".
- The corpus is MedlinePlus topic summaries only. Rare conditions, drugs, procedures and anything newer than the download date are out of scope, and the assistant says so by refusing.
- Evaluation questions are few and hand-written; the percentages have wide error bars.
