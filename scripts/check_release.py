"""Small, read-only production sample. Only the approved origin is allowed."""
import json
import os
import statistics
import sys
import time
import urllib.error
import urllib.request

ORIGIN = 'https://13.55.148.149/scientia-api'
SCI = 'scientia-api' in ORIGIN


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


client = urllib.request.build_opener(NoRedirect())


def check(path):
    req = urllib.request.Request(ORIGIN + path, headers={'Accept': 'application/json'})
    with client.open(req, timeout=60) as response:
        return json.loads(response.read(65536))


def main():
    if os.getenv('PAGES_API', '').rstrip('/') != ORIGIN:
        sys.exit('Pages backend differs. Verify the configured public origin first.')
    identity = check('/api/health' if SCI else '/api/v1/capabilities')
    if SCI:
        if identity.get('service') != 'Scientia.ai':
            sys.exit('Unexpected application')
    elif not {'languages', 'providers', 'gemini_model', 'upload_limit_mb'} <= identity.keys():
        sys.exit('Unexpected application')
    else:
        identity = check('/health/live')
    print('Identity confirmed. Release:', identity.get('release', 'unverified'),
          'distributed:', identity.get('distributed', 'unknown'))
    if os.getenv('PREFLIGHT') == '1':
        check('/api/system/readiness' if SCI else '/health/ready')
        print('Existing endpoint responded to one readiness request')
        return
    durations = []
    for _ in range(30):
        time.sleep(1)
        start = time.monotonic()
        result = check('/api/system/readiness' if SCI else '/health/ready')
        durations.append((time.monotonic()-start)*1000)
        if not (result.get('ready') if SCI else result.get('status') == 'ready'):
            sys.exit('Service is not ready. Stopping.')
    print(f'Readiness n=30 median={statistics.median(durations):.2f}ms p95={sorted(durations)[28]:.2f}ms')
    if identity.get('release') != 'portfolio-queue-v1':
        sys.exit('Backend rollout not verified')


if __name__ == '__main__':
    try:
        main()
    except urllib.error.HTTPError as exc:
        if exc.code == 503:
            try:
                data = json.loads(exc.read(65536))
                for label in ('database', 'storage', 'provider_configured'):
                    state = data.get('checks', {}).get(label, {}).get('status', data.get(label))
                    if state in ('ok', 'down', True, False):
                        print(label, state)
            except (ValueError, TypeError, AttributeError):
                pass
        sys.exit(f'Stopped on HTTP {exc.code}')
    except Exception as exc:
        sys.exit('Stopped: ' + type(exc).__name__)
