# Automated figure review pilot

Two separate automated reviewers, AI-M3-R01 and AI-M3-R02, each assessed 28 items in orchestration sessions with no inherited conversation history. A third session, AI-M3-ADJ01, independently examined four disagreements following schema validation and SHA-256 locking of both reviewer exports. The interface did not expose immutable model identifiers, model versions, or sampling parameters. Model-family diversity remains unverified, and shared model behavior could correlate errors.

The four figure assets came from one rights-reviewed paper in the archived PMC pilot. Each asset and the source item index matched the private checkpoint manifest. The coordinator crossed four previously frozen caption-informed queries with those four figures, which yielded 16 relevance pairs, then reused 12 caption link, caption accuracy and visible-fact assessments. Each reviewer received independently shuffled items with random reviewer-specific sample and figure aliases. Relevance packets omitted captions and source target keys. Each reviewer saved its relevance export before opening the caption packet. The rubric, packet hashes, output hashes and per-task results are recorded in the aggregate report. [Machine-readable results](figure-pilot-v1.json)

The evaluation used ordinal relevance grades from 0 through 3 and allowed `UNJUDGED`. Reviewers referenced blinded figure IDs, gave confidence scores and documented evidence-specific rationales. Strict validation checked item coverage, allowed labels, confidence bounds, figure IDs and nonempty rationales. Agreement is exact label agreement and unweighted Cohen's kappa. Kappa is computed on jointly judged rows, and is undefined when expected agreement equals 1. No reviewer abstained in this pilot.

| Assessment | Exact agreement | Cohen's kappa |
| --- | ---: | ---: |
| Figure relevance | 13/16 | 0.739 |
| Caption link | 4/4 | Undefined |
| Caption correctness | 4/4 | 1.000 |
| Factual consistency | 3/4 | 0.500 |

The adjudicator considered the two competing rationales and the image for each disagreement. The three disputed relevance pairs received grades 1, 2 and 3. The disputed factual consistency item was resolved as unclear. The final decisions summarize exploratory judgments for this small, clustered sample. Caption-informed queries and one paper constrain generalization.

A separate Tesseract 5.3.4 check using English and page segmentation mode 11 yielded text for all four pilot figures. No compatible independent transcriptions were available for CER, WER, numerical preservation or scientific symbol preservation. QASPER's recorded reference-based test metrics and SciFact's recorded evidence metrics remain separate from this figure pilot. The recovered archives lacked the original QASPER candidates and citation passages. A separate pinned GPU replay recovered inputs for the QA pilot below. Suitable held-out three-class claim review material remains unavailable. Genuine human roles M3-R01, M3-R02 and M3-ADJ01 remain unassigned.

The raw packets, alias mapping, normalized judgments and adjudication evidence remain private. To reproduce agreement from recovered exports, join each alias to the coordinator's sample key, compare each pair within its task, and compute kappa as `(p_observed - p_expected) / (1 - p_expected)`. Compute `p_expected` from the product of the reviewers' marginal label proportions on jointly judged pairs. Verify each packet and output SHA-256 against the aggregate before joining. A fresh reviewer run can produce different labels.

## Automated QASPER semantic review pilot

The coordinator froze the rubric and sampling policy before examining replayed official test candidates. The policy uses seeded SHA-256 ordering to select one question from each of six distinct test papers. It supplies the abstract, up to six source paragraphs ranked by query term overlap, and the citations returned with either candidate. A development check based on the published QASPER development partition exercised the option to abstain when the supplied passage was insufficient. A separate synthetic numerical check yielded the expected supported and contradicted labels. The check context was isolated from the test reviewers. [Official protocol replay](../../reports/level-b-qasper-official-replay.json)

Each of two reviewers assessed both candidates on six dimensions. Candidate order was randomized independently for each reviewer, and sample, citation and candidate identifiers were pseudonymized. Reviewers could leave a dimension unjudged and record unsupported or contradicted atomic claims. Candidate wording and style remain visible. The coordinator required an evidence-specific rationale and validated the evidence IDs against each packet. A separate adjudicator received disputed candidates after both initial exports were validated and hashed. A candidate enters adjudication when a rubric label differs or the reviewers' unsupported or contradictory claim lists differ after case and whitespace normalization.

This exploratory sample does not estimate benchmark-wide semantic rates. The supplied excerpts can be incomplete. The report records raw agreement, judged denominators and Cohen's kappa for each dimension, automated adjudication outcomes and a separate reference-compatibility check against eligible published answerability judgments. It contains aggregate counts and checksums. Candidate text, paper excerpts and individual rationales remain outside the release.

| QA assessment | Exact agreement | Jointly judged | Cohen's kappa |
| --- | ---: | ---: | ---: |
| Answer correctness | 10/12 | 12 | 0.571 |
| Citation relevance | 9/12 | 12 | 0.625 |
| Citation sufficiency | 11/12 | 12 | 0.760 |
| Citation completeness | 11/12 | 12 | 0.760 |
| Source consistency | 11/12 | 12 | 0.765 |
| Abstention appropriateness | 12/12 | 0 | Undefined |

The adjudicator resolved eight disputed candidates. Final correctness ratings for generation were two partial and four incorrect. Extraction received one partial and five incorrect ratings. Citation labels can differ because a passage may support an off-topic candidate while being irrelevant to the question. Published QASPER annotations included five unanimously answerable and one mixed-reference question in this sample. All candidates answered, leaving zero eligible abstentions for the reference comparison. [QA pilot aggregate results](qa-semantic-pilot-v1.json)
