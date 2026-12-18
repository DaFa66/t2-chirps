import http from 'k6/http';
import exec from 'k6/execution';

const base = __ENV.BASE_URL;
const RATE = Number(__ENV.RATE);
const SECONDS = Number(__ENV.DURATION || 45);

export const options = {
  scenarios: {
    load: {
      executor: 'constant-arrival-rate',
      rate: RATE, timeUnit: '1s', duration: `${SECONDS}s`,
      preAllocatedVUs: Number(__ENV.PREALLOC_VUS || 600), maxVUs: Number(__ENV.MAX_VUS || 4000),
      gracefulStop: '5s',
    },
  },
  maxRedirects: 0,
  summaryTrendStats: ['avg', 'min', 'med', 'p(95)', 'p(99)', 'max'],
};

export default function () {
  const i = exec.scenario.iterationInTest;
  const slot = i % 10;
  let url;
  if (slot < 7) url = `${base}/api/v1/chirps`;
  else if (slot < 8) url = `${base}/api/v1/chirps?page=2`;
  else {
    const group = Math.floor(i / 10);
    const pool = (group % 5 < 4) ? 20 : 40;
    url = `${base}/api/v1/chirps/${(group % pool) + 1}`;
  }
  http.get(url, { headers: { Accept: 'application/json' }, timeout: '5s', redirects: 0 });
}

