---
name: load-test-with-k6-or-locust
description: Write and run load tests in k6 or Locust with correct arrival rates, thresholds, checks and data handling. Use when k6 reports dropped_iterations or "Insufficient VUs", when Locust cannot reach the target rate or warns about CPU usage, when results have one metric series per URL, or when a load test must fail a pipeline. Not for deciding what traffic to simulate; see design-realistic-load-tests.
license: MIT
metadata:
  subcategory: load
  technologies: k6, locust, javascript, python
  stage: test
  level: mid
  environment: ci, staging
  tools: k6, locust
  outputs: load test script, thresholds, CI job, results file
  related: design-realistic-load-tests, find-breaking-point-with-stress-tests, run-soak-tests, detect-performance-regressions-in-ci
  version: '1.0'
  provenance: original
---

# Load test with k6 or Locust

Aim for a script that offers a stated rate, fails by itself when targets are missed, and cannot report success while the generator is the bottleneck.

## Decisions

- **k6** when you need a fixed arrival rate, thresholds as exit codes and high throughput from one machine. Scripts are JavaScript, but it is not Node: npm packages that use Node APIs do not work.
- **Locust** when behaviour is easier in Python, or the protocol needs a Python client. It models users, so the rate is an outcome of user count and wait time.

## Workflow: rate and thresholds

k6, open model:

```js
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    steady: { executor: 'constant-arrival-rate', rate: 200, timeUnit: '1s',
              duration: '10m', preAllocatedVUs: 100, maxVUs: 400 },
  },
  thresholds: {
    http_req_duration: ['p(95)<300'],
    http_req_failed: [{ threshold: 'rate<0.01', abortOnFail: true, delayAbortEval: '30s' }],
    checks: ['rate>0.99'],
    dropped_iterations: ['count==0'],
  },
};

export default function () {
  const id = Math.floor(Math.random() * 50000);
  const res = http.get(`${__ENV.BASE_URL}/items/${id}`, { tags: { name: '/items/:id' } });
  check(res, { 'is item': (r) => r.status === 200 && r.json('id') === id });
}
```

Locust, constant pace per user:

```python
import random

from locust import FastHttpUser, constant_throughput, task


class Reader(FastHttpUser):
    wait_time = constant_throughput(0.5)  # at most one task every 2 s per user

    @task
    def item(self):
        item_id = random.randrange(50_000)
        with self.client.get(f"/items/{item_id}", name="/items/:id", catch_response=True) as r:
            if r.status_code != 200 or r.json().get("id") != item_id:
                r.failure("wrong body")
```

400 such users offer up to 200 requests per second: `locust --headless -u 400 -r 20 -t 10m --processes -1 --csv out -H "$BASE_URL"`.

## Workflow

1. Run one iteration by hand and look at the responses.
2. Size k6's VUs: rate times worst expected iteration time, plus a margin. `maxVUs` left unset equals `preAllocatedVUs`.
3. Run a two-minute smoke at 5% of the rate, then the full test, from a machine near but not on the target.
4. Export raw results (`--out json=...` or `--csv`) and store them with the commit as the before or after sample.
5. In CI use k6's exit code. In Locust set `environment.process_exit_code` in a `quitting` listener, since a latency miss does not fail the run by default.

## Pitfalls

- **`checks` do not fail a run.** Without a threshold on them, k6 exits 0 with every check red.
- **`dropped_iterations` above zero** means the planned load was never delivered. The latencies are then too optimistic.
- **IDs in URLs** create one series per URL and exhaust memory. Set the `name` tag or argument.
- **`sleep()` with an arrival-rate executor** only ties up VUs; pacing already comes from the executor.
- **Large files opened per VU** multiply memory. Load them through `SharedArray`.
- **Locust uses one core per process**, and `--processes` needs `fork`, so it is unavailable on Windows. Its CPU warning invalidates the result.
- **k6 version 2** removed the `externally-controlled` executor, `--no-summary` and `k6 cloud script.js`. Old pipelines need `--summary-mode=disabled` and `k6 cloud run`.

## Verify

- Request count equals rate times duration within 1%.
- Point the script at an endpoint with 500 ms added. The pipeline fails for the threshold, not for a script error.
- Generator CPU stays below about 80%, and doubling the generators changes no percentile.
- Server-side metrics for the window agree on request count and roughly on p95.

## References

- [k6: constant arrival rate](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-arrival-rate/)
- [k6: thresholds](https://grafana.com/docs/k6/latest/using-k6/thresholds/)
- [Locust: writing a locustfile](https://docs.locust.io/en/stable/writing-a-locustfile.html)
- [Locust: distributed load generation](https://docs.locust.io/en/stable/running-distributed.html)
