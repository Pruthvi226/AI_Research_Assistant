"""Bounded aggregate metrics. No user IDs, request content or URLs in labels."""
import hmac
import os
import time

from starlette.responses import PlainTextResponse


class OperationalMetrics:
    limits = (0.05, 0.1, 0.2, 0.3, 0.5, 1, 2, 5, 10, 30, 120)

    def __init__(self, app, gauges):
        self.app = app
        self.gauges = gauges
        self.secret = os.getenv('METRICS_TOKEN', '')
        self.counts = [0] * 6
        self.buckets = [0] * len(self.limits)
        self.elapsed = 0.0
        self.active = 0

    def render(self):
        rows = ['# TYPE api_responses_total counter']
        for code in range(1, 6):
            rows.append(f'api_responses_total{{status="{code}xx"}} {self.counts[code]}')
        rows.append('# TYPE api_duration_seconds histogram')
        for limit, value in zip(self.limits, self.buckets):
            rows.append(f'api_duration_seconds_bucket{{le="{limit}"}} {value}')
        total = sum(self.counts)
        rows.extend([f'api_duration_seconds_bucket{{le="+Inf"}} {total}',
                     f'api_duration_seconds_sum {self.elapsed}', f'api_duration_seconds_count {total}',
                     f'api_in_flight {self.active}'])
        rows.extend(f'{key} {value}' for key, value in self.gauges().items())
        return '\n'.join(rows) + '\n'

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return await self.app(scope, receive, send)
        if scope['path'] == '/internal/metrics':
            supplied = dict(scope['headers']).get(b'authorization', b'')
            allowed = (scope['method'] == 'GET' and len(self.secret) >= 32
                       and hmac.compare_digest(supplied, ('Bearer ' + self.secret).encode()))
            response = PlainTextResponse(self.render() if allowed else '', status_code=200 if allowed else 404,
                                         headers={'Cache-Control': 'no-store'},
                                         media_type='text/plain; version=0.0.4')
            return await response(scope, receive, send)
        start = time.perf_counter()
        self.active += 1
        status = 500

        async def capture(message):
            nonlocal status
            if message['type'] == 'http.response.start':
                status = message['status']
            await send(message)

        try:
            await self.app(scope, receive, capture)
        finally:
            self.active -= 1
            elapsed = time.perf_counter() - start
            self.elapsed += elapsed
            self.counts[status // 100] += 1
            for i, bound in enumerate(self.limits):
                if elapsed <= bound:
                    self.buckets[i] += 1
