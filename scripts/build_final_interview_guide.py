"""Assemble the historical Scientia 4 and verified Scientia 5 interview material."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT / "docs" / "SCIENTIA_4_INTERVIEW_PREPARATION.md"
NEW = ROOT / "docs" / "SCIENTIA_5_INTERVIEW_PREPARATION.md"
OUT = ROOT / "docs" / "SCIENTIA_AI_FINAL_INTERVIEW_PREPARATION.md"


def question_count(text: str) -> int:
    return len(re.findall(r"(?m)^\d+\. \*\*", text))


def main() -> None:
    old = OLD.read_text(encoding="utf-8")
    old_start = old.index("## 100 project-specific questions with answers")
    old_end = old.index("## Revised resume bullets", old_start)
    old_questions = old[old_start:old_end]
    new = NEW.read_text(encoding="utf-8")
    start = new.index("## 50 project-specific questions and answers")
    end = new.index("## Primary reading", start)
    new_questions = new[start:end].split("\n", 1)[1].strip()
    old_count = question_count(old_questions)
    new_count = question_count(new_questions)
    if old_count != 100 or new_count != 50:
        raise SystemExit(f"Expected >=100 old and >=50 new questions; found {old_count} and {new_count}")
    new_questions = re.sub(
        r"(?m)^(\d+)\. (\*\*.*)$",
        lambda m: f"{int(m.group(1)) + old_count}. {m.group(2)}",
        new_questions,
    )
    current = """# Scientia AI final interview preparation

**Evidence cutoff:** 15 December 2026. This guide combines the Scientia 4.0 technical guide with the verified 5.0 work, including a two-layer CuPy Transformer trained from scratch within the 20 GiB process cap. It completed 540 updates but scored far below BM25 on development and was not promoted. No pretrained fine-tuning, cross-encoder training, confirmatory test evaluation, or GitHub push was completed.

## Current 30-second summary

Scientia is a scientific-paper research workspace with retrieval, evidence-grounded QA, claim verification, and figure-search experiments. The validated default remains a simpler lexical/CPU path. Earlier work found the SciFact adaptive router reduced mean latency by 48.5% but failed its predeclared noninferiority margin, and a grouped ArguAna study fell back to TF-IDF for every held-out query. A three-seed pairwise MLP scored 0.5507 nDCG@10 vs fixed fusion 0.5665. A later two-layer from-scratch CuPy Transformer trained 540 updates on RTX 3050 within the 20 GiB process cap, but NFCorpus dev nDCG@10 was 0.0229 vs BM25 0.2682. Neither learned model was promoted.

## Current two-minute explanation

The project is an existing React/FastAPI/PostgreSQL research workspace. It preserves authenticated document workflows, BM25 and extractive fallback, optional model registry, and controlled evaluation artifacts. The scientific work compared retrieval actions on SciFact and ArguAna, documented their split limits, and preserved negative results instead of selecting a better-looking outcome after test.

For the latest model diagnostic I first computed development-only candidate recall and an unattainable oracle, then trained a three-seed pairwise MLP. The follow-up Transformer run used official NFCorpus train/dev query partitions, CuPy backward propagation, 540 Adam updates, and a 20 GiB RSS cap. Nine finite-difference probes had maximum relative error 0.00150. On 324 dev queries, its best nDCG@10 was 0.02290 vs BM25 0.26816; paired delta -0.24526, 95% CI [-0.27692, -0.21446]. The official test qrels were not read. It was from scratch, not pretrained fine-tuning, and it was not promoted.

## Current five-minute research explanation

1. **Question:** Can an adaptive or learned component improve scientific evidence retrieval under a fair cost/quality comparison?
2. **Baseline and methods:** BM25/TF-IDF, dense MiniLM, RRF, reranking, and the small EAR score correction.
3. **Protocols:** Official SciFact test was used once and later shown to have cross-partition evidence/query overlap; ArguAna grouping was retrospective; the new EAR run used train/validation only.
4. **Results:** SciFact router failed NI despite −48.5% latency; ArguAna conservative fallback exactly selected TF-IDF; EAR validation did not beat fixed fusion.
5. **Decision:** No novel method or superiority established. Keep simpler baseline; identify what independent data and CUDA training environment would be needed for a next study.

