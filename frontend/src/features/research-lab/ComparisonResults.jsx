export default function ComparisonResults({ run, onDownload, busy }) {
  return <article className="lab-run">
    <h3>Retrieval comparison · {run.kind} · {run.split}</h3>
    <p>{run.hypothesis}</p>
    <p>{run.corpus_records} documents · {run.query_count} queries. Neural models run locally on CPU.</p>
    <div className="lab-table" tabIndex={0} role="region" aria-label="Scrollable model comparison">
      <table><caption>Actual model comparison</caption><thead><tr><th scope="col">Variant</th><th scope="col">nDCG@10</th><th scope="col">Recall@10</th><th scope="col">p95 ms</th><th scope="col">nDCG difference 95% CI</th></tr></thead>
        <tbody>{Object.entries(run.variants).map(([name, value]) => <tr key={name}>
          <th scope="row">{name}</th><td>{value.metrics["ndcg@10"].toFixed(4)}</td><td>{value.metrics["recall@10"].toFixed(4)}</td><td>{value.p95_ms.toFixed(2)}</td>
          <td>{run.comparisons[name] ? run.comparisons[name].ci95.map((n) => n.toFixed(4)).join(" to ") : "Baseline"}</td>
        </tr>)}</tbody>
      </table>
    </div>
    <p>Intervals spanning zero do not establish an improvement. No model is promoted from these results.</p>
    <p>{run.limitations.join(" ")}</p>
    <button disabled={busy} onClick={onDownload}>Download comparison JSON</button>
  </article>;
}
