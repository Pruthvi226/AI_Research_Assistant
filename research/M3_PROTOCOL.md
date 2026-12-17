# M3 claim and figure baseline protocol

Before scoring, freeze a SciFact claim/document classification baseline using
the original official train/dev claim partitions. For each cited document,
select its five highest lexical-overlap sentences using the claim, without
using gold rationales. Gold support/contradiction labels apply to annotated
claim/document pairs; other cited pairs are insufficient evidence. Exclude and
count conflicting evidence labels rather than choosing one. TF-IDF unigram/
bigram features (max 20000, min document frequency two) and balanced logistic
regression (seed 42, max 500 iterations) are fixed before dev evaluation. Report
macro/per-class F1, confusion matrix, counts, Brier score and majority baseline.
This candidate-evidence classification experiment is not a full-corpus verifier.
Retain official splits and audit repeated claims/paper IDs without silently
changing the benchmark. No private uploads enter training.

The original SciFact terms distinguish CC-BY-4.0 claim annotations from ODC-By-1.0
abstracts. Preserve attribution and original/mirror terms; do not publish raw
text or weights. Dataset archive SHA256 is frozen by the evaluation script.

Figure software validation uses authored synthetic PDFs with known inserted
images and native captions. It measures extraction and caption association
against those known annotations, and must be labeled synthetic. No scientific
figure-retrieval quality or visual embedding result follows from synthetic
software checks. Public SciCap/CLIP studies require separately reviewed data,
model revisions and resource budgets before those results can be claimed.