## Thirty-minute technical defense

| Time | Topic | Evidence to show |
| --- | --- | --- |
| 0–2 min | Problem, product context and primary research question | Existing local architecture and task boundaries; no broad “scientific truth” claim. |
| 2–5 min | Related work / novelty boundary | RankNet, LambdaRank/MART, DPR, Contriever, E5/BGE, SPLADE, ColBERT and adaptive-RAG overlap. State that combining them is not novelty. |
| 5–9 min | Dataset sources, leakage and held-out protocols | SciFact overlap audit; qrel-connected ArguAna retrospective groups; NFCorpus zero-test blocker; QASPER/SciFact-Open prior test use. |
| 9–13 min | Retrieval model formulation | BM25, cosine bi-encoder, RRF, RankNet pair probability, residual score; describe what is and is not stage-available. |
| 13-17 min | GPU diagnostic and resource audit | RTX 3050 6GB, CuPy MLP and from-scratch Transformer; 540 updates, 0.78 GB peak RSS, gradient check. Distinguish this from pretrained fine-tuning. |
| 17-21 min | Quantitative results and uncertainty | SciFact failed NI; ArguAna fell back to TF-IDF; EAR below fusion; NFCorpus Transformer 0.0229 vs BM25 0.2682 nDCG@10, paired dev CI [-0.2769,-0.2145]. |
| 21–24 min | Claim verification, QA, UQ and multimodal evidence | Report historical metrics with denominators and coverage; distinguish automated text metrics from independent semantic/human review. |
| 24-27 min | Prototype and systems design | FastAPI/React/Postgres/pgvector, registry, CPU fallback and tests. The CuPy checkpoint is not integrated; ORT CUDA DLL issue remains. |
| 27-29 min | Failure analysis and decision | Why BM25 remains stronger; unjudged negatives, dev-only selection, no paper-disjoint generalization or promotion. |
| 29-30 min | Next valid experiment and questions | Supported PyTorch CUDA environment for pretrained fine-tuning, frozen unused benchmark, and independent evaluation; do not reopen old test qrels. |

### Mathematical derivations to be ready to explain

- **Cosine retrieval:** `sim(q,d)=zqᵀzd/(||zq||₂||zd||₂)`; if both vectors are unit norm, this is just the dot product.
- **InfoNCE:** for positive `d+` among `B` candidates, `Lᵢ=−log exp(sim(qᵢ,dᵢ+)/τ) / Σⱼ exp(sim(qᵢ,dⱼ)/τ)`. False negatives in the denominator bias training; query grouping and known qrels matter.
- **RankNet:** `P(i>j)=σ(sᵢ−sⱼ)`; binary cross-entropy penalizes a wrong ordering. It is a training surrogate, not direct nDCG optimization.
- **Residual score:** `S(q,d)=S₀(q,d)+γfθ(x(q,d))`. Compare residual and direct learning; regularization cannot create evidence absent from candidate generation.
- **nDCG:** `DCG@k=Σᵢ≤k (2^{relᵢ}−1)/log₂(i+1)`; divide by ideal DCG. Labels/judgment coverage define what this metric means.
- **Paired bootstrap:** resample the same independent units for both methods; sample papers/groups when those create dependence. The observed interval is not a posterior probability.
- **Calibration:** Brier is mean squared probability error; ECE averages confidence/accuracy gaps in chosen bins and is sample/bin sensitive.
- **Latency:** report cold start, model/index load, preprocessing, host-device transfer and synchronized inference separately, plus total endpoint cost.

## Leadership Principles: evidence-based STAR examples

Use these examples only if they accurately describe your own role. They are framed as technical project outcomes and do not claim customers, team size or business impact.

