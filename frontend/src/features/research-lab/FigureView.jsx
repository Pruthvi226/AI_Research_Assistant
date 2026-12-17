import { useEffect, useState } from "react";
import api, { errorMessage } from "../../api";

function FigureImage({ document, figure }) {
  const [source, setSource] = useState("");
  const [error, setError] = useState("");
  useEffect(() => {
    let disposed = false;
    let objectUrl = "";
    api.get(`/api/v2/lab/documents/${encodeURIComponent(document)}/figures/${figure.element_id}/image`, { responseType: "blob" }).then(({ data }) => {
      if (disposed) return;
      objectUrl = URL.createObjectURL(data);
      setSource(objectUrl);
    }).catch((err) => { if (!disposed) setError(errorMessage(err)); });
    return () => { disposed = true; if (objectUrl) URL.revokeObjectURL(objectUrl); };
  }, [document, figure.element_id]);
  if (error) return <p role="alert">{error}</p>;
  return source ? <img src={source} alt={figure.caption || `Extracted region on page ${figure.page}; caption unavailable`} style={{ maxWidth: "100%", maxHeight: 360, objectFit: "contain" }} /> : <p role="status">Loading private image…</p>;
}

export default function FigureView() {
  const [documents, setDocuments] = useState([]);
  const [selected, setSelected] = useState("");
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(false);
  const [query, setQuery] = useState("");
  const [error, setError] = useState("");
  useEffect(() => { api.get("/api/documents").then(({ data }) => setDocuments(data.documents)).catch((err) => setError(errorMessage(err))); }, []);
  useEffect(() => {
    if (!selected) return;
    const controller = new AbortController();
    api.get(`/api/v2/lab/documents/${encodeURIComponent(selected)}/figures`, {
      signal: controller.signal,
    }).then(({ data }) => {
      if (!controller.signal.aborted && data.state !== "not_extracted") setResult(data);
    }).catch((err) => {
      if (!controller.signal.aborted) setError(errorMessage(err));
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false);
    });
    return () => controller.abort();
  }, [selected]);

  function selectDocument(event) {
    const document = event.target.value;
    setSelected(document);
    setResult(null);
    setQuery("");
    setError("");
    setLoading(Boolean(document));
  }

  async function extract() {
    setBusy(true); setError("");
    try {
      const { data } = await api.post(`/api/v2/lab/documents/${encodeURIComponent(selected)}/figures`);
      const deadline = Date.now() + 120000;
      while (Date.now() < deadline) {
        await new Promise((resolve) => setTimeout(resolve, 1000));
        const response = await api.get(`/api/jobs/${data.job_id}`);
        if (response.data.job.status === "failed") throw new Error(response.data.job.error);
        if (response.data.job.status === "done") { setResult(response.data.job.result); return; }
      }
      throw new Error("Extraction is taking longer than expected. Check the job before retrying.");
    } catch (err) { setError(errorMessage(err)); } finally { setBusy(false); }
  }
  const terms = query.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const matches = result?.figures.filter(({ caption }) =>
    terms.every((term) => caption?.toLowerCase().includes(term))
  ) ?? [];

  return <div className="lab-panel">
    <h2>Evidence Explorer</h2>
    <p>Extract embedded image regions and nearby native captions from your uploaded PDFs. Up to 12 pages and 200 regions.</p>
    {error && <p role="alert">{error}</p>}
    <label htmlFor="lab-figure-document">Uploaded PDF for figures</label>
    <select id="lab-figure-document" value={selected} disabled={busy} onChange={selectDocument}>
      <option value="">Choose an owned document</option>
      {documents.map((document) => {
        const id = document.session_id || document.id;
        return <option key={id} value={id}>{document.filename}</option>;
      })}
    </select>
    <button disabled={busy || loading || !selected} onClick={extract}>{busy ? "Extracting regions…" : "Extract figure regions"}</button>
    {loading && <p role="status">Loading saved regions…</p>}
    {result && <>
      <p>{result.figures.length} regions from {result.pages_examined} examined pages. Caption matches require review.</p>
      {result.figures.length === 0 && <p>No embedded image regions found. A vector-only plot may not be detected.</p>}
      {result.figures.length > 0 && <>
        <label htmlFor="lab-figure-caption-query">Search figure captions</label>
        <input id="lab-figure-caption-query" type="search" value={query} onChange={(event) => setQuery(event.target.value)} />
        <p role="status">{matches.length === 0 ? "No captions match." : `${matches.length} of ${result.figures.length} regions shown.`}</p>
      </>}
      {matches.map((figure) => <figure key={figure.element_id}><FigureImage document={selected} figure={figure} /><figcaption>Page {figure.page}: {figure.caption || "No native caption found"} · {figure.association} · Unverified</figcaption></figure>)}
    </>}
  </div>;
}
