import { useCallback, useEffect, useState } from "react";
import api, { backendConfigured, errorMessage } from "../../api";
import { download } from "../../research";
import "./lab.css";
import ComparisonResults from "./ComparisonResults";
import FigureView from "./FigureView";

const prefix = "/api/v2/lab";
const jobActive = (job) => ["queued", "running"].includes(job?.status);

export default function CorpusView() {
  const [corpora, setCorpora] = useState([]);
  const [selected, setSelected] = useState("");
  const [versionId, setVersionId] = useState("");
  const [version, setVersion] = useState(null);
  const [runs, setRuns] = useState([]);
  const [job, setJob] = useState(null);
  const [name, setName] = useState("");
  const [file, setFile] = useState(null);
  const [queriesFile, setQueriesFile] = useState(null);
  const [source, setSource] = useState("");
  const [revision, setRevision] = useState("");
  const [license, setLicense] = useState("CC-BY-4.0");
  const [consent, setConsent] = useState(false);
  const [query, setQuery] = useState("");
  const [hits, setHits] = useState(null);
  const [hypothesis, setHypothesis] = useState("");
  const [split, setSplit] = useState("dev");
  const [kind, setKind] = useState("pilot");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [loaded, setLoaded] = useState(false);
  const [retrievalMode, setRetrievalMode] = useState("");
  const [retrievalPolicy, setRetrievalPolicy] = useState("legacy_bm25");
  const [capabilities, setCapabilities] = useState(null);
  const [compareModels, setCompareModels] = useState(false);
  const [answer, setAnswer] = useState(null);

  const refresh = useCallback(async () => {
    const [corpusResponse, runResponse] = await Promise.all([
      api.get(`${prefix}/corpora`), api.get(`${prefix}/runs`),
    ]);
    setCorpora(corpusResponse.data.corpora);
    setRuns(runResponse.data.runs);
    setLoaded(true);
  }, []);

  useEffect(() => {
    if (backendConfigured) {
      refresh().catch((err) => setError(errorMessage(err)));
      api.get(`${prefix}/capabilities`).then(({ data }) => setCapabilities(data)).catch((err) => setError(errorMessage(err)));
    }
  }, [refresh]);

  useEffect(() => {
    let disposed = false;
    setVersion(null);
    setHits(null);
    setRetrievalMode("");
    setAnswer(null);
    if (versionId && selected) {
      api.get(`${prefix}/corpora/${selected}/versions/${versionId}`).then(({ data }) => {
        if (!disposed) setVersion(data.version);
      }).catch((err) => { if (!disposed) setError(errorMessage(err)); });
    }
    return () => { disposed = true; };
  }, [selected, versionId]);

  useEffect(() => {
    if (!jobActive(job)) return;
    let disposed = false;
    const timer = setInterval(async () => {
      try {
        const { data } = await api.get(`${prefix}/jobs/${job.id}`);
        if (disposed) return;
        if (!jobActive(data.job)) {
          await refresh();
          const response = await api.get(`${prefix}/corpora/${selected}/versions/${data.job.version_id}`);
          if (!disposed) {
            setVersion(response.data.version);
            setJob(data.job);
          }
        } else {
          setJob(data.job);
        }
      } catch (err) { if (!disposed) setError(errorMessage(err)); }
    }, 1500);
    return () => { disposed = true; clearInterval(timer); };
  }, [job, refresh, selected]);

  async function action(fn) {
    setBusy(true);
    setError("");
    try { await fn(); } catch (err) { setError(errorMessage(err)); }
    finally { setBusy(false); }
  }

  function chooseCorpus(id) {
    setSelected(id);
    setVersionId("");
    setVersion(null);
    setJob(null);
    setHits(null);
    setRetrievalMode("");
  }

  async function fileText(input) {
    if (!input || input.size > 4 * 1024 * 1024) throw new Error("Choose a file smaller than 4 MiB.");
    return input.text();
  }

  return (
    <section className="lab-page" aria-labelledby="lab-title">
      <p className="eyebrow">RESEARCH LAB · CPU BASELINE</p>
      <h1 id="lab-title">Corpus Studio</h1>
      <p>Curate a licensed dataset, freeze its provenance, and measure the existing lexical retriever.</p>
      <p className="lab-note">CPU lexical retrieval works by default. Optional neural comparisons require the research worker; training uses the offline CLI. Vision and model promotion remain unavailable. These tools do not send documents to an external AI provider.</p>
      {!backendConfigured ? <p role="status">Connect the backend in Settings to use owner-scoped corpora and measured runs.</p> : <>
        {error && <p className="error-banner" role="alert">{error}</p>}
        {!loaded && !error && <p role="status">Loading your corpora…</p>}
        <div className="lab-columns">
          <form className="lab-panel" onSubmit={(event) => {
            event.preventDefault();
            action(async () => {
              const { data } = await api.post(`${prefix}/corpora`, { name });
              await refresh(); chooseCorpus(data.corpus.id); setName("");
            });
          }}>
            <h2>Your corpora</h2>
            <label htmlFor="lab-name">New corpus name</label>
            <input id="lab-name" required maxLength={160} value={name} onChange={(e) => setName(e.target.value)} />
            <button className="primary-button" disabled={busy}>Create corpus</button>
            <label htmlFor="lab-corpus">Selected corpus</label>
            <select id="lab-corpus" value={selected} disabled={busy || jobActive(job)} onChange={(e) => chooseCorpus(e.target.value)}>
              <option value="">Choose a corpus</option>
              {corpora.map((corpus) => <option key={corpus.id} value={corpus.id}>{corpus.name}</option>)}
            </select>
            {!corpora.length && loaded && <p>No corpora yet. Create your first dataset above.</p>}
            <label htmlFor="lab-version">Dataset version</label>
            <select id="lab-version" value={versionId} disabled={jobActive(job)} onChange={(e) => setVersionId(e.target.value)}>
              <option value="">Choose a version</option>
              {(corpora.find((c) => c.id === selected)?.versions || []).map((v) => <option key={v.id} value={v.id}>{v.id.slice(0, 10)} · {v.state}</option>)}
            </select>
          </form>
          <form className="lab-panel" onSubmit={(event) => {
            event.preventDefault();
            action(async () => {
              const raw = await fileText(file);
              const records = raw.split(/\r?\n/).filter((line) => line.trim()).map((line) => JSON.parse(line));
              const { data } = await api.post(`${prefix}/corpora/${selected}/imports`, {
                records, source: { url: source, revision, license, retrieved_at: new Date().toISOString() },
                idempotency_key: crypto.randomUUID(),
              });
              setJob(data.job); setVersionId(data.dataset_version_id); await refresh();
            });
          }}>
            <h2>Import licensed JSONL</h2>
            <p>One record per line: record_id, title, text, license. Optional DOI, authors, year, split, language, source_uri and source_type. Up to 1000 records / 4 MiB per version. Records with unknown licenses are excluded.</p>
            <label htmlFor="lab-records">Record file</label>
            <input id="lab-records" type="file" accept=".jsonl,.ndjson" required onChange={(e) => setFile(e.target.files[0])} />
            <label htmlFor="lab-source">Source URL or attribution</label>
            <input id="lab-source" required maxLength={2000} value={source} onChange={(e) => setSource(e.target.value)} />
            <label htmlFor="lab-revision">Source revision or checksum</label>
            <input id="lab-revision" required maxLength={2000} value={revision} onChange={(e) => setRevision(e.target.value)} />
            <label htmlFor="lab-license">Source license</label>
            <select id="lab-license" value={license} onChange={(e) => setLicense(e.target.value)}>
              {["CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0", "MIT", "Apache-2.0", "synthetic"].map((item) => <option key={item}>{item}</option>)}
            </select>
            <label className="lab-checkbox"><input type="checkbox" required checked={consent} onChange={(e) => setConsent(e.target.checked)} />I have permission to store and evaluate these records locally.</label>
            <button className="primary-button" disabled={busy || !selected || !consent || jobActive(job)}>Queue import</button>
          </form>
        </div>
        {job && <div className="lab-panel" role="status">
          <h2>Job: {job.status}</h2>
          <p>{job.kind} · {job.offset} records processed · {job.accepted} accepted · {job.rejected} excluded</p>
          {Object.entries(job.reasons || {}).map(([reason, count]) => <p key={reason}>{reason}: {count}</p>)}
          {job.error && <p>{job.error}</p>}
          {jobActive(job) && <>
            <p>The local worker must be running. Queued jobs persist until it starts; a hosted demo may have no worker.</p>
            <button disabled={busy} onClick={() => action(async () => setJob((await api.post(`${prefix}/jobs/${job.id}/cancel`)).data.job))}>Cancel job</button>
          </>}
        </div>}
        {version && <div className="lab-panel">
          <h2>Version audit</h2>
          <p>State: {version.state} · Index: {version.index_ready ? "ready" : "not built"}</p>
          {version.manifest && <>
            <p>{version.manifest.retained_records} accepted / {version.manifest.source_records} input · {version.manifest.excluded_records} excluded</p>
            <p>Near duplicates: not audited. Exact content and DOI duplicates are checked.</p>
            <button onClick={() => download("dataset-manifest.json", JSON.stringify(version.manifest, null, 2), "application/json")}>Export manifest</button>
          </>}
          <div className="lab-actions">
            <button disabled={busy || version.state === "frozen" || jobActive(job)} onClick={() => action(async () => {
              await api.post(`${prefix}/corpora/${selected}/versions/${versionId}/freeze`);
              setVersion((await api.get(`${prefix}/corpora/${selected}/versions/${versionId}`)).data.version); await refresh();
            })}>Freeze version</button>
            <button disabled={busy || version.state !== "frozen" || version.index_ready || jobActive(job)} onClick={() => action(async () => {
              setJob((await api.post(`${prefix}/corpora/${selected}/versions/${versionId}/index`)).data.job);
            })}>Build lexical index</button>
          </div>
          <form onSubmit={(event) => { event.preventDefault(); action(async () => { setRetrievalMode(""); const { data } = await api.post(`${prefix}/retrieve`, { dataset_version_id: versionId, query, top_k: 5, variant: retrievalPolicy }); setHits(data.hits); setRetrievalMode(retrievalPolicy === "adaptive" ? `Adaptive selected ${data.selected_action || "BM25 fallback"}${data.fallback_reason ? ` · ${data.fallback_reason}` : ""} · ${Number(data.latency_ms?.total || 0).toFixed(1)} ms · evidence sufficiency ${data.evidence_sufficiency || "unreported"}` : `BM25 · ${Number(data.latency_ms?.total || 0).toFixed(1)} ms`); }); }}>
            <label htmlFor="lab-query">Search frozen corpus</label>
            <input id="lab-query" required maxLength={4000} value={query} onChange={(e) => setQuery(e.target.value)} />
            <label htmlFor="lab-retrieval-policy">Retrieval policy</label>
            <select id="lab-retrieval-policy" value={retrievalPolicy} onChange={(e) => setRetrievalPolicy(e.target.value)}><option value="legacy_bm25">BM25 baseline</option><option value="adaptive">Learned adaptive (fallbacks shown)</option></select>
            <button disabled={busy || !version.index_ready}>Retrieve evidence</button>
            <button type="button" disabled={busy || !version.index_ready || !query.trim()} onClick={() => action(async () => setAnswer((await api.post(`${prefix}/qa`, { dataset_version_id: versionId, question: query })).data))}>Extract an answer</button>
          </form>
          {capabilities?.experimental_retrieval && <button type="button" disabled={busy || !version.index_ready || !query.trim()} onClick={() => action(async () => {
            const { data } = await api.post(`${prefix}/retrieve/experimental`, { dataset_version_id: versionId, query, top_k: 5 });
            setHits(data.hits);
            setRetrievalMode(data.model ? `Experimental model ${data.model.id} ${data.model.version}` : `Lexical fallback (${data.fallback_reason})`);
          })}>Try experimental retrieval</button>}
          {retrievalMode && <p role="status">{retrievalMode}</p>}
          {answer && <div className="lab-note"><h3>Extractive answer</h3><p>{answer.abstained ? answer.reason : answer.answer}</p><p>Exact extraction with checked source IDs; scientific entailment is unverified.</p></div>}
          {hits?.length === 0 && <p>No matching evidence was returned.</p>}
          {hits?.map((hit) => <article className="lab-hit" key={hit.element_id}><h3>{hit.rank}. {hit.title}</h3><p>{hit.text}</p><small>{hit.source_type} · {hit.license} · Unverified evidence · distance {hit.distance.toFixed(4)}{hit.page && ` · Page ${hit.page}`}</small></article>)}
          <form onSubmit={(event) => { event.preventDefault(); action(async () => {
            const queries = JSON.parse(await fileText(queriesFile));
            setJob((await api.post(`${prefix}/runs`, { dataset_version_id: versionId, queries, split, kind, hypothesis, idempotency_key: crypto.randomUUID(), ...(compareModels ? { variants: capabilities.variants } : {}) })).data.job);
          }); }}>
            <h2>Experiment Studio</h2>
            <p>Upload a JSON array of query_id, text, judgments (document ID → integer relevance 0–5). Use real labels for a pilot. Fixture scores validate software only.</p>
            <label htmlFor="lab-hypothesis">Research question or hypothesis</label>
            <input id="lab-hypothesis" required maxLength={2000} value={hypothesis} onChange={(e) => setHypothesis(e.target.value)} />
            <label htmlFor="lab-queries">Labeled queries</label>
            <input id="lab-queries" type="file" required accept=".json" onChange={(e) => setQueriesFile(e.target.files[0])} />
            <label htmlFor="lab-split">Query split</label>
            <select id="lab-split" value={split} onChange={(e) => setSplit(e.target.value)}>{["train", "dev", "test"].map((item) => <option key={item}>{item}</option>)}</select>
            <label htmlFor="lab-kind">Data category</label>
            <select id="lab-kind" value={kind} onChange={(e) => setKind(e.target.value)}><option value="pilot">Licensed pilot</option><option value="fixture">Synthetic fixture</option></select>
            <label className="lab-checkbox"><input type="checkbox" checked={compareModels} disabled={!capabilities?.variants.includes("dense")} onChange={(e) => setCompareModels(e.target.checked)} />Compare dense, RRF and reranking with the lexical baseline</label>
            {!capabilities?.variants.includes("dense") && <p>Neural comparisons are disabled in this demo profile. Enable a local research API and worker with the optional models to run them.</p>}
            {capabilities?.model_registry?.models.length > 0 && (
              <details>
                <summary>Experimental model inventory</summary>
                <ul>{capabilities.model_registry.models.map((model) => (
                  <li key={`${model.id}/${model.version}`}>{model.id} {model.version} · {model.profile.toUpperCase()}</li>
                ))}</ul>
              </details>
            )}
            <button className="primary-button" disabled={busy || !version.index_ready || jobActive(job)}>Queue baseline evaluation</button>
          </form>
        </div>}
        <div className="lab-panel">
          <h2>Measured runs</h2>
          <button disabled={busy} onClick={() => action(refresh)}>Refresh results</button>
          {!runs.length && <p>No measured results yet. Build an index and evaluate labeled queries to create a real run.</p>}
          {runs.map((run) => run.variants ? <ComparisonResults key={run.run_id} run={run} busy={busy} onDownload={() => action(async () => {
            const { data } = await api.get(`${prefix}/runs/${run.run_id}/artifacts/result`);
            download(`comparison-${run.run_id}.json`, JSON.stringify(data, null, 2), "application/json");
          })} /> : <article className="lab-run" key={run.run_id}>
            <h3>{run.variant} · {run.kind} · {run.split}</h3>
            <p>{run.hypothesis}</p>
            <p>{run.corpus_records} documents · {run.query_count ?? run.per_query?.length} queries · paper-level evaluation</p>
            <div className="lab-table" tabIndex={0} role="region" aria-label="Scrollable retrieval metrics"><table><caption>Measured retrieval metrics</caption><thead><tr><th scope="col">Metric</th><th scope="col">Value</th><th scope="col">Query count</th></tr></thead><tbody>
              {Object.entries(run.metrics).map(([metric, value]) => <tr key={metric}><th scope="row">{metric}</th><td>{value.value == null ? "Not measured" : value.value.toFixed(4)}</td><td>{value.denominator}</td></tr>)}
            </tbody></table></div>
            <p>Warm ranking p95: {run.latency_ms.p95.toFixed(2)} ms at concurrency 1. No comparison CI has been computed.</p>
            <p>{run.limitations.join(" ")}</p>
            <button disabled={busy} onClick={() => action(async () => {
              const { data } = await api.get(`${prefix}/runs/${run.run_id}/artifacts/result`);
              download(`run-${run.run_id}.json`, JSON.stringify(data, null, 2), "application/json");
            })}>Download run JSON</button>
          </article>)}
        </div>
        <FigureView />
      </>}
    </section>
  );
}
