# Stage 2A frozen query inspection — 2026-12-09

**Scope:** all 40 distinct executable `(source, expression, limit)` keys and the one intentional compilation failure in the checksum-verified six-arm manifest. The companion [70-row inventory](stage2a-query-inventory-2026-12-09.csv) joins every arm, question, selected plan, sub-query, expression, source, limit and status. Key IDs below follow first appearance in the manifest. Repeated appearances under different plans are visible in the CSV. This is an **offline qualitative audit**; predictions below are not measured mining outcomes or relevance judgments.

The questions cover natural remedies for gout (Q1), CAR-T versus bispecific antibodies in diffuse large B-cell lymphoma (Q2), and reducing LLM hallucinations (Q3). The frozen compiler uses unfielded PubMed terms and `all:` arXiv phrases, without explicit synonym OR groups, MeSH, `[tiab]` or arXiv categories. PubMed's automatic term mapping can change the meaning of untagged terms; field tags disable that mapping. arXiv supports `ti`, `abs`, `cat` and `all` fields. These are future comparison candidates, not changes to this baseline. [PubMed syntax](https://pubmed.ncbi.nlm.nih.gov/help/) · [arXiv API manual](https://github.com/arXiv/arxiv-docs/blob/develop/source/help/api/user-manual.md).

## Q1 — gout (PubMed)

| Key | Frozen expression (abbreviated; exact bytes in CSV) | Qualitative assessment |
| --- | --- | --- |
| K01 | cherry + gout + uric acid AND systematic review | Relevant intervention; mandatory review facet may exclude trials and mechanistic papers. Cherry emphasis narrows the natural-remedies question. |
| K02 | turmeric/curcumin + gout + inflammation AND clinical trial | Intervention-specific; many required concepts may yield few records. Clinical trial facet may exclude preclinical evidence. |
| K03 | vitamin C + gout + serum uric acid AND randomized trial | Focused trial intent; may miss observational and synthesis evidence. Uric acid is a surrogate, not necessarily gout benefit. |
| K10 | gout natural supplement AND systematic review | Broad supplement class but singular wording and review facet; may omit diet and non-supplement approaches. |
| K11 | cherry + uric acid + gout + randomized controlled trial | Reused across four plans. Potentially restrictive; overlaps K01/K31 but has a different design constraint. |
| K12 | vitamin C + serum uric acid + gout AND clinical trial | Reused across three plans; overlaps K03/K32. |
| K13 | coffee intake gout risk meta-analysis | Addresses risk/prevention more directly than symptom treatment; may broaden the question's meaning. |
| K22 | adverse effects natural remedies gout patients | Safety direction; generic intervention term may retrieve heterogeneous papers. |
| K23 | natural xanthine oxidase inhibitors **arXiv** AND gout | `arXiv` is unnecessary in a PubMed expression and likely suppresses biomedical hits. Mechanism does not establish clinical benefit. |
| K27 | turmeric ginger xanthine oxidase inhibition gout | Requires two interventions together; may miss single-intervention work and is mechanistic. |
| K30 | natural remedies gout AND systematic review | Broadest remedy category among the review searches; review-only design may omit primary trials. Selected for pilot. |
| K31 | cherry gout serum uric acid | Broader cherry search than K01/K11; still surrogate-focused. |
| K32 | vitamin C gout uric acid | Broader vitamin C search than K03/K12; no clinical design requirement. |
| K33 | turmeric ginger gout inflammation AND clinical trial | Two interventions plus trial facet may be unnecessarily conjunctive. |

The selection heavily samples cherries, turmeric/ginger and vitamin C. It cannot test comprehensive natural-remedy coverage by itself. A future OR-group of synonyms and intervention families would need a separate, controlled compiler arm.

## Q2 — lymphoma comparison (PubMed)

