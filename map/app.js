/* Map, layer list, index builder and region panel. Plain JavaScript, no library, no network. */
(() => {
  "use strict";
  const D = window.MAP_DATA;
  const RECORDS = window.MAP_RECORDS || null; // map/records.js, made from official tables of the user
  if (RECORDS) D.layers = [...D.layers.filter((l) => l.group !== "Priority"), ...RECORDS.layers, ...D.layers.filter((l) => l.group === "Priority")];
  const $ = (id) => document.getElementById(id);
  const make = (tag, props = {}, ...children) => {
    const node = Object.assign(document.createElement(tag), props);
    node.append(...children);
    return node;
  };
  const SVG = "http://www.w3.org/2000/svg";
  const BORDERS = window.MAP_BORDERS || null; // map/borders.js, downloaded by the user
  const REGIONS = D.regions.map(([id, name, country, area]) => {
    const [path, box] = BORDERS ? BORDERS[id] : [null, null];
    return { id, name, country, area, path, box };
  });
  const LAYERS = Object.fromEntries(D.layers.map((layer) => [layer.id, layer]));
  const POSITION = Object.fromEntries(REGIONS.map((r, i) => [r.id, i]));
  const WITHHELD = new Set(D.withheld.ids.map((id) => POSITION[id]));
  const WITHHELD_TEXT = "Result withheld: the official fire record and the satellites disagree in this province.";
  const PRESETS = Object.fromEntries(D.indices.map((index) => [index.id, index]));
  const NO_COLOR = "#d3d7d5", ZERO_COLOR = "#fffdf5";
  const INDEX_COLORS = ["#fdeccb", "#f7c37c", "#e98a45", "#bf4a1f", "#741a0c"];
  const METHODS = {
    multiply: "One very low value pulls the score to zero. High values elsewhere cannot make up for it.",
    topsis: "The score is the distance to the worst case, divided by the distances to the worst and the best case.",
    mean: "High values can make up for low ones.",
  };

  const state = {
    mode: "layers", layer: "forest_area", period: null, selected: null,
    preset: "forest", method: "topsis", parts: [], stable: null,
  };

  // ---------- numbers ----------
  const periodsOf = (layer) => Object.keys(layer.values);
  const periodName = (p) => (p === "mean" ? "mean of all years" : p);
  const show = (v) => v == null || Number.isNaN(v) ? "no value"
    : Math.abs(v) >= 1000 ? Math.round(v).toLocaleString("en-US")
      : String(+(+v).toPrecision(4));
  const withUnit = (v, unit) => v == null || Number.isNaN(v) ? "no value"
    : unit.startsWith("%") ? show(v) + unit : unit === "index" ? show(v) : `${show(v)} ${unit}`;

  function indexResult() {
    const preset = PRESETS[state.preset];
    const columns = state.parts.map((part) => {
      const layer = LAYERS[part.id], range = part.limits || layer.index.limits;
      return Score.scale(Score.mainValue(layer.values, layer.index.average), range, layer.index.log, part.direction);
    });
    const usesFire = state.parts.some((part) => part.weight > 0 && LAYERS[part.id].group === "Fire");
    const allowed = REGIONS.map((_, i) => (!preset || !preset.allowed || preset.allowed[i] === 1) && !(usesFire && WITHHELD.has(i)));
    const weights = state.parts.map((part) => part.weight);
    const scores = Score.combine(columns, weights, state.method);
    allowed.forEach((ok, i) => { if (!ok) scores[i] = NaN; });
    return { columns, weights, allowed, scores, usesFire };
  }

  // What the map shows now: values, colours and words, the same for a layer and for an index.
  function view() {
    if (state.mode === "index") {
      const result = indexResult(), breaks = Score.fiveClasses(result.scores);
      return {
        values: Array.from(result.scores, (s) => (Number.isNaN(s) ? null : Math.round(s * 100) / 100)),
        breaks, colors: INDEX_COLORS, unit: "points", zero: state.method === "multiply", result,
        title: PRESETS[state.preset] ? PRESETS[state.preset].label : "Your own index",
        text: `${PRESETS[state.preset] ? PRESETS[state.preset].question : "Your layers and weights."} Darker regions score higher.`,
      };
    }
    const layer = LAYERS[state.layer];
    return {
      values: layer.values[state.period], breaks: layer.breaks, colors: layer.colors, unit: layer.unit,
      title: layer.label, text: layer.text, layer, zero: layer.group === "Priority",
    };
  }

  function colorOf(value, v) {
    if (value == null) return NO_COLOR;
    if (v.zero && value === 0) return ZERO_COLOR;
    let k = 0;
    while (k < v.breaks.length && value >= v.breaks[k]) k++;
    return v.colors[k];
  }

  // ---------- map ----------
  const svg = $("map");
  const shapes = [];
  // Three island groups are far from the mainland and are drawn in boxes over the Atlantic.
  const INSETS = [
    { name: "Azores", test: (id) => id.startsWith("PT200") },
    { name: "Madeira", test: (id) => id.startsWith("PT300") },
    { name: "Canary Islands", test: (id) => id.startsWith("ES70") },
  ];
  const INSET_LEFT = 22900, INSET_TOP = -46000, INSET_GAP = 1300;
  let home, box;

  const joined = (list) => list.reduce((a, b) => [Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[2], b[2]), Math.max(a[3], b[3])]);
  function drawMap() {
    if (!BORDERS) {
      $("no-borders").hidden = false;
      document.querySelector(".zoom").hidden = true;
      return;
    }
    const layer = document.createElementNS(SVG, "g");
    REGIONS.forEach((region, i) => {
      const path = document.createElementNS(SVG, "path");
      path.setAttribute("d", region.path);
      path.dataset.i = i;
      shapes.push(path);
      layer.append(path);
    });
    svg.append(layer);
    const rest = REGIONS.filter((r) => !INSETS.some((inset) => inset.test(r.id)));
    let top = INSET_TOP;
    for (const inset of INSETS) {
      const members = REGIONS.map((r, i) => [r, i]).filter(([r]) => inset.test(r.id));
      const b = joined(members.map(([r]) => r.box)), pad = 250;
      inset.at = [INSET_LEFT, top];
      inset.move = [INSET_LEFT - b[0] + pad, top - b[1] + pad];
      members.forEach(([, i]) => shapes[i].setAttribute("transform", `translate(${inset.move})`));
      const frame = document.createElementNS(SVG, "rect"), name = document.createElementNS(SVG, "text");
      const size = [b[2] - b[0] + 2 * pad, b[3] - b[1] + 2 * pad];
      Object.entries({ x: inset.at[0], y: inset.at[1], width: size[0], height: size[1], class: "inset" })
        .forEach(([k, val]) => frame.setAttribute(k, val));
      name.setAttribute("x", inset.at[0]);
      name.setAttribute("y", inset.at[1] - 180);
      name.textContent = inset.name;
      svg.append(frame, name);
      top += size[1] + INSET_GAP;
    }
    const b = joined(rest.map((r) => r.box)), left = Math.min(b[0], INSET_LEFT) - 400;
    home = [left, b[1] - 400, b[2] - left + 400, b[3] - b[1] + 800];
    setBox(home);
  }

  function setBox(next) {
    box = next;
    svg.setAttribute("viewBox", box.join(" "));
  }
  function zoom(factor, x = box[0] + box[2] / 2, y = box[1] + box[3] / 2) {
    const width = Math.min(home[2] * 1.2, Math.max(home[2] / 40, box[2] * factor)), f = width / box[2];
    setBox([x - (x - box[0]) * f, y - (y - box[1]) * f, width, box[3] * f]);
  }
  function mapPoint(event) {
    const p = new DOMPoint(event.clientX, event.clientY).matrixTransform(svg.getScreenCTM().inverse());
    return [p.x, p.y];
  }
  function zoomTo(i) {
    const inset = INSETS.find((s) => s.test(REGIONS[i].id)), move = inset ? inset.move : [0, 0], b = REGIONS[i].box;
    const width = Math.max((b[2] - b[0]) * 6, home[2] / 7), height = width * home[3] / home[2];
    setBox([(b[0] + b[2]) / 2 + move[0] - width / 2, (b[1] + b[3]) / 2 + move[1] - height / 2, width, height]);
  }

  // ---------- painting ----------
  let current;
  function paint() {
    current = view();
    shapes.forEach((shape, i) => { shape.style.fill = colorOf(current.values[i], current); });
    $("title").textContent = current.title;
    $("text").textContent = current.text;
    drawLegend();
    drawHow();
    if (!$("table").hidden) drawTable();
    drawRegion();
    history.replaceState(null, "", state.mode === "index" ? `#index/${state.preset}` : `#${state.layer}/${state.period}`);
  }

  function drawLegend() {
    const { breaks, colors, unit, zero } = current, items = [];
    const add = (color, text) => {
      const swatch = make("i");
      swatch.style.background = color;
      items.push(make("li", {}, swatch, text));
    };
    if (zero) add(ZERO_COLOR, "0");
    colors.forEach((color, k) => {
      const low = breaks[k - 1], high = breaks[k];
      add(color, k === 0 ? `below ${show(high)}` : k === breaks.length ? `${show(low)} and above` : `${show(low)} to ${show(high)}`);
    });
    if (current.values.some((v) => v == null)) add(NO_COLOR, "no value");
    if (unit !== "index") items[0].prepend(make("strong", { textContent: unit }));
    $("legend").replaceChildren(...items);
  }

  function drawHow() {
    const lines = [], layer = current.layer;
    if (layer) {
      lines.push(layer.method, `Source: ${layer.source}. Terms: ${layer.licence}.`);
      if (layer.note) lines.push(layer.note);
      if (layer.empty) lines.push(`No value: ${layer.empty}`);
      if (layer.group === "Priority") lines.push(`${D.withheld.ids.map((id) => REGIONS[POSITION[id]].name).join(" and ")}: ${WITHHELD_TEXT}`);
    } else {
      lines.push("Each layer is scaled to 0-1 between two limits and then combined with your weights. The result is multiplied by 100.");
      const preset = PRESETS[state.preset], kind = preset ? preset.scale : "study";
      lines.push({
        own: "The limits are the smallest and the largest value. Regions with less than 5 % or 50 km2 of forest are left out. The starting weights come from published studies.",
        world: "The limits are the 5th and the 95th percentile of the regions of the whole world. Values outside get 0 or 1. The starting weights come from the CRITIC method, which gives more weight to layers that vary more and repeat the others less.",
        study: preset ? "The limits are the 5th and the 95th percentile of the regions of the EU and Turkey. Values outside get 0 or 1. The starting weights come from the CRITIC method, which gives more weight to layers that vary more and repeat the others less."
          : "The limits are the 5th and the 95th percentile of the regions of the EU and Turkey. Values outside get 0 or 1.",
      }[kind]);
      if (preset && preset.note) lines.push(preset.note);
      if (current.result.usesFire) lines.push(`${[...WITHHELD].map((i) => REGIONS[i].name).join(" and ")}: ${WITHHELD_TEXT}`);
    }
    $("how").replaceChildren(...lines.map((text) => make("p", { textContent: text })));
  }

  // ---------- layers ----------
  function drawLayerList() {
    const groups = new Map();
    D.layers.forEach((layer) => groups.set(layer.group, [...(groups.get(layer.group) || []), layer]));
    $("layer-list").replaceChildren(...[...groups.keys()].map((group) => {
      const fold = make("details", { open: group === LAYERS[state.layer].group }, make("summary", { textContent: group }));
      groups.get(group).forEach((layer) => {
        const button = make("button", { type: "button", textContent: layer.label });
        button.dataset.layer = layer.id;
        button.addEventListener("click", () => chooseLayer(layer.id));
        fold.append(button);
      });
      return fold;
    }));
    if (!RECORDS) {
      $("layer-list").append(make("details", {}, make("summary", { textContent: "Record and satellite" }),
        make("p", { className: "small", textContent: "Forest and burned area on paper against the view from space, for the 81 provinces of Turkey or your own table. The official tables are not in the repository. Download them and run:" }),
        make("pre", { className: "small", textContent: "forest-on-paper records --ogm FOLDER" })));
    }
  }
  function chooseLayer(id, period) {
    const names = periodsOf(LAYERS[id]);
    state.layer = id;
    state.period = names.includes(period) ? period : names[names.length - 1];
    document.querySelectorAll("#layer-list button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.layer === id));
    $("period").max = names.length - 1;
    $("period").value = names.indexOf(state.period);
    $("period-name").textContent = periodName(state.period);
    $("period").disabled = names.length < 2;
    $("period").hidden = names.length < 2;
    paint();
  }

  // ---------- index ----------
  const presetParts = () => PRESETS[state.preset]
    ? PRESETS[state.preset].parts.map((part) => ({ ...part }))
    : [["forest_area", 40, 1], ["fire_weather", 35, -1], ["green_area", 25, 1]].map(([id, weight, direction]) => ({ id, weight, direction }));

  const presetMethod = () => (PRESETS[state.preset] ? PRESETS[state.preset].method : "topsis");

  function drawIndexPanel() {
    $("preset").value = state.preset;
    $("method").value = state.method;
    $("method-text").textContent = METHODS[state.method];
    const total = state.parts.reduce((sum, part) => sum + part.weight, 0);
    $("parts").replaceChildren(...state.parts.map((part, k) => {
      const layer = LAYERS[part.id], id = `weight-${k}`;
      const share = make("strong", { textContent: `${total ? Math.round(part.weight / total * 100) : 0} %` });
      const slider = make("input", { type: "range", min: 0, max: 100, value: part.weight, id });
      slider.addEventListener("input", () => { part.weight = +slider.value; state.stable = null; updateShares(); paint(); });
      const turn = make("button", { type: "button", textContent: part.direction > 0 ? "High value raises the score" : "High value lowers the score" });
      turn.addEventListener("click", () => { part.direction *= -1; changed(); });
      const remove = make("button", { type: "button", textContent: "Remove", ariaLabel: `Remove ${layer.label}` });
      remove.disabled = state.parts.length < 3;
      remove.addEventListener("click", () => { state.parts.splice(k, 1); changed(); });
      return make("li", {}, make("div", { className: "head" }, make("label", { htmlFor: id, textContent: layer.label }), share), slider, make("div", { className: "row" }, turn, remove));
    }));
    const free = D.layers.filter((layer) => layer.index && !state.parts.some((part) => part.id === layer.id));
    $("add-layer").replaceChildren(make("option", { value: "", textContent: "Choose a layer" }), ...free.map((layer) => make("option", { value: layer.id, textContent: `${layer.group}: ${layer.label}` })));
    $("index-note").textContent = "";
  }
  function updateShares() {
    const total = state.parts.reduce((sum, part) => sum + part.weight, 0);
    document.querySelectorAll("#parts strong").forEach((node, k) => { node.textContent = `${total ? Math.round(state.parts[k].weight / total * 100) : 0} %`; });
    $("index-note").textContent = total ? "" : "Give at least one layer a weight above zero.";
  }
  function changed() {
    state.stable = null;
    drawIndexPanel();
    paint();
  }
  function setMode(mode) {
    state.mode = mode;
    $("mode-layers").setAttribute("aria-pressed", mode === "layers");
    $("mode-index").setAttribute("aria-pressed", mode === "index");
    $("layer-list").hidden = mode !== "layers";
    $("index-panel").hidden = mode !== "index";
    $("period-box").hidden = mode !== "layers";
    if (mode === "index" && !state.parts.length) state.parts = presetParts();
    if (mode === "index") drawIndexPanel();
    paint();
  }

  // ---------- region panel, table, file ----------
  function rowsByValue() {
    const rank = Score.rank(Float64Array.from(current.values, (v) => (v == null ? NaN : v)));
    return REGIONS.map((region, i) => ({ region, i, value: current.values[i], rank: rank[i] }))
      .sort((a, b) => (a.rank || 1e9) - (b.rank || 1e9) || a.region.id.localeCompare(b.region.id));
  }
  function drawRegion() {
    if (state.selected == null) return;
    const i = state.selected, region = REGIONS[i], parts = [];
    const ranked = rowsByValue(), own = ranked.find((row) => row.i === i), count = ranked.filter((row) => row.value != null).length;
    parts.push(make("h2", { textContent: region.name }), make("p", { textContent: `${region.id}, ${region.country}, ${Math.round(region.area).toLocaleString("en-US")} km2` }));
    parts.push(make("h3", { textContent: current.title + (state.mode === "layers" ? `, ${periodName(state.period)}` : "") }));
    parts.push(make("p", { className: "big", textContent: withUnit(own.value, current.unit) }));
    if (own.value != null) parts.push(make("p", { textContent: `Rank ${show(own.rank)} of ${count}, highest value first` }));
    const empty = current.layer && current.layer.empty;
    const hidden = WITHHELD.has(i) && (current.layer ? current.layer.group === "Priority" : current.result.usesFire);
    if (hidden) parts.push(make("p", { className: "alert", textContent: WITHHELD_TEXT }));
    else if (own.value == null && empty) parts.push(make("p", { className: "alert", textContent: empty }));
    else if (own.value == null && state.mode === "index") {
      const gaps = state.parts.filter((part) => part.weight > 0 && Score.mainValue(LAYERS[part.id].values, false)[i] == null);
      parts.push(make("p", { className: "alert", textContent: gaps.length ? `No score, because this layer has no value here: ${gaps.map((part) => LAYERS[part.id].label).join(", ")}.` : "No score: too little forest for the fire index." }));
    }
    if (state.mode === "index" && state.stable && own.value != null) {
      parts.push(make("p", { textContent: `In the highest fifth in ${Math.round(state.stable[i] * 100)} % of 1,000 random weight changes.` }));
    }
    let group = "", body;
    D.layers.forEach((layer) => {
      if (layer.group !== group) {
        group = layer.group;
        body = make("tbody");
        parts.push(make("h3", { textContent: group }), make("table", {}, body));
      }
      const names = periodsOf(layer), last = names[names.length - 1], value = layer.values[last][i];
      body.append(make("tr", {}, make("td", { textContent: layer.label + (names.length > 1 ? ` (${last === "mean" ? "mean" : last})` : "") }), make("td", { className: "n", textContent: withUnit(value, layer.unit) })));
    });
    $("region").replaceChildren(...parts);
  }
  function select(i, move) {
    if (BORDERS) {
      if (state.selected != null) shapes[state.selected].classList.remove("on");
      shapes[i].classList.add("on");
      shapes[i].parentNode.append(shapes[i]);
      if (move) zoomTo(i);
    }
    state.selected = i;
    drawRegion();
  }
  function drawTable() {
    const head = make("tr", {}, ...["Rank", "Region", "Code", "Country"].map((t) => make("th", { textContent: t, scope: "col" })), make("th", { className: "n", scope: "col", textContent: `Value (${current.unit})` }));
    const body = make("tbody");
    rowsByValue().forEach(({ region, i, value, rank }) => {
      const button = make("button", { type: "button", textContent: region.name });
      button.addEventListener("click", () => select(i, true));
      body.append(make("tr", {}, make("td", { textContent: Number.isNaN(rank) ? "" : show(rank) }), make("td", {}, button), make("td", { textContent: region.id }), make("td", { textContent: region.country }), make("td", { className: "n", textContent: show(value) })));
    });
    $("table").replaceChildren(make("table", {}, make("thead", {}, head), body));
  }
  function download() {
    const quote = (text) => `"${String(text).replace(/"/g, '""')}"`;
    const name = state.mode === "index" ? "index" : `${state.layer}_${state.period}`;
    const lines = ["rank,region_id,name,country,value", ...rowsByValue().map((row) => [Number.isNaN(row.rank) ? "" : row.rank, row.region.id, quote(row.region.name), row.region.country, row.value ?? ""].join(","))];
    const link = make("a", { href: URL.createObjectURL(new Blob([lines.join("\n") + "\n"], { type: "text/csv" })), download: `${name}.csv` });
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  }

  // ---------- events ----------
  let drag = null, near = null;
  svg.addEventListener("pointerdown", (e) => { drag = { x: e.clientX, y: e.clientY, box: [...box], moved: false }; });
  window.addEventListener("pointerup", () => { setTimeout(() => { drag = null; }, 0); });
  svg.addEventListener("pointermove", (e) => {
    if (drag) {
      const k = box[2] / svg.clientWidth, dx = e.clientX - drag.x, dy = e.clientY - drag.y;
      if (Math.abs(dx) + Math.abs(dy) > 4) drag.moved = true;
      if (drag.moved) setBox([drag.box[0] - dx * k, drag.box[1] - dy * k, box[2], box[3]]);
    }
    const i = e.target.dataset ? e.target.dataset.i : undefined, tip = $("tip");
    if (near) near.classList.remove("near");
    near = null;
    tip.hidden = i === undefined;
    if (i === undefined) return;
    near = e.target;
    near.classList.add("near");
    const value = current.values[i], frame = $("frame").getBoundingClientRect();
    tip.replaceChildren(make("strong", { textContent: REGIONS[i].name }), make("br"), withUnit(value, current.unit));
    tip.style.left = `${Math.min(e.clientX - frame.left + 14, frame.width - 200)}px`;
    tip.style.top = `${Math.min(e.clientY - frame.top + 14, frame.height - 60)}px`;
  });
  svg.addEventListener("pointerleave", () => { $("tip").hidden = true; });
  svg.addEventListener("click", (e) => { if (!(drag && drag.moved) && e.target.dataset.i !== undefined) select(+e.target.dataset.i); });
  svg.addEventListener("wheel", (e) => { e.preventDefault(); zoom(e.deltaY > 0 ? 1.2 : 1 / 1.2, ...mapPoint(e)); }, { passive: false });
  $("zoom-in").addEventListener("click", () => zoom(1 / 1.6));
  $("zoom-out").addEventListener("click", () => zoom(1.6));
  $("zoom-reset").addEventListener("click", () => setBox(home));
  $("period").addEventListener("input", () => chooseLayer(state.layer, periodsOf(LAYERS[state.layer])[+$("period").value]));
  $("mode-layers").addEventListener("click", () => setMode("layers"));
  $("mode-index").addEventListener("click", () => setMode("index"));
  $("preset").addEventListener("change", () => { state.preset = $("preset").value; state.method = presetMethod(); state.parts = presetParts(); changed(); });
  $("method").addEventListener("change", () => { state.method = $("method").value; changed(); });
  $("add-layer").addEventListener("change", () => { const id = $("add-layer").value; if (id) { state.parts.push({ id, weight: 20, direction: 1 }); changed(); } });
  $("reset").addEventListener("click", () => { state.method = presetMethod(); state.parts = presetParts(); changed(); });
  $("stability").addEventListener("click", () => {
    const { columns, weights, allowed, scores } = indexResult();
    if (!weights.some((w) => w > 0)) return;
    state.stable = Score.stability(columns, weights, state.method, allowed, 1000);
    const ranked = Array.from(scores, (s, i) => [s, i]).filter(([s]) => !Number.isNaN(s)).sort((a, b) => b[0] - a[0]);
    const top = ranked.slice(0, Math.round(ranked.length / 5)), firm = top.filter(([, i]) => state.stable[i] >= 0.9).length;
    $("index-note").textContent = `Each weight was changed at random between half and double, 1,000 times. ${firm} of the ${top.length} regions in the highest fifth stay there in at least 90 % of the tries.`;
    drawRegion();
  });
  $("table-button").addEventListener("click", () => {
    const open = $("table").hidden;
    $("table").hidden = !open;
    $("table-button").setAttribute("aria-expanded", open);
    $("table-button").textContent = open ? "Hide the table" : "Show as a table";
    if (open) drawTable();
  });
  $("download").addEventListener("click", download);
  $("region-names").append(...REGIONS.map((r) => make("option", { value: `${r.name} (${r.id})` })));
  $("search").addEventListener("change", () => {
    const text = $("search").value.trim().toLowerCase();
    if (!text) return;
    const code = /\(([^)]+)\)$/.exec(text);
    let i = REGIONS.findIndex((r) => r.id.toLowerCase() === (code ? code[1] : text));
    if (i < 0) i = REGIONS.findIndex((r) => r.name.toLowerCase().startsWith(text));
    if (i >= 0) select(i, true);
  });

  $("preset").append(...D.indices.map((index) => make("option", { value: index.id, textContent: index.label })), make("option", { value: "own", textContent: "Your own index" }));
  drawMap();
  const [wanted, period] = location.hash.slice(1).split("/");
  if (LAYERS[wanted]) state.layer = wanted;
  drawLayerList();
  chooseLayer(state.layer, period);
  if (wanted === "index") {
    if (PRESETS[period] || period === "own") state.preset = period;
    state.method = presetMethod();
    setMode("index");
  }
})();
