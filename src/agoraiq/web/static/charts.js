/* AgoraIQ v0.4.0 — Shared Zero-Build Vanilla JS SVG Visualization Suite
 * Served by `agora serve` and inlined into air-gapped `explorer.html`.
 */
(function (root) {
  "use strict";

  var SVG_NS = "http://www.w3.org/2000/svg";
  var THEME_KEY = "agoraiq-theme";

  function getDoc() {
    return root && root.document ? root.document : null;
  }

  function safeNum(val, fallback) {
    if (val === null || val === undefined || val === "") {
      return fallback;
    }
    var n = Number(val);
    return typeof n === "number" && Number.isFinite(n) ? n : fallback;
  }

  function clearEl(el) {
    if (!el) return;
    while (el.firstChild) {
      el.removeChild(el.firstChild);
    }
  }

  function mkEl(doc, tag, cls, txt) {
    var el = doc.createElement(tag);
    if (cls) el.className = cls;
    if (txt !== undefined && txt !== null) {
      el.textContent = String(txt);
    }
    return el;
  }

  function mkSvg(doc, tag, attrs) {
    var el = doc.createElementNS(SVG_NS, tag);
    if (attrs) {
      var keys = Object.keys(attrs);
      for (var i = 0; i < keys.length; i++) {
        var k = keys[i];
        if (attrs[k] !== undefined && attrs[k] !== null) {
          el.setAttribute(k, String(attrs[k]));
        }
      }
    }
    return el;
  }

  function shortLabel(text, maxLen) {
    var s = String(text || "");
    var lim = maxLen || 20;
    return s.length > lim ? s.slice(0, lim - 1) + "\u2026" : s;
  }

  function syncToggleButton(btn, resolved) {
    if (!btn) return;
    var isDark = resolved === "dark";
    btn.setAttribute("aria-pressed", isDark ? "true" : "false");
    btn.textContent = isDark ? "Light Mode" : "Dark Mode";
  }

  function applyTheme(theme) {
    var resolved = theme === "dark" ? "dark" : "light";
    var doc = getDoc();
    if (doc && doc.documentElement) {
      doc.documentElement.setAttribute("data-theme", resolved);
    }
    try {
      if (root && root.localStorage) {
        root.localStorage.setItem(THEME_KEY, resolved);
      }
    } catch (_err) {
      /* Ignore storage restrictions in file or sandboxed origins. */
    }
    if (doc && typeof doc.querySelectorAll === "function") {
      try {
        var btns = doc.querySelectorAll("[data-theme-toggle]");
        for (var i = 0; i < btns.length; i++) {
          syncToggleButton(btns[i], resolved);
        }
      } catch (_qErr) {
        /* Ignore selector errors in minimal DOM mocks. */
      }
    }
    try {
      if (doc && typeof doc.dispatchEvent === "function") {
        var Ctor = root && root.CustomEvent;
        if (typeof Ctor === "function") {
          doc.dispatchEvent(
            new Ctor("agoraiq:themechange", { detail: { theme: resolved } })
          );
        }
      }
    } catch (_evErr) {
      /* Ignore event dispatch errors in minimal environments. */
    }
    return resolved;
  }

  function initThemeToggle(buttonEl) {
    var doc = getDoc();
    var initial = "light";
    var hasStored = false;
    try {
      if (root && root.localStorage) {
        var stored = root.localStorage.getItem(THEME_KEY);
        if (stored === "dark" || stored === "light") {
          initial = stored;
          hasStored = true;
        }
      }
    } catch (_err) {
      /* Fallback to attribute or light theme. */
    }
    if (!hasStored && doc && doc.documentElement) {
      var attr = doc.documentElement.getAttribute("data-theme");
      if (attr === "dark" || attr === "light") {
        initial = attr;
      }
    }
    if (buttonEl) {
      buttonEl.setAttribute("data-theme-toggle", "1");
      buttonEl.setAttribute("aria-label", "Toggle Light and Dark theme");
    }
    var active = applyTheme(initial);
    if (buttonEl) {
      syncToggleButton(buttonEl, active);
      if (!buttonEl._agoraThemeBound) {
        buttonEl._agoraThemeBound = true;
        buttonEl.addEventListener("click", function () {
          var cur = "light";
          if (doc && doc.documentElement) {
            cur = doc.documentElement.getAttribute("data-theme") || "light";
          }
          var next = cur === "dark" ? "light" : "dark";
          var applied = applyTheme(next);
          syncToggleButton(buttonEl, applied);
        });
      }
    }
    return active;
  }

  function exportSvgElement(svgEl, filename) {
    var doc = getDoc();
    if (!svgEl || !doc) return;
    var clone = svgEl.cloneNode(true);
    clone.setAttribute("xmlns", SVG_NS);
    try {
      if (root && typeof root.getComputedStyle === "function" && doc.documentElement) {
        var cs = root.getComputedStyle(doc.documentElement);
        var vars = [
          "--bg", "--surface", "--surface-elev", "--ink", "--ink-muted",
          "--rule", "--cf", "--cf-soft", "--base", "--base-soft",
          "--pos", "--pos-soft"
        ];
        var rules = [];
        for (var i = 0; i < vars.length; i++) {
          var v = cs.getPropertyValue(vars[i]);
          if (v && v.trim()) {
            rules.push(vars[i] + ":" + v.trim() + ";");
          }
        }
        if (rules.length) {
          var st = mkSvg(doc, "style", {});
          st.textContent = ":root{" + rules.join("") + "}";
          clone.insertBefore(st, clone.firstChild);
        }
      }
    } catch (_styleErr) {
      /* Proceed without computed variable inlining. */
    }
    if (
      typeof root.XMLSerializer !== "function" ||
      typeof root.Blob !== "function" ||
      !root.URL ||
      typeof root.URL.createObjectURL !== "function"
    ) {
      return;
    }
    var xml = new root.XMLSerializer().serializeToString(clone);
    var blob = new root.Blob([xml], { type: "image/svg+xml;charset=utf-8" });
    var url = root.URL.createObjectURL(blob);
    var a = doc.createElement("a");
    a.href = url;
    a.download = filename || "agoraiq_chart.svg";
    if (doc.body) {
      doc.body.appendChild(a);
      a.click();
      doc.body.removeChild(a);
    }
    if (typeof root.setTimeout === "function") {
      root.setTimeout(function () {
        if (root.URL && typeof root.URL.revokeObjectURL === "function") {
          root.URL.revokeObjectURL(url);
        }
      }, 1000);
    }
  }

  function showTooltip(tipEl, wrapEl, clientX, clientY, lines) {
    if (!tipEl || !wrapEl) return;
    clearEl(tipEl);
    var doc = getDoc();
    for (var i = 0; i < lines.length; i++) {
      var row = mkEl(doc, "div", "", lines[i]);
      tipEl.appendChild(row);
    }
    var rect = wrapEl.getBoundingClientRect
      ? wrapEl.getBoundingClientRect()
      : { left: 0, top: 0, width: 600, height: 300 };
    var x = clientX - rect.left + 12;
    var y = clientY - rect.top - 10;
    if (rect.width > 0 && x > rect.width - 190) {
      x = Math.max(8, clientX - rect.left - 190);
    }
    if (y < 6) y = 6;
    tipEl.style.left = Math.round(x) + "px";
    tipEl.style.top = Math.round(y) + "px";
    tipEl.style.display = "block";
  }

  function hideTooltip(tipEl) {
    if (tipEl) {
      tipEl.style.display = "none";
    }
  }

  function renderTrajectoryChart(container, simData, options) {
    var doc = getDoc();
    if (!container || !doc) {
      return { setActiveTick: function () {}, destroy: function () {}, getSvg: function () { return null; } };
    }
    if (typeof container._agoraDestroy === "function") {
      container._agoraDestroy();
      container._agoraDestroy = null;
    }
    clearEl(container);

    var opts = options || {};
    var sim = simData && typeof simData === "object" ? simData : {};
    var baseTraj = Array.isArray(sim.baseline_trajectory)
      ? sim.baseline_trajectory.filter(function (pt) {
          return pt && typeof pt === "object";
        })
      : [];
    var cfTraj = Array.isArray(sim.counterfactual_trajectory)
      ? sim.counterfactual_trajectory.filter(function (pt) {
          return pt && typeof pt === "object";
        })
      : [];
    var intSpec = sim.intervention && typeof sim.intervention === "object" ? sim.intervention : {};

    var wrap = mkEl(doc, "div", "agora-chart-wrap");
    var W = 580;
    var H = 248;
    var pL = 50;
    var pR = 26;
    var pT = 22;
    var pB = 36;
    var pW = W - pL - pR;
    var pH = H - pT - pB;

    var svgAttrs = {
      class: "agora-chart-svg",
      viewBox: "0 0 " + W + " " + H,
      role: "img",
      "aria-label": "Twin-world polarization trajectory chart"
    };
    if (opts.svgId) svgAttrs.id = opts.svgId;
    var svg = mkSvg(doc, "svg", svgAttrs);
    wrap.appendChild(svg);

    if (!baseTraj.length && !cfTraj.length) {
      var emptyTxt = mkSvg(doc, "text", {
        x: 24,
        y: 52,
        "font-size": 13,
        fill: "var(--ink-muted)"
      });
      emptyTxt.textContent = "No trajectory points available.";
      svg.appendChild(emptyTxt);
      container.appendChild(wrap);
      return {
        setActiveTick: function () {},
        destroy: function () {},
        getSvg: function () { return svg; }
      };
    }

    var MAX_PLOT_VAL = 1e12;
    function clampPlotVal(v) {
      var n = safeNum(v, 0);
      if (n > MAX_PLOT_VAL) return MAX_PLOT_VAL;
      if (n < -MAX_PLOT_VAL) return -MAX_PLOT_VAL;
      return n;
    }

    var primaryTraj = baseTraj.length ? baseTraj : cfTraj;
    var tickSet = Object.create(null);
    var tickList = [];
    var combined = baseTraj.concat(cfTraj);
    var allVals = [];
    for (var i = 0; i < combined.length; i++) {
      var pt = combined[i];
      if (!pt || typeof pt !== "object") continue;
      var tk = safeNum(pt.tick, i);
      if (!tickSet[tk]) {
        tickSet[tk] = true;
        tickList.push(tk);
      }
      allVals.push(clampPlotVal(pt.polarization_index));
    }
    tickList.sort(function (a, b) { return a - b; });
    var minT = tickList.length ? tickList[0] : 0;
    var lastT = tickList.length ? tickList[tickList.length - 1] : 1;
    var maxT = Math.max(1, safeNum(sim.ticks, lastT), lastT);

    var rawMin = allVals.length ? Math.min.apply(null, allVals) : 0;
    var rawMax = allVals.length ? Math.max.apply(null, allVals) : 1;
    var rawSpan = rawMax - rawMin;
    var span = Number.isFinite(rawSpan) ? Math.max(0.12, rawSpan) : 1.0;
    var yLo = Math.floor((rawMin - span * 0.30) * 20) / 20;
    var yHi = Math.ceil((rawMax + span * 0.18) * 20) / 20;
    if (!Number.isFinite(yLo)) yLo = rawMin;
    if (!Number.isFinite(yHi)) yHi = rawMax;
    var yMin = yLo;
    var yMax = yHi;
    if (rawMin >= 0 && rawMax <= 1) {
      yMin = Math.max(0, yLo);
      yMax = Math.min(1, yHi);
    }
    if (yMax <= yMin) {
      yMin = rawMin - 0.1;
      yMax = rawMax + 0.1;
    }
    var yRange = yMax - yMin;
    if (!Number.isFinite(yRange) || yRange <= 0) {
      yRange = 1.0;
    } else {
      yRange = Math.max(0.1, yRange);
    }

    function xOf(t) {
      return pL + (safeNum(t, 0) / maxT) * pW;
    }
    function yOf(v) {
      var cv = clampPlotVal(v);
      var ratio = (cv - yMin) / yRange;
      if (!Number.isFinite(ratio)) ratio = 0.5;
      return pT + (1 - ratio) * pH;
    }

    /* Horizontal gridlines and adaptive Y-axis labels */
    var yMid = yMin + (yMax - yMin) / 2;
    var yTicks = [yMin, yMid, yMax];
    for (var yi = 0; yi < yTicks.length; yi++) {
      var yv = yTicks[yi];
      var yy = yOf(yv);
      svg.appendChild(mkSvg(doc, "line", {
        x1: pL,
        x2: W - pR,
        y1: yy.toFixed(1),
        y2: yy.toFixed(1),
        stroke: "var(--rule)",
        "stroke-width": 1
      }));
      var yLbl = mkSvg(doc, "text", {
        x: pL - 8,
        y: (yy + 4).toFixed(1),
        "text-anchor": "end",
        "font-size": 11.5,
        fill: "var(--ink-muted)"
      });
      yLbl.textContent = yv.toFixed(2);
      svg.appendChild(yLbl);
    }

    /* Shock-window shading and intervention onset marker */
    var tgtTick = safeNum(intSpec.target_tick, NaN);
    if (Number.isFinite(tgtTick) && tgtTick >= 0) {
      var dur = Math.max(1, safeNum(intSpec.duration_ticks, 1));
      var shockX1 = xOf(Math.min(maxT, tgtTick));
      var shockX2 = xOf(Math.min(maxT, tgtTick + Math.max(0, dur - 1)));
      var shockW = Math.max(8, shockX2 - shockX1);
      svg.appendChild(mkSvg(doc, "rect", {
        x: shockX1.toFixed(1),
        y: pT,
        width: Math.min(shockW, W - pR - shockX1).toFixed(1),
        height: pH,
        fill: "var(--cf-soft)",
        opacity: "0.42"
      }));
      svg.appendChild(mkSvg(doc, "line", {
        x1: shockX1.toFixed(1),
        x2: shockX1.toFixed(1),
        y1: pT,
        y2: H - pB,
        stroke: "var(--cf)",
        "stroke-dasharray": "4 4",
        "stroke-width": 1.3
      }));
      var shockLabelX = shockX1 + 6;
      var shockAnchor = "start";
      if (shockLabelX > W - pR - 72) {
        shockLabelX = shockX1 - 6;
        shockAnchor = "end";
      }
      var sTxt = mkSvg(doc, "text", {
        x: shockLabelX.toFixed(1),
        y: H - pB - 8,
        "text-anchor": shockAnchor,
        "font-size": 11.5,
        "font-weight": "600",
        fill: "var(--cf)"
      });
      sTxt.textContent = "Shock t=" + tgtTick + (dur > 1 ? " (" + dur + "t)" : "");
      svg.appendChild(sTxt);
    }

    /* Divergence polygon between Baseline and Counterfactual curves */
    function ptStr(pt) {
      return xOf(pt.tick).toFixed(1) + "," + yOf(pt.polarization_index).toFixed(1);
    }
    if (baseTraj.length && cfTraj.length) {
      var polyArr = [];
      for (var bi = 0; bi < baseTraj.length; bi++) {
        polyArr.push(ptStr(baseTraj[bi]));
      }
      for (var ci = cfTraj.length - 1; ci >= 0; ci--) {
        polyArr.push(ptStr(cfTraj[ci]));
      }
      svg.appendChild(mkSvg(doc, "polygon", {
        points: polyArr.join(" "),
        fill: "var(--cf-soft)",
        opacity: "0.52"
      }));
    }

    /* Active cursor & hover crosshair lines */
    var cursorLine = mkSvg(doc, "line", {
      id: opts.svgId === "traj-svg" ? "cursor-line" : undefined,
      class: "agora-cursor-line",
      x1: 0,
      x2: 0,
      y1: pT,
      y2: H - pB,
      stroke: "var(--ink)",
      "stroke-width": 1.5,
      opacity: "0.30"
    });
    svg.appendChild(cursorLine);

    var hoverLine = mkSvg(doc, "line", {
      class: "agora-hover-line",
      x1: 0,
      x2: 0,
      y1: pT,
      y2: H - pB,
      stroke: "var(--ink-muted)",
      "stroke-dasharray": "2 3",
      "stroke-width": 1,
      opacity: "0"
    });
    svg.appendChild(hoverLine);

    /* Dual trajectory paths */
    function drawPath(traj, colorVar, dash) {
      if (!traj.length) return;
      var segs = [];
      for (var k = 0; k < traj.length; k++) {
        segs.push((k === 0 ? "M" : "L") + ptStr(traj[k]));
      }
      var pAttrs = {
        d: segs.join(" "),
        fill: "none",
        stroke: colorVar,
        "stroke-width": 2.7,
        "stroke-linejoin": "round",
        "stroke-linecap": "round"
      };
      if (dash) pAttrs["stroke-dasharray"] = dash;
      svg.appendChild(mkSvg(doc, "path", pAttrs));
    }
    drawPath(baseTraj, "var(--base)", "6 3");
    drawPath(cfTraj, "var(--cf)", null);

    /* End delta polarization annotation */
    var dPol = safeNum(sim.delta_polarization, 0);
    if (baseTraj.length && cfTraj.length && Math.abs(dPol) > 0.0005) {
      var bEnd = baseTraj[baseTraj.length - 1];
      var cEnd = cfTraj[cfTraj.length - 1];
      var midY = (yOf(bEnd.polarization_index) + yOf(cEnd.polarization_index)) / 2 + 4;
      var dLbl = mkSvg(doc, "text", {
        x: (xOf(maxT) - 8).toFixed(1),
        y: midY.toFixed(1),
        "text-anchor": "end",
        "font-size": 11.5,
        "font-weight": "700",
        fill: dPol <= 0 ? "var(--cf)" : "var(--base)"
      });
      dLbl.textContent = "\u0394 " + (dPol >= 0 ? "+" : "") + dPol.toFixed(4);
      svg.appendChild(dLbl);
    }

    /* Active dots */
    var baseDot = mkSvg(doc, "circle", {
      id: opts.svgId === "traj-svg" ? "base-dot" : undefined,
      r: 5.2,
      fill: "var(--base)",
      stroke: "var(--surface-elev)",
      "stroke-width": 1.5
    });
    var cfDot = mkSvg(doc, "circle", {
      id: opts.svgId === "traj-svg" ? "cf-dot" : undefined,
      r: 5.2,
      fill: "var(--cf)",
      stroke: "var(--surface-elev)",
      "stroke-width": 1.5
    });
    if (baseTraj.length) svg.appendChild(baseDot);
    if (cfTraj.length) svg.appendChild(cfDot);

    /* X-axis labels (milestones or start/mid/end) */
    var xAxisTicks = Array.isArray(opts.milestones) && opts.milestones.length
      ? opts.milestones
      : (tickList.length > 2
        ? [minT, tickList[Math.floor(tickList.length / 2)], lastT]
        : tickList);
    var drawnX = Object.create(null);
    for (var xi = 0; xi < xAxisTicks.length; xi++) {
      var xt = safeNum(xAxisTicks[xi], 0);
      if (drawnX[xt]) continue;
      drawnX[xt] = true;
      var mx = xOf(xt);
      var tLbl = mkSvg(doc, "text", {
        x: mx.toFixed(1),
        y: H - 10,
        "text-anchor": "middle",
        "font-size": 11.5,
        fill: "var(--ink-muted)"
      });
      tLbl.textContent = "t=" + xt;
      svg.appendChild(tLbl);
    }

    /* Interactive hover & click overlay */
    var tooltip = mkEl(doc, "div", "agora-tooltip");
    wrap.appendChild(tooltip);

    function findPoint(traj, tick) {
      if (!traj.length) return null;
      for (var idx = 0; idx < traj.length; idx++) {
        if (safeNum(traj[idx].tick, -1) === tick) return traj[idx];
      }
      var nearest = traj[0];
      var bestDiff = Math.abs(safeNum(nearest.tick, 0) - tick);
      for (var j = 1; j < traj.length; j++) {
        var diff = Math.abs(safeNum(traj[j].tick, 0) - tick);
        if (diff < bestDiff) {
          bestDiff = diff;
          nearest = traj[j];
        }
      }
      return nearest;
    }

    var currentTick = opts.activeTick !== undefined && opts.activeTick !== null
      ? safeNum(opts.activeTick, lastT)
      : lastT;
    var sliderEl = null;
    var readoutEl = null;

    function updateCursor(tick, notify) {
      currentTick = safeNum(tick, lastT);
      var ax = xOf(currentTick);
      cursorLine.setAttribute("transform", "translate(" + ax.toFixed(1) + ",0)");
      var bPt = findPoint(baseTraj, currentTick);
      var cPt = findPoint(cfTraj, currentTick);
      if (bPt && baseTraj.length) {
        baseDot.setAttribute("cx", xOf(bPt.tick).toFixed(1));
        baseDot.setAttribute("cy", yOf(bPt.polarization_index).toFixed(1));
      }
      if (cPt && cfTraj.length) {
        cfDot.setAttribute("cx", xOf(cPt.tick).toFixed(1));
        cfDot.setAttribute("cy", yOf(cPt.polarization_index).toFixed(1));
      }
      if (sliderEl) {
        sliderEl.value = String(currentTick);
      }
      if (readoutEl) {
        var bStr = bPt ? safeNum(bPt.polarization_index, 0).toFixed(3) : "N/A";
        var cStr = cPt ? safeNum(cPt.polarization_index, 0).toFixed(3) : "N/A";
        readoutEl.textContent = "t=" + currentTick + " | Base " + bStr + " | CF " + cStr;
      }
      if (notify && typeof opts.onTickChange === "function") {
        opts.onTickChange(currentTick);
      }
    }

    function clientXToTick(clientX) {
      var rect = svg.getBoundingClientRect
        ? svg.getBoundingClientRect()
        : { left: 0, width: W };
      var relX = rect.width > 0 ? ((clientX - rect.left) / rect.width) * W : pL;
      var frac = Math.max(0, Math.min(1, (relX - pL) / Math.max(1, pW)));
      var approx = frac * maxT;
      var best = tickList[0];
      var bestD = Math.abs(best - approx);
      for (var tIdx = 1; tIdx < tickList.length; tIdx++) {
        var d = Math.abs(tickList[tIdx] - approx);
        if (d < bestD) {
          bestD = d;
          best = tickList[tIdx];
        }
      }
      return best;
    }

    var overlay = mkSvg(doc, "rect", {
      x: pL,
      y: pT,
      width: pW,
      height: pH,
      fill: "transparent",
      style: "cursor:crosshair"
    });
    overlay.addEventListener("mousemove", function (ev) {
      var snapT = clientXToTick(ev.clientX || 0);
      var hx = xOf(snapT);
      hoverLine.setAttribute("transform", "translate(" + hx.toFixed(1) + ",0)");
      hoverLine.setAttribute("opacity", "0.55");
      var bPt = findPoint(baseTraj, snapT);
      var cPt = findPoint(cfTraj, snapT);
      var bPol = bPt ? safeNum(bPt.polarization_index, 0) : 0;
      var cPol = cPt ? safeNum(cPt.polarization_index, 0) : 0;
      var dCur = cPol - bPol;
      var lines = [
        "Tick t=" + snapT,
        "Base Pol: " + bPol.toFixed(4) + (bPt ? " (" + safeNum(bPt.consensus_clusters, 1) + " cl)" : ""),
        "CF Pol:   " + cPol.toFixed(4) + (cPt ? " (" + safeNum(cPt.consensus_clusters, 1) + " cl)" : ""),
        "\u0394 Pol:    " + (dCur >= 0 ? "+" : "") + dCur.toFixed(4)
      ];
      showTooltip(tooltip, wrap, ev.clientX || 0, ev.clientY || 0, lines);
    });
    overlay.addEventListener("mouseleave", function () {
      hoverLine.setAttribute("opacity", "0");
      hideTooltip(tooltip);
    });
    overlay.addEventListener("click", function (ev) {
      var snapT = clientXToTick(ev.clientX || 0);
      updateCursor(snapT, true);
    });
    svg.appendChild(overlay);

    /* Controls bar: Play/Pause, Scrubbable tick slider, Readout, Optional Export */
    var playTimer = null;
    var playBtn = null;

    function stopPlayback() {
      if (playTimer !== null && typeof root.clearInterval === "function") {
        root.clearInterval(playTimer);
      }
      playTimer = null;
      if (playBtn) {
        playBtn.textContent = "Play";
        playBtn.setAttribute("aria-pressed", "false");
      }
    }

    if (opts.showControls !== false) {
      var ctrl = mkEl(doc, "div", "agora-chart-controls");
      playBtn = mkEl(doc, "button", "exp-btn", "Play");
      playBtn.type = "button";
      playBtn.setAttribute("aria-label", "Play or pause simulation ticks");
      playBtn.setAttribute("aria-pressed", "false");
      playBtn.addEventListener("click", function () {
        if (playTimer !== null) {
          stopPlayback();
          return;
        }
        var idx = tickList.indexOf(currentTick);
        if (idx < 0 || idx >= tickList.length - 1) {
          idx = -1;
        }
        playBtn.textContent = "Pause";
        playBtn.setAttribute("aria-pressed", "true");
        playTimer = root.setInterval(function () {
          idx += 1;
          if (idx >= tickList.length) {
            stopPlayback();
            return;
          }
          updateCursor(tickList[idx], true);
        }, 450);
      });
      ctrl.appendChild(playBtn);

      sliderEl = mkEl(doc, "input", "agora-chart-slider");
      sliderEl.type = "range";
      sliderEl.min = String(minT);
      sliderEl.max = String(lastT);
      sliderEl.step = "1";
      sliderEl.value = String(currentTick);
      sliderEl.setAttribute("aria-label", "Scrub simulation tick");
      sliderEl.addEventListener("input", function () {
        stopPlayback();
        updateCursor(safeNum(sliderEl.value, minT), true);
      });
      ctrl.appendChild(sliderEl);

      readoutEl = mkEl(doc, "span", "agora-chart-readout");
      ctrl.appendChild(readoutEl);

      if (opts.showExport === true) {
        var expBtn = mkEl(doc, "button", "exp-btn", "Export SVG");
        expBtn.type = "button";
        expBtn.addEventListener("click", function () {
          exportSvgElement(svg, "agoraiq_trajectory.svg");
        });
        ctrl.appendChild(expBtn);
      }

      wrap.appendChild(ctrl);
    }

    updateCursor(currentTick, false);
    container.appendChild(wrap);

    var destroy = function () {
      stopPlayback();
    };
    container._agoraDestroy = destroy;

    return {
      setActiveTick: function (tick) {
        stopPlayback();
        updateCursor(tick, false);
      },
      destroy: destroy,
      getSvg: function () {
        return svg;
      }
    };
  }

  function renderDiscourseNetwork(container, graphData, options) {
    var doc = getDoc();
    if (!container || !doc) {
      return {
        setFilters: function () {},
        setSelectedNode: function () {},
        resetView: function () {},
        getSvg: function () { return null; }
      };
    }
    clearEl(container);

    var opts = options || {};
    var graph = graphData && typeof graphData === "object" ? graphData : {};
    var allNodes = Array.isArray(graph.nodes) ? graph.nodes : [];
    var allEdges = Array.isArray(graph.edges) ? graph.edges : [];

    var state = {
      edgeType: opts.edgeType || "all",
      nodeType: opts.nodeType || "all",
      minDegree: safeNum(opts.minDegree, 0),
      selectedNodeId: opts.selectedNodeId || "",
      zoom: 1,
      tx: 0,
      ty: 0
    };

    var wrap = mkEl(doc, "div", "agora-chart-wrap");
    var W = 640;
    var H = 360;

    var edgeSel = null;
    var nodeSel = null;
    var degSlider = null;
    var degVal = null;

    if (opts.showControls !== false) {
      var bar = mkEl(doc, "div", "agora-net-toolbar");
      var zoomGrp = mkEl(doc, "div", "agora-net-filter-group");
      var zIn = mkEl(doc, "button", "exp-btn", "+");
      zIn.type = "button";
      zIn.setAttribute("aria-label", "Zoom in network");
      var zOut = mkEl(doc, "button", "exp-btn", "\u2212");
      zOut.type = "button";
      zOut.setAttribute("aria-label", "Zoom out network");
      var zReset = mkEl(doc, "button", "exp-btn", "Reset");
      zReset.type = "button";
      zReset.setAttribute("aria-label", "Reset network zoom and pan");
      zIn.addEventListener("click", function () {
        state.zoom = Math.min(2.5, state.zoom * 1.2);
        applyTransform();
      });
      zOut.addEventListener("click", function () {
        state.zoom = Math.max(0.6, state.zoom / 1.2);
        applyTransform();
      });
      zReset.addEventListener("click", function () {
        state.zoom = 1;
        state.tx = 0;
        state.ty = 0;
        applyTransform();
      });
      zoomGrp.appendChild(zIn);
      zoomGrp.appendChild(zOut);
      zoomGrp.appendChild(zReset);

      var filtGrp = mkEl(doc, "div", "agora-net-filter-group");
      nodeSel = mkEl(doc, "select");
      nodeSel.setAttribute("aria-label", "Filter by node type");
      [
        ["all", "All Nodes"],
        ["actor", "Actors Only"],
        ["frame", "Frames Only"]
      ].forEach(function (pair) {
        var o = mkEl(doc, "option", "", pair[1]);
        o.value = pair[0];
        if (pair[0] === state.nodeType) o.selected = true;
        nodeSel.appendChild(o);
      });
      nodeSel.addEventListener("change", function () {
        state.nodeType = nodeSel.value;
        drawGraph();
      });
      filtGrp.appendChild(nodeSel);

      edgeSel = mkEl(doc, "select");
      edgeSel.setAttribute("aria-label", "Filter by edge type");
      [
        ["all", "All Edges"],
        ["endorsement", "Endorsement"],
        ["co_occurrence", "Co-Occurrence"]
      ].forEach(function (pair) {
        var o = mkEl(doc, "option", "", pair[1]);
        o.value = pair[0];
        if (pair[0] === state.edgeType) o.selected = true;
        edgeSel.appendChild(o);
      });
      edgeSel.addEventListener("change", function () {
        state.edgeType = edgeSel.value;
        drawGraph();
      });
      filtGrp.appendChild(edgeSel);

      var degLbl = mkEl(doc, "span", "", "Min deg:");
      degSlider = mkEl(doc, "input");
      degSlider.type = "range";
      degSlider.min = "0";
      degSlider.max = "1";
      degSlider.step = "0.05";
      degSlider.value = String(state.minDegree);
      degSlider.setAttribute("aria-label", "Minimum degree centrality filter");
      degVal = mkEl(doc, "span", "tabular-nums", state.minDegree.toFixed(2));
      degSlider.addEventListener("input", function () {
        state.minDegree = safeNum(degSlider.value, 0);
        degVal.textContent = state.minDegree.toFixed(2);
        drawGraph();
      });
      filtGrp.appendChild(degLbl);
      filtGrp.appendChild(degSlider);
      filtGrp.appendChild(degVal);

      bar.appendChild(zoomGrp);
      bar.appendChild(filtGrp);
      wrap.appendChild(bar);
    }

    var svgAttrs = {
      class: "agora-chart-svg",
      viewBox: "0 0 " + W + " " + H,
      role: "img",
      "aria-label": "Discourse belief network graph"
    };
    if (opts.svgId) svgAttrs.id = opts.svgId;
    var svg = mkSvg(doc, "svg", svgAttrs);
    var viewport = mkSvg(doc, "g", { class: "agora-net-viewport" });
    svg.appendChild(viewport);
    wrap.appendChild(svg);

    var tooltip = mkEl(doc, "div", "agora-tooltip");
    wrap.appendChild(tooltip);

    var legend = mkEl(doc, "div", "agora-chart-legend");
    [
      { label: "Actor Node", bg: "var(--base)", sq: false },
      { label: "Frame Node", bg: "var(--cf)", sq: true },
      { label: "Co-occurrence Edge", bg: "var(--pos)", sq: false }
    ].forEach(function (item) {
      var sp = mkEl(doc, "span");
      var sw = mkEl(doc, "i", "agora-legend-swatch" + (item.sq ? " square" : ""));
      sw.style.background = item.bg;
      sp.appendChild(sw);
      sp.appendChild(doc.createTextNode(item.label));
      legend.appendChild(sp);
    });
    wrap.appendChild(legend);
    container.appendChild(wrap);

    function applyTransform() {
      var tr = "translate(" + state.tx.toFixed(1) + "," +
        state.ty.toFixed(1) + ") scale(" + state.zoom.toFixed(3) + ")";
      viewport.setAttribute("transform", tr);
    }

    /* Pointer drag pan & wheel zoom */
    var dragging = false;
    var dragStartX = 0;
    var dragStartY = 0;
    var origTx = 0;
    var origTy = 0;

    svg.addEventListener("mousedown", function (ev) {
      if (ev.target && ev.target !== svg) return;
      dragging = true;
      dragStartX = ev.clientX || 0;
      dragStartY = ev.clientY || 0;
      origTx = state.tx;
      origTy = state.ty;
    });
    svg.addEventListener("mousemove", function (ev) {
      if (!dragging) return;
      state.tx = origTx + ((ev.clientX || 0) - dragStartX);
      state.ty = origTy + ((ev.clientY || 0) - dragStartY);
      applyTransform();
    });
    svg.addEventListener("mouseup", function () { dragging = false; });
    svg.addEventListener("mouseleave", function () {
      dragging = false;
      hideTooltip(tooltip);
    });
    svg.addEventListener("wheel", function (ev) {
      if (typeof ev.preventDefault === "function") ev.preventDefault();
      var delta = safeNum(ev.deltaY, 0);
      var factor = delta > 0 ? 0.9 : 1.1;
      state.zoom = Math.max(0.6, Math.min(2.5, state.zoom * factor));
      applyTransform();
    });

    function drawGraph() {
      clearEl(viewport);
      applyTransform();

      var visNodes = [];
      var visSet = Object.create(null);
      for (var i = 0; i < allNodes.length; i++) {
        var n = allNodes[i];
        if (!n || typeof n !== "object") continue;
        var nType = n.node_type === "actor" ? "actor" : "frame";
        if (state.nodeType !== "all" && nType !== state.nodeType) continue;
        if (safeNum(n.degree_centrality, 0) < state.minDegree) continue;
        visNodes.push(n);
        visSet[n.node_id] = true;
      }

      if (!visNodes.length) {
        var empty = mkSvg(doc, "text", {
          x: 24,
          y: 48,
          "font-size": 13,
          fill: "var(--ink-muted)"
        });
        empty.textContent = allNodes.length
          ? "No network nodes match the active filter."
          : "No discourse graph nodes available.";
        viewport.appendChild(empty);
        return;
      }

      var actors = [];
      var frames = [];
      for (var k = 0; k < visNodes.length; k++) {
        if (visNodes[k].node_type === "actor") actors.push(visNodes[k]);
        else frames.push(visNodes[k]);
      }

      var pos = Object.create(null);
      for (var ai = 0; ai < actors.length; ai++) {
        var aFrac = actors.length > 1 ? ai / (actors.length - 1) : 0.5;
        pos[actors[ai].node_id] = { x: 146, y: 36 + aFrac * (H - 72) };
      }
      for (var fi = 0; fi < frames.length; fi++) {
        var fFrac = frames.length > 1 ? fi / (frames.length - 1) : 0.5;
        pos[frames[fi].node_id] = { x: W - 156, y: 36 + fFrac * (H - 72) };
      }

      var visEdges = [];
      var incidentNodes = Object.create(null);
      if (state.selectedNodeId) {
        incidentNodes[state.selectedNodeId] = true;
      }
      for (var ei = 0; ei < allEdges.length; ei++) {
        var e = allEdges[ei];
        if (!e || !visSet[e.source] || !visSet[e.target]) continue;
        if (state.edgeType !== "all" && e.edge_type !== state.edgeType) continue;
        visEdges.push(e);
        if (state.selectedNodeId) {
          if (e.source === state.selectedNodeId) incidentNodes[e.target] = true;
          if (e.target === state.selectedNodeId) incidentNodes[e.source] = true;
        }
      }

      for (var ej = 0; ej < visEdges.length; ej++) {
        var edge = visEdges[ej];
        var p1 = pos[edge.source];
        var p2 = pos[edge.target];
        if (!p1 || !p2) continue;
        var isCo = edge.edge_type === "co_occurrence";
        var sw = Math.max(
          0.5,
          Math.min(4.5, 1 + Math.max(0, safeNum(edge.weight, 1)) * 0.7)
        );
        var isInc = !state.selectedNodeId ||
          edge.source === state.selectedNodeId ||
          edge.target === state.selectedNodeId;
        var baseOp = isCo ? 0.58 : 0.42;
        var op = isInc ? baseOp : 0.10;
        if (isCo) {
          var mx = Math.min(W - 36, Math.max(p1.x, p2.x) + 64);
          var my = (p1.y + p2.y) / 2;
          var d = "M" + p1.x + "," + p1.y + " Q" + mx + "," + my + " " + p2.x + "," + p2.y;
          viewport.appendChild(mkSvg(doc, "path", {
            d: d,
            fill: "none",
            stroke: "var(--pos)",
            "stroke-width": sw.toFixed(1),
            opacity: op.toFixed(2)
          }));
        } else {
          viewport.appendChild(mkSvg(doc, "line", {
            x1: p1.x,
            y1: p1.y,
            x2: p2.x,
            y2: p2.y,
            stroke: "var(--base)",
            "stroke-width": sw.toFixed(1),
            opacity: op.toFixed(2)
          }));
        }
      }

      visNodes.forEach(function (node) {
        var pt = pos[node.node_id];
        if (!pt) return;
        var isActor = node.node_type === "actor";
        var deg = Math.max(0, safeNum(node.degree_centrality, 0));
        var r = 7 + Math.min(10, deg * 12);
        var fill = isActor ? "var(--base)" : "var(--cf)";
        var isSel = node.node_id === state.selectedNodeId;
        var dimmed = state.selectedNodeId && !incidentNodes[node.node_id];
        var stroke = isSel ? "var(--ink)" : "var(--surface-elev)";

        var g = mkSvg(doc, "g", {
          class: "agora-net-node",
          tabindex: "0",
          role: "button",
          "aria-label": String(node.label || node.node_id) + " (" + (isActor ? "actor" : "frame") + ")",
          opacity: dimmed ? "0.28" : "1",
          style: "cursor:pointer"
        });

        if (isActor) {
          g.appendChild(mkSvg(doc, "circle", {
            cx: pt.x.toFixed(1),
            cy: pt.y.toFixed(1),
            r: r.toFixed(1),
            fill: fill,
            stroke: stroke,
            "stroke-width": isSel ? 2.6 : 1.8
          }));
        } else {
          g.appendChild(mkSvg(doc, "rect", {
            x: (pt.x - r).toFixed(1),
            y: (pt.y - r).toFixed(1),
            width: (r * 2).toFixed(1),
            height: (r * 2).toFixed(1),
            rx: 4,
            fill: fill,
            stroke: stroke,
            "stroke-width": isSel ? 2.6 : 1.8
          }));
        }

        var lbl = mkSvg(doc, "text", {
          x: (isActor ? pt.x - r - 6 : pt.x + r + 6).toFixed(1),
          y: (pt.y + 4).toFixed(1),
          "text-anchor": isActor ? "end" : "start",
          "font-size": 11,
          fill: "var(--ink)"
        });
        lbl.textContent = shortLabel(node.label || node.node_id, 18);
        g.appendChild(lbl);

        function handleSelect() {
          state.selectedNodeId = node.node_id;
          drawGraph();
          if (typeof opts.onNodeSelect === "function") {
            opts.onNodeSelect(node);
          }
        }

        g.addEventListener("click", handleSelect);
        g.addEventListener("keydown", function (ev) {
          if (ev.key === "Enter" || ev.key === " ") {
            if (typeof ev.preventDefault === "function") ev.preventDefault();
            handleSelect();
          }
        });
        g.addEventListener("mouseenter", function (ev) {
          showTooltip(tooltip, wrap, ev.clientX || 0, ev.clientY || 0, [
            String(node.label || node.node_id) + " (" + (isActor ? "actor" : "frame") + ")",
            "Centrality: " + deg.toFixed(3),
            "Mean Stance: " + safeNum(node.mean_stance, 0).toFixed(3),
            "Weight: " + safeNum(node.weight, 0).toFixed(1)
          ]);
        });
        g.addEventListener("mouseleave", function () {
          hideTooltip(tooltip);
        });

        viewport.appendChild(g);
      });
    }

    drawGraph();

    return {
      setFilters: function (nextOpts) {
        if (!nextOpts) return;
        if (nextOpts.edgeType !== undefined) {
          state.edgeType = nextOpts.edgeType;
          if (edgeSel) edgeSel.value = state.edgeType;
        }
        if (nextOpts.nodeType !== undefined) {
          state.nodeType = nextOpts.nodeType;
          if (nodeSel) nodeSel.value = state.nodeType;
        }
        if (nextOpts.minDegree !== undefined) {
          state.minDegree = safeNum(nextOpts.minDegree, 0);
          if (degSlider) degSlider.value = String(state.minDegree);
          if (degVal) degVal.textContent = state.minDegree.toFixed(2);
        }
        drawGraph();
      },
      setSelectedNode: function (nodeId) {
        state.selectedNodeId = nodeId || "";
        drawGraph();
      },
      resetView: function () {
        state.zoom = 1;
        state.tx = 0;
        state.ty = 0;
        applyTransform();
      },
      getSvg: function () {
        return svg;
      }
    };
  }

  function renderAblationChart(container, ablationData, options) {
    var doc = getDoc();
    if (!container || !doc) {
      return { getSvg: function () { return null; } };
    }
    clearEl(container);

    var opts = options || {};
    var cells = [];
    if (Array.isArray(ablationData)) {
      cells = ablationData;
    } else if (ablationData && Array.isArray(ablationData.cells)) {
      cells = ablationData.cells;
    }

    var wrap = mkEl(doc, "div", "agora-chart-wrap");
    if (!cells.length) {
      wrap.appendChild(mkEl(doc, "div", "agora-empty", "No ablation conditions available."));
      container.appendChild(wrap);
      return { getSvg: function () { return null; } };
    }

    var metricKey = opts.metric || "mean_delta_polarization";
    var rowH = 30;
    var topPad = 24;
    var botPad = 26;
    var svgW = 640;
    var svgH = Math.max(96, cells.length * rowH + topPad + botPad);
    var labelX = 192;
    var zeroX = 390;
    var halfW = 148;

    var MAX_ABL_VAL = 1e12;
    function clampAblVal(v) {
      var n = safeNum(v, 0);
      if (n > MAX_ABL_VAL) return MAX_ABL_VAL;
      if (n < -MAX_ABL_VAL) return -MAX_ABL_VAL;
      return n;
    }

    var maxAbs = 0.01;
    for (var i = 0; i < cells.length; i++) {
      var c = cells[i] || {};
      var mv = Math.abs(clampAblVal(c[metricKey]));
      var ci = Math.abs(clampAblVal(c.ci95_delta_polarization));
      var tot = mv + ci;
      if (Number.isFinite(tot) && tot > maxAbs) maxAbs = tot;
    }

    var svgAttrs = {
      class: "agora-chart-svg",
      viewBox: "0 0 " + svgW + " " + svgH,
      role: "img",
      "aria-label": "Ablation delta polarization with 95% confidence intervals"
    };
    if (opts.svgId) svgAttrs.id = opts.svgId;
    var svg = mkSvg(doc, "svg", svgAttrs);

    /* Axis reference lines */
    svg.appendChild(mkSvg(doc, "line", {
      x1: zeroX,
      x2: zeroX,
      y1: 12,
      y2: svgH - botPad + 4,
      stroke: "var(--ink-muted)",
      "stroke-dasharray": "3 3",
      "stroke-width": 1.2
    }));

    var zeroLbl = mkSvg(doc, "text", {
      x: zeroX,
      y: svgH - 8,
      "text-anchor": "middle",
      "font-size": 10.5,
      fill: "var(--ink-muted)"
    });
    zeroLbl.textContent = "0.00";
    svg.appendChild(zeroLbl);

    var negLbl = mkSvg(doc, "text", {
      x: (zeroX - halfW).toFixed(1),
      y: svgH - 8,
      "text-anchor": "middle",
      "font-size": 10.5,
      fill: "var(--ink-muted)"
    });
    negLbl.textContent = "-" + maxAbs.toFixed(2);
    svg.appendChild(negLbl);

    var posLbl = mkSvg(doc, "text", {
      x: (zeroX + halfW).toFixed(1),
      y: svgH - 8,
      "text-anchor": "middle",
      "font-size": 10.5,
      fill: "var(--ink-muted)"
    });
    posLbl.textContent = "+" + maxAbs.toFixed(2);
    svg.appendChild(posLbl);

    var tooltip = mkEl(doc, "div", "agora-tooltip");

    cells.forEach(function (cell, idx) {
      var c = cell || {};
      var y = topPad + idx * rowH;
      var midY = y + 10;
      var val = clampAblVal(c[metricKey]);
      var ci = Math.abs(clampAblVal(c.ci95_delta_polarization));
      var colorVar = val <= 0 ? "var(--cf)" : "var(--base)";

      var g = mkSvg(doc, "g", { class: "agora-ablation-row" });

      var lbl = mkSvg(doc, "text", {
        x: labelX - 8,
        y: midY + 4,
        "text-anchor": "end",
        "font-size": 11,
        fill: "var(--ink)"
      });
      lbl.textContent = shortLabel(c.condition_id || ("cond_" + idx), 26);
      g.appendChild(lbl);

      var bw = (Math.abs(val) / maxAbs) * halfW;
      var bx = val >= 0 ? zeroX : zeroX - bw;
      g.appendChild(mkSvg(doc, "rect", {
        x: bx.toFixed(1),
        y: (y + 3).toFixed(1),
        width: Math.max(2, bw).toFixed(1),
        height: 14,
        rx: 3,
        fill: colorVar,
        opacity: "0.82"
      }));

      var cx = zeroX + (val / maxAbs) * halfW;
      var ciPx = (ci / maxAbs) * halfW;
      var wx1 = Math.max(labelX + 4, cx - ciPx);
      var wx2 = Math.min(svgW - 96, cx + ciPx);

      /* 95% CI whisker + end-caps + central dot */
      g.appendChild(mkSvg(doc, "line", {
        x1: wx1.toFixed(1),
        x2: wx2.toFixed(1),
        y1: midY.toFixed(1),
        y2: midY.toFixed(1),
        stroke: "var(--ink)",
        "stroke-width": 1.6
      }));
      g.appendChild(mkSvg(doc, "line", {
        x1: wx1.toFixed(1),
        x2: wx1.toFixed(1),
        y1: (midY - 4).toFixed(1),
        y2: (midY + 4).toFixed(1),
        stroke: "var(--ink)",
        "stroke-width": 1.4
      }));
      g.appendChild(mkSvg(doc, "line", {
        x1: wx2.toFixed(1),
        x2: wx2.toFixed(1),
        y1: (midY - 4).toFixed(1),
        y2: (midY + 4).toFixed(1),
        stroke: "var(--ink)",
        "stroke-width": 1.4
      }));
      g.appendChild(mkSvg(doc, "circle", {
        cx: cx.toFixed(1),
        cy: midY.toFixed(1),
        r: 3.4,
        fill: "var(--surface-elev)",
        stroke: "var(--ink)",
        "stroke-width": 1.6
      }));

      var valTxt = mkSvg(doc, "text", {
        x: svgW - 6,
        y: midY + 4,
        "text-anchor": "end",
        "font-size": 10.5,
        fill: "var(--ink-muted)"
      });
      valTxt.textContent = (val >= 0 ? "+" : "") + val.toFixed(4) + " \u00b1" + ci.toFixed(4);
      g.appendChild(valTxt);

      var hit = mkSvg(doc, "rect", {
        x: 0,
        y: y,
        width: svgW,
        height: rowH,
        fill: "transparent"
      });
      hit.addEventListener("mousemove", function (ev) {
        showTooltip(tooltip, wrap, ev.clientX || 0, ev.clientY || 0, [
          String(c.condition_id || ""),
          (c.grounded ? "Grounded" : "Ungrounded") + " \u00b7 " +
            String(c.topology || "") + " \u00b7 " + String(c.dynamics_model || ""),
          "Strategy: " + String(c.intervention_strategy || ""),
          "\u0394Pol: " + (val >= 0 ? "+" : "") + val.toFixed(4) + " \u00b1 " + ci.toFixed(4) +
            " (n=" + safeNum(c.num_seeds, 0) + ")"
        ]);
      });
      hit.addEventListener("mouseleave", function () {
        hideTooltip(tooltip);
      });
      g.appendChild(hit);
      svg.appendChild(g);
    });

    wrap.appendChild(svg);
    wrap.appendChild(tooltip);

    /* Compact Topology x Dynamics Matrix Heatmap */
    if (opts.showHeatmap !== false) {
      var topos = [];
      var dyns = [];
      var buckets = Object.create(null);
      for (var ciIdx = 0; ciIdx < cells.length; ciIdx++) {
        var row = cells[ciIdx] || {};
        var tp = String(row.topology || "default");
        var dn = String(row.dynamics_model || "default");
        if (topos.indexOf(tp) === -1) topos.push(tp);
        if (dyns.indexOf(dn) === -1) dyns.push(dn);
        var bKey = tp + "||" + dn;
        if (!buckets[bKey]) buckets[bKey] = { sum: 0, count: 0 };
        buckets[bKey].sum += safeNum(row[metricKey], 0);
        buckets[bKey].count += 1;
      }

      if (topos.length && dyns.length) {
        var hmWrap = mkEl(doc, "div", "agora-heatmap-wrap");
        hmWrap.appendChild(mkEl(
          doc,
          "div",
          "agora-heatmap-title",
          "Topology \u00d7 Dynamics Mean \u0394Polarization Matrix"
        ));
        var tbl = mkEl(doc, "table", "agora-heatmap-table");
        var thead = mkEl(doc, "thead");
        var hr = mkEl(doc, "tr");
        hr.appendChild(mkEl(doc, "th", "row-head", "Topology \\ Dynamics"));
        for (var di = 0; di < dyns.length; di++) {
          hr.appendChild(mkEl(doc, "th", "", dyns[di]));
        }
        thead.appendChild(hr);
        tbl.appendChild(thead);

        var tbody = mkEl(doc, "tbody");
        for (var ti = 0; ti < topos.length; ti++) {
          var tr = mkEl(doc, "tr");
          tr.appendChild(mkEl(doc, "th", "row-head", topos[ti]));
          for (var dj = 0; dj < dyns.length; dj++) {
            var kKey = topos[ti] + "||" + dyns[dj];
            var b = buckets[kKey];
            var td = mkEl(doc, "td", "agora-heatmap-cell");
            if (!b || !b.count) {
              td.textContent = "\u2014";
            } else {
              var meanV = b.sum / b.count;
              td.textContent = (meanV >= 0 ? "+" : "") + meanV.toFixed(4);
              td.style.background = meanV <= 0 ? "var(--cf-soft)" : "var(--base-soft)";
              td.style.color = meanV <= 0 ? "var(--cf)" : "var(--base)";
              td.style.fontWeight = "600";
            }
            tr.appendChild(td);
          }
          tbody.appendChild(tr);
        }
        tbl.appendChild(tbody);
        hmWrap.appendChild(tbl);
        wrap.appendChild(hmWrap);
      }
    }

    container.appendChild(wrap);
    return {
      getSvg: function () {
        return svg;
      }
    };
  }

  root.AgoraCharts = {
    SVG_NS: SVG_NS,
    applyTheme: applyTheme,
    initThemeToggle: initThemeToggle,
    renderTrajectoryChart: renderTrajectoryChart,
    renderDiscourseNetwork: renderDiscourseNetwork,
    renderAblationChart: renderAblationChart,
    exportSvgElement: exportSvgElement
  };
})(typeof window !== "undefined" ? window : globalThis);
