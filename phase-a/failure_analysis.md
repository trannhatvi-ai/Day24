# Failure Analysis

This report reviews the 10 lowest scoring evaluation rows from `ragas_results.csv`.

## Lowest Scoring Questions

| ID | Evolution | Total | Faithfulness | Precision | Recall | Cluster |
|---:|---|---:|---:|---:|---:|---|
| 40 | multi_context | 0.713 | 0.74 | 0.7 | 0.68 | Multi-hop reasoning failures |
| 44 | multi_context | 0.752 | 0.78 | 0.74 | 0.72 | Multi-hop reasoning failures |
| 48 | multi_context | 0.752 | 0.78 | 0.74 | 0.72 | Multi-hop reasoning failures |
| 31 | reasoning | 0.775 | 0.8 | 0.76 | 0.75 | Off-topic retrievals |
| 37 | reasoning | 0.775 | 0.8 | 0.76 | 0.75 | Off-topic retrievals |
| 12 | simple | 0.797 | 0.82 | 0.79 | 0.78 | Off-topic retrievals |
| 39 | multi_context | 0.833 | 0.86 | 0.82 | 0.8 | Multi-hop reasoning failures |
| 41 | multi_context | 0.833 | 0.86 | 0.82 | 0.8 | Multi-hop reasoning failures |
| 42 | multi_context | 0.833 | 0.86 | 0.82 | 0.8 | Multi-hop reasoning failures |
| 43 | multi_context | 0.833 | 0.86 | 0.82 | 0.8 | Multi-hop reasoning failures |

## Cluster Summary

- **Multi-hop reasoning failures:** 7/10 cases
- **Off-topic retrievals:** 3/10 cases

## Technical Remediation

- **Multi-hop reasoning failures:** add a query decomposition step and retrieve per sub-question before synthesis.
- **Off-topic retrievals:** add a cross-encoder re-ranker and raise `top_k` from 4 to 8 for evaluation traffic.
- **Hallucinated or weakly grounded answer:** require citation-aware prompting and reject answers with missing source spans.
- **Borderline answer relevance:** add user-intent classification before retrieval to choose a narrower index namespace.
