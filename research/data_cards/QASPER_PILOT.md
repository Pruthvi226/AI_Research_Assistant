# QASPER evidence QA pilot data card

Source: [Ai2 QASPER card](https://huggingface.co/datasets/allenai/qasper),
declared CC-BY-4.0. Attribution: Dasigi et al. (2021). Original train/dev v0.3:
`https://qasper-dataset.s3.us-west-2.amazonaws.com/qasper-train-dev-v0.3.tgz`.
SHA256: `a28fdf966db827bcee3d873107d6b6669864fb7ca8fbf73a192f5e39191bdb5a`.
Official evaluator source:
`https://raw.githubusercontent.com/allenai/qasper-led-baseline/main/scripts/evaluator.py`;
reviewed SHA256 `781aba7cd8e524bef4f0a1b4bf3504e5b02cb1d8d5bf32a8f0a89dfa83e86bfe`.
The runner refuses a different evaluator rather than executing arbitrary code.

First 20 questions in numeric paper-ID order from dev were selected before
scoring. Boolean, unanswerable and free-form questions were retained. This is
a convenience pilot, not a full benchmark score. Paragraphs have no page/bbox
annotations; none are invented. Raw public answers/evidence remain local,
while reports contain IDs and measured metrics. Only the official evaluator's
text-evidence option is used. No private uploads, provider calls or human
entailment labels were added. Answer F1 and Evidence F1 are poor enough to
require substantial method development before any release-quality claim.
