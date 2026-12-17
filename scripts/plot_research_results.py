"""Generate the manuscript's publication figure from tracked experiment reports."""

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]


def report(name):
    return json.loads((ROOT / "research" / "reports" / (name + ".json")).read_text())


def main():
    baseline = report("m3-mulms-annotation-diagnostic")["metrics"]
    dense = report("m3-mulms-dense-caption")["metrics"]
    figure, axes = plt.subplots(1, 2, figsize=(9.0, 3.1), width_ratios=[1.3, 1], layout="constrained")
    for axis in axes:
        axis.spines[["top", "right"]].set_visible(False)
    metrics = ["known_hit@1", "known_hit@5", "known_hit@10", "known_mrr@10"]
    x = list(range(4))
    axis = axes[0]
    series = [
        ("Caption BM25", [baseline[m]["caption_bm25"] for m in metrics], "#1c6480"),
        ("Dense caption", [dense[m]["dense"] for m in metrics], "#b95020"),
        ("Human transcription BM25", [baseline[m]["human_transcription_bm25"] for m in metrics], "#6a5981"),
    ]
    for index, (label, values, color) in enumerate(series):
        axis.bar([position + (index - 1) * .25 for position in x], values, width=.23,
                 label=label, color=color, zorder=2)
    axis.set(xticks=x, xticklabels=["Hit@1", "Hit@5", "Hit@10", "MRR@10"], ylim=(0, 1.24),
             ylabel="Known-target score", title="A   MuLMS-Img annotation diagnostic")
    axis.set_yticks([0, .25, .5, .75, 1])
    axis.legend(frameon=False, fontsize=7, loc="upper left")
    axis.grid(axis="y", alpha=.2, zorder=0)
    axis = axes[1]
    for y, metric in enumerate(metrics):
        result = dense[metric]["exploratory_dense_minus_lexical"]
        left, right = result["ci95"]
        axis.hlines(y, left, right, color="#b95020", linewidth=2)
        axis.scatter(result["difference"], y, color="#b95020", zorder=2)
    axis.axvline(0, color="#555555", lw=1, ls="--")
    axis.set(yticks=x, yticklabels=["Hit@1", "Hit@5", "Hit@10", "MRR@10"], ylim=(3.5, -.5),
             xlabel="Dense minus caption BM25 (95% interval)", title="B   Paired exploratory differences")
    output = ROOT / "research" / "manuscript" / "mulms-retrieval"
    figure.savefig(output.with_suffix(".png"), dpi=300)
    figure.savefig(output.with_suffix(".pdf"), metadata={"CreationDate": None})


if __name__ == "__main__":
    main()