| Key | Frozen expression (abbreviated; exact bytes in CSV) | Qualitative assessment |
| --- | --- | --- |
| K04 | CAR-T + DLBCL + efficacy + clinical trials | Single-arm efficacy search is aligned with one side of the comparison; trial and outcome terms may be restrictive. Selected for pilot. |
| K05 | bispecific antibody + DLBCL clinical studies + efficacy | Single-arm efficacy search, but `DLBCL clinical studies` is grouped as one unfielded span; possible translation/coverage issue. Selected for pilot. |
| K06 | safety + adverse events + CAR-T + bispecific + DLBCL | Requires both treatments in every record; likely misses separate safety cohorts. |
| K14 | CAR-T + DLBCL + outcomes AND clinical trial | Reused across three plans and overlaps K04; outcome synonym differs. |
| K15 | bispecific + DLBCL + outcomes AND clinical trial | Overlaps K05; may miss real-world and secondary evidence. |
| K16 | CAR-T AND bispecific/DLBCL/comparative | Reused across three plans. Direct-comparison focus may miss indirect comparisons that mention arms separately. |
| K17 | CAR-T + cytokine-release syndrome + DLBCL AND safety | Reused across three plans. Useful toxicity facet, but no bispecific comparator and CAR-T safety emphasis. |
| K24 | biomarkers predictive response CAR-T DLBCL | Exploratory subgroup question; indirect to comparative efficacy. |
| K28 | real-world outcomes CAR-T DLBCL registry | Observational evidence is useful, but only the CAR-T arm appears. |
| K34 | both treatments + DLBCL + comparative AND meta-analysis AND efficacy | High-specificity synthesis intent; multiple mandatory terms may exclude relevant network reviews. |
| K35 | CAR-T AND bispecific/DLBCL/head-to-head study | Direct-comparison intent; very narrow for a literature where direct trials may be scarce. |
| K36 | both treatments + CAR-T cytokine-release syndrome + DLBCL AND safety | Combines both arms with a CAR-T-specific adverse event; potential asymmetry and low recall. |

The **FAIL** row is A/Q2's third step. The selected sub-query asks for “Head-to-head or indirect comparison”; the frozen compiler raises `ValueError` because it cannot preserve that alternative. It has no expression, is not submitted and remains in all denominators. Changing it would change the accepted design. Across Q2, searches that require both arm names may undercount single-arm studies needed for an indirect comparison. K17/K24/K28 and K36 give CAR-T more dedicated facets than bispecific therapies, a possible selection bias.

## Q3 — LLM hallucinations (arXiv)

| Key | Frozen expression (abbreviated; exact bytes in CSV) | Qualitative assessment |
| --- | --- | --- |
| K07 | `all:"hallucination mitigation techniques" AND all:"large language models"` | Aligned to mitigation, but an exact multiword phrase may miss papers using different wording. Selected for pilot. |
| K08 | evaluation benchmarks + hallucination + LLM | Evaluation evidence, not necessarily a mitigation method. |
| K09 | `retrieval-augmented generation to reduce hallucinations` + LLM | Long exact phrase likely misses RAG papers phrased differently. |
| K18 | same K07 expression, limit 5 instead of 7 | Same source search with different slot limit: a distinct physical key but semantically redundant. |
| K19 | retrieval augmented generation to reduce hallucinations + `LLMs` | Acronym and exact phrase can miss full-name variants; overlaps K09/K37. |
| K20 | full RLHF/factual-consistency/LLM span | Entire method/outcome span is quoted; potential severe restriction. |
| K21 | `all:"chain" AND all:"thought prompting self consistency hallucination reduction"` | Hyphen processing splits “chain-of-thought” poorly; likely loses method intent. |
| K25 | knowledge grounding AND tool use AND factuality AND LLM | Multiple mandatory mechanisms; may exclude papers studying one method. |
| K26 | evaluation metrics AND hallucination detection AND LLM | Detection rather than reduction; useful measurement facet only. |
| K29 | post hoc verification AND fact-checking modules AND LLM outputs | Method-specific, exact phrases and module wording may be restrictive. |
| K37 | RAG AND factuality AND LLM | More concise than K09; omits hallucination wording but may find closely related papers. Selected for pilot. |
| K38 | RLHF AND hallucinations AND LLM | Better separated concepts than K20; still no synonym for RLHF or hallucination. |
| K39 | prompt engineering AND factuality AND hallucination control AND LLM | Four exact required phrases may be restrictive. |
| K40 | evaluation metrics AND benchmarks AND detecting hallucinations AND LLM | Measurement focus; not direct evidence of reduction. |

No arXiv query uses a category constraint, title/abstract distinction or controlled OR synonyms. A future arm can test those choices while retaining the same plan and selector. K07/K18 illustrate why physical-key accounting must include the slot limit; repeated expressions are not independent scientific observations.

## Pilot selection and interpretation

The five authorized keys are **K30, K04, K05, K07 and K37**: three PubMed and two arXiv keys covering all three questions, one broader Q1 review query, both Q2 treatment arms and two Q3 phrase styles. This selection is diagnostic, not a balanced outcome comparison. Expected native request count is 3 PubMed ESearch plus up to 3 EFetch plus 2 arXiv Atom requests (5–8 without retries, at most 16 if each eligible HTTP request uses its one allowed retry). The runner may stop a source after repeated failures or a long `Retry-After`. All other keys remain pending. Results, if obtained, must be reported separately from these qualitative expectations.
