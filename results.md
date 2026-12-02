# Evaluation results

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
