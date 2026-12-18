
import http from 'k6/http';
import exec from 'k6/execution';

// Flat-rate companion to benchmark.js: the same traffic mix (50% feed, 20% page
// two, 10% previous page, 20% detail) held at one offered rate for the whole
// run, with no JSON trace so the generator stays cheap. Used for the squeeze
// ladder, where each rung is its own short run and k6's own summary is the
// measurement.
const base = __ENV.BASE_URL;
const RATE = Number(__ENV.RATE);
const SECONDS = Number(__ENV.DURATION || 45);
const PREALLOC = Number(__ENV.PREALLOC_VUS || 600);
const MAXVUS = Number(__ENV.MAX_VUS || 4000);

export const options = {
  scenarios: {
    load: {
      executor: 'constant-arrival-rate',
      rate: RATE, timeUnit: '1s', duration: `${SECONDS}s`,
      preAllocatedVUs: PREALLOC, maxVUs: MAXVUS,
      gracefulStop: '5s',
    },
  },
  maxRedirects: 0,
  summaryTrendStats: ['avg', 'min', 'med', 'p(95)', 'p(99)', 'max'],
};

function get(url) {
  const r = http.get(url, { headers: { Accept: 'application/json' }, timeout: '5s', redirects: 0 });
  return r;
}

export default function () {
  const i = exec.scenario.iterationInTest;
  const slot = i % 10;
  if (slot < 5) {
    const r = get(`${base}/api/v1/chirps`); try { r.json(); } catch (_) {}
  } else if (slot < 7) {
    const r = get(`${base}/api/v1/chirps?page=2`); try { r.json(); } catch (_) {}
  } else if (slot < 8) {
    const r = get(`${base}/api/v1/chirps`); try { r.json(); } catch (_) {}
  } else {
    const group = Math.floor(i / 10);
    const pool = (group % 5 < 4) ? 20 : 40;
    const id = (group % pool) + 1;
    const r = get(`${base}/api/v1/chirps/${id}`); try { r.json(); } catch (_) {}
  }
}

