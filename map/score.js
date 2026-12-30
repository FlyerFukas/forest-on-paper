/* Index arithmetic of the map: numbers only, nothing about the screen.
   The same file runs in the page and in Node (tests/test_map.py compares it with Python). */
const Score = (() => {
  // One value per region: the mean if there is one, else the average of all periods or the last one.
  function mainValue(periods, average) {
    if (periods.mean) return periods.mean;
    const names = Object.keys(periods);
    if (!average || names.length === 1) return periods[names[names.length - 1]];
    return periods[names[0]].map((_, i) => {
      let sum = 0, n = 0;
      for (const name of names) {
        const v = periods[name][i];
        if (v != null) { sum += v; n++; }
      }
      return n ? sum / n : null;
    });
  }

  // Scale to 0-1 between two limits. direction -1 turns the scale around. Missing stays NaN.
  function scale(values, [low, high], log, direction) {
    const f = log ? (x) => Math.log10(1 + x) : (x) => x;
    const a = f(low), span = f(high) - a;
    return Float64Array.from(values, (v) => {
      if (v == null) return NaN;
      const u = Math.min(1, Math.max(0, (f(v) - a) / span));
      return direction < 0 ? 1 - u : u;
    });
  }

  /* columns: one scaled array per layer, weights: any positive numbers.
     method: "multiply" weighted geometric mean, "topsis", "mean" weighted mean.
     Result 0-100, NaN where a layer has no value. */
  function combine(columns, weights, method) {
    const n = columns.length ? columns[0].length : 0;
    const out = new Float64Array(n).fill(NaN);
    const used = weights.map((w, j) => j).filter((j) => weights[j] > 0);
    const total = used.reduce((sum, j) => sum + weights[j], 0);
    if (!total) return out;
    for (let i = 0; i < n; i++) {
      let toBest = 0, toWorst = 0, sum = 0, zero = false, missing = false;
      for (const j of used) {
        const u = columns[j][i], w = weights[j] / total;
        if (Number.isNaN(u)) { missing = true; break; }
        if (method === "topsis") {
          toBest += (w * (1 - u)) ** 2;
          toWorst += (w * u) ** 2;
        } else if (method === "mean") sum += w * u;
        else if (u <= 0) zero = true;
        else sum += w * Math.log(u);
      }
      if (missing) continue;
      let score;
      if (method === "topsis") score = Math.sqrt(toWorst) / (Math.sqrt(toBest) + Math.sqrt(toWorst));
      else if (method === "mean") score = sum;
      else score = zero ? 0 : Math.exp(sum);
      out[i] = Math.round(1e11 * score) / 1e9; // equal scores stay equal in every browser
    }
    return out;
  }

  // Rank from high to low; equal scores share the average rank.
  function rank(scores) {
    const order = [];
    scores.forEach((s, i) => { if (!Number.isNaN(s)) order.push(i); });
    order.sort((a, b) => scores[b] - scores[a] || a - b);
    const out = new Float64Array(scores.length).fill(NaN);
    for (let i = 0; i < order.length;) {
      let j = i;
      while (j + 1 < order.length && scores[order[j + 1]] === scores[order[i]]) j++;
      for (let k = i; k <= j; k++) out[order[k]] = (i + j) / 2 + 1;
      i = j + 1;
    }
    return out;
  }

  // Four limits for five colours with about the same number of regions in each.
  function fiveClasses(scores) {
    const s = Array.from(scores).filter((x) => x > 0).sort((a, b) => a - b);
    if (s.length < 5) return [20, 40, 60, 80];
    const cut = [0.2, 0.4, 0.6, 0.8].map((q) => s[Math.floor(q * (s.length - 1))]);
    const whole = cut.map(Math.round);
    return new Set(whole).size === 4 ? whole : cut.map((x) => Math.round(x * 10) / 10);
  }

  // Small seeded generator, so that the stability check gives the same answer every time.
  function random(seed) {
    return () => {
      seed = (seed + 0x6d2b79f5) | 0;
      let x = Math.imul(seed ^ (seed >>> 15), 1 | seed);
      x = (x + Math.imul(x ^ (x >>> 7), 61 | x)) ^ x;
      return ((x ^ (x >>> 14)) >>> 0) / 4294967296;
    };
  }

  /* Every weight is multiplied by a random factor between 1/2 and 2.
     Returns the share of draws in which each region stays in the highest fifth. */
  function stability(columns, weights, method, allowed, draws) {
    const next = random(20261226), n = columns[0].length, hits = new Float64Array(n);
    for (let d = 0; d < draws; d++) {
      const scores = combine(columns, weights.map((w) => w * 2 ** (2 * next() - 1)), method);
      const list = [];
      for (let i = 0; i < n; i++) if (allowed[i] && !Number.isNaN(scores[i])) list.push(scores[i]);
      list.sort((a, b) => a - b);
      const limit = list[list.length - Math.round(list.length / 5)];
      for (let i = 0; i < n; i++) if (allowed[i] && scores[i] > 0 && scores[i] >= limit) hits[i]++;
    }
    return hits.map((h) => h / draws);
  }

  return { mainValue, scale, combine, rank, fiveClasses, stability };
})();
if (typeof module !== "undefined") module.exports = Score;
