# M3 progress at GitHub push

This milestone is **not complete**. M4/M5 gates have not been claimed or passed.

Implemented and exercised: original SciFact train/dev cited-document claim
classification with TF-IDF/logistic regression; bounded embedded-image region
extraction from owned uploaded PDFs; nearest-below native-caption association;
private authenticated image access; an Evidence Explorer in the existing lab.
The existing bounded job manager runs figure extraction, with the same owner
filters as other document jobs. This job facade remains in-process, not durable.

Measured claim results are in `research/reports/m3-scifact-claims.json`:
919 training pairs, 340 dev pairs, macro F1 0.429838 versus majority 0.192469,
multiclass Brier 0.661319. Gold rationales are not input features. This evaluates
cited-document candidates, not full-corpus verification. The official splits
share 181 paper IDs and two exact claim texts; no clean paper-disjoint score or
significance claim follows. Per-class metrics, confusion matrix and example IDs
are retained. Original annotations are CC-BY-4.0 and abstracts ODC-By-1.0;
raw texts and weights remain local. A NumPy vocabulary serialization failure
was corrected; the failed partial checkpoint was preserved privately and the
successful checkpoint was published atomically.

Figure checks use authored synthetic PDFs with known image placement and native
captions, including a rotated page. Real Flask tests verify anonymous denial,
cross-owner denial for manifests/jobs/images, successful owner extraction and
`private, no-store` image responses. These are software checks, not scientific
figure-detection or visual retrieval scores. Extraction inspects at most 12 pages,
limits regions/pixels/bytes, records bbox/page/checksum/rotation, and labels
caption links as requiring review. Empty/missing-caption states are visible.

Commands run before push: `python scripts/upgrade_baseline.py verify` passed
70 tests plus four smoke checks; frontend lint, seven unit tests and production
build passed. The preceding M2 browser run passed eight tests including actual
neural jobs and three-size accessibility. The new Figure Explorer has backend
integration coverage and build/lint validation; its complete browser workflow
has not yet been run. Historical screenshots were restored after browser tests.

The follow-up increment adds case-insensitive caption filtering within the selected
document and reopens the saved manifest without a new extraction job. The browser
test exercises real upload, extraction, private crops, search and reopening using
an authored two-caption PDF. It caught and verified a fix for the figure selector
using the filename in place of the document ID returned by the list API.

Still required for M3: vector-region/structured-table extraction,
visual embeddings/fusion, a licensed public figure evaluation, an evaluated NLI
model, and figure correction controls. No placeholder
metrics or model success states stand in for those capabilities. M4 model
promotion/rollback/serving/resource gates and M5 final white paper/release remain
unfinished. No paid infrastructure was provisioned or production deployment run.

Raw PDFs, crops, database backups, source datasets, optimizer states and model
weights are ignored and excluded from the GitHub push. Rollback code to the M2
commit `5fa8f4e6`; additive data remains local and original records are preserved.
Figure assets become inaccessible when their source document is deleted; physical
cleanup/retention of derived crops remains an outstanding production task.

M3.1 has a fixture-tested validation and freeze command for a rights-reviewed PMC figure corpus. Source curation and independent annotations remain pending. See the [candidate corpus data card](../../research/data_cards/PMC_FIGURE_CORPUS.md).

The caption-only lexical benchmark now checks the frozen corpus and judgment hashes and reports metrics by query origin. Authored-fixture execution passed. Public figure retrieval and the independent evaluation gates remain pending.

The rights-reviewed PMC Cloud acquisition pilot froze nine figures from three papers. The reviewer CLI and evaluation protocol support blinded packets, agreement and adjudication. The independent annotations and larger evaluation corpus remain pending. See the [gate evidence](ACCEPTANCE.md) for individual status entries.

The current single-process Flask deployment now physically removes derived figure assets during owner-authorized document deletion. Extraction staging is cleaned on failure and guarded against concurrent deletion in that process.

MuLMS-Img external annotation verification scored a frozen official-test subset of 43 figures and 76 published domain-expert queries. Known-target Hit@5 was 0.8684 with captions and 0.5263 with published human transcriptions. The comparison is positive-only. It leaves the graded relevance, machine OCR and visual retrieval gates open. Blinded caption review packets were prepared for the two placeholder aliases. See [external judgments](M3_EXTERNAL_JUDGMENTS.md).

Actual Tesseract 5.3.4 produced nonempty text on eight of nine rights-reviewed PMC pilot figures. There are no independent transcription references for this seed. The exploratory CUDA caption-only MuLMS comparison used the same 76 queries and 43 candidates as the published-association diagnostic. Dense Hit@5 was 0.934 versus lexical 0.868, with a paired exploratory interval touching zero and lower dense MRR@10. The default caption BM25 is retained. The [final matrix](FINAL_ACCEPTANCE_MATRIX.md) distinguishes these measurements from outstanding OCR retrieval, visual model and human gates.
