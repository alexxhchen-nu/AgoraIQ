(function () {
  "use strict";

  var state = {
    datasets: [],
    runs: [],
    activeRunId: null,
    activeRun: null,
    lastSim: null,
    activeTick: 0,
    adjDrafts: {},
    sandboxTimer: null,
    trajHandle: null,
    netHandle: null,
    ablationHandle: null
  };

  var DECISION_OPTIONS = [
    { id: "accept_coder_a", label: "Accept Coder A", cls: "active-accept" },
    { id: "accept_coder_b", label: "Accept Coder B", cls: "active-accept" },
    { id: "accept_both", label: "Accept Both", cls: "active-accept" },
    { id: "reject", label: "Reject", cls: "active-reject" },
    { id: "custom", label: "Custom Stance", cls: "active-pending" }
  ];

  var METHOD_LABELS = {
    echo_chamber: "Echo chamber",
    watts_strogatz: "Watts\u2013Strogatz",
    barabasi_albert: "Barab\u00e1si\u2013Albert",
    complete: "Complete",
    hegselmann_krause: "Hegselmann\u2013Krause",
    deffuant_weisbuch: "Deffuant\u2013Weisbuch",
    friedkin_johnsen: "Friedkin\u2013Johnsen",
    backfire_polarization: "Backfire",
    framing_shock: "Framing shock",
    bridge_tie_injection: "Bridge ties",
    hub_inoculation: "Hub inoculation",
    norm_broadcast: "Norm broadcast"
  };

  function methodLabel(id) {
    if (!id) return "\u2014";
    return METHOD_LABELS[id] || id;
  }

  function clearEl(el) {
    while (el && el.firstChild) {
      el.removeChild(el.firstChild);
    }
  }

  function mkEl(tag, cls, txt) {
    var el = document.createElement(tag);
    if (cls) el.className = cls;
    if (txt !== undefined && txt !== null) el.textContent = String(txt);
    return el;
  }

  function fmtNum(val, digits) {
    if (val === null || val === undefined || !Number.isFinite(Number(val))) {
      return "\u2014";
    }
    return Number(val).toFixed(digits === undefined ? 3 : digits);
  }

  function fmtSigned(val, digits) {
    if (val === null || val === undefined || !Number.isFinite(Number(val))) {
      return "\u2014";
    }
    var n = Number(val);
    var s = n.toFixed(digits === undefined ? 4 : digits);
    return n > 0 ? "+" + s : s;
  }

  function formatApiErrorDetail(detail, status) {
    if (typeof detail === "string" && detail.trim()) {
      return detail;
    }
    if (Array.isArray(detail) && detail.length) {
      return detail.map(function (entry) {
        if (typeof entry === "string") return entry;
        if (entry && typeof entry === "object") {
          var loc = Array.isArray(entry.loc) ? entry.loc.join(".") : "";
          var msg = entry.msg ? String(entry.msg) : JSON.stringify(entry);
          return loc ? (loc + ": " + msg) : msg;
        }
        return String(entry);
      }).join("; ");
    }
    if (detail && typeof detail === "object") {
      if (typeof detail.message === "string" && detail.message.trim()) {
        return detail.message;
      }
      try {
        return JSON.stringify(detail);
      } catch (_e) {
        return "Request failed (" + status + ")";
      }
    }
    return "Request failed (" + status + ")";
  }

  async function apiJson(url, opts) {
    var resp = await fetch(url, opts || {});
    var data = null;
    if (typeof resp.text === "function") {
      var rawText = await resp.text();
      if (rawText) {
        try {
          data = JSON.parse(rawText);
        } catch (_parseErr) {
          if (!resp.ok) {
            throw new Error(
              "Request failed (" + resp.status + "): " + rawText.slice(0, 160)
            );
          }
          throw new Error("Invalid JSON response (" + resp.status + ")");
        }
      }
    } else if (typeof resp.json === "function") {
      try {
        data = await resp.json();
      } catch (_jsonErr) {
        if (!resp.ok) {
          throw new Error("Request failed (" + resp.status + ")");
        }
        throw new Error("Invalid JSON response (" + resp.status + ")");
      }
    }
    if (!resp.ok) {
      var detail = data && typeof data === "object" ? data.detail : null;
      throw new Error(formatApiErrorDetail(detail, resp.status));
    }
    return data;
  }

  function switchTab(target) {
    var buttons = document.querySelectorAll(".tab-btn[data-tab]");
    buttons.forEach(function (b) {
      var active = b.getAttribute("data-tab") === target;
      b.classList.toggle("active", active);
      b.setAttribute("aria-selected", active ? "true" : "false");
    });
    document.querySelectorAll(".panel[data-panel]").forEach(function (p) {
      p.classList.toggle("active", p.getAttribute("data-panel") === target);
    });
  }

  function bindTabs() {
    var buttons = document.querySelectorAll(".tab-btn[data-tab]");
    buttons.forEach(function (btn) {
      btn.addEventListener("click", function () {
        switchTab(btn.getAttribute("data-tab"));
      });
    });
  }

  function renderKpiCards(host, pairs) {
    if (!host) return;
    clearEl(host);
    pairs.forEach(function (pair) {
      var card = mkEl("div", "kpi-card");
      card.appendChild(mkEl("div", "k-label", pair[0]));
      card.appendChild(mkEl("div", "k-val", pair[1]));
      host.appendChild(card);
    });
  }

  function updateTopbarActiveRun(run) {
    var activeEl = document.getElementById("active-run-label");
    var kappaEl = document.getElementById("topbar-kappa-label");
    var deltaEl = document.getElementById("topbar-delta-label");
    if (!run) {
      if (activeEl) activeEl.textContent = "none";
      if (kappaEl) kappaEl.textContent = "\u2014";
      if (deltaEl) deltaEl.textContent = "\u2014";
      return;
    }
    if (activeEl) activeEl.textContent = run.run_id;
    if (kappaEl) kappaEl.textContent = fmtNum(run.cohens_kappa, 3);
    if (deltaEl) deltaEl.textContent = fmtSigned(run.delta_polarization, 4);
  }

  function populateDatasetSelects(datasets) {
    var ids = [
      "run-dataset",
      "prev-dataset",
      "eval-dataset",
      "abl-dataset",
      "cmp-dataset"
    ];
    ids.forEach(function (selId) {
      var sel = document.getElementById(selId);
      if (!sel) return;
      var prev = sel.value;
      clearEl(sel);
      datasets.forEach(function (ds) {
        var opt = document.createElement("option");
        opt.value = ds.dataset_id;
        opt.textContent = ds.dataset_id + " (" + ds.document_count + " docs)";
        sel.appendChild(opt);
      });
      if (prev && Array.prototype.some.call(sel.options, function (o) { return o.value === prev; })) {
        sel.value = prev;
      }
    });
  }

  function populateRunSelects(runs) {
    var singleIds = ["network-run-select", "adj-run-select"];
    singleIds.forEach(function (selId) {
      var sel = document.getElementById(selId);
      if (!sel) return;
      clearEl(sel);
      if (!runs.length) {
        var emptyOpt = document.createElement("option");
        emptyOpt.value = "";
        emptyOpt.setAttribute("data-i18n", "opt_no_runs");
        emptyOpt.textContent =
          document.documentElement.getAttribute("lang") === "zh-CN"
            ? "\u6682\u65e0\u8fd0\u884c\u8bb0\u5f55"
            : "No runs recorded";
        sel.appendChild(emptyOpt);
        return;
      }
      runs.forEach(function (r) {
        var opt = document.createElement("option");
        opt.value = r.run_id;
        var suffix = r.parent_run_id ? " [child of " + r.parent_run_id + "]" : "";
        opt.textContent = r.run_id + " \u00b7 " + methodLabel(r.topology) + suffix;
        sel.appendChild(opt);
      });
      if (state.activeRunId) {
        sel.value = state.activeRunId;
      }
    });

    var cmpA = document.getElementById("cmp-run-a");
    var cmpB = document.getElementById("cmp-run-b");
    [cmpA, cmpB].forEach(function (sel, idx) {
      if (!sel) return;
      var prev = sel.value;
      clearEl(sel);
      if (!runs.length) {
        var emptyOpt = document.createElement("option");
        emptyOpt.value = "";
        emptyOpt.setAttribute("data-i18n", "opt_no_runs");
        emptyOpt.textContent =
          document.documentElement.getAttribute("lang") === "zh-CN"
            ? "\u6682\u65e0\u8fd0\u884c\u8bb0\u5f55"
            : "No runs recorded";
        sel.appendChild(emptyOpt);
        return;
      }
      runs.forEach(function (r) {
        var opt = document.createElement("option");
        opt.value = r.run_id;
        var suffix = r.parent_run_id ? " (child of " + r.parent_run_id + ")" : "";
        opt.textContent = r.run_id + " \u00b7 " + methodLabel(r.topology) + suffix;
        sel.appendChild(opt);
      });
      if (prev && Array.prototype.some.call(sel.options, function (o) { return o.value === prev; })) {
        sel.value = prev;
      } else if (runs.length > idx) {
        sel.value = runs[idx].run_id;
      }
    });
  }

  function renderDatasetPreview(ds) {
    var host = document.getElementById("dataset-preview-host");
    if (!host) return;
    clearEl(host);
    if (!ds) {
      host.className = "dataset-preview empty-state";
      host.textContent = "Select a dataset row to inspect its schema.";
      return;
    }
    host.className = "dataset-preview";
    host.appendChild(mkEl("div", "dataset-preview-title", ds.title || ds.dataset_id));
    host.appendChild(
      mkEl(
        "div",
        "dataset-preview-desc",
        (ds.description || "Empirical CSS corpus.") +
          " (" +
          ds.document_count +
          " documents, license: " +
          ds.license +
          (ds.has_gold_codes ? ", gold codes included" : "") +
          ")"
      )
    );

    if (ds.groups && ds.groups.length) {
      var grpRow = mkEl("div", "chip-row");
      grpRow.appendChild(mkEl("span", "chip chip-base", "Groups:"));
      ds.groups.forEach(function (g) {
        grpRow.appendChild(mkEl("span", "chip", g));
      });
      host.appendChild(grpRow);
    }

    if (ds.code_ids && ds.code_ids.length) {
      var codeRow = mkEl("div", "chip-row");
      codeRow.appendChild(mkEl("span", "chip chip-cf", "Codebook:"));
      ds.code_ids.forEach(function (c) {
        codeRow.appendChild(mkEl("span", "chip", c));
      });
      host.appendChild(codeRow);
    }

    var actions = mkEl("div", "actions-row section-gap");
    var useRunBtn = mkEl("button", "btn-sm btn-sm-accent", "Load in Runner");
    useRunBtn.type = "button";
    useRunBtn.addEventListener("click", function () {
      var sel = document.getElementById("run-dataset");
      if (sel) sel.value = ds.dataset_id;
      var st = document.getElementById("run-status");
      if (st) st.textContent = "Selected dataset " + ds.dataset_id + " for pipeline run.";
    });
    var usePrevBtn = mkEl("button", "btn-sm", "Open in Sandbox");
    usePrevBtn.type = "button";
    usePrevBtn.addEventListener("click", function () {
      var sel = document.getElementById("prev-dataset");
      if (sel) sel.value = ds.dataset_id;
      switchTab("observatory");
      runSandboxPreview();
    });
    actions.appendChild(useRunBtn);
    actions.appendChild(usePrevBtn);
    host.appendChild(actions);
  }

  function renderDatasetsTable(datasets) {
    var host = document.getElementById("datasets-table-host");
    if (!host) return;
    clearEl(host);
    if (!datasets.length) {
      host.className = "empty-state";
      host.textContent = "No built-in datasets available.";
      renderDatasetPreview(null);
      return;
    }
    host.className = "table-wrap";
    var tbl = mkEl("table", "data-table");
    var thead = mkEl("thead");
    var hr = mkEl("tr");
    ["Dataset ID", "Domain", "Docs", "License"].forEach(function (h) {
      hr.appendChild(mkEl("th", "", h));
    });
    thead.appendChild(hr);
    tbl.appendChild(thead);

    var tbody = mkEl("tbody");
    datasets.forEach(function (ds, idx) {
      var tr = mkEl("tr", "row-clickable" + (idx === 0 ? " row-selected" : ""));
      tr.appendChild(mkEl("td", "", ds.dataset_id));
      tr.appendChild(mkEl("td", "", ds.domain));
      tr.appendChild(mkEl("td", "", ds.document_count));
      tr.appendChild(mkEl("td", "", ds.license));
      tr.addEventListener("click", function () {
        tbody.querySelectorAll("tr").forEach(function (row) {
          row.classList.remove("row-selected");
        });
        tr.classList.add("row-selected");
        renderDatasetPreview(ds);
      });
      tbody.appendChild(tr);
    });
    tbl.appendChild(tbody);
    host.appendChild(tbl);
    renderDatasetPreview(datasets[0]);
  }

  function renderIrbFlagsCell(flags) {
    var td = mkEl("td", "mono-wrap");
    var f = flags || {};
    var painted = 0;
    function chip(label) {
      td.appendChild(mkEl("span", "flag-chip", label));
      painted += 1;
    }
    // Active-only chips: muted off-state chips read as if IRB/OCR ran.
    if (f.warn_names) {
      chip("WARN");
    }
    if (f.redact_names) {
      chip("REDACT");
    }
    if (Number(f.ocr_count) > 0) {
      chip("OCR " + f.ocr_count);
    }
    if (Number(f.name_hits) > 0) {
      chip("NAMES " + f.name_hits);
    }
    if (Number(f.quality_flagged) > 0) {
      chip("QUALITY " + f.quality_flagged);
    }
    if (!painted) {
      td.textContent = "\u2014";
    }
    return td;
  }

  function renderIrbPanel(run) {
    var host = document.getElementById("irb-panel-host");
    if (!host) return;
    clearEl(host);
    var warnings = run && run.irb_warnings;
    var flags = (run && run.irb_flags) || {};
    var quality = run && run.corpus_quality;
    var hasWarn = !!(warnings && Number(warnings.person_name_like) > 0);
    var hasQuality = !!(
      quality && Number(quality.document_count_flagged) > 0
    );
    var hasFlags =
      !!flags.warn_names ||
      !!flags.redact_names ||
      Number(flags.ocr_count) > 0 ||
      Number(flags.quality_flagged) > 0;
    if (!run || (!hasWarn && !hasFlags && !hasQuality)) {
      host.className = "irb-panel empty-state";
      host.textContent =
        "IRB name warnings appear here after a run with Warn names enabled.";
      return;
    }
    host.className = "irb-panel";
    host.appendChild(mkEl("div", "irb-panel-title", "IRB ingest summary"));
    var metaBits = [];
    if (flags.warn_names) metaBits.push("warn-names on");
    if (flags.redact_names) metaBits.push("redact-names on");
    if (Number(flags.ocr_count) > 0) {
      metaBits.push("OCR fallback: " + flags.ocr_count + " PDF(s)");
    }
    if (hasWarn) {
      metaBits.push(
        "person-name-like hits: " + warnings.person_name_like
      );
    }
    if (hasQuality) {
      metaBits.push(
        "quality-flagged docs: " + quality.document_count_flagged
      );
    }
    host.appendChild(
      mkEl("div", "irb-panel-meta", metaBits.join(" · ") || "No IRB flags")
    );

    if (hasQuality && quality.by_code) {
      var codeBits = Object.keys(quality.by_code)
        .slice(0, 8)
        .map(function (code) {
          return code + "=" + quality.by_code[code];
        });
      if (codeBits.length) {
        host.appendChild(
          mkEl(
            "div",
            "irb-panel-meta",
            "Quality signals: " + codeBits.join(", ")
          )
        );
      }
    }

    var hasByDoc =
      hasWarn && Array.isArray(warnings.by_doc) && warnings.by_doc.length;
    // Skip flat corpus samples when by_doc is present (expandable rows own them).
    if (
      hasWarn &&
      !hasByDoc &&
      Array.isArray(warnings.samples) &&
      warnings.samples.length
    ) {
      host.appendChild(mkEl("div", "irb-panel-meta", "Sample spans"));
      var ul = mkEl("ul", "irb-sample-list");
      warnings.samples.slice(0, 12).forEach(function (sample) {
        ul.appendChild(mkEl("li", "mono-wrap", sample));
      });
      host.appendChild(ul);
    }

    if (hasByDoc) {
      host.appendChild(mkEl("div", "irb-panel-meta", "By document"));
      var docHost = mkEl("div", "irb-doc-list");
      warnings.by_doc.slice(0, 8).forEach(function (entry) {
        var details = mkEl("details", "irb-doc-details");
        var summaryLabel =
          (entry.doc_id || "?") + ": " + (entry.count || 0) + " hit(s)";
        var summary = mkEl("summary", "irb-doc-summary mono-wrap", summaryLabel);
        details.appendChild(summary);
        var sampleUl = mkEl("ul", "irb-doc-samples irb-sample-list");
        var samples = Array.isArray(entry.samples) ? entry.samples : [];
        if (!samples.length) {
          sampleUl.appendChild(
            mkEl("li", "mono-wrap", "(no sample spans for this document)")
          );
        } else {
          samples.forEach(function (sample) {
            sampleUl.appendChild(mkEl("li", "mono-wrap", sample));
          });
        }
        details.appendChild(sampleUl);
        docHost.appendChild(details);
      });
      host.appendChild(docHost);
    }

    var actions = mkEl("div", "actions-row");
    if (flags.has_candidates || run.irb_name_candidates_path) {
      var a = mkEl("a", "btn-sm btn-sm-accent", "Download name candidates");
      a.href =
        "/api/runs/" +
        encodeURIComponent(run.run_id) +
        "/artifacts/irb_name_candidates";
      a.target = "_blank";
      a.rel = "noopener";
      actions.appendChild(a);
    }
    if (actions.childNodes.length) {
      host.appendChild(actions);
    }
  }

  function syncStudioLayout(runs) {
    var stack = document.getElementById("tab-studio");
    var setup = document.getElementById("studio-setup");
    if (!stack || !setup) return;
    var has = !!(runs && runs.length);
    var was = stack.classList.contains("studio-has-runs");
    stack.classList.toggle("studio-has-runs", has);
    if (!has) {
      setup.setAttribute("open", "");
      return;
    }
    if (!was) setup.removeAttribute("open");
  }

  function renderRunsTable(runs) {
    var countEl = document.getElementById("runs-count-label");
    if (countEl) countEl.textContent = String(runs.length);
    syncStudioLayout(runs);
    var host = document.getElementById("runs-table-host");
    if (!host) return;
    clearEl(host);
    if (!runs.length) {
      host.className = "empty-state";
      host.textContent = "No workflow runs recorded yet.";
      return;
    }
    host.className = "table-wrap";
    var tbl = mkEl("table", "data-table");
    var thead = mkEl("thead");
    var hr = mkEl("tr");
    [
      "Run ID & Lineage",
      "Goal",
      "Status",
      "Flags",
      "Topology",
      "Cohen's \u03ba",
      "\u0394Pol.",
      "Inspect & Export"
    ].forEach(function (h) {
      hr.appendChild(mkEl("th", "", h));
    });
    thead.appendChild(hr);
    tbl.appendChild(thead);

    var tbody = mkEl("tbody");
    runs.forEach(function (r) {
      var isSelected = r.run_id === state.activeRunId;
      var tr = mkEl("tr", isSelected ? "row-selected" : "");

      var idTd = mkEl("td", "");
      idTd.appendChild(mkEl("div", "mono-wrap", r.run_id));
      if (r.parent_run_id) {
        idTd.appendChild(mkEl("span", "lineage-badge", "Parent: " + r.parent_run_id));
      }
      tr.appendChild(idTd);

      tr.appendChild(mkEl("td", "mono-wrap", r.goal || "\u2014"));
      tr.appendChild(mkEl("td", "", r.status));
      tr.appendChild(renderIrbFlagsCell(r.irb_flags));
      tr.appendChild(mkEl("td", "", methodLabel(r.topology)));
      tr.appendChild(mkEl("td", "", fmtNum(r.cohens_kappa, 3)));
      tr.appendChild(mkEl("td", "", fmtSigned(r.delta_polarization, 4)));

      var actTd = mkEl("td", "actions-row");
      var inspBtn = mkEl("button", "btn-sm btn-sm-accent", "Inspect");
      inspBtn.type = "button";
      inspBtn.addEventListener("click", function () {
        selectRun(r.run_id).then(function () {
          switchTab("observatory");
        }).catch(function () {});
      });
      actTd.appendChild(inspBtn);

      var netBtn = mkEl("button", "btn-sm", "Network");
      netBtn.type = "button";
      netBtn.addEventListener("click", function () {
        selectRun(r.run_id).then(function () {
          switchTab("network");
        }).catch(function () {});
      });
      actTd.appendChild(netBtn);

      var adjBtn = mkEl("button", "btn-sm", "Adjudicate");
      adjBtn.type = "button";
      adjBtn.addEventListener("click", function () {
        selectRun(r.run_id).then(function () {
          switchTab("adjudication");
        }).catch(function () {});
      });
      actTd.appendChild(adjBtn);

      var exportMenu = mkEl("details", "export-menu");
      exportMenu.appendChild(
        mkEl("summary", "btn-sm export-menu-summary", "Export")
      );
      var exportList = mkEl("div", "export-menu-list");
      ["html", "json", "csv", "markdown"].forEach(function (fmt) {
        var a = mkEl("a", "export-menu-item", fmt.toUpperCase());
        a.href = "/api/runs/" + encodeURIComponent(r.run_id) + "/export/" + fmt;
        a.target = "_blank";
        a.rel = "noopener";
        exportList.appendChild(a);
      });
      exportMenu.appendChild(exportList);
      actTd.appendChild(exportMenu);
      tr.appendChild(actTd);
      tbody.appendChild(tr);
    });
    tbl.appendChild(tbody);
    host.appendChild(tbl);
  }

  /* ------------------------------------------------------------------
   * View 2: Twin-World Observatory & Live Counterfactual Sandbox
   * ------------------------------------------------------------------ */

  function renderDeliberationCards(sim, tick) {
    var host = document.getElementById("deliberation-host");
    if (!host) return;
    clearEl(host);
    var delib = sim && sim.deliberation;
    var turns = delib && Array.isArray(delib.turns) ? delib.turns : [];
    if (!turns.length) {
      host.className = "empty-state";
      host.textContent = "No deliberation turns recorded for this simulation.";
      return;
    }

    var availableTicks = [];
    turns.forEach(function (t) {
      if (availableTicks.indexOf(t.tick) === -1) availableTicks.push(t.tick);
    });
    availableTicks.sort(function (a, b) { return a - b; });
    var nearest = availableTicks[0];
    var bestDist = Math.abs(nearest - tick);
    availableTicks.forEach(function (candidate) {
      var d = Math.abs(candidate - tick);
      if (d < bestDist) {
        bestDist = d;
        nearest = candidate;
      }
    });

    var baseTurns = turns.filter(function (t) {
      return t.tick === nearest && t.world === "baseline";
    });
    var cfTurns = turns.filter(function (t) {
      return t.tick === nearest && t.world === "counterfactual";
    });

    host.className = "";
    host.appendChild(
      mkEl(
        "div",
        "status-line",
        "Showing deliberation snapshot at tick " + nearest + " (active cursor: tick " + tick + ")"
      )
    );

    var grid = mkEl("div", "delib-grid section-gap");

    function buildCol(title, cls, items) {
      var col = mkEl("div", "");
      col.appendChild(mkEl("div", "delib-col-title " + cls, title));
      if (!items.length) {
        col.appendChild(mkEl("div", "empty-state", "No turns at this tick."));
        return col;
      }
      items.slice(0, 4).forEach(function (item) {
        var card = mkEl("div", "delib-card " + cls);
        var meta = mkEl("div", "delib-meta");
        meta.appendChild(mkEl("span", "", item.persona_label || item.agent_id));
        meta.appendChild(
          mkEl(
            "span",
            "",
            "op " + fmtSigned(item.opinion, 2) + " \u00b7 " + (item.primary_frame || "neutral")
          )
        );
        card.appendChild(meta);
        card.appendChild(mkEl("div", "delib-utterance", item.utterance || ""));
        if (item.anchored_quote) {
          card.appendChild(mkEl("div", "delib-quote", "\u201c" + item.anchored_quote + "\u201d"));
        }
        col.appendChild(card);
      });
      return col;
    }

    grid.appendChild(buildCol("Baseline World", "is-base", baseTurns));
    grid.appendChild(buildCol("Counterfactual World", "is-cf", cfTurns));
    host.appendChild(grid);
  }

  function renderFrameSalience(sim) {
    var host = document.getElementById("salience-host");
    if (!host) return;
    clearEl(host);
    var delib = sim && sim.deliberation;
    var deltas = delib && delib.delta_frame_salience ? delib.delta_frame_salience : null;
    if (!deltas || !Object.keys(deltas).length) {
      host.className = "empty-state";
      host.textContent = "No frame salience shifts recorded for this simulation.";
      return;
    }

    host.className = "salience-list";
    var keys = Object.keys(deltas).sort(function (a, b) {
      return Math.abs(deltas[b]) - Math.abs(deltas[a]);
    });
    var maxAbs = 1;
    keys.forEach(function (k) {
      maxAbs = Math.max(maxAbs, Math.abs(Number(deltas[k]) || 0));
    });

    keys.forEach(function (codeId) {
      var val = Number(deltas[codeId]) || 0;
      var row = mkEl("div", "salience-row");
      row.appendChild(mkEl("span", "salience-label", codeId));
      var track = mkEl("div", "salience-track");
      var fill = mkEl("div", "salience-fill " + (val >= 0 ? "is-pos" : "is-neg"));
      var pct = Math.min(100, Math.max(4, Math.round((Math.abs(val) / maxAbs) * 100)));
      fill.style.width = pct + "%";
      track.appendChild(fill);
      row.appendChild(track);
      row.appendChild(mkEl("span", "salience-val", (val > 0 ? "+" : "") + val));
      host.appendChild(row);
    });
  }

  function renderSimulationView(sim, sourceLabel) {
    state.lastSim = sim;
    var base = (sim && sim.baseline_trajectory) || [];
    var cf = (sim && sim.counterfactual_trajectory) || [];
    var lastBase = base.length ? base[base.length - 1] : null;
    var lastCf = cf.length ? cf[cf.length - 1] : null;
    var lastTick = lastBase ? lastBase.tick : 0;
    state.activeTick = lastTick;

    var peakDiv = 0;
    var len = Math.min(base.length, cf.length);
    for (var i = 0; i < len; i++) {
      var diff = Math.abs((cf[i].polarization_index || 0) - (base[i].polarization_index || 0));
      if (diff > peakDiv) peakDiv = diff;
    }

    var clusters = lastCf && lastCf.consensus_clusters !== undefined
      ? String(lastCf.consensus_clusters)
      : "\u2014";

    renderKpiCards(document.getElementById("preview-kpis"), [
      ["Dynamics", methodLabel(sim.dynamics_model)],
      ["Strategy", methodLabel(sim.intervention && sim.intervention.strategy)],
      ["\u0394Polarization", fmtSigned(sim.delta_polarization, 4)],
      ["\u0394Mean Opinion", fmtSigned(sim.delta_mean_opinion, 4)],
      ["Peak Divergence", fmtNum(peakDiv, 4)],
      ["CF Clusters", clusters],
      ["Agents", sim.agent_count !== undefined ? String(sim.agent_count) : "\u2014"]
    ]);

    var chartHost = document.getElementById("preview-chart");
    if (chartHost && window.AgoraCharts && window.AgoraCharts.renderTrajectoryChart) {
      state.trajHandle = window.AgoraCharts.renderTrajectoryChart(chartHost, sim, {
        svgId: "workbench-traj-svg",
        activeTick: lastTick,
        showControls: true,
        showExport: true,
        onTickChange: function (t) {
          state.activeTick = t;
          renderDeliberationCards(sim, t);
        }
      });
    }

    renderDeliberationCards(sim, lastTick);
    renderFrameSalience(sim);

    var st = document.getElementById("preview-status");
    if (st) {
      st.textContent = (sourceLabel ? sourceLabel + " \u2014 " : "") + (sim.summary || "Trajectory ready.");
    }
  }

  async function runSandboxPreview() {
    var dsEl = document.getElementById("prev-dataset");
    if (!dsEl || !dsEl.value) return;
    var st = document.getElementById("preview-status");
    if (st) st.textContent = "Simulating twin worlds...";
    try {
      var ticksVal = parseIntOr("prev-ticks", 15);
      var shockVal = parseIntOr("prev-shock-tick", 5);
      if (shockVal < 1) shockVal = 1;
      if (shockVal > ticksVal) shockVal = Math.max(1, Math.floor(ticksVal / 2));
      var payload = {
        dataset_id: dsEl.value,
        topology: document.getElementById("prev-topology").value,
        dynamics_model: document.getElementById("prev-dynamics").value,
        intervention_strategy: document.getElementById("prev-intervention").value,
        ticks: ticksVal,
        shock_tick: shockVal,
        duration_ticks: Math.max(1, parseIntOr("prev-duration", 2)),
        rewire_bridges: Math.max(0, parseIntOr("prev-bridges", 3)),
        seed: parseIntOr("prev-seed", 42),
        offline: true
      };
      var sim = await apiJson("/api/simulate/preview", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      renderSimulationView(sim, "Live Sandbox");
    } catch (err) {
      if (st) st.textContent = "Error: " + err.message;
    }
  }

  function scheduleSandboxPreview() {
    var toggle = document.getElementById("sandbox-live-toggle");
    if (toggle && !toggle.checked) return;
    if (state.sandboxTimer) {
      window.clearTimeout(state.sandboxTimer);
    }
    state.sandboxTimer = window.setTimeout(function () {
      state.sandboxTimer = null;
      runSandboxPreview().catch(function () {});
    }, 240);
  }

  /* ------------------------------------------------------------------
   * View 3: Discourse Network & Grounded Agent Inspector
   * ------------------------------------------------------------------ */

  function findAgentForNode(run, node) {
    if (!run || !Array.isArray(run.agents) || !node) return null;
    var nid = String(node.node_id || "");
    var rawDoc = nid.indexOf("actor:") === 0 ? nid.slice(6) : String(node.label || "");
    for (var i = 0; i < run.agents.length; i++) {
      var ag = run.agents[i];
      if (ag.source_doc_id === rawDoc || ag.agent_id === rawDoc || ag.persona_label === node.label) {
        return ag;
      }
    }
    return null;
  }

  function renderNodeInspector(node) {
    var host = document.getElementById("agent-inspector");
    var run = state.activeRun;
    if (!host) return;
    clearEl(host);
    if (!node || !run) {
      host.appendChild(
        mkEl(
          "div",
          "empty-state",
          "Click any Actor or Frame node to inspect grounded parameters and verbatim quotes."
        )
      );
      return;
    }

    var head = mkEl("div", "inspector-head");
    head.appendChild(mkEl("div", "inspector-title", node.label || node.node_id));
    head.appendChild(
      mkEl(
        "span",
        "chip " + (node.node_type === "actor" ? "chip-base" : "chip-cf"),
        node.node_type || "node"
      )
    );
    host.appendChild(head);

    var edges = (run.graph && Array.isArray(run.graph.edges) ? run.graph.edges : []).filter(
      function (e) {
        return e.source === node.node_id || e.target === node.node_id;
      }
    );

    var agent = node.node_type === "actor" ? findAgentForNode(run, node) : null;
    var metrics = mkEl("div", "inspector-metrics");
    var metricPairs = [
      ["Mean Stance", fmtSigned(node.mean_stance, 3)],
      ["Degree Centrality", fmtNum(node.degree_centrality, 3)],
      ["Incident Edges", String(edges.length)],
      ["Node Weight", fmtNum(node.weight, 2)]
    ];
    if (agent) {
      metricPairs = [
        ["Initial Opinion", fmtSigned(agent.initial_opinion, 3)],
        ["Bounded Conf.", fmtNum(agent.bounded_confidence, 3)],
        ["Conviction", fmtNum(agent.conviction, 3)],
        ["Connections", String(edges.length)]
      ];
    }
    metricPairs.forEach(function (pair) {
      var box = mkEl("div", "inspector-metric");
      box.appendChild(mkEl("div", "m-lbl", pair[0]));
      box.appendChild(mkEl("div", "m-val", pair[1]));
      metrics.appendChild(box);
    });
    host.appendChild(metrics);

    if (agent) {
      host.appendChild(
        mkEl(
          "div",
          "status-line",
          "Persona: " + agent.persona_label + " (doc: " + agent.source_doc_id + ")"
        )
      );
      if (agent.primary_frames && agent.primary_frames.length) {
        var fRow = mkEl("div", "chip-row");
        agent.primary_frames.forEach(function (f) {
          fRow.appendChild(mkEl("span", "chip chip-cf", f));
        });
        host.appendChild(fRow);
      }
    }

    if (edges.length) {
      var connRow = mkEl("div", "chip-row section-gap");
      edges.slice(0, 8).forEach(function (e) {
        var other = e.source === node.node_id ? e.target : e.source;
        connRow.appendChild(mkEl("span", "chip", other + " (" + e.edge_type + ")"));
      });
      host.appendChild(connRow);
    }

    var quotes = [];
    if (agent && Array.isArray(agent.empirical_quotes)) {
      agent.empirical_quotes.forEach(function (q) {
        if (q && quotes.indexOf(q) === -1) quotes.push(q);
      });
    }
    var annotations = Array.isArray(run.annotations) ? run.annotations : [];
    var nid = String(node.node_id || "");
    var rawKey = nid.indexOf(":") !== -1 ? nid.slice(nid.indexOf(":") + 1) : nid;
    annotations.forEach(function (ann) {
      if (
        (node.node_type === "actor" && ann.doc_id === rawKey) ||
        (node.node_type === "frame" && ann.code_id === rawKey)
      ) {
        if (ann.quote && quotes.indexOf(ann.quote) === -1) {
          quotes.push(ann.quote);
        }
      }
    });

    host.appendChild(mkEl("div", "status-line section-gap", "Quotes"));
    if (!quotes.length) {
      host.appendChild(mkEl("div", "empty-state", "No verbatim quotes linked to this node."));
    } else {
      var qList = mkEl("div", "quote-list");
      quotes.slice(0, 6).forEach(function (q) {
        qList.appendChild(mkEl("div", "quote-card", "\u201c" + q + "\u201d"));
      });
      host.appendChild(qList);
    }

    var rosterCards = document.querySelectorAll("#agent-cards-host .agent-card");
    rosterCards.forEach(function (card) {
      var match = agent && card.getAttribute("data-agent-id") === agent.agent_id;
      card.classList.toggle("active", Boolean(match));
    });
  }

  function renderNetworkView(run) {
    var st = document.getElementById("network-status");
    var chartHost = document.getElementById("network-chart");
    var rosterHost = document.getElementById("agent-cards-host");
    var inspHost = document.getElementById("agent-inspector");

    if (!run || !run.graph || !(run.graph.nodes || []).length) {
      if (st) st.textContent = "No discourse graph available for the selected run.";
      if (chartHost) {
        clearEl(chartHost);
        chartHost.appendChild(
          mkEl("div", "empty-state", "Execute or inspect a run to render its discourse network.")
        );
      }
      if (rosterHost) {
        clearEl(rosterHost);
        rosterHost.className = "agent-roster empty-state";
        rosterHost.textContent = "No grounded agents loaded.";
      }
      if (inspHost) {
        clearEl(inspHost);
        inspHost.appendChild(
          mkEl("div", "empty-state", "Select a run with a discourse graph to inspect agents.")
        );
      }
      state.netHandle = null;
      return;
    }

    var nodes = run.graph.nodes || [];
    var edges = run.graph.edges || [];
    if (st) {
      st.textContent =
        "Run " +
        run.run_id +
        " \u2014 " +
        nodes.length +
        " nodes, " +
        edges.length +
        " edges, " +
        (run.agents || []).length +
        " grounded agents.";
    }

    if (chartHost && window.AgoraCharts && window.AgoraCharts.renderDiscourseNetwork) {
      state.netHandle = window.AgoraCharts.renderDiscourseNetwork(chartHost, run.graph, {
        svgId: "workbench-network-svg",
        showControls: true,
        onNodeSelect: function (node) {
          renderNodeInspector(node);
        }
      });
    }

    var firstActor = nodes.find(function (n) { return n.node_type === "actor"; }) || nodes[0];
    renderNodeInspector(firstActor);

    if (rosterHost) {
      clearEl(rosterHost);
      var agents = Array.isArray(run.agents) ? run.agents : [];
      if (!agents.length) {
        rosterHost.className = "agent-roster empty-state";
        rosterHost.textContent = "No grounded agent profiles persisted for this run.";
        return;
      }
      rosterHost.className = "agent-roster";
      agents.forEach(function (ag) {
        var card = mkEl("div", "agent-card");
        card.setAttribute("data-agent-id", ag.agent_id);
        card.setAttribute("tabindex", "0");
        card.setAttribute("role", "button");
        card.appendChild(mkEl("div", "agent-card-name", ag.persona_label || ag.agent_id));
        card.appendChild(
          mkEl(
            "div",
            "agent-card-meta",
            "op " +
              fmtSigned(ag.initial_opinion, 2) +
              " \u00b7 bc " +
              fmtNum(ag.bounded_confidence, 2) +
              " \u00b7 conv " +
              fmtNum(ag.conviction, 2)
          )
        );
        var selectThisAgent = function () {
          var actorNodeId = "actor:" + ag.source_doc_id;
          var matchedNode = nodes.find(function (n) {
            return n.node_id === actorNodeId || n.label === ag.source_doc_id;
          });
          if (state.netHandle && matchedNode) {
            state.netHandle.setSelectedNode(matchedNode.node_id);
          }
          renderNodeInspector(
            matchedNode || {
              node_id: actorNodeId,
              node_type: "actor",
              label: ag.persona_label || ag.source_doc_id,
              mean_stance: ag.initial_opinion,
              degree_centrality: 0,
              weight: 1
            }
          );
        };
        card.addEventListener("click", selectThisAgent);
        card.addEventListener("keydown", function (ev) {
          if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            selectThisAgent();
          }
        });
        rosterHost.appendChild(card);
      });
    }
  }

  /* ------------------------------------------------------------------
   * View 4: Interactive IRR Adjudication Queue & Immutable Re-Sim
   * ------------------------------------------------------------------ */

  function appendHighlightedContext(container, fullText, annA, annB) {
    clearEl(container);
    var text = String(fullText || "");
    if (!text) {
      container.textContent = "(Corpus document text unavailable.)";
      return;
    }

    var primary = annA || annB;
    var start = -1;
    var end = -1;
    if (
      primary &&
      typeof primary.start_char === "number" &&
      typeof primary.end_char === "number" &&
      primary.start_char >= 0 &&
      primary.end_char > primary.start_char &&
      primary.end_char <= text.length
    ) {
      start = primary.start_char;
      end = primary.end_char;
    } else if (primary && primary.quote) {
      var idx = text.indexOf(primary.quote);
      if (idx !== -1) {
        start = idx;
        end = idx + primary.quote.length;
      }
    }

    if (start === -1 || end <= start) {
      container.appendChild(document.createTextNode(text));
      return;
    }

    var before = text.slice(0, start);
    var match = text.slice(start, end);
    var after = text.slice(end);
    if (before) container.appendChild(document.createTextNode(before));
    container.appendChild(mkEl("mark", "adj-mark", match));
    if (after) container.appendChild(document.createTextNode(after));
  }

  function buildAdjudicationItems(run) {
    var annotations = Array.isArray(run && run.annotations) ? run.annotations : [];
    var corpusMap = Object.create(null);
    (Array.isArray(run && run.corpus) ? run.corpus : []).forEach(function (doc) {
      corpusMap[doc.doc_id] = doc;
    });
    var needSet = Object.create(null);
    var irrNeeded = (run && run.irr && Array.isArray(run.irr.adjudication_needed))
      ? run.irr.adjudication_needed
      : [];
    irrNeeded.forEach(function (entry) {
      if (entry !== null && entry !== undefined) {
        needSet[String(entry)] = true;
      }
    });

    var groups = Object.create(null);
    annotations.forEach(function (ann) {
      var key = ann.doc_id + "::" + ann.code_id;
      if (!groups[key]) {
        groups[key] = {
          key: key,
          doc_id: ann.doc_id,
          code_id: ann.code_id,
          coder_a: null,
          coder_b: null,
          doc: corpusMap[ann.doc_id] || null
        };
      }
      if (ann.coder_id === "coder_a") {
        groups[key].coder_a = ann;
      } else if (ann.coder_id === "coder_b") {
        groups[key].coder_b = ann;
      } else if (!groups[key].coder_a) {
        groups[key].coder_a = ann;
      } else {
        groups[key].coder_b = ann;
      }
    });

    var items = Object.keys(groups).map(function (k) {
      var item = groups[k];
      var onlyOne = Boolean(item.coder_a) !== Boolean(item.coder_b);
      var stanceGap = item.coder_a && item.coder_b
        ? Math.abs((Number(item.coder_a.stance) || 0) - (Number(item.coder_b.stance) || 0))
        : 1.0;
      var pairKey = item.doc_id + ":" + item.code_id;
      item.isDisagreement = (
        onlyOne ||
        stanceGap >= 0.25 ||
        Boolean(needSet[pairKey] || needSet[item.code_id])
      );
      item.stanceGap = stanceGap;
      return item;
    });

    items.sort(function (a, b) {
      if (a.isDisagreement !== b.isDisagreement) {
        return a.isDisagreement ? -1 : 1;
      }
      if (a.doc_id !== b.doc_id) return a.doc_id < b.doc_id ? -1 : 1;
      return a.code_id < b.code_id ? -1 : 1;
    });
    return items;
  }

  function renderAdjudicationView(run, persistedList) {
    var queueHost = document.getElementById("adj-queue-host");
    var kpiHost = document.getElementById("adj-kpis");
    var lineageEl = document.getElementById("adj-lineage-info");
    var st = document.getElementById("adj-status");

    state.adjDrafts = {};
    if (lineageEl) clearEl(lineageEl);

    if (!run) {
      if (kpiHost) clearEl(kpiHost);
      if (queueHost) {
        clearEl(queueHost);
        queueHost.appendChild(
          mkEl("div", "empty-state", "No active run selected. Execute or inspect a run from Studio.")
        );
      }
      if (st) st.textContent = "Select a run to review Coder A vs. Coder B annotations.";
      return;
    }

    if (lineageEl && run.parent_run_id) {
      lineageEl.appendChild(mkEl("span", "lineage-badge", "Child of " + run.parent_run_id));
    }

    var savedMap = {};
    var savedItems = Array.isArray(persistedList)
      ? persistedList
      : Array.isArray(run.adjudications)
        ? run.adjudications
        : [];
    savedItems.forEach(function (a) {
      var key = a.doc_id + "::" + a.code_id;
      savedMap[key] = a;
      state.adjDrafts[key] = {
        doc_id: a.doc_id,
        code_id: a.code_id,
        decision: a.decision,
        resolved_stance: a.resolved_stance !== undefined ? a.resolved_stance : null,
        note: a.note || ""
      };
    });

    var items = buildAdjudicationItems(run);
    var disagreementCount = items.filter(function (it) { return it.isDisagreement; }).length;
    var irr = run.irr || {};

    renderKpiCards(kpiHost, [
      ["Cohen's \u03ba", fmtNum(irr.cohens_kappa !== undefined ? irr.cohens_kappa : run.cohens_kappa, 3)],
      ["% Agreement", irr.percent_agreement !== undefined ? (irr.percent_agreement * 100).toFixed(1) + "%" : "\u2014"],
      ["Review Items", String(items.length)],
      ["Flagged Disagreements", String(disagreementCount)],
      ["Adjudications Saved", String(savedItems.length)]
    ]);

    if (!queueHost) return;
    clearEl(queueHost);
    if (!items.length) {
      queueHost.appendChild(
        mkEl("div", "empty-state", "No dual-coder annotations found on disk for run " + run.run_id + ".")
      );
      if (st) st.textContent = "Run " + run.run_id + " has no annotation items to adjudicate.";
      return;
    }

    if (st) {
      st.textContent =
        "Loaded " +
        items.length +
        " coded spans (" +
        disagreementCount +
        " flagged, " +
        savedItems.length +
        " persisted) for run " +
        run.run_id +
        ".";
    }

    items.forEach(function (item) {
      var saved = savedMap[item.key] || null;
      var card = mkEl(
        "article",
        "adj-card " + (saved ? "is-adjudicated" : item.isDisagreement ? "is-disagreement" : "")
      );
      card.setAttribute("data-adj-key", item.key);

      var head = mkEl("div", "adj-card-head");
      head.appendChild(mkEl("div", "adj-card-title", item.doc_id + " \u00b7 " + item.code_id));
      var badges = mkEl("div", "actions-row");
      badges.appendChild(
        mkEl(
          "span",
          "chip " + (item.isDisagreement ? "chip-base" : "chip-pos"),
          item.isDisagreement ? "Disagreement / Review" : "Coder Agreement"
        )
      );
      var statusChip = mkEl(
        "span",
        "chip " + (saved ? "chip-pos" : ""),
        saved ? "Saved: " + saved.decision : "Pending"
      );
      badges.appendChild(statusChip);
      head.appendChild(badges);
      card.appendChild(head);

      var ctxEl = mkEl("div", "adj-context");
      appendHighlightedContext(
        ctxEl,
        item.doc ? item.doc.sanitized_text : (item.coder_a || item.coder_b || {}).quote,
        item.coder_a,
        item.coder_b
      );
      card.appendChild(ctxEl);

      var codersGrid = mkEl("div", "adj-coders");
      [
        { label: "Coder A", ann: item.coder_a },
        { label: "Coder B", ann: item.coder_b }
      ].forEach(function (pair) {
        var box = mkEl("div", "coder-box");
        box.appendChild(mkEl("div", "coder-box-title", pair.label));
        if (!pair.ann) {
          box.appendChild(mkEl("div", "status-line", "Not coded by " + pair.label + "."));
        } else {
          box.appendChild(
            mkEl(
              "div",
              "mono-wrap",
              "Stance: " +
                fmtSigned(pair.ann.stance, 2) +
                " \u00b7 Conf: " +
                fmtNum(pair.ann.confidence, 2)
            )
          );
          box.appendChild(mkEl("div", "delib-quote", "\u201c" + (pair.ann.quote || "") + "\u201d"));
          if (pair.ann.rationale) {
            box.appendChild(mkEl("div", "status-line", pair.ann.rationale));
          }
        }
        codersGrid.appendChild(box);
      });
      card.appendChild(codersGrid);

      var decRow = mkEl("div", "adj-decisions");
      var stanceInput = document.createElement("input");
      stanceInput.type = "number";
      stanceInput.min = "-1";
      stanceInput.max = "1";
      stanceInput.step = "0.05";
      stanceInput.placeholder = "e.g. -0.35";
      if (saved && saved.resolved_stance !== null && saved.resolved_stance !== undefined) {
        stanceInput.value = String(saved.resolved_stance);
      }

      var noteInput = document.createElement("input");
      noteInput.type = "text";
      noteInput.placeholder = "Adjudicator rationale note (optional)";
      if (saved && saved.note) {
        noteInput.value = saved.note;
      }

      function ensureDraft(decisionVal) {
        if (!state.adjDrafts[item.key]) {
          state.adjDrafts[item.key] = {
            doc_id: item.doc_id,
            code_id: item.code_id,
            decision: decisionVal || "accept_coder_a",
            resolved_stance: null,
            note: noteInput.value || ""
          };
        }
        if (decisionVal) {
          state.adjDrafts[item.key].decision = decisionVal;
        }
        var rawStance = stanceInput.value.trim();
        if (rawStance !== "" && Number.isFinite(Number(rawStance))) {
          state.adjDrafts[item.key].resolved_stance = Math.max(-1, Math.min(1, Number(rawStance)));
        } else {
          state.adjDrafts[item.key].resolved_stance = null;
        }
        state.adjDrafts[item.key].note = noteInput.value || "";
      }

      DECISION_OPTIONS.forEach(function (opt) {
        var btn = mkEl("button", "dec-btn", opt.label);
        btn.type = "button";
        btn.setAttribute("data-decision", opt.id);
        if (saved && saved.decision === opt.id) {
          btn.classList.add(opt.cls);
        }
        btn.addEventListener("click", function () {
          decRow.querySelectorAll(".dec-btn").forEach(function (b) {
            b.classList.remove("active-accept", "active-reject", "active-pending");
          });
          btn.classList.add(opt.cls);
          ensureDraft(opt.id);
          statusChip.textContent = "Draft: " + opt.id;
          statusChip.className = "chip chip-cf";
          card.classList.add("is-adjudicated");
        });
        decRow.appendChild(btn);
      });
      card.appendChild(decRow);

      stanceInput.addEventListener("change", function () {
        if (state.adjDrafts[item.key]) {
          ensureDraft(state.adjDrafts[item.key].decision);
        }
      });
      noteInput.addEventListener("input", function () {
        if (state.adjDrafts[item.key]) {
          ensureDraft(state.adjDrafts[item.key].decision);
        }
      });

      var inputsGrid = mkEl("div", "adj-inputs");
      var stanceField = mkEl("label", "field", "Resolved Stance (-1..1)");
      stanceField.appendChild(stanceInput);
      var noteField = mkEl("label", "field", "Researcher Note");
      noteField.appendChild(noteInput);
      inputsGrid.appendChild(stanceField);
      inputsGrid.appendChild(noteField);
      card.appendChild(inputsGrid);

      queueHost.appendChild(card);
    });
  }

  function updateOcrBadge(source) {
    var badge = document.getElementById("ocr-badge");
    if (!badge) return;
    var count = 0;
    if (source && source.ocr_fallback) {
      count = Number(source.ocr_fallback.document_count) || 0;
    } else if (source && Array.isArray(source.corpus)) {
      count = source.corpus.filter(function (rec) {
        return rec && rec.extract_method === "pdf_ocr";
      }).length;
    }
    if (count > 0) {
      badge.hidden = false;
      badge.textContent = "OCR FALLBACK (" + count + ")";
      badge.title =
        count +
        " PDF(s) used Indra OCR because the embedded text layer was empty or near-empty";
    } else {
      badge.hidden = true;
      badge.textContent = "OCR FALLBACK";
    }
  }

  async function selectRun(runId) {
    if (!runId) return null;
    var run = await apiJson("/api/runs/" + encodeURIComponent(runId));
    var adjResp = await apiJson("/api/runs/" + encodeURIComponent(runId) + "/adjudications");
    state.activeRunId = run.run_id;
    state.activeRun = run;

    updateTopbarActiveRun(run);
    updateOcrBadge(run);
    renderIrbPanel(run);
    populateRunSelects(state.runs);
    renderRunsTable(state.runs);

    if (run.simulation) {
      renderSimulationView(run.simulation, "Run " + run.run_id);
    }
    renderNetworkView(run);
    renderAdjudicationView(run, adjResp.adjudications || []);
    return run;
  }

  async function refreshRunsOnly() {
    var runs = await apiJson("/api/runs");
    state.runs = runs;
    renderRunsTable(runs);
    populateRunSelects(runs);
    return runs;
  }

  async function refreshAll() {
    var health = await apiJson("/api/health");
    var verEl = document.getElementById("version-badge");
    if (verEl) verEl.textContent = "v" + health.version;
    var wsEl = document.getElementById("workspace-label");
    if (wsEl) wsEl.textContent = health.workspace;
    var keyEl = document.getElementById("llm-key-label");
    if (keyEl) keyEl.textContent = health.has_llm_key ? "configured" : "offline";

    var datasets = await apiJson("/api/datasets");
    state.datasets = datasets;
    populateDatasetSelects(datasets);
    renderDatasetsTable(datasets);

    var runs = await refreshRunsOnly();
    if (runs.length) {
      var targetId = state.activeRunId;
      var stillExists = runs.some(function (r) { return r.run_id === targetId; });
      if (!stillExists) {
        targetId = runs[0].run_id;
      }
      await selectRun(targetId);
    } else {
      state.activeRunId = null;
      state.activeRun = null;
      updateTopbarActiveRun(null);
      updateOcrBadge(null);
      renderIrbPanel(null);
      renderNetworkView(null);
      renderAdjudicationView(null, []);
    }
  }

  function parseIntOr(elId, fallback) {
    var el = document.getElementById(elId);
    if (!el) return fallback;
    var raw = el.value.trim();
    if (raw === "") {
      return fallback;
    }
    var num = Number(raw);
    return Number.isFinite(num) ? Math.trunc(num) : fallback;
  }

  function bindActions() {
    var refreshBtn = document.getElementById("refresh-all-btn");
    if (refreshBtn) {
      refreshBtn.addEventListener("click", function () {
        refreshAll().catch(function () {});
      });
    }

    var launchBtn = document.getElementById("launch-run-btn");
    if (launchBtn) {
      launchBtn.addEventListener("click", async function () {
        var st = document.getElementById("run-status");
        var label = launchBtn.textContent;
        launchBtn.disabled = true;
        launchBtn.setAttribute("aria-busy", "true");
        launchBtn.textContent = "Running pipeline...";
        if (st) st.textContent = "Running verified 5-stage pipeline...";
        try {
          var goalEl = document.getElementById("run-goal");
          var warnNamesEl = document.getElementById("run-warn-names");
          var warnNamesOn = !!(warnNamesEl && warnNamesEl.checked);
          var redactNamesEl = document.getElementById("run-redact-names");
          var redactNamesOn = !!(redactNamesEl && redactNamesEl.checked);
          var payload = {
            goal: (goalEl && goalEl.value.trim()) || "Workbench pipeline study",
            dataset_id: document.getElementById("run-dataset").value,
            topology: document.getElementById("run-topology").value,
            dynamics_model: document.getElementById("run-dynamics").value,
            intervention_strategy: document.getElementById("run-intervention").value,
            ticks: parseIntOr("run-ticks", 12),
            seed: parseIntOr("run-seed", 42),
            offline: true,
            warn_names: warnNamesOn,
            redact_names: redactNamesOn
          };
          var res = await apiJson("/api/runs", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
          });
          if (st) {
            st.textContent = "Completed run " + res.run_id;
            if (warnNamesOn) {
              st.textContent +=
                " (IRB name warnings enabled; sample spans are in the ingest step summary / CLI).";
            }
            if (redactNamesOn) {
              st.textContent +=
                " (Name redaction enabled; spans replaced with [REDACTED_NAME].)";
            }
            var ocrCount =
              res.ocr_fallback && Number(res.ocr_fallback.document_count);
            if (ocrCount > 0) {
              st.textContent +=
                " (OCR fallback on " + ocrCount + " PDF(s); see topbar badge).";
            }
          }
          updateOcrBadge(res);
          renderIrbPanel(res);
          await refreshRunsOnly();
          await selectRun(res.run_id);
        } catch (err) {
          if (st) st.textContent = "Error: " + err.message;
        } finally {
          launchBtn.disabled = false;
          launchBtn.removeAttribute("aria-busy");
          launchBtn.textContent = label;
        }
      });
    }

    var prevBtn = document.getElementById("run-preview-btn");
    if (prevBtn) {
      prevBtn.addEventListener("click", function () {
        runSandboxPreview().catch(function () {});
      });
    }

    document.querySelectorAll(".sandbox-ctrl").forEach(function (ctrl) {
      ctrl.addEventListener("change", scheduleSandboxPreview);
    });

    var exportTrajBtn = document.getElementById("export-traj-svg-btn");
    if (exportTrajBtn) {
      exportTrajBtn.addEventListener("click", function () {
        if (state.trajHandle && state.trajHandle.getSvg && window.AgoraCharts) {
          var svg = state.trajHandle.getSvg();
          if (svg) window.AgoraCharts.exportSvgElement(svg, "agoraiq_trajectory.svg");
        }
      });
    }

    var netRunSel = document.getElementById("network-run-select");
    if (netRunSel) {
      netRunSel.addEventListener("change", function () {
        if (netRunSel.value) selectRun(netRunSel.value).catch(function () {});
      });
    }

    var exportNetBtn = document.getElementById("export-network-svg-btn");
    if (exportNetBtn) {
      exportNetBtn.addEventListener("click", function () {
        if (state.netHandle && state.netHandle.getSvg && window.AgoraCharts) {
          var svg = state.netHandle.getSvg();
          if (svg) window.AgoraCharts.exportSvgElement(svg, "agoraiq_discourse_network.svg");
        }
      });
    }

    var adjRunSel = document.getElementById("adj-run-select");
    if (adjRunSel) {
      adjRunSel.addEventListener("change", function () {
        if (adjRunSel.value) selectRun(adjRunSel.value).catch(function () {});
      });
    }

    var saveAdjBtn = document.getElementById("save-adj-btn");
    if (saveAdjBtn) {
      saveAdjBtn.addEventListener("click", async function () {
        var st = document.getElementById("adj-status");
        if (!state.activeRunId) {
          if (st) st.textContent = "Select a run before saving adjudications.";
          return;
        }
        var items = Object.keys(state.adjDrafts).map(function (k) {
          return state.adjDrafts[k];
        });
        if (!items.length) {
          if (st) st.textContent = "Select at least one adjudication decision before saving.";
          return;
        }
        if (st) st.textContent = "Saving " + items.length + " adjudication(s)...";
        try {
          var resp = await apiJson(
            "/api/runs/" + encodeURIComponent(state.activeRunId) + "/adjudications",
            {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ adjudications: items })
            }
          );
          if (state.activeRun) {
            state.activeRun.adjudications = resp.adjudications || [];
            renderAdjudicationView(state.activeRun, resp.adjudications || []);
          }
          if (st) {
            st.textContent =
              "Saved " +
              (resp.adjudications || []).length +
              " adjudication(s)" +
              (resp.adjudications_path ? " \u2192 " + resp.adjudications_path : ".");
          }
        } catch (err) {
          if (st) st.textContent = "Error saving adjudications: " + err.message;
        }
      });
    }

    var resimBtn = document.getElementById("resim-run-btn");
    if (resimBtn) {
      resimBtn.addEventListener("click", async function () {
        var st = document.getElementById("resim-status");
        if (!state.activeRunId) {
          if (st) st.textContent = "Select a run before re-simulating.";
          return;
        }
        if (st) st.textContent = "Re-compiling grounded agents and re-simulating child run...";
        try {
          var body = { offline: true };
          var dyn = document.getElementById("resim-dynamics").value;
          var intv = document.getElementById("resim-intervention").value;
          var topo = document.getElementById("resim-topology").value;
          if (dyn) body.dynamics_model = dyn;
          if (intv) body.intervention_strategy = intv;
          if (topo) body.topology = topo;

          var res = await apiJson(
            "/api/runs/" + encodeURIComponent(state.activeRunId) + "/resimulate",
            {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify(body)
            }
          );
          await refreshRunsOnly();
          await selectRun(res.new_run_id);
          if (st) {
            st.textContent =
              "Created immutable child run " +
              res.new_run_id +
              " (parent: " +
              res.parent_run_id +
              ", applied adjudications: " +
              res.applied_adjudications +
              ").";
          }
        } catch (err) {
          if (st) st.textContent = "Error re-simulating: " + err.message;
        }
      });
    }

    var evalBtn = document.getElementById("run-eval-btn");
    if (evalBtn) {
      evalBtn.addEventListener("click", async function () {
        var st = document.getElementById("eval-status");
        if (st) st.textContent = "Running evaluation harness...";
        try {
          var rep = await apiJson("/api/eval", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              dataset_id: document.getElementById("eval-dataset").value,
              offline: true
            })
          });
          if (st) st.textContent = "Evaluation persisted (" + rep.num_docs + " docs).";
          renderKpiCards(document.getElementById("eval-kpis"), [
            ["Macro F1", fmtNum(rep.macro_f1, 3)],
            ["Micro F1", fmtNum(rep.micro_f1, 3)],
            ["Cohen's \u03ba", fmtNum(rep.cohens_kappa, 3)],
            ["Krippendorff \u03b1", fmtNum(rep.krippendorffs_alpha, 3)],
            ["Stance MAE", fmtNum(rep.stance_mae, 3)],
            ["Span Fidelity", (rep.span_grounding_fidelity * 100).toFixed(1) + "%"]
          ]);

          var perHost = document.getElementById("eval-percode-host");
          if (perHost && rep.per_code_f1 && Object.keys(rep.per_code_f1).length) {
            clearEl(perHost);
            perHost.className = "table-wrap section-gap";
            var tbl = mkEl("table", "data-table");
            var thead = mkEl("thead");
            var hr = mkEl("tr");
            ["Code ID", "F1 Score"].forEach(function (h) {
              hr.appendChild(mkEl("th", "", h));
            });
            thead.appendChild(hr);
            tbl.appendChild(thead);
            var tbody = mkEl("tbody");
            Object.keys(rep.per_code_f1).forEach(function (cid) {
              var tr = mkEl("tr");
              tr.appendChild(mkEl("td", "", cid));
              tr.appendChild(mkEl("td", "", fmtNum(rep.per_code_f1[cid], 3)));
              tbody.appendChild(tr);
            });
            tbl.appendChild(tbody);
            perHost.appendChild(tbl);
          }
        } catch (err) {
          if (st) st.textContent = "Error: " + err.message;
        }
      });
    }

    var ablBtn = document.getElementById("run-ablation-btn");
    if (ablBtn) {
      ablBtn.addEventListener("click", async function () {
        var st = document.getElementById("ablation-status");
        if (st) st.textContent = "Running multi-seed ablation...";
        try {
          var abl = await apiJson("/api/ablation", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              dataset_id: document.getElementById("abl-dataset").value,
              seeds: [42, 43],
              topologies: ["echo_chamber", "watts_strogatz"],
              dynamics_models: ["hegselmann_krause", "deffuant_weisbuch"],
              intervention_strategies: ["framing_shock"],
              include_ungrounded_baseline: true,
              ticks: parseIntOr("abl-ticks", 10)
            })
          });
          if (st) st.textContent = "Completed " + abl.total_runs + " ablation runs.";

          var chartHost = document.getElementById("ablation-chart");
          if (chartHost && window.AgoraCharts && window.AgoraCharts.renderAblationChart) {
            state.ablationHandle = window.AgoraCharts.renderAblationChart(chartHost, abl, {
              svgId: "workbench-ablation-svg",
              showHeatmap: true
            });
          }

          var host = document.getElementById("ablation-table-host");
          if (host) {
            clearEl(host);
            host.className = "table-wrap section-gap";
            var tbl = mkEl("table", "data-table");
            var thead = mkEl("thead");
            var hr = mkEl("tr");
            ["Condition", "Grounded", "Topology", "Dynamics", "Mean \u0394Pol.", "CI95"].forEach(
              function (h) {
                hr.appendChild(mkEl("th", "", h));
              }
            );
            thead.appendChild(hr);
            tbl.appendChild(thead);
            var tbody = mkEl("tbody");
            (abl.cells || []).forEach(function (c) {
              var tr = mkEl("tr");
              tr.appendChild(mkEl("td", "", c.condition_id));
              tr.appendChild(mkEl("td", "", c.grounded ? "yes" : "no"));
              tr.appendChild(mkEl("td", "", c.topology));
              tr.appendChild(mkEl("td", "", methodLabel(c.dynamics_model)));
              tr.appendChild(mkEl("td", "", fmtSigned(c.mean_delta_polarization, 4)));
              tr.appendChild(mkEl("td", "", fmtNum(c.ci95_delta_polarization, 4)));
              tbody.appendChild(tr);
            });
            tbl.appendChild(tbody);
            host.appendChild(tbl);
          }
        } catch (err) {
          if (st) st.textContent = "Error: " + err.message;
        }
      });
    }

    var exportAblBtn = document.getElementById("export-ablation-svg-btn");
    if (exportAblBtn) {
      exportAblBtn.addEventListener("click", function () {
        if (state.ablationHandle && state.ablationHandle.getSvg && window.AgoraCharts) {
          var svg = state.ablationHandle.getSvg();
          if (svg) window.AgoraCharts.exportSvgElement(svg, "agoraiq_ablation.svg");
        }
      });
    }

    var cmpBtn = document.getElementById("run-compare-btn");
    if (cmpBtn) {
      cmpBtn.addEventListener("click", async function () {
        var st = document.getElementById("compare-status");
        if (st) st.textContent = "Comparing branches...";
        try {
          var cmp = await apiJson("/api/compare", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              dataset_id: document.getElementById("cmp-dataset").value,
              ticks: parseIntOr("cmp-ticks", 12),
              seed: 42,
              left: { dynamics_model: document.getElementById("cmp-left-dyn").value },
              right: { dynamics_model: document.getElementById("cmp-right-dyn").value }
            })
          });
          if (st) {
            st.textContent =
              "\u0394Polarization diff (Right \u2212 Left): " +
              fmtSigned(cmp.delta_polarization_diff, 4);
          }
          var host = document.getElementById("compare-output");
          renderKpiCards(host, [
            ["Left Model", methodLabel(cmp.left.dynamics_model)],
            ["Left \u0394Pol.", fmtSigned(cmp.left.delta_polarization, 4)],
            ["Right Model", methodLabel(cmp.right.dynamics_model)],
            ["Right \u0394Pol.", fmtSigned(cmp.right.delta_polarization, 4)],
            ["Diff (R \u2212 L)", fmtSigned(cmp.delta_polarization_diff, 4)]
          ]);
        } catch (err) {
          if (st) st.textContent = "Error: " + err.message;
        }
      });
    }

    var cmpRunsBtn = document.getElementById("run-compare-runs-btn");
    if (cmpRunsBtn) {
      cmpRunsBtn.addEventListener("click", async function () {
        var st = document.getElementById("compare-runs-status");
        var runA = document.getElementById("cmp-run-a").value;
        var runB = document.getElementById("cmp-run-b").value;
        if (!runA || !runB) {
          if (st) st.textContent = "Record at least two runs to compare stored outcomes.";
          return;
        }
        if (st) st.textContent = "Comparing stored runs...";
        try {
          var cmp = await apiJson("/api/compare", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ run_ids: [runA, runB] })
          });
          if (st) {
            st.textContent =
              "Compared " +
              cmp.runs.length +
              " runs (\u0394Pol spread: " +
              fmtNum(cmp.delta_polarization_spread, 4) +
              ").";
          }
          var host = document.getElementById("compare-runs-output");
          if (host) {
            clearEl(host);
            host.className = "table-wrap section-gap";
            var tbl = mkEl("table", "data-table");
            var thead = mkEl("thead");
            var hr = mkEl("tr");
            ["Run ID", "Parent Run", "Topology", "Cohen's \u03ba", "\u0394Pol."].forEach(
              function (h) {
                hr.appendChild(mkEl("th", "", h));
              }
            );
            thead.appendChild(hr);
            tbl.appendChild(thead);
            var tbody = mkEl("tbody");
            (cmp.runs || []).forEach(function (r) {
              var tr = mkEl("tr");
              tr.appendChild(mkEl("td", "", r.run_id));
              tr.appendChild(mkEl("td", "", r.parent_run_id || "\u2014"));
              tr.appendChild(mkEl("td", "", methodLabel(r.topology)));
              tr.appendChild(mkEl("td", "", fmtNum(r.cohens_kappa, 3)));
              tr.appendChild(mkEl("td", "", fmtSigned(r.delta_polarization, 4)));
              tbody.appendChild(tr);
            });
            tbl.appendChild(tbody);
            host.appendChild(tbl);
          }
        } catch (err) {
          if (st) st.textContent = "Error: " + err.message;
        }
      });
    }
  }

  var I18N_EN = {
    badge_airgapped: "LOCAL AIR-GAPPED",
    badge_ocr: "OCR FALLBACK",
    chip_run: "Run",
    tab_studio: "1. Studio & Runner",
    tab_observatory: "2. Twin-World & Sandbox",
    tab_network: "3. Discourse Network",
    tab_adjudication: "4. IRR Adjudication",
    tab_lab: "5. Ablation, Eval & Compare",
    btn_refresh: "Refresh Ledger",
    title_ledger: "Provenance ledger",
    meta_workspace: "Workspace",
    meta_llm: "LLM",
    meta_runs: "Runs",
    empty_runs: "No runs recorded yet.",
    empty_irb: "IRB name warnings appear here after a run with Warn names enabled.",
    summary_setup: "Study setup",
    title_datasets: "Datasets",
    loading_datasets: "Loading datasets...",
    empty_dataset_preview: "Select a dataset to view its topic, speaker groups, and codes.",
    title_run_study: "Run a study",
    lbl_goal: "Research Goal",
    lbl_dataset: "Dataset",
    lbl_topology: "Topology",
    lbl_dynamics: "Dynamics Model",
    lbl_intervention: "Intervention",
    lbl_intervention_strategy: "Intervention Strategy",
    lbl_ticks: "Ticks",
    lbl_shock_tick: "Shock Tick",
    lbl_duration_ticks: "Duration Ticks",
    lbl_rewire_bridges: "Rewire Bridges",
    lbl_seed: "Seed",
    lbl_run: "Run",
    lbl_resim_dyn: "Re-sim Dynamics",
    lbl_resim_int: "Re-sim Intervention",
    lbl_resim_topo: "Re-sim Topology",
    lbl_left_dyn: "Left Dynamics",
    lbl_right_dyn: "Right Dynamics",
    lbl_run_a: "Run A (e.g., Parent)",
    lbl_run_b: "Run B (e.g., Adjudicated Child)",
    opt_echo_chamber: "Echo chamber",
    opt_watts_strogatz: "Watts\u2013Strogatz",
    opt_barabasi_albert: "Barab\u00e1si\u2013Albert",
    opt_complete: "Complete",
    opt_hegselmann_krause: "Hegselmann\u2013Krause",
    opt_deffuant_weisbuch: "Deffuant\u2013Weisbuch",
    opt_friedkin_johnsen: "Friedkin\u2013Johnsen",
    opt_backfire_polarization: "Backfire",
    opt_framing_shock: "Framing shock",
    opt_bridge_tie_injection: "Bridge ties",
    opt_hub_inoculation: "Hub inoculation",
    opt_norm_broadcast: "Norm broadcast",
    opt_inherit: "inherit parent",
    opt_no_runs: "No runs recorded",
    btn_launch_run: "Execute Verified Pipeline",
    chk_warn_names: "Warn names (IRB heuristic)",
    chk_redact_names: "Redact names (opt-in)",
    status_ready: "Ready. Runs offline with deterministic results by default.",
    title_param_deck: "Twin-World Parameter Deck",
    chk_auto_preview: "Auto-preview on change",
    btn_run_preview: "Run Twin-World Preview",
    btn_export_traj: "Export Trajectory SVG",
    status_preview: "Change any parameter or click Run to compare baseline and intervention worlds.",
    title_trajectory: "Twin-World Polarization Trajectory",
    empty_trajectory: "Run a preview or open a recorded run to view the polarization trajectory.",
    title_deliberation: "Paired Deliberation Cards",
    empty_deliberation: "Deliberation turns appear here after a simulation runs.",
    title_salience: "\u0394Frame Salience",
    empty_salience: "Frame salience shifts appear here after a simulation runs.",
    title_network: "Discourse Belief Network & Agent Inspector",
    btn_export_net: "Export Network SVG",
    status_network: "Select a run to inspect its discourse graph and grounded agent profiles.",
    empty_network: "No discourse network loaded yet. Run or open a study in Studio.",
    empty_inspector: "Click any actor or frame node, or pick an agent below, to inspect parameters and source quotes.",
    title_roster: "Grounded Agent Roster",
    empty_roster: "No grounded agents loaded for the active run.",
    title_adjudication: "IRR Adjudication Queue & Immutable Re-Simulation",
    btn_save_adj: "Save Adjudications",
    btn_resim: "Re-compile & Re-simulate",
    hint_child_run: "Writes a new child run.",
    status_adj: "Pick a run to compare Coder A and Coder B labels and resolve disagreements.",
    empty_adj: "No coding annotations loaded. Run or open a study to begin IRR adjudication.",
    title_eval: "Coding Evaluation Harness",
    btn_run_eval: "Run Offline Evaluation",
    status_eval: "Measures Macro/Micro F1, Cohen's \u03ba, \u03b1, stance MAE, and span fidelity.",
    title_ablation: "Ablation Study (95% CI & Matrix)",
    btn_run_ablation: "Run Multi-Seed Ablation",
    btn_export_ablation: "Export Ablation SVG",
    status_ablation: "Compares grounded and ungrounded agents across seeds and models.",
    empty_ablation: "Run an ablation study to view the 95% CI error-bar chart and heatmap.",
    title_compare_scenarios: "Side-by-Side Scenario Comparison",
    btn_compare_scenarios: "Compare Scenarios",
    status_compare_scenarios: "Compare dynamics and intervention branches side by side.",
    title_compare_runs: "Run-vs-Run / Parent-vs-Child Comparison",
    btn_compare_runs: "Compare Stored Runs",
    status_compare_runs: "Select two recorded runs to compare outcomes and provenance lineage."
  };

  var I18N_ZH = {
    badge_airgapped: "\u672c\u5730\u79bb\u7ebf",
    badge_ocr: "OCR \u8865\u5168",
    chip_run: "\u5f53\u524d\u8fd0\u884c",
    tab_studio: "1. \u5de5\u4f5c\u53f0\u4e0e\u8fd0\u884c",
    tab_observatory: "2. \u5e73\u884c\u4e16\u754c\u63a8\u6f14",
    tab_network: "3. \u8bdd\u8bed\u4fe1\u5ff5\u7f51\u7edc",
    tab_adjudication: "4. \u7f16\u7801\u4e00\u81f4\u6027\u88c1\u5b9a",
    tab_lab: "5. \u6d88\u878d\u3001\u8bc4\u4f30\u4e0e\u5bf9\u6bd4",
    btn_refresh: "\u5237\u65b0\u8d26\u672c",
    title_ledger: "\u8fd0\u884c\u6eaf\u6e90\u8d26\u672c",
    meta_workspace: "\u5de5\u4f5c\u76ee\u5f55",
    meta_llm: "\u6a21\u578b\u72b6\u6001",
    meta_runs: "\u8fd0\u884c\u6570",
    empty_runs: "\u8fd8\u6ca1\u6709\u8fd0\u884c\u8bb0\u5f55\u3002",
    empty_irb: "\u5f00\u542f\u59d3\u540d\u9884\u8b66\u5e76\u5b8c\u6210\u8fd0\u884c\u540e\uff0c\u4f26\u7406\u68c0\u67e5\u63d0\u793a\u4f1a\u663e\u793a\u5728\u8fd9\u91cc\u3002",
    summary_setup: "\u7814\u7a76\u914d\u7f6e",
    title_datasets: "\u5185\u7f6e\u6570\u636e\u96c6",
    loading_datasets: "\u6b63\u5728\u52a0\u8f7d\u6570\u636e\u96c6...",
    empty_dataset_preview: "\u70b9\u51fb\u4e00\u4e2a\u6570\u636e\u96c6\uff0c\u67e5\u770b\u5b83\u7684\u8bae\u9898\u3001\u53d1\u8a00\u7fa4\u4f53\u548c\u7f16\u7801\u8868\u3002",
    title_run_study: "\u542f\u52a8\u7814\u7a76",
    lbl_goal: "\u7814\u7a76\u76ee\u6807",
    lbl_dataset: "\u6570\u636e\u96c6",
    lbl_topology: "\u7f51\u7edc\u7ed3\u6784",
    lbl_dynamics: "\u89c2\u70b9\u6f14\u5316\u6a21\u578b",
    lbl_intervention: "\u5e72\u9884\u7b56\u7565",
    lbl_intervention_strategy: "\u5e72\u9884\u7b56\u7565",
    lbl_ticks: "\u63a8\u6f14\u6b65\u6570",
    lbl_shock_tick: "\u5e72\u9884\u89e6\u53d1\u6b65",
    lbl_duration_ticks: "\u6301\u7eed\u6b65\u6570",
    lbl_rewire_bridges: "\u6865\u63a5\u8fb9\u6570",
    lbl_seed: "\u968f\u673a\u79cd\u5b50",
    lbl_run: "\u9009\u62e9\u8fd0\u884c",
    lbl_resim_dyn: "\u91cd\u8dd1\u6f14\u5316\u6a21\u578b",
    lbl_resim_int: "\u91cd\u8dd1\u5e72\u9884\u7b56\u7565",
    lbl_resim_topo: "\u91cd\u8dd1\u7f51\u7edc\u7ed3\u6784",
    lbl_left_dyn: "\u5de6\u4fa7\u6f14\u5316\u6a21\u578b",
    lbl_right_dyn: "\u53f3\u4fa7\u6f14\u5316\u6a21\u578b",
    lbl_run_a: "\u8fd0\u884c A\uff08\u5982\u7236\u8fd0\u884c\uff09",
    lbl_run_b: "\u8fd0\u884c B\uff08\u5982\u88c1\u5b9a\u540e\u5b50\u8fd0\u884c\uff09",
    opt_echo_chamber: "\u56de\u97f3\u5ba4\u7f51\u7edc",
    opt_watts_strogatz: "\u5c0f\u4e16\u754c\u7f51\u7edc (WS)",
    opt_barabasi_albert: "\u65e0\u6807\u5ea6\u7f51\u7edc (BA)",
    opt_complete: "\u5168\u8fde\u63a5\u7f51\u7edc",
    opt_hegselmann_krause: "\u6709\u754c\u4fe1\u4efb\u5747\u503c (HK)",
    opt_deffuant_weisbuch: "\u6210\u5bf9\u4ea4\u4e92 (DW)",
    opt_friedkin_johnsen: "\u56fa\u6267\u5ea6\u951a\u5b9a (FJ)",
    opt_backfire_polarization: "\u9006\u706b\u6781\u5316",
    opt_framing_shock: "\u6846\u67b6\u51b2\u51fb",
    opt_bridge_tie_injection: "\u8de8\u7fa4\u6865\u63a5",
    opt_hub_inoculation: "\u6838\u5fc3\u8282\u70b9\u514d\u75ab",
    opt_norm_broadcast: "\u89c4\u8303\u5e7f\u64ad",
    opt_inherit: "\u6cbf\u7528\u7236\u8fd0\u884c\u8bbe\u7f6e",
    opt_no_runs: "\u6682\u65e0\u8fd0\u884c\u8bb0\u5f55",
    btn_launch_run: "\u8fd0\u884c\u9a8c\u8bc1\u6d41\u6c34\u7ebf",
    chk_warn_names: "\u59d3\u540d\u9884\u8b66\uff08\u4f26\u7406\u521d\u7b5b\uff09",
    chk_redact_names: "\u8131\u654f\u59d3\u540d\uff08\u53ef\u9009\uff09",
    status_ready: "\u5df2\u5c31\u7eea\u3002\u9ed8\u8ba4\u5728\u672c\u5730\u79bb\u7ebf\u8fd0\u884c\uff0c\u7ed3\u679c\u53ef\u590d\u73b0\u3002",
    title_param_deck: "\u5e73\u884c\u4e16\u754c\u53c2\u6570\u53f0",
    chk_auto_preview: "\u6539\u53c2\u6570\u65f6\u81ea\u52a8\u9884\u6f14",
    btn_run_preview: "\u8fd0\u884c\u5e73\u884c\u4e16\u754c\u9884\u6f14",
    btn_export_traj: "\u5bfc\u51fa\u8f68\u8ff9 SVG",
    status_preview: "\u8c03\u6574\u4efb\u610f\u53c2\u6570\u6216\u70b9\u51fb\u8fd0\u884c\uff0c\u5bf9\u6bd4\u57fa\u7ebf\u4e0e\u5e72\u9884\u4e24\u4e2a\u4e16\u754c\u7684\u8d70\u52bf\u3002",
    title_trajectory: "\u5e73\u884c\u4e16\u754c\u6781\u5316\u8f68\u8ff9",
    empty_trajectory: "\u8fd0\u884c\u9884\u6f14\u6216\u6253\u5f00\u4e00\u6761\u5386\u53f2\u8bb0\u5f55\uff0c\u5373\u53ef\u67e5\u770b\u6781\u5316\u8f68\u8ff9\u56fe\u3002",
    title_deliberation: "\u5bf9\u7167\u534f\u5546\u53d1\u8a00\u5361",
    empty_deliberation: "\u5b8c\u6210\u4e00\u6b21\u63a8\u6f14\u540e\uff0c\u8fd9\u91cc\u4f1a\u663e\u793a\u667a\u80fd\u4f53\u7684\u5bf9\u7167\u53d1\u8a00\u3002",
    title_salience: "\u6846\u67b6\u663e\u8457\u5ea6\u53d8\u5316 (\u0394)",
    empty_salience: "\u5b8c\u6210\u4e00\u6b21\u63a8\u6f14\u540e\uff0c\u8fd9\u91cc\u4f1a\u663e\u793a\u5404\u8bdd\u8bed\u6846\u67b6\u7684\u6743\u91cd\u53d8\u5316\u3002",
    title_network: "\u8bdd\u8bed\u4fe1\u5ff5\u7f51\u7edc\u4e0e\u667a\u80fd\u4f53\u68c0\u67e5\u5668",
    btn_export_net: "\u5bfc\u51fa\u7f51\u7edc SVG",
    status_network: "\u9009\u62e9\u4e00\u6b21\u8fd0\u884c\uff0c\u67e5\u770b\u8bdd\u8bed\u56fe\u8c31\u548c\u667a\u80fd\u4f53\u7684\u5b9e\u8bc1\u53c2\u6570\u3002",
    empty_network: "\u5c1a\u672a\u52a0\u8f7d\u8bdd\u8bed\u7f51\u7edc\u3002\u8bf7\u5148\u5728\u5de5\u4f5c\u53f0\u8fd0\u884c\u6216\u6253\u5f00\u4e00\u9879\u7814\u7a76\u3002",
    empty_inspector: "\u70b9\u51fb\u56fe\u4e2d\u7684\u53d1\u8a00\u8005\u6216\u6846\u67b6\u8282\u70b9\uff0c\u6216\u5728\u4e0b\u65b9\u9009\u62e9\u667a\u80fd\u4f53\uff0c\u67e5\u770b\u53c2\u6570\u4e0e\u539f\u8bdd\u5f15\u7528\u3002",
    title_roster: "\u5b9e\u8bc1\u667a\u80fd\u4f53\u540d\u5355",
    empty_roster: "\u5f53\u524d\u8fd0\u884c\u6ca1\u6709\u52a0\u8f7d\u667a\u80fd\u4f53\u3002",
    title_adjudication: "\u7f16\u7801\u4e00\u81f4\u6027\u88c1\u5b9a\u4e0e\u4e0d\u53ef\u53d8\u91cd\u8dd1",
    btn_save_adj: "\u4fdd\u5b58\u88c1\u5b9a\u7ed3\u679c",
    btn_resim: "\u91cd\u65b0\u7f16\u8bd1\u5e76\u91cd\u8dd1",
    hint_child_run: "\u4f1a\u751f\u6210\u4e00\u6761\u65b0\u7684\u5b50\u8fd0\u884c\u8bb0\u5f55\u3002",
    status_adj: "\u9009\u62e9\u4e00\u6b21\u8fd0\u884c\uff0c\u5bf9\u6bd4\u7f16\u7801\u5458 A \u4e0e B \u7684\u6807\u6ce8\u5e76\u88c1\u5b9a\u5206\u6b67\u3002",
    empty_adj: "\u5c1a\u672a\u52a0\u8f7d\u7f16\u7801\u6807\u6ce8\u3002\u8bf7\u5148\u8fd0\u884c\u6216\u6253\u5f00\u4e00\u9879\u7814\u7a76\u3002",
    title_eval: "\u7f16\u7801\u8d28\u91cf\u8bc4\u4f30",
    btn_run_eval: "\u8fd0\u884c\u79bb\u7ebf\u8bc4\u4f30",
    status_eval: "\u8ba1\u7b97 Macro/Micro F1\u3001Cohen's \u03ba\u3001\u03b1\u3001\u7acb\u573a MAE \u4e0e\u539f\u6587\u6eaf\u6e90\u7387\u3002",
    title_ablation: "\u6d88\u878d\u5b9e\u9a8c\uff0895% \u7f6e\u4fe1\u533a\u95f4\u4e0e\u77e9\u9635\uff09",
    btn_run_ablation: "\u8fd0\u884c\u591a\u79cd\u5b50\u6d88\u878d",
    btn_export_ablation: "\u5bfc\u51fa\u6d88\u878d\u56fe SVG",
    status_ablation: "\u8de8\u968f\u673a\u79cd\u5b50\u4e0e\u6a21\u578b\u5bf9\u6bd4\u5b9e\u8bc1\u951a\u5b9a\u4e0e\u975e\u951a\u5b9a\u667a\u80fd\u4f53\u3002",
    empty_ablation: "\u8fd0\u884c\u6d88\u878d\u5b9e\u9a8c\u540e\uff0c\u8fd9\u91cc\u4f1a\u663e\u793a 95% \u7f6e\u4fe1\u533a\u95f4\u8bef\u5dee\u68d2\u56fe\u548c\u70ed\u529b\u56fe\u3002",
    title_compare_scenarios: "\u53cc\u65b9\u6848\u5e76\u6392\u5bf9\u6bd4",
    btn_compare_scenarios: "\u5bf9\u6bd4\u65b9\u6848",
    status_compare_scenarios: "\u5e76\u6392\u5bf9\u6bd4\u4e0d\u540c\u6f14\u5316\u6a21\u578b\u4e0e\u5e72\u9884\u5206\u652f\u7684\u7ed3\u679c\u3002",
    title_compare_runs: "\u5386\u53f2\u8fd0\u884c / \u7236\u5b50\u8fd0\u884c\u5bf9\u6bd4",
    btn_compare_runs: "\u5bf9\u6bd4\u5df2\u5b58\u8fd0\u884c",
    status_compare_runs: "\u9009\u62e9\u4e24\u6761\u5df2\u8bb0\u5f55\u7684\u8fd0\u884c\uff0c\u5bf9\u6bd4\u7ed3\u679c\u4e0e\u6eaf\u6e90\u5173\u7cfb\u3002"
  };

  function syncThemeButtonLabel() {
    var themeBtn = document.getElementById("theme-toggle");
    if (!themeBtn) return;
    var isDark = document.documentElement.getAttribute("data-theme") === "dark";
    var isZh = document.documentElement.getAttribute("lang") === "zh-CN";
    if (isZh) {
      themeBtn.textContent = isDark ? "\u6d45\u8272\u6a21\u5f0f" : "\u6df1\u8272\u6a21\u5f0f";
    } else {
      themeBtn.textContent = isDark ? "Light Mode" : "Dark Mode";
    }
  }

  function applyLanguage(lang) {
    var code = lang === "zh" ? "zh" : "en";
    var dict = code === "zh" ? I18N_ZH : I18N_EN;
    document.documentElement.setAttribute("lang", code === "zh" ? "zh-CN" : "en");
    document.querySelectorAll("[data-i18n]").forEach(function (el) {
      var key = el.getAttribute("data-i18n");
      if (key && Object.prototype.hasOwnProperty.call(dict, key)) {
        el.textContent = dict[key];
      }
    });
    var langBtn = document.getElementById("lang-toggle");
    if (langBtn) {
      langBtn.textContent = code === "zh" ? "EN" : "\u4e2d\u6587";
      langBtn.setAttribute("aria-pressed", code === "zh" ? "true" : "false");
    }
    syncThemeButtonLabel();
    try {
      window.localStorage.setItem("agoraiq_lang", code);
    } catch (_err) {
      // Ignore storage errors in private or sandboxed sessions.
    }
  }

  function initLangToggle() {
    var saved = "en";
    try {
      var raw = window.localStorage.getItem("agoraiq_lang");
      if (raw === "zh") saved = "zh";
    } catch (_err) {
      saved = "en";
    }
    if (saved === "zh") {
      applyLanguage("zh");
    }
    var btn = document.getElementById("lang-toggle");
    if (btn) {
      btn.addEventListener("click", function () {
        var cur = document.documentElement.getAttribute("lang") === "zh-CN" ? "zh" : "en";
        applyLanguage(cur === "zh" ? "en" : "zh");
      });
    }
    var themeBtn = document.getElementById("theme-toggle");
    if (themeBtn) {
      themeBtn.addEventListener("click", function () {
        window.setTimeout(syncThemeButtonLabel, 0);
      });
    }
  }

  if (window.AgoraCharts && window.AgoraCharts.initThemeToggle) {
    window.AgoraCharts.initThemeToggle(document.getElementById("theme-toggle"));
  }
  initLangToggle();
  bindTabs();
  bindActions();
  refreshAll().catch(function () {});
})();
