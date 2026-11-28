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
  const [error, setError] = useState("");
  useEffect(() => { api.get("/api/documents").then(({ data }) => setDocuments(data.documents)).catch((err) => setError(errorMessage(err))); }, []);
  async function extract() {
    setBusy(true); setError(""); setResult(null);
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
  return <div className="lab-panel">
    <h2>Evidence Explorer</h2>
    <p>Extract embedded image regions and nearby native captions from your uploaded PDFs. Up to 12 pages and 200 regions. Vector plot grouping, structured tables and visual model retrieval remain unavailable.</p>
    {error && <p role="alert">{error}</p>}
    <label htmlFor="lab-figure-document">Uploaded PDF for figures</label>
    <select id="lab-figure-document" value={selected} disabled={busy} onChange={(event) => { setSelected(event.target.value); setResult(null); }}>
      <option value="">Choose an owned document</option>
      {documents.map((document) => <option key={document.session_id} value={document.session_id}>{document.filename}</option>)}
    </select>
    <button disabled={busy || !selected} onClick={extract}>{busy ? "Extracting regions…" : "Extract figure regions"}</button>
    {result && <>
      <p>{result.figures.length} regions from {result.pages_examined} examined pages. Caption matches require review.</p>
      {result.figures.length === 0 && <p>No embedded image regions found. A vector-only plot may not be detected.</p>}
      {result.figures.map((figure) => <figure key={figure.element_id}><FigureImage document={selected} figure={figure} /><figcaption>Page {figure.page}: {figure.caption || "No native caption found"} · {figure.association} · Unverified</figcaption></figure>)}
    </>}
  </div>;
}
