/* N5 MAX results charts — read-only.
 *
 * Every plotted value comes from the JSON that scripts/site/build.py embeds in #n5-data, which is itself a
 * set of lookups into data/sealed-metrics.json. The data is deep-frozen on load. The only interaction is
 * choosing among configurations that were actually tested (regime radios, layout checkboxes). There are
 * no sliders, weights, drag handles or editable fields, and chart click events are disabled.
 *
 * Append ?selftest to the URL to run the audit and print its result into <pre id="n5-selftest">.
 */
(function () {
  "use strict";

  function deepFreeze(o) {
    if (o && typeof o === "object" && !Object.isFrozen(o)) {
      Object.freeze(o);
      Object.keys(o).forEach(function (k) { deepFreeze(o[k]); });
    }
    return o;
  }

  var DATA = deepFreeze(JSON.parse(document.getElementById("n5-data").textContent));
  var CHARTS = {};
  var MAX_PICK = 4;
  var POINT_STYLES = ["circle", "rectRot", "triangle", "rect"];
  var READ_ONLY_EVENTS = ["mousemove", "mouseout", "touchstart", "touchmove"]; // no click → nothing to toggle or edit

  function css(v, fb) {
    var s = getComputedStyle(document.documentElement).getPropertyValue(v).trim();
    return s || fb;
  }

  // "--token" -> its current #rrggbb value; a literal colour passes through.
  function col(c) {
    return c && c.charAt(0) === "-" ? css(c, "#808080") : c;
  }

  var MONO = css("--mono", "monospace");

  function fmt(v, unit) {
    if (v === null || v === undefined) return "not plotted";
    var n = Number(v);
    var precision = unit === "IOPS" || unit === "s" ? 0 : unit === "GB/s" ? 4 : 2;
    var text = n.toLocaleString("en-US", { maximumFractionDigits: precision });
    return text + (unit === "%" ? "%" : " " + unit);
  }

  function baseOptions(unit) {
    return {
      responsive: true,
      maintainAspectRatio: false,
      animation: false,
      events: READ_ONLY_EVENTS,
      plugins: {
        legend: { onClick: function () {}, labels: {
          color: css("--ink-soft", "#333"), font: { size: 12 }, usePointStyle: true, boxWidth: 13
        } },
        tooltip: {
          callbacks: {
            label: function (ctx) {
              return ctx.dataset.label + ": " + fmt(ctx.dataset.n5raw ? ctx.dataset.n5raw[ctx.dataIndex] : ctx.raw, unit);
            },
          },
        },
      },
    };
  }

  function readoutLabels(spec) {
    return {
      id: "readoutLabels",
      afterDatasetsDraw: function (chart) {
        if (spec.x_values && chart.width < 460) return;
        var ctx = chart.ctx;
        ctx.save();
        ctx.font = '12px ' + MONO;
        ctx.textBaseline = "middle";
        ctx.fillStyle = css("--ink", "#222");
        var horizontal = spec.direct_values;
        spec.series.forEach(function (series, i) {
          var elements = chart.getDatasetMeta(i).data;
          var start = horizontal ? 0 : elements.length - 1;
          for (var j = start; j < elements.length; j++) {
            if (series.values[j] === null) continue;
            var xy = elements[j].getProps(["x", "y"], true);
            var text = horizontal ? fmt(series.values[j], spec.unit) : series.label
            .replace("Muse Glimmer 1.5 30B", "Glimmer 30B").replace("Qwen3.5-122B-A10B", "Qwen 122B");
            var x = Math.min(xy.x + 8, chart.width - ctx.measureText(text).width - 4);
            ctx.fillText(text, x, xy.y);
          }
        });
        ctx.restore();
      }
    };
  }

  function renderStatic(spec) {
    var el = document.getElementById(spec.id);
    if (!el) return;
    var horizontal = !!spec.horizontal;
    var dots = spec.type === "scatter";
    var wide = el.parentElement.clientWidth >= 460;
    var endpointLabels = spec.type === "line" && wide;
    var opts = baseOptions(spec.unit);
    opts.plugins.legend.display = spec.series.length > 1 && !endpointLabels;
    if (dots) opts.interaction = { mode: "nearest", intersect: false };
    if (spec.direct_values) {
      opts.layout = { padding: { right: 68 } };
    }
    if (spec.x_values) {
      opts.layout = { padding: { right: endpointLabels ? 120 : 0 } };
      opts.onResize = function (chart, size) {
        chart.options.plugins.legend.display = size.width < 460;
        chart.options.layout.padding.right = size.width < 460 ? 0 : 120;
      };
    }
    var monoTick = { color: css("--muted", "#666"), font: { family: MONO, size: 12 } };
    var valAxis = {
      type: spec.log ? "logarithmic" : "linear",
      beginAtZero: !spec.log,
      title: { display: true, text: spec.axis_minutes ? "Minutes" : spec.unit, color: css("--muted", "#666") },
      ticks: Object.assign({}, monoTick),
      grid: { color: css("--grid", "#ddd") },
      border: { color: css("--border", "#ccc") },
    };
    if (spec.log) {
      var values = spec.series.flatMap(function (s) { return s.values.filter(function (v) { return v > 0; }); });
      valAxis.min = Math.pow(10, Math.floor(Math.log10(Math.min.apply(null, values))));
      valAxis.max = Math.pow(10, Math.ceil(Math.log10(Math.max.apply(null, values))));
      valAxis.afterBuildTicks = function (axis) {
        axis.ticks = axis.ticks.filter(function (tick) {
          return tick.value === Math.pow(10, Math.round(Math.log10(tick.value)));
        });
      };
    }
    if (spec.max) valAxis.max = spec.max;
    if (spec.axis_minutes) valAxis.ticks.stepSize = 1200; // 20-minute gridlines
    if (spec.axis_minutes) valAxis.ticks.callback = function (seconds) {
      return (seconds / 60).toLocaleString("en-US", { maximumFractionDigits: 1 });
    };
    var catAxis = {
      type: "category", offset: true,
      ticks: { color: css("--ink-soft", "#333"), font: { size: 12 }, autoSkip: false },
      grid: { display: false },
    };
    if (horizontal) {
      catAxis.ticks.callback = function (value) {
        var label = this.getLabelForValue(value);
        var split = label.lastIndexOf(" ");
        if (this.chart.width < 400 && label.length > 14 && split > 0) {
          return [label.slice(0, split), label.slice(split + 1)];
        }
        return label;
      };
    }
    opts.indexAxis = horizontal ? "y" : "x";
    opts.scales = horizontal ? { x: valAxis, y: catAxis } : { x: catAxis, y: valAxis };
    if (spec.x_values) {
      opts.scales.x = {
        type: "linear", min: spec.x_values[0], max: spec.x_values[spec.x_values.length - 1],
        title: { display: true, text: "Cached tokens", color: css("--muted", "#666") },
        ticks: Object.assign({}, monoTick, { autoSkip: false, callback: function (value) {
          return value === 0 ? "0" : Math.round(value / 1024) + "k";
        } }),
        afterBuildTicks: function (axis) {
          axis.ticks = spec.x_values.map(function (value) { return { value: value }; });
        },
      };
    }
    var chart = new Chart(el, {
      type: spec.type,
      data: {
        labels: spec.labels.slice(),
        datasets: spec.series.map(function (s, i) {
          var color = col(s.color);
          var values = s.values.map(function (value, j) {
            if (spec.x_values) return { x: spec.x_values[j], y: value };
            if (dots) return { x: value, y: j };
            return value;
          });
          return {
            label: s.label, data: values, n5raw: s.values.slice(), showLine: !dots,
            backgroundColor: color, borderColor: color, borderRadius: 2,
            borderWidth: spec.type === "line" ? 2 : 0,
            pointStyle: POINT_STYLES[i % POINT_STYLES.length],
            pointRadius: dots ? 6 : 4, pointHoverRadius: 7, clip: spec.type === "bar" ? 0 : 6,
            spanGaps: false,
          };
        }),
      },
      options: opts,
      plugins: spec.direct_values || spec.x_values ? [readoutLabels(spec)] : [],
    });
    CHARTS[spec.id] = { chart: chart, spec: spec };
  }

  // ------------------------------------------------------------ explorer
  var ex = { regime: null, picked: {} };

  function regimeById(id) {
    return DATA.explorer.regimes.filter(function (r) { return r.id === id; })[0];
  }

  function axisMax(regime) {
    var mx = {};
    DATA.explorer.axes.forEach(function (a) {
      var best = null, who = null;
      regime.configs.forEach(function (c) {
        var v = c.values[a.key];
        if (v !== null && (best === null || v > best)) { best = v; who = c.label; }
      });
      mx[a.key] = { v: best, who: who };
    });
    return mx;
  }

  function pickedConfigs() {
    return regimeById(ex.regime).configs.filter(function (c) { return ex.picked[c.id]; });
  }

  function html(value) {
    return String(value).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  function drawExplorer() {
    var regime = regimeById(ex.regime);
    var maxima = axisMax(regime);
    var picks = pickedConfigs();
    var plot = document.getElementById("ex-chart");
    plot.innerHTML = DATA.explorer.axes.map(function (axis) {
      var max = maxima[axis.key];
      var benchmark = max.v === null ? "No figure" :
        "Best recorded: " + fmt(max.v, axis.unit) + " · " + max.who;
      var ordered = picks.slice().sort(function (a, b) { // best first; missing figures last
        var x = a.values[axis.key], y = b.values[axis.key];
        return (x === null) - (y === null) || y - x;
      });
      var marks = ordered.map(function (config) {
        var value = config.values[axis.key];
        var fraction = value === null || !max.v ? null : value / max.v;
        var mark = fraction === null ? "" : '<span class="ex-dot" aria-hidden="true" style="--position:' +
          (fraction * 100) + '%"></span>';
        return '<li data-layout="' + html(config.id) + '" data-axis="' + html(axis.key) +
          '" data-position="' + (fraction === null ? "" : fraction) + '" style="--mark:var(' + config.color + ')">' +
          '<span class="ex-name">' + html(config.label) + '</span><span class="ex-rail">' + mark + '</span>' +
          '<span class="ex-value">' + html(value === null ? config.notes[axis.key] : fmt(value, axis.unit)) +
          '</span></li>';
      }).join("");
      return '<section class="ex-metric"><h3>' + html(axis.label) + ' <span class="better">↑ Higher is better</span></h3><ul>' + marks +
        '</ul><p class="cap">' + html(benchmark) + '</p></section>';
    }).join("");

    var head = '<tr><th scope="col">Layout</th>' + DATA.explorer.axes.map(function (a) {
      return '<th scope="col">' + html(a.label) + '<br><small>' + html(a.unit) + '</small></th>';
    }).join("") + '</tr>';
    var best = '<tr class="best"><th scope="row">Best recorded</th>' + DATA.explorer.axes.map(function (axis) {
      var max = maxima[axis.key];
      return '<td>' + (max.v === null ? '—' :
        html(fmt(max.v, axis.unit)) + '<br><small>' + html(max.who) + '</small>') + '</td>';
    }).join("") + '</tr>';
    var rows = picks.map(function (c) {
      return '<tr><th scope="row">' + html(c.label) + '</th>' + DATA.explorer.axes.map(function (a) {
        var value = c.values[a.key];
        return '<td data-src="' + html(c.src[a.key]) + '">' +
          html(value === null ? c.notes[a.key] : fmt(value, a.unit)) + '</td>';
      }).join("") + '</tr>';
    }).join("");
    var host = document.getElementById("ex-table");
    var previous = host.querySelector(".tbl");
    if (previous && tableObserver) tableObserver.unobserve(previous);
    host.innerHTML = '<div class="tbl" role="region" aria-label="Selected layout measurements">' +
      '<table class="data"><caption class="sr-only">Selected layout measurements</caption><thead>' +
      head + '</thead><tbody>' + rows + best + '</tbody></table></div>';
    observeTables(host);
  }

  function buildConfigList() {
    var r = regimeById(ex.regime);
    var host = document.getElementById("ex-configs");
    host.innerHTML = "";
    r.configs.forEach(function (c) {
      var lab = document.createElement("label");
      lab.className = "ex-opt";
      var inp = document.createElement("input");
      inp.type = "checkbox";
      inp.value = c.id;
      inp.checked = !!ex.picked[c.id];
      inp.addEventListener("change", function () {
        if (inp.checked) ex.picked[c.id] = true; else delete ex.picked[c.id];
        syncLimits();
        drawExplorer();
      });
      lab.appendChild(inp);
      lab.appendChild(document.createTextNode(" " + c.label));
      host.appendChild(lab);
    });
    syncLimits();
  }

  function syncLimits() {
    var n = pickedConfigs().length;
    document.querySelectorAll("#ex-configs input").forEach(function (i) { i.disabled = !i.checked && n >= MAX_PICK; });
    document.getElementById("ex-status").textContent = n + " of " + MAX_PICK + " layouts selected." +
      (n >= MAX_PICK ? " Clear one selection to add another." : "");
  }

  var DEFAULT_PICKS = {
    cold: ["stage1-raidz1-full", "stage1-raid10-full", "stage2-raidz2-full", "stage5-btrfs-raid5-full"],
    metadata: ["stage2-raidz1-full", "stage1-raid10-full", "stage2-raidz2-full"],
    warm: ["stage5-btrfs-raid5-full", "stage5-mdadm-ext4-raid5-full"],
  };

  function setRegime(id) {
    ex.regime = id;
    ex.picked = {};
    (DEFAULT_PICKS[id] || []).forEach(function (lf) { ex.picked[id + ":" + lf] = true; });
    buildConfigList();
    drawExplorer();
  }

  function buildExplorer() {
    var host = document.getElementById("ex-regimes");
    if (!host) return;
    DATA.explorer.regimes.forEach(function (r, i) {
      var lab = document.createElement("label");
      lab.className = "ex-opt";
      var inp = document.createElement("input");
      inp.type = "radio";
      inp.name = "ex-regime";
      inp.value = r.id;
      inp.checked = i === 0;
      inp.addEventListener("change", function () { if (inp.checked) setRegime(r.id); });
      lab.appendChild(inp);
      lab.appendChild(document.createTextNode(" " + r.label));
      host.appendChild(lab);
    });
    setRegime(DATA.explorer.regimes[0].id);
  }

  // ------------------------------------------------------------ audit (?selftest)
  function near(a, b) {
    if (a === null || b === null || a === undefined || b === undefined) return a === b || (a == null && b == null);
    return Math.abs(a - b) <= 1e-9 * Math.max(1, Math.abs(b));
  }

  function audit() {
    var fails = [];
    var checked = { static_points: 0, explorer_configs: 0, explorer_points: 0 };
    // 1. no control on the page can carry a free value
    document.querySelectorAll("input, select, textarea, [contenteditable]").forEach(function (el) {
      var t = (el.getAttribute("type") || "").toLowerCase();
      var ok = el.tagName === "INPUT" && (t === "radio" || t === "checkbox") && el.closest("#explorer");
      if (!ok) fails.push("free-value control: <" + el.tagName.toLowerCase() + " type=" + t + ">");
    });
    // 2. embedded data is frozen
    if (!Object.isFrozen(DATA) || !Object.isFrozen(DATA.explorer.regimes[0].configs[0].values)) fails.push("data not frozen");
    // 3. static charts plot exactly their spec
    DATA.charts.forEach(function (spec) {
      var h = CHARTS[spec.id];
      if (!h) { fails.push("chart missing: " + spec.id); return; }
      if (h.chart.options.events.indexOf("click") !== -1) fails.push(spec.id + ": click events enabled");
      spec.series.forEach(function (s, i) {
        s.values.forEach(function (v, j) {
          checked.static_points++;
          var point = h.chart.data.datasets[i].data[j];
          var plotted = spec.x_values ? point.y : spec.type === "scatter" ? point.x : point;
          if (!near(plotted, v)) fails.push(spec.id + " " + s.label + "[" + j + "]");
          if (spec.x_values && !near(point.x, spec.x_values[j])) fails.push(spec.id + " incorrect depth");
        });
      });
    });
    // 4. every selectable explorer option is a tested config and plots its own record
    var mxCache = {};
    DATA.explorer.regimes.forEach(function (r) {
      var radio = document.querySelector("#ex-regimes input[value='" + r.id + "']");
      if (!radio) { fails.push("regime not selectable: " + r.id); return; }
      radio.checked = true;
      setRegime(r.id);
      var offered = Array.prototype.map.call(document.querySelectorAll("#ex-configs input"), function (i) { return i.value; });
      var known = r.configs.map(function (c) { return c.id; });
      offered.forEach(function (id) { if (known.indexOf(id) === -1) fails.push("selectable but not in data: " + id); });
      known.forEach(function (id) { if (offered.indexOf(id) === -1) fails.push("in data but not selectable: " + id); });
      var mx = axisMax(r);
      r.configs.forEach(function (c) {
        ex.picked = {};
        ex.picked[c.id] = true;
        drawExplorer();
        checked.explorer_configs++;
        var marks = Array.from(document.querySelectorAll("#ex-chart [data-layout]"));
        if (marks.length !== DATA.explorer.axes.length || marks.some(function (el) { return el.dataset.layout !== c.id; })) {
          fails.push("explorer did not plot " + c.id);
          return;
        }
        DATA.explorer.axes.forEach(function (a, k) {
          checked.explorer_points++;
          var expected = c.values[a.key] === null ? null : c.values[a.key] / mx[a.key].v;
          var pos = marks[k].dataset.position;
          var plotted = pos === "" ? null : Number(pos);
          if (!near(plotted, expected)) fails.push(c.id + " " + a.key + " plotted " + plotted + " want " + expected);
          if (marks[k].style.getPropertyValue("--mark") !== "var(" + c.color + ")") {
            fails.push(c.id + " unstable layout colour");
          }
        });
      });
    });
    // 5. no chart plugin beyond Chart.js built-ins (e.g. no drag-data plugin)
    var builtins = ["colors", "decimation", "filler", "legend", "subtitle", "title", "tooltip"];
    var plugins = Object.keys((Chart.registry && Chart.registry.plugins && Chart.registry.plugins.items) || {});
    plugins.forEach(function (p) { if (builtins.indexOf(p) === -1) fails.push("unexpected chart plugin: " + p); });
    var first = DATA.explorer.regimes[0];
    document.querySelector("#ex-regimes input[value='" + first.id + "']").checked = true;
    setRegime(first.id);
    return { ok: fails.length === 0, fails: fails, checked: checked, plugins: plugins };
  }

  // Re-read the tokens when the visitor flips Light/Dark, so charts follow the theme.
  function rethemeOnToggle() {
    if (!window.MutationObserver) return;
    new MutationObserver(function () {
      Chart.defaults.color = css("--muted", "#666");
      Object.keys(CHARTS).forEach(function (id) { CHARTS[id].chart.destroy(); delete CHARTS[id]; });
      DATA.charts.forEach(renderStatic);
    }).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  }

  // Table widths can change after fonts load, a disclosure opens, or the viewport resizes.
  function tableOverflow(wrapper) {
    var overflow = wrapper.clientWidth > 0 && wrapper.scrollWidth > wrapper.clientWidth + 1;
    wrapper.dataset.scroll = String(overflow);
    if (overflow) wrapper.tabIndex = 0; else wrapper.removeAttribute("tabindex");
  }

  var tableObserver = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(function (entries) {
    entries.forEach(function (entry) { tableOverflow(entry.target); });
  });

  function observeTables(root) {
    root.querySelectorAll(".tbl").forEach(function (wrapper) {
      if (tableObserver) tableObserver.observe(wrapper);
      tableOverflow(wrapper);
    });
  }

  function main() {
    document.querySelectorAll("table.comparison").forEach(function (table) {
      [3, 4].forEach(function (column) {
        var cells = Array.from(table.querySelectorAll("td:nth-child(" + column + ")"));
        var metrics = cells.map(function (cell) { return cell.querySelectorAll(".m"); });
        if (!metrics.length || metrics.some(function (cell) { return cell.length !== 1; })) return;
        var values = metrics.map(function (cell) { return Number(cell[0].textContent.replace(/,/g, "")); });
        var peak = Math.max.apply(null, values);
        if (!(peak > 0)) return;
        cells.forEach(function (cell, i) {
          cell.classList.add("metric-bar");
          cell.style.setProperty("--length", (values[i] / peak * 100) + "%");
        });
      });
    });
    observeTables(document);
    buildExplorer();
    if (typeof Chart === "undefined") return;
    Chart.defaults.font.family = '"Ubuntu", "Segoe UI", system-ui, sans-serif';
    Chart.defaults.color = css("--muted", "#666");
    DATA.charts.forEach(renderStatic);
    rethemeOnToggle();
    if (/[?&]selftest\b/.test(location.search)) {
      var pre = document.createElement("pre");
      pre.id = "n5-selftest";
      pre.textContent = JSON.stringify(audit());
      document.body.appendChild(pre);
    }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", main);
  else main();
})();
