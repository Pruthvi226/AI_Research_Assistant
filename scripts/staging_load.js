// Use an authorized staging environment or an explicitly enabled loopback test, with a disposable tenant and PDF.
import http from 'k6/http';
import { sleep } from 'k6';
import { Rate, Trend } from 'k6/metrics';

const origin = (__ENV.SCIENTIA_STAGING_ORIGIN || '').replace(/\/$/, '');
const token = __ENV.SCIENTIA_STAGING_TOKEN;
const version = __ENV.SCIENTIA_CORPUS_VERSION;
const question = __ENV.SCIENTIA_QUESTION;
const phase = __ENV.SCIENTIA_PHASE;
const mode = __ENV.SCIENTIA_MODEL_MODE || 'default';

const secureStaging = /^https:\/\/[^/@?#]+$/.test(origin);
const loopbackTest = __ENV.SCIENTIA_ALLOW_LOCAL_HTTP === '1' && /^http:\/\/127\.0\.0\.1:\d+$/.test(origin);
if ((!secureStaging && !loopbackTest) || !token || !version || !question) {
  throw new Error('Configure an authorized origin, token, corpus version, and fixture question.');
}
if (!['cold', 'warm'].includes(phase) || !['default', 'experimental'].includes(mode)) {
  throw new Error('Choose cold or warm and default or experimental.');
}
if (!__ENV.SCIENTIA_FIXTURE_PDF) throw new Error('Supply an authored disposable PDF.');
const pdf = open(__ENV.SCIENTIA_FIXTURE_PDF, 'b');

const workloadErrors = new Rate('scientia_workload_errors');
const fallbacks = new Rate('scientia_experimental_fallbacks');
const uploadTime = new Trend('scientia_upload_completion_ms', true);
const iterations = Number(__ENV.SCIENTIA_ITERATIONS || 25);
const vus = Number(__ENV.SCIENTIA_VUS || 2);
if (!Number.isInteger(iterations) || iterations < 1 || !Number.isInteger(vus) || vus < 1 || vus > iterations) {
  throw new Error('Use positive integer iterations and VUs, with at least one iteration per VU.');
}

export const options = {
  thresholds: {
    scientia_workload_errors: ['rate<0.01'],
    'http_req_duration{name:pdf_enqueue}': ['p(95)<500'],
  },
  scenarios: {
    research: { executor: 'shared-iterations', vus: phase === 'cold' ? 1 : vus,
      iterations: phase === 'cold' ? 1 : iterations, maxDuration: '15m' },
  },
  summaryTrendStats: ['med', 'p(95)', 'p(99)', 'avg', 'max'],
  discardResponseBodies: false,
  tags: { phase, model_mode: mode },
};

const auth = { Authorization: `Bearer ${token}` };
const headers = { ...auth, 'Content-Type': 'application/json' };
const body = (response) => {
  try {
    return response.json();
  } catch {
    return {};
  }
};

function post(path, payload, name) {
  return http.post(origin + path, JSON.stringify(payload), {
    headers, redirects: 0, timeout: '30s', tags: { name },
  });
}

function uploadAndDelete() {
  const started = Date.now();
  let jobId;
  let documentId;
  const upload = http.post(origin + '/api/upload/pdf?async=true', {
    file: http.file(pdf, 'scientia-staging-fixture.pdf', 'application/pdf'),
  }, { headers: auth, redirects: 0, timeout: '20s', tags: { name: 'pdf_enqueue' } });
  if (upload.status !== 202 || !(jobId = body(upload).job_id)) return false;
  for (let poll = 0; poll < 30; poll++) {
    const response = http.get(origin + '/api/jobs/' + encodeURIComponent(jobId), {
      headers: auth, redirects: 0, timeout: '10s', tags: { name: 'pdf_job' },
    });
    if (response.status !== 200) return false;
    const job = body(response).job || body(response);
    if (job.status === 'failed') return false;
    if (job.status === 'done') {
      documentId = job.result && job.result.session_id;
      if (!documentId) return false;
      uploadTime.add(Date.now() - started);
      const cleanup = http.del(origin + '/api/documents/' + encodeURIComponent(documentId), null, {
        headers: auth, redirects: 0, timeout: '15s', tags: { name: 'pdf_delete' },
      });
      return cleanup.status === 200 || cleanup.status === 204;
    }
    sleep(1);
  }
  return false;
}

export default function () {
  const dataset_version_id = version;
  const retrieve = post('/api/v2/lab/retrieve', { dataset_version_id, query: question, top_k: 5 }, 'retrieve');
  workloadErrors.add(retrieve.status !== 200 || !Array.isArray(body(retrieve).hits), { operation: 'retrieve' });
  const qa = post('/api/v2/lab/qa', { dataset_version_id, question }, 'qa');
  workloadErrors.add(qa.status !== 200 || !Array.isArray(body(qa).evidence), { operation: 'qa' });
  if (mode === 'experimental') {
    const result = post('/api/v2/lab/retrieve/experimental',
      { dataset_version_id, query: question, top_k: 5 }, 'experimental_retrieval');
    const payload = body(result);
    const ok = result.status === 200 && Array.isArray(payload.hits) &&
      (payload.mode === 'experimental_dense' || Boolean(payload.fallback_reason));
    workloadErrors.add(!ok, { operation: 'experimental_retrieval' });
    if (ok) fallbacks.add(Boolean(payload.fallback_reason));
  }
  workloadErrors.add(!uploadAndDelete(), { operation: 'pdf_lifecycle' });
}