| Principle | Situation / task | Action | Result |
| --- | --- | --- | --- |
| Customer Obsession | Research users need traceable sources and should not receive unsupported evidence. | Preserve owner-scoped documents, citation spans, abstention/fallback behavior and clear experimental labels. | Existing application keeps provenance and simpler fallback paths; scientific QA correctness still needs human review. |
| Ownership | Router evaluation looked promising on latency but had quality and split risks. | Complete the paired metric/CI and audit the source-paper/query overlap. | Reported failed noninferiority and exploratory status rather than promoting the router. |
| Invent and Simplify | A costly learned selector was considered for a fixed candidate pool. | Establish an oracle upper bound, train a small residual diagnostic, and compare with simple fusion. | Fixed fusion remained strongest; avoided complexity without measured gain. |
| Are Right, A Lot | Grouping choices can change apparent generalization. | Inspect qrel-connected groups and compare the partition to original query/paper boundaries. | Found retrospective ArguAna grouping and SciFact cross-partition overlaps; narrowed claims. |
| Learn and Be Curious | Need determine what the 6GB GPU can support. | Audit dependencies and weights, then implement a small CuPy Transformer with measured memory and checked gradients. | Trained 540 updates within budget; gradient check passed, but retrieval result was negative. |
| Insist on Highest Standards | Pairwise ranker could overstate evidence by treating unlabeled as negative. | Explicitly label proxy negatives and run rank-floor sensitivity. | Sensitivity degraded; result presented as a limitation, not a win. |
| Think Big | Project spans retrieval, verification, QA, UQ and multimodal search. | Maintain separate component and acceptance gates rather than one aggregate quality claim. | Failures and partial evaluations stay visible in the final ledger. |
| Bias for Action | A test run had unexplained quality/cost trade-off. | Run the analysis and artifact verification already authorized, then commit reproducibly. | Produced a reviewable local record; external push remains blocked by credentials/network. |
| Frugality | GPU/space/time is limited. | Use the local RTX 3050 and a compact CuPy Transformer under a 20 GiB cap; stop when the development result loses to BM25. | Completed a bounded run in 0.78 GB RSS and retained the stronger baseline after negative results. |
| Earn Trust | Users/interviewers need exact scope. | Record split, model, metric, interval, test reuse and source hashes. | Reports distinguish historical test, exploratory validation and blocked experiments. |
| Dive Deep | A cached ONNX model appeared to offer GPU inference. | Inspect ORT provider initialization and CUDA DLL dependencies. | Found missing `cublasLt64_13.dll`; current session falls back to CPU. |
| Have Backbone; Disagree and Commit | Requested final result may be expected to be superior. | Keep the baseline after learned models fail; report failed hypotheses. | No unsupported promotion or novelty claim. |
| Deliver Results | Research package needed runnable artifacts and regression evidence. | Preserve scripts, reports, checkpoints, manifest and run commands; execute backend/frontend checks. | Backend 86 pass/3 skip/16 subtests; frontend 7 tests, lint and build pass. |

## Verified resume bullets

- Evaluated a validation-selected retrieval router on 300 official SciFact test queries: reduced mean CPU latency 48.5%, but nDCG@10 changed −0.00968 (95% grouped interval [−0.02602, +0.00660]) and failed the prespecified −0.01 noninferiority gate; subsequent overlap audit limits generalization claims.
- Compared seven retrieval actions on a retrospective qrel-grouped BEIR ArguAna evaluation (140 held-out queries/groups); TF-IDF achieved 0.5360 nDCG@10 at 47.31 ms/query and the calibrated adaptive policy selected it on every query, showing no routing gain.
- Trained and gradient-checked CuPy models on the RTX 3050 within a 20 GiB process cap: the three-seed MLP remained below fixed fusion, and the two-layer Transformer completed 540 updates but scored 0.0229 dev nDCG@10 vs BM25 0.2682; kept the stronger baseline.
- Ran the existing backend/frontend validation for the local research prototype: backend 86 passed, 3 skipped and 16 subtests; frontend 7 passed with lint and build clean.

## Earlier verified project guide (historical context)

The next section preserves the earlier interview material. Treat its Scientia 4-era results and scripts as historic evidence, not experiments newly repeated in the final mission.

"""
    historical = old.replace("# Scientia AI 4.0 interview preparation", "## Historical Scientia 4.0 interview material", 1)
    final = current + historical + "\n\n## Additional Scientia 5 project-specific questions (101–150)\n\n" + new_questions + "\n"
    if question_count(final) < 150:
        raise SystemExit(f"Integrated guide has only {question_count(final)} numbered questions")
    OUT.write_text(final, encoding="utf-8", newline="\n")
    print(f"Wrote {OUT}; old={old_count}, new={new_count}, total={question_count(final)}")


if __name__ == "__main__":
    main()
