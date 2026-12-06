(function () {
  "use strict";

  var state = {
    datasets: [],
    selectedDatasetId: null,
    runs: [],
    activeRunId: null,
    activeRun: null,
    lastSim: null,
    lastSimSource: null,
    hasLlmKey: null,
    activeTick: 0,
    adjDrafts: {},
    adjFilter: "all",
    lastEval: null,
    lastAblation: null,
    lastScenarioCmp: null,
    lastRunsCmp: null,
    sandboxTimer: null,
    trajHandle: null,
    netHandle: null,
    ablationHandle: null,
    sourceBundles: [],
    configuredSecrets: [],
    fetchedTargetDir: null,
    activeBundleId: null,
    rawWorkspace: null,
    ledgerFilter: "all",
    ledgerQuery: ""
  };

  var DECISION_OPTIONS = [
    { id: "accept_coder_a", labelKey: "dec_accept_coder_a", cls: "active-accept" },
    { id: "accept_coder_b", labelKey: "dec_accept_coder_b", cls: "active-accept" },
    { id: "accept_both", labelKey: "dec_accept_both", cls: "active-accept" },
    { id: "reject", labelKey: "dec_reject", cls: "active-reject" },
    { id: "custom", labelKey: "dec_custom", cls: "active-pending" }
  ];

  function currentLang() {
    return document.documentElement.getAttribute("lang") === "zh-CN" ? "zh" : "en";
  }

  function t(key, vars) {
    var dict = currentLang() === "zh" ? I18N_ZH : I18N_EN;
    var raw = Object.prototype.hasOwnProperty.call(dict, key)
      ? dict[key]
      : Object.prototype.hasOwnProperty.call(I18N_EN, key)
        ? I18N_EN[key]
        : key;
    if (!vars) return raw;
    return String(raw).replace(/\{([a-z0-9_]+)\}/gi, function (_m, name) {
      return Object.prototype.hasOwnProperty.call(vars, name) ? String(vars[name]) : "";
    });
  }

  function methodLabel(id) {
    if (!id) return "\u2014";
    var optKey = "opt_" + id;
    if (Object.prototype.hasOwnProperty.call(I18N_EN, optKey)) {
      return t("opt_" + id);
    }
    return id;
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
  // Prepends a sprite icon (#i-<name> in index.html) and moves the label
  // into a <span>, matching the static buttons.
  function withIcon(btn, name) {
    if (!window.AgoraCharts || !window.AgoraCharts.SVG_NS) return btn;
    var ns = window.AgoraCharts.SVG_NS;
    var svg = document.createElementNS(ns, "svg");
    svg.setAttribute("class", "ico");
    svg.setAttribute("aria-hidden", "true");
    var use = document.createElementNS(ns, "use");
    use.setAttribute("href", "#i-" + name);
    svg.appendChild(use);
    var label = mkEl("span", "", btn.textContent);
    btn.textContent = "";
    btn.appendChild(svg);
    btn.appendChild(label);
    return btn;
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
      var valCls = "k-val" + (pair[2] ? " is-" + pair[2] : "");
      card.appendChild(mkEl("div", valCls, pair[1]));
      host.appendChild(card);
    });
  }

  function updateTopbarActiveRun(run) {
    var activeEl = document.getElementById("active-run-label");
    if (!activeEl) return;
    activeEl.textContent = run ? run.run_id : t("val_none");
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
        opt.textContent = t("opt_dataset_docs", { id: ds.dataset_id, count: ds.document_count });
        sel.appendChild(opt);
      });
      if (prev && Array.prototype.some.call(sel.options, function (o) { return o.value === prev; })) {
        sel.value = prev;
      }
    });
    syncSetupCorpusPill();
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
        emptyOpt.textContent = t("opt_no_runs");
        sel.appendChild(emptyOpt);
        return;
      }
      runs.forEach(function (r) {
        var opt = document.createElement("option");
        opt.value = r.run_id;
        var suffix = r.parent_run_id ? " " + t("run_child_tag", { parent: r.parent_run_id }) : "";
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
        emptyOpt.textContent = t("opt_no_runs");
        sel.appendChild(emptyOpt);
        return;
      }
      runs.forEach(function (r) {
        var opt = document.createElement("option");
        opt.value = r.run_id;
        var suffix = r.parent_run_id ? " " + t("run_child_tag", { parent: r.parent_run_id }) : "";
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
      host.textContent = t("empty_dataset_preview");
      return;
    }
    state.selectedDatasetId = ds.dataset_id;
    host.className = "dataset-preview";
    host.appendChild(mkEl("div", "dataset-preview-title", ds.title || ds.dataset_id));
    host.appendChild(
      mkEl(
        "div",
        "dataset-preview-desc",
        (ds.description || t("ds_default_desc")) +
          " " +
          t("ds_meta_line", {
            count: ds.document_count,
            license: ds.license,
            gold: ds.has_gold_codes ? t("ds_gold_suffix") : ""
          })
      )
    );

    if (ds.groups && ds.groups.length) {
      var grpRow = mkEl("div", "chip-row");
      grpRow.appendChild(mkEl("span", "chip chip-base", t("lbl_groups")));
      ds.groups.forEach(function (g) {
        grpRow.appendChild(mkEl("span", "chip", g));
      });
      host.appendChild(grpRow);
    }

    if (ds.code_ids && ds.code_ids.length) {
      var codeRow = mkEl("div", "chip-row");
      codeRow.appendChild(mkEl("span", "chip chip-cf", t("lbl_codebook")));
      ds.code_ids.forEach(function (c) {
        codeRow.appendChild(mkEl("span", "chip", c));
      });
      host.appendChild(codeRow);
    }

    var actions = mkEl("div", "actions-row section-gap");
    var useRunBtn = mkEl("button", "btn-sm btn-sm-accent", t("btn_load_runner"));
    useRunBtn.type = "button";
    useRunBtn.addEventListener("click", function () {
      state.fetchedTargetDir = null;
      state.activeBundleId = null;
      var sel = document.getElementById("run-dataset");
      if (sel) sel.value = ds.dataset_id;
      renderSourceBundles();
      syncSetupCorpusPill();
      var st = document.getElementById("run-status");
      if (st) st.textContent = t("status_selected_dataset", { id: ds.dataset_id });
    });
    var usePrevBtn = mkEl("button", "btn-sm", t("btn_open_sandbox"));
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
      host.textContent = t("empty_datasets");
      renderDatasetPreview(null);
      return;
    }
    var selectedDs = datasets.find(function (d) {
      return d.dataset_id === state.selectedDatasetId;
    }) || datasets[0];
    host.className = "table-wrap";
    var tbl = mkEl("table", "data-table");
    var thead = mkEl("thead");
    var hr = mkEl("tr");
    [t("col_dataset_id"), t("col_domain"), t("col_docs"), t("col_license")].forEach(function (h) {
      hr.appendChild(mkEl("th", "", h));
    });
    thead.appendChild(hr);
    tbl.appendChild(thead);

    var tbody = mkEl("tbody");
    datasets.forEach(function (ds) {
      var isSel = ds.dataset_id === selectedDs.dataset_id;
      var tr = mkEl("tr", "row-clickable" + (isSel ? " row-selected" : ""));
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
    renderDatasetPreview(selectedDs);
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
      host.textContent = t("empty_irb");
      return;
    }
    host.className = "irb-panel";
    host.appendChild(mkEl("div", "irb-panel-title", t("irb_summary_title")));
    var metaBits = [];
    if (flags.warn_names) metaBits.push(t("irb_warn_on"));
    if (flags.redact_names) metaBits.push(t("irb_redact_on"));
    if (Number(flags.ocr_count) > 0) {
      metaBits.push(t("irb_ocr_pdfs", { count: flags.ocr_count }));
    }
    if (hasWarn) {
      metaBits.push(t("irb_name_hits", { count: warnings.person_name_like }));
    }
    if (hasQuality) {
      metaBits.push(t("irb_quality_docs", { count: quality.document_count_flagged }));
    }
    host.appendChild(
      mkEl("div", "irb-panel-meta", metaBits.join(" · ") || t("irb_no_flags"))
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
            t("irb_quality_signals", { codes: codeBits.join(", ") })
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
      host.appendChild(mkEl("div", "irb-panel-meta", t("irb_sample_spans")));
      var ul = mkEl("ul", "irb-sample-list");
      warnings.samples.slice(0, 12).forEach(function (sample) {
        ul.appendChild(mkEl("li", "mono-wrap", sample));
      });
      host.appendChild(ul);
    }

    if (hasByDoc) {
      host.appendChild(mkEl("div", "irb-panel-meta", t("irb_by_doc")));
      var docHost = mkEl("div", "irb-doc-list");
      warnings.by_doc.slice(0, 8).forEach(function (entry) {
        var details = mkEl("details", "irb-doc-details");
        var summaryLabel = t("irb_doc_hits", {
          doc: entry.doc_id || "?",
          count: entry.count || 0
        });
        var summary = mkEl("summary", "irb-doc-summary mono-wrap", summaryLabel);
        details.appendChild(summary);
        var sampleUl = mkEl("ul", "irb-doc-samples irb-sample-list");
        var samples = Array.isArray(entry.samples) ? entry.samples : [];
        if (!samples.length) {
          sampleUl.appendChild(
            mkEl("li", "mono-wrap", t("irb_no_doc_samples"))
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
      var a = mkEl("a", "btn-sm btn-sm-accent", t("btn_dl_candidates"));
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

  function shortPath(raw) {
    var s = String(raw || "");
    if (!s || s.length <= 34) return s;
    var parts = s.split(/[\\/]+/).filter(Boolean);
    if (parts.length <= 2) return s;
    return "\u2026/" + parts.slice(-2).join("/");
  }

  function hasAnyIrbFlag(flags) {
    var f = flags || {};
    return Boolean(
      f.warn_names ||
      f.redact_names ||
      Number(f.ocr_count) > 0 ||
      Number(f.name_hits) > 0 ||
      Number(f.quality_flagged) > 0
    );
  }

  function syncSetupCorpusPill() {
    var pill = document.getElementById("setup-corpus-pill");
    var dsField = document.getElementById("run-dataset-field");
    var notice = document.getElementById("run-fetched-notice");
    var dsSel = document.getElementById("run-dataset");
    if (state.fetchedTargetDir) {
      if (pill) {
        pill.textContent = t("pill_fetched_target", { dir: shortPath(state.fetchedTargetDir) });
        pill.title = state.fetchedTargetDir;
      }
      if (dsField) dsField.classList.add("is-overridden");
      if (dsSel) dsSel.disabled = true;
      if (notice) {
        clearEl(notice);
        notice.hidden = false;
        var span = mkEl(
          "span",
          "",
          t("notice_using_snapshot", { dir: shortPath(state.fetchedTargetDir) })
        );
        span.title = state.fetchedTargetDir;
        notice.appendChild(span);
        var switchBtn = mkEl("button", "exp-btn", t("btn_clear_fetched"));
        switchBtn.type = "button";
        switchBtn.addEventListener("click", function () {
          state.fetchedTargetDir = null;
          state.activeBundleId = null;
          renderSourceBundles();
          syncSetupCorpusPill();
        });
        notice.appendChild(switchBtn);
      }
    } else {
      var curDs = (dsSel && dsSel.value) || state.selectedDatasetId || "municipal_ai_hearings";
      if (pill) {
        pill.textContent = curDs;
        pill.title = curDs;
      }
      if (dsField) dsField.classList.remove("is-overridden");
      if (dsSel) dsSel.disabled = false;
      if (notice) {
        clearEl(notice);
        notice.hidden = true;
      }
    }
  }

  function renderRunInspector(runSummary) {
    var host = document.getElementById("run-inspector-host");
    if (!host) return;
    clearEl(host);
    if (!runSummary) {
      host.className = "empty-state";
      host.textContent = t("empty_selected_run");
      return;
    }
    host.className = "run-inspector-body";

    var headRow = mkEl("div", "actions-row");
    headRow.appendChild(mkEl("div", "run-inspector-id", runSummary.run_id));
    if (runSummary.parent_run_id) {
      headRow.appendChild(
        mkEl("span", "lineage-badge", t("lbl_parent", { id: runSummary.parent_run_id }))
      );
    }
    host.appendChild(headRow);
    host.appendChild(mkEl("div", "run-inspector-goal", runSummary.goal || "\u2014"));

    var kpis = mkEl("div", "run-inspector-kpis");
    var k1 = mkEl("div", "kpi-card");
    k1.appendChild(mkEl("div", "k-label", "Cohen's \u03ba"));
    k1.appendChild(mkEl("div", "k-val", fmtNum(runSummary.cohens_kappa, 3)));
    kpis.appendChild(k1);

    var dNum = Number(runSummary.delta_polarization);
    var dTone = Number.isFinite(dNum)
      ? (dNum < -0.0001 ? " is-pos" : dNum > 0.0001 ? " is-base" : "")
      : "";
    var k2 = mkEl("div", "kpi-card");
    k2.appendChild(mkEl("div", "k-label", "\u0394Pol."));
    k2.appendChild(mkEl("div", "k-val" + dTone, fmtSigned(runSummary.delta_polarization, 4)));
    kpis.appendChild(k2);
    host.appendChild(kpis);

    var metaLine = mkEl(
      "div",
      "status-line",
      methodLabel(runSummary.topology) + " \u00b7 " + runSummary.status
    );
    metaLine.style.marginBottom = "12px";
    host.appendChild(metaLine);

    var actRow = mkEl("div", "actions-row");
    var inspBtn = mkEl("button", "primary-btn", t("btn_inspect"));
    inspBtn.type = "button";
    inspBtn.addEventListener("click", function () {
      selectRun(runSummary.run_id).then(function () {
        switchTab("observatory");
      }).catch(function () {});
    });
    actRow.appendChild(withIcon(inspBtn, "eye"));

    var netBtn = mkEl("button", "exp-btn", t("btn_network"));
    netBtn.type = "button";
    netBtn.addEventListener("click", function () {
      selectRun(runSummary.run_id).then(function () {
        switchTab("network");
      }).catch(function () {});
    });
    actRow.appendChild(withIcon(netBtn, "graph-hub"));

    var adjBtn = mkEl("button", "exp-btn", t("btn_adjudicate"));
    adjBtn.type = "button";
    adjBtn.addEventListener("click", function () {
      selectRun(runSummary.run_id).then(function () {
        switchTab("adjudication");
      }).catch(function () {});
    });
    actRow.appendChild(withIcon(adjBtn, "scale"));

    var exportMenu = mkEl("details", "export-menu");
    exportMenu.appendChild(
      withIcon(
        mkEl("summary", "exp-btn export-menu-summary", t("btn_export")),
        "download"
      )
    );
    var exportList = mkEl("div", "export-menu-list");
    ["html", "json", "csv", "markdown"].forEach(function (fmt) {
      var a = mkEl("a", "export-menu-item", fmt.toUpperCase());
      a.href = "/api/runs/" + encodeURIComponent(runSummary.run_id) + "/export/" + fmt;
      a.target = "_blank";
      a.rel = "noopener";
      exportList.appendChild(a);
    });
    exportMenu.appendChild(exportList);
    actRow.appendChild(exportMenu);
    host.appendChild(actRow);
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
      host.textContent = t("empty_runs");
      renderRunInspector(null);
      return;
    }
    var selectedSummary =
      runs.find(function (r) { return r.run_id === state.activeRunId; }) || runs[0];
    renderRunInspector(selectedSummary);

    var q = String(state.ledgerQuery || "").trim().toLowerCase();
    var flt = state.ledgerFilter || "all";
    var filtered = runs.filter(function (r) {
      if (flt === "lineage" && !r.parent_run_id) return false;
      if (flt === "flagged" && !hasAnyIrbFlag(r.irb_flags)) return false;
      if (!q) return true;
      var hay = [
        r.run_id,
        r.parent_run_id || "",
        r.goal || "",
        r.topology || "",
        methodLabel(r.topology),
        r.status || ""
      ].join(" ").toLowerCase();
      return hay.indexOf(q) !== -1;
    });

    if (!filtered.length) {
      host.className = "empty-state";
      host.textContent = t("empty_ledger_filter");
      return;
    }

    host.className = "table-wrap";
    var tbl = mkEl("table", "data-table");
    var thead = mkEl("thead");
    var hr = mkEl("tr");
    [
      { label: t("col_run_lineage"), cls: "" },
      { label: t("col_goal"), cls: "" },
      { label: t("col_status"), cls: "" },
      { label: t("col_flags"), cls: "" },
      { label: "Cohen's \u03ba", cls: "num-col", title: "Cohen's \u03ba" },
      { label: "\u0394Pol.", cls: "num-col", title: t("kpi_delta_pol") }
    ].forEach(function (col) {
      var th = mkEl("th", col.cls, col.label);
      if (col.title) th.title = col.title;
      hr.appendChild(th);
    });
    thead.appendChild(hr);
    tbl.appendChild(thead);

    var tbody = mkEl("tbody");
    filtered.forEach(function (r) {
      var isSelected = r.run_id === selectedSummary.run_id;
      var tr = mkEl(
        "tr",
        isSelected ? "row-selected ledger-row-clickable" : "ledger-row-clickable"
      );
      tr.addEventListener("click", function () {
        selectRun(r.run_id).catch(function () {});
      });

      var idTd = mkEl("td", "");
      var stack = mkEl("div", "ledger-id-stack");
      var idBtn = mkEl("button", "ledger-id-btn mono-wrap", r.run_id);
      idBtn.type = "button";
      idBtn.addEventListener("click", function (ev) {
        ev.stopPropagation();
        selectRun(r.run_id).catch(function () {});
      });
      stack.appendChild(idBtn);
      if (r.parent_run_id) {
        stack.appendChild(
          mkEl("span", "lineage-badge", t("lbl_parent", { id: r.parent_run_id }))
        );
      }
      idTd.appendChild(stack);
      tr.appendChild(idTd);

      var goalTd = mkEl("td", "ledger-goal-cell", r.goal || "\u2014");
      goalTd.title = r.goal || "";
      tr.appendChild(goalTd);

      var statusTd = mkEl("td", "");
      var isDone = String(r.status || "").toUpperCase() === "COMPLETED";
      statusTd.appendChild(
        mkEl("span", "status-pill" + (isDone ? " is-done" : ""), r.status)
      );
      tr.appendChild(statusTd);

      tr.appendChild(renderIrbFlagsCell(r.irb_flags));
      tr.appendChild(mkEl("td", "num-col", fmtNum(r.cohens_kappa, 3)));
      tr.appendChild(mkEl("td", "num-col", fmtSigned(r.delta_polarization, 4)));
      tbody.appendChild(tr);
    });
    tbl.appendChild(tbody);
    host.appendChild(tbl);
  }

  /* ------------------------------------------------------------------
   * View 2: Twin-World Observatory & Live Counterfactual Sandbox
   * ------------------------------------------------------------------ */

  function stanceTone(val) {
    var n = Number(val);
    if (!Number.isFinite(n) || Math.abs(n) < 0.05) return "is-neu";
    return n > 0 ? "is-pos" : "is-neg";
  }

  function renderDeliberationCards(sim, tick) {
    var host = document.getElementById("deliberation-host");
    if (!host) return;
    clearEl(host);
    var delib = sim && sim.deliberation;
    var turns = delib && Array.isArray(delib.turns) ? delib.turns : [];
    if (!turns.length) {
      host.className = "empty-state section-gap";
      host.textContent = t("empty_delib_sim");
      return;
    }

    var availableTicks = [];
    turns.forEach(function (turn) {
      if (availableTicks.indexOf(turn.tick) === -1) availableTicks.push(turn.tick);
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

    var baseTurns = turns.filter(function (turn) {
      return turn.tick === nearest && turn.world === "baseline";
    });
    var cfTurns = turns.filter(function (turn) {
      return turn.tick === nearest && turn.world === "counterfactual";
    });

    host.className = "section-gap";
    host.appendChild(
      mkEl(
        "div",
        "status-line",
        t("delib_snapshot_status", { nearest: nearest, tick: tick })
      )
    );

    var grid = mkEl("div", "delib-grid section-gap");

    function buildCol(title, cls, items) {
      var col = mkEl("div", "");
      col.appendChild(mkEl("div", "delib-col-title " + cls, title));
      if (!items.length) {
        col.appendChild(mkEl("div", "empty-state", t("empty_delib_tick")));
        return col;
      }
      items.slice(0, 4).forEach(function (item) {
        var card = mkEl("div", "delib-card " + cls);
        var meta = mkEl("div", "delib-meta");
        meta.appendChild(mkEl("span", "delib-persona", item.persona_label || item.agent_id));
        var rightMeta = mkEl("div", "actions-row");
        rightMeta.appendChild(
          mkEl(
            "span",
            "stance-pill " + stanceTone(item.opinion),
            fmtSigned(item.opinion, 2)
          )
        );
        rightMeta.appendChild(
          mkEl("span", "chip", item.primary_frame || "neutral")
        );
        meta.appendChild(rightMeta);
        card.appendChild(meta);
        card.appendChild(mkEl("div", "delib-utterance", item.utterance || ""));
        if (item.anchored_quote) {
          card.appendChild(mkEl("div", "delib-quote", "\u201c" + item.anchored_quote + "\u201d"));
        }
        col.appendChild(card);
      });
      return col;
    }

    grid.appendChild(buildCol(t("world_baseline"), "is-base", baseTurns));
    grid.appendChild(buildCol(t("world_counterfactual"), "is-cf", cfTurns));
    host.appendChild(grid);
  }

  function renderFrameSalience(sim) {
    var host = document.getElementById("salience-host");
    if (!host) return;
    clearEl(host);
    var delib = sim && sim.deliberation;
    var deltas = delib && delib.delta_frame_salience ? delib.delta_frame_salience : null;
    if (!deltas || !Object.keys(deltas).length) {
      host.className = "empty-state section-gap";
      host.textContent = t("empty_salience_sim");
      return;
    }

    host.className = "salience-list section-gap";
    var keys = Object.keys(deltas).sort(function (a, b) {
      return Math.abs(deltas[b]) - Math.abs(deltas[a]);
    });
    var maxAbs = 1;
    keys.forEach(function (k) {
      maxAbs = Math.max(maxAbs, Math.abs(Number(deltas[k]) || 0));
    });

    keys.forEach(function (codeId) {
      var val = Number(deltas[codeId]) || 0;
      var signCls = val > 0 ? "is-pos" : val < 0 ? "is-neg" : "";
      var row = mkEl("div", "salience-row");
      row.appendChild(mkEl("span", "salience-label", codeId));
      var track = mkEl("div", "salience-track");
      var fill = mkEl("div", "salience-fill " + (val >= 0 ? "is-pos" : "is-neg"));
      var pct = Math.min(100, Math.max(4, Math.round((Math.abs(val) / maxAbs) * 100)));
      fill.style.width = pct + "%";
      track.appendChild(fill);
      row.appendChild(track);
      row.appendChild(
        mkEl("span", "salience-val" + (signCls ? " " + signCls : ""), (val > 0 ? "+" : "") + val)
      );
      host.appendChild(row);
    });
  }

  function renderSimulationView(sim, sourceLabel) {
    state.lastSim = sim;
    state.lastSimSource = sourceLabel || null;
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

    var dPolNum = Number(sim && sim.delta_polarization);
    var dPolTone = Number.isFinite(dPolNum)
      ? (dPolNum < -0.0001 ? "pos" : dPolNum > 0.0001 ? "base" : "")
      : "";

    var srcChip = document.getElementById("preview-source-chip");
    if (srcChip) {
      if (sourceLabel) {
        srcChip.hidden = false;
        srcChip.textContent =
          sourceLabel === "Live Sandbox" ? t("lbl_live_sandbox") : sourceLabel;
      } else {
        srcChip.hidden = true;
      }
    }

    renderKpiCards(document.getElementById("preview-kpis"), [
      [t("kpi_dynamics"), methodLabel(sim.dynamics_model)],
      [t("kpi_strategy"), methodLabel(sim.intervention && sim.intervention.strategy)],
      [t("kpi_delta_pol"), fmtSigned(sim.delta_polarization, 4), dPolTone],
      [t("kpi_delta_mean"), fmtSigned(sim.delta_mean_opinion, 4)],
      [t("kpi_peak_div"), fmtNum(peakDiv, 4)],
      [t("kpi_cf_clusters"), clusters],
      [t("kpi_agents"), sim.agent_count !== undefined ? String(sim.agent_count) : "\u2014"]
    ]);

    var chartHost = document.getElementById("preview-chart");
    if (chartHost && window.AgoraCharts && window.AgoraCharts.renderTrajectoryChart) {
      state.trajHandle = window.AgoraCharts.renderTrajectoryChart(chartHost, sim, {
        svgId: "workbench-traj-svg",
        activeTick: lastTick,
        showControls: true,
        showExport: true,
        onTickChange: function (nextTick) {
          state.activeTick = nextTick;
          renderDeliberationCards(sim, nextTick);
        }
      });
    }

    renderDeliberationCards(sim, lastTick);
    renderFrameSalience(sim);

    var st = document.getElementById("preview-status");
    if (st) {
      var dispSrc =
        sourceLabel === "Live Sandbox" ? t("lbl_live_sandbox") : sourceLabel;
      st.textContent =
        (dispSrc ? dispSrc + " \u00b7 " : "") +
        (sim.summary || t("status_traj_ready"));
    }
  }

  async function runSandboxPreview() {
    var dsEl = document.getElementById("prev-dataset");
    if (!dsEl || !dsEl.value) return;
    var st = document.getElementById("preview-status");
    if (st) st.textContent = t("status_simulating");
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
      host.appendChild(mkEl("div", "empty-state", t("empty_inspector")));
      return;
    }

    var head = mkEl("div", "inspector-head");
    head.appendChild(mkEl("div", "inspector-title", node.label || node.node_id));
    head.appendChild(
      mkEl(
        "span",
        "chip " + (node.node_type === "actor" ? "chip-base" : "chip-cf"),
        node.node_type === "actor"
          ? t("lbl_node_actor")
          : node.node_type === "frame"
            ? t("lbl_node_frame")
            : node.node_type || "node"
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
      [t("m_mean_stance"), fmtSigned(node.mean_stance, 3)],
      [t("m_degree_cent"), fmtNum(node.degree_centrality, 3)],
      [t("m_incident_edges"), String(edges.length)],
      [t("m_node_weight"), fmtNum(node.weight, 2)]
    ];
    if (agent) {
      metricPairs = [
        [t("m_init_opinion"), fmtSigned(agent.initial_opinion, 3)],
        [t("m_bounded_conf"), fmtNum(agent.bounded_confidence, 3)],
        [t("m_conviction"), fmtNum(agent.conviction, 3)],
        [t("m_connections"), String(edges.length)]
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
      var metaRow = mkEl("div", "chip-row");
      metaRow.appendChild(
        mkEl("span", "chip chip-pos", t("lbl_persona_chip", { name: agent.persona_label }))
      );
      metaRow.appendChild(
        mkEl("span", "chip", t("lbl_doc_chip", { doc: agent.source_doc_id }))
      );
      host.appendChild(metaRow);
      if (agent.primary_frames && agent.primary_frames.length) {
        host.appendChild(mkEl("div", "inspector-sublabel", t("lbl_primary_frames")));
        var fRow = mkEl("div", "chip-row");
        agent.primary_frames.forEach(function (f) {
          fRow.appendChild(mkEl("span", "chip chip-cf", f));
        });
        host.appendChild(fRow);
      }
    }

    if (edges.length) {
      host.appendChild(mkEl("div", "inspector-sublabel", t("lbl_linked_edges")));
      var connRow = mkEl("div", "chip-row");
      edges.slice(0, 8).forEach(function (e) {
        var other = e.source === node.node_id ? e.target : e.source;
        connRow.appendChild(mkEl("span", "chip", other + " \u00b7 " + e.edge_type));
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

    host.appendChild(mkEl("div", "inspector-sublabel", t("lbl_quotes")));
    if (!quotes.length) {
      host.appendChild(mkEl("div", "empty-state", t("empty_quotes")));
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
    var countBadge = document.getElementById("roster-count-badge");

    if (!run || !run.graph || !(run.graph.nodes || []).length) {
      if (st) st.textContent = t("status_no_graph");
      if (countBadge) countBadge.hidden = true;
      if (chartHost) {
        clearEl(chartHost);
        chartHost.appendChild(
          mkEl("div", "empty-state", t("empty_network"))
        );
      }
      if (rosterHost) {
        clearEl(rosterHost);
        rosterHost.className = "agent-roster empty-state";
        rosterHost.textContent = t("empty_roster");
      }
      if (inspHost) {
        clearEl(inspHost);
        inspHost.appendChild(
          mkEl("div", "empty-state", t("empty_inspector"))
        );
      }
      state.netHandle = null;
      return;
    }

    var nodes = run.graph.nodes || [];
    var edges = run.graph.edges || [];
    var agents = Array.isArray(run.agents) ? run.agents : [];
    if (st) {
      st.textContent = t("status_network_loaded", {
        run: run.run_id,
        nodes: nodes.length,
        edges: edges.length,
        agents: agents.length
      });
    }
    if (countBadge) {
      countBadge.hidden = !agents.length;
      countBadge.textContent = t("badge_agents_count", { count: agents.length });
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

    if (rosterHost) {
      clearEl(rosterHost);
      if (!agents.length) {
        rosterHost.className = "agent-roster empty-state";
        rosterHost.textContent = t("empty_roster");
      } else {
        rosterHost.className = "agent-roster";
        agents.forEach(function (ag) {
          var card = mkEl("button", "agent-card");
          card.type = "button";
          card.setAttribute("data-agent-id", ag.agent_id);
          var topRow = mkEl("div", "agent-card-top");
          topRow.appendChild(mkEl("div", "agent-card-name", ag.persona_label || ag.agent_id));
          topRow.appendChild(
            mkEl(
              "span",
              "stance-pill " + stanceTone(ag.initial_opinion),
              fmtSigned(ag.initial_opinion, 2)
            )
          );
          card.appendChild(topRow);
          var leadFrame =
            ag.primary_frames && ag.primary_frames.length ? " \u00b7 " + ag.primary_frames[0] : "";
          card.appendChild(
            mkEl(
              "div",
              "agent-card-meta",
              "BC " +
                fmtNum(ag.bounded_confidence, 2) +
                " \u00b7 Conv " +
                fmtNum(ag.conviction, 2) +
                leadFrame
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
          rosterHost.appendChild(card);
        });
      }
    }

    renderNodeInspector(firstActor);
  }

  /* ------------------------------------------------------------------
   * View 4: Interactive IRR Adjudication Queue & Immutable Re-Sim
   * ------------------------------------------------------------------ */

  function appendHighlightedContext(container, fullText, annA, annB) {
    clearEl(container);
    var text = String(fullText || "");
    if (!text) {
      container.textContent = t("empty_doc_text");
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

  function updateAdjDraftBadge() {
    var badge = document.getElementById("adj-draft-badge");
    if (!badge) return;
    var cards = document.querySelectorAll("#adj-queue-host .adj-card[data-adj-state='draft']");
    var count = cards ? cards.length : 0;
    if (count > 0) {
      badge.hidden = false;
      badge.textContent = t("badge_unsaved_drafts", { count: count });
    } else {
      badge.hidden = true;
    }
  }

  function applyAdjFilter(mode) {
    if (mode) state.adjFilter = mode;
    var activeFilter = state.adjFilter || "all";
    document.querySelectorAll("#adj-filter-bar [data-adj-filter]").forEach(function (btn) {
      var match = btn.getAttribute("data-adj-filter") === activeFilter;
      btn.classList.toggle("active", match);
    });
    document.querySelectorAll("#adj-queue-host .adj-card").forEach(function (card) {
      var isDis = card.getAttribute("data-is-disagreement") === "1";
      var stVal = card.getAttribute("data-adj-state") || "pending";
      var show = true;
      if (activeFilter === "disagreement") {
        show = isDis;
      } else if (activeFilter === "pending") {
        show = stVal === "pending";
      } else if (activeFilter === "saved") {
        show = stVal === "saved" || stVal === "draft";
      }
      card.hidden = !show;
    });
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
          mkEl("div", "empty-state", t("empty_adj"))
        );
      }
      if (st) st.textContent = t("status_adj");
      updateAdjDraftBadge();
      return;
    }

    if (lineageEl && run.parent_run_id) {
      lineageEl.appendChild(
        mkEl("span", "lineage-badge", t("lbl_child_of", { parent: run.parent_run_id }))
      );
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
      [t("kpi_agreement"), irr.percent_agreement !== undefined ? (irr.percent_agreement * 100).toFixed(1) + "%" : "\u2014"],
      [t("kpi_review_items"), String(items.length)],
      [t("kpi_disagreements"), String(disagreementCount), disagreementCount > 0 ? "base" : ""],
      [t("kpi_adj_saved"), String(savedItems.length), savedItems.length > 0 ? "pos" : ""]
    ]);

    if (!queueHost) return;
    clearEl(queueHost);
    if (!items.length) {
      queueHost.appendChild(
        mkEl("div", "empty-state", t("empty_adj_run", { run: run.run_id }))
      );
      if (st) st.textContent = t("status_adj_none", { run: run.run_id });
      updateAdjDraftBadge();
      return;
    }

    if (st) {
      st.textContent = t("status_adj_loaded", {
        total: items.length,
        flagged: disagreementCount,
        saved: savedItems.length,
        run: run.run_id
      });
    }

    items.forEach(function (item) {
      var saved = savedMap[item.key] || null;
      var card = mkEl(
        "article",
        "adj-card " + (saved ? "is-adjudicated" : item.isDisagreement ? "is-disagreement" : "")
      );
      card.setAttribute("data-adj-key", item.key);
      card.setAttribute("data-is-disagreement", item.isDisagreement ? "1" : "0");
      card.setAttribute("data-adj-state", saved ? "saved" : "pending");

      var head = mkEl("div", "adj-card-head");
      head.appendChild(mkEl("div", "adj-card-title", item.doc_id + " \u00b7 " + item.code_id));
      var badges = mkEl("div", "actions-row");
      badges.appendChild(
        mkEl(
          "span",
          "chip " + (item.isDisagreement ? "chip-base" : "chip-pos"),
          item.isDisagreement ? t("badge_disagreement") : t("badge_agreement")
        )
      );
      var statusChip = mkEl(
        "span",
        "chip " + (saved ? "chip-pos" : ""),
        saved ? t("badge_saved", { decision: saved.decision }) : t("badge_pending")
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
        { label: t("lbl_coder_a"), ann: item.coder_a },
        { label: t("lbl_coder_b"), ann: item.coder_b }
      ].forEach(function (pair) {
        var box = mkEl("div", "coder-box");
        var boxHead = mkEl("div", "coder-box-head");
        boxHead.appendChild(mkEl("div", "coder-box-title", pair.label));
        if (pair.ann) {
          boxHead.appendChild(
            mkEl(
              "div",
              "coder-stance-meta",
              t("lbl_stance_conf", {
                stance: fmtSigned(pair.ann.stance, 2),
                conf: fmtNum(pair.ann.confidence, 2)
              })
            )
          );
        }
        box.appendChild(boxHead);
        if (!pair.ann) {
          box.appendChild(mkEl("div", "status-line", t("lbl_not_coded", { coder: pair.label })));
        } else {
          box.appendChild(mkEl("div", "delib-quote", "\u201c" + (pair.ann.quote || "") + "\u201d"));
          if (pair.ann.rationale) {
            box.appendChild(mkEl("div", "status-line", pair.ann.rationale));
          }
        }
        codersGrid.appendChild(box);
      });
      card.appendChild(codersGrid);

      var resBar = mkEl("div", "adj-resolution-bar");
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
      noteInput.placeholder = t("ph_adj_note");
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
        var btn = mkEl("button", "dec-btn", t(opt.labelKey));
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
          statusChip.textContent = t("badge_draft", { decision: opt.id });
          statusChip.className = "chip chip-cf";
          card.classList.add("is-adjudicated");
          card.setAttribute("data-adj-state", "draft");
          updateAdjDraftBadge();
        });
        decRow.appendChild(btn);
      });
      resBar.appendChild(decRow);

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
      var stanceField = mkEl("label", "field", t("lbl_resolved_stance"));
      stanceField.appendChild(stanceInput);
      var noteField = mkEl("label", "field", t("lbl_researcher_note"));
      noteField.appendChild(noteInput);
      inputsGrid.appendChild(stanceField);
      inputsGrid.appendChild(noteField);
      resBar.appendChild(inputsGrid);
      card.appendChild(resBar);

      queueHost.appendChild(card);
    });

    updateAdjDraftBadge();
    applyAdjFilter();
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
      badge.textContent = t("badge_ocr_count", { count: count });
      badge.title = t("badge_ocr_title", { count: count });
    } else {
      badge.hidden = true;
      badge.textContent = t("badge_ocr");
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
    state.rawWorkspace = health.workspace || "";
    if (wsEl) {
      wsEl.textContent = shortPath(health.workspace);
      wsEl.title = health.workspace || "";
    }
    var keyEl = document.getElementById("llm-key-label");
    state.hasLlmKey = Boolean(health.has_llm_key);
    if (keyEl) keyEl.textContent = state.hasLlmKey ? t("llm_configured") : t("llm_offline");

    var datasets = await apiJson("/api/datasets");
    state.datasets = datasets;
    populateDatasetSelects(datasets);
    renderDatasetsTable(datasets);
    syncSetupCorpusPill();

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

    document.querySelectorAll("#ledger-filter-bar [data-ledger-filter]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.ledgerFilter = btn.getAttribute("data-ledger-filter") || "all";
        document.querySelectorAll("#ledger-filter-bar [data-ledger-filter]").forEach(function (b) {
          b.classList.toggle("active", b === btn);
        });
        renderRunsTable(state.runs);
      });
    });

    var ledgerSearchEl = document.getElementById("ledger-search");
    if (ledgerSearchEl) {
      ledgerSearchEl.addEventListener("input", function () {
        state.ledgerQuery = ledgerSearchEl.value || "";
        renderRunsTable(state.runs);
      });
    }

    var runDsSel = document.getElementById("run-dataset");
    if (runDsSel) {
      runDsSel.addEventListener("change", syncSetupCorpusPill);
    }

    var launchBtn = document.getElementById("launch-run-btn");
    if (launchBtn) {
      launchBtn.addEventListener("click", async function () {
        var st = document.getElementById("run-status");
        var labelEl = launchBtn.querySelector("span") || launchBtn;
        var label = labelEl.textContent;
        launchBtn.disabled = true;
        launchBtn.setAttribute("aria-busy", "true");
        labelEl.textContent = "Running pipeline...";
        if (st) st.textContent = "Running verified 5-stage pipeline...";
        try {
          var goalEl = document.getElementById("run-goal");
          var warnNamesEl = document.getElementById("run-warn-names");
          var warnNamesOn = !!(warnNamesEl && warnNamesEl.checked);
          var redactNamesEl = document.getElementById("run-redact-names");
          var redactNamesOn = !!(redactNamesEl && redactNamesEl.checked);
          var payload = {
            goal: (goalEl && goalEl.value.trim()) || "Workbench pipeline study",
            dataset_id: state.fetchedTargetDir
              ? null
              : document.getElementById("run-dataset").value,
            target_directory: state.fetchedTargetDir || null,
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
          labelEl.textContent = label;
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

    document.querySelectorAll("#adj-filter-bar [data-adj-filter]").forEach(function (fBtn) {
      fBtn.addEventListener("click", function () {
        applyAdjFilter(fBtn.getAttribute("data-adj-filter") || "all");
      });
    });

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
          state.lastEval = rep;
          renderEvalReport(rep);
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
          state.lastAblation = abl;
          renderAblationReport(abl);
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
          state.lastScenarioCmp = cmp;
          renderScenarioComparison(cmp);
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
          state.lastRunsCmp = cmp;
          renderRunsComparison(cmp);
        } catch (err) {
          if (st) st.textContent = "Error: " + err.message;
        }
      });
    }
  }

  function dpolTone(val) {
    var n = Number(val);
    if (!Number.isFinite(n)) return "";
    return n < -0.0001 ? "pos" : n > 0.0001 ? "base" : "";
  }

  function renderEvalReport(rep) {
    if (!rep) return;
    var st = document.getElementById("eval-status");
    if (st) st.textContent = t("status_eval_done", { count: rep.num_docs });
    renderKpiCards(document.getElementById("eval-kpis"), [
      ["Macro F1", fmtNum(rep.macro_f1, 3), Number(rep.macro_f1) >= 0.85 ? "pos" : ""],
      ["Micro F1", fmtNum(rep.micro_f1, 3), Number(rep.micro_f1) >= 0.85 ? "pos" : ""],
      ["Cohen's \u03ba", fmtNum(rep.cohens_kappa, 3), Number(rep.cohens_kappa) >= 0.75 ? "pos" : ""],
      ["Krippendorff \u03b1", fmtNum(rep.krippendorffs_alpha, 3)],
      [t("kpi_stance_mae"), fmtNum(rep.stance_mae, 3)],
      [t("kpi_span_fidelity"), (rep.span_grounding_fidelity * 100).toFixed(1) + "%", "pos"]
    ]);

    var perHost = document.getElementById("eval-percode-host");
    if (perHost && rep.per_code_f1 && Object.keys(rep.per_code_f1).length) {
      clearEl(perHost);
      perHost.className = "table-wrap section-gap";
      var tbl = mkEl("table", "data-table");
      var thead = mkEl("thead");
      var hr = mkEl("tr");
      hr.appendChild(mkEl("th", "", t("col_code_id")));
      var scoreTh = mkEl("th", "", t("col_f1_score"));
      scoreTh.style.textAlign = "right";
      hr.appendChild(scoreTh);
      thead.appendChild(hr);
      tbl.appendChild(thead);
      var tbody = mkEl("tbody");
      Object.keys(rep.per_code_f1).forEach(function (cid) {
        var scoreVal = Number(rep.per_code_f1[cid]) || 0;
        var tr = mkEl("tr");
        tr.appendChild(mkEl("td", "", cid));
        var tdScore = mkEl("td", "");
        var cellWrap = mkEl("div", "f1-score-cell");
        var miniTrack = mkEl("div", "f1-mini-track");
        var miniFill = mkEl("div", "f1-mini-fill");
        miniFill.style.width = Math.max(0, Math.min(100, Math.round(scoreVal * 100))) + "%";
        miniTrack.appendChild(miniFill);
        cellWrap.appendChild(miniTrack);
        cellWrap.appendChild(mkEl("span", "", fmtNum(scoreVal, 3)));
        tdScore.appendChild(cellWrap);
        tr.appendChild(tdScore);
        tbody.appendChild(tr);
      });
      tbl.appendChild(tbody);
      perHost.appendChild(tbl);
    }
  }

  function renderAblationReport(abl) {
    if (!abl) return;
    var st = document.getElementById("ablation-status");
    if (st) st.textContent = t("status_abl_done", { count: abl.total_runs });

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
      [
        t("col_condition"),
        t("col_grounded"),
        t("col_topology"),
        t("kpi_dynamics"),
        t("col_mean_dpol"),
        "CI95"
      ].forEach(function (h) {
        hr.appendChild(mkEl("th", "", h));
      });
      thead.appendChild(hr);
      tbl.appendChild(thead);
      var tbody = mkEl("tbody");
      (abl.cells || []).forEach(function (c) {
        var tr = mkEl("tr");
        tr.appendChild(mkEl("td", "", c.condition_id));
        tr.appendChild(
          mkEl(
            "td",
            "",
            c.grounded ? t("val_yes") : t("val_no")
          )
        );
        tr.appendChild(mkEl("td", "", methodLabel(c.topology)));
        tr.appendChild(mkEl("td", "", methodLabel(c.dynamics_model)));
        tr.appendChild(mkEl("td", "", fmtSigned(c.mean_delta_polarization, 4)));
        tr.appendChild(mkEl("td", "", fmtNum(c.ci95_delta_polarization, 4)));
        tbody.appendChild(tr);
      });
      tbl.appendChild(tbody);
      host.appendChild(tbl);
    }
  }

  function renderScenarioComparison(cmp) {
    if (!cmp) return;
    var st = document.getElementById("compare-status");
    if (st) {
      st.textContent = t("status_cmp_done", {
        diff: fmtSigned(cmp.delta_polarization_diff, 4)
      });
    }
    var host = document.getElementById("compare-output");
    renderKpiCards(host, [
      [t("kpi_left_model"), methodLabel(cmp.left.dynamics_model)],
      [t("kpi_left_dpol"), fmtSigned(cmp.left.delta_polarization, 4), dpolTone(cmp.left.delta_polarization)],
      [t("kpi_right_model"), methodLabel(cmp.right.dynamics_model)],
      [t("kpi_right_dpol"), fmtSigned(cmp.right.delta_polarization, 4), dpolTone(cmp.right.delta_polarization)],
      [t("kpi_diff_rl"), fmtSigned(cmp.delta_polarization_diff, 4), dpolTone(cmp.delta_polarization_diff)]
    ]);
  }

  function renderRunsComparison(cmp) {
    if (!cmp) return;
    var st = document.getElementById("compare-runs-status");
    if (st) {
      st.textContent = t("status_cmp_runs_done", {
        count: cmp.runs.length,
        spread: fmtNum(cmp.delta_polarization_spread, 4)
      });
    }
    var host = document.getElementById("compare-runs-output");
    if (host) {
      clearEl(host);
      host.className = "table-wrap section-gap";
      var tbl = mkEl("table", "data-table");
      var thead = mkEl("thead");
      var hr = mkEl("tr");
      [t("col_run_id"), t("col_parent_run"), t("col_topology"), "Cohen's \u03ba", "\u0394Pol."].forEach(
        function (h, idx) {
          hr.appendChild(mkEl("th", idx >= 3 ? "num-col" : "", h));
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
        tr.appendChild(mkEl("td", "num-col", fmtNum(r.cohens_kappa, 3)));
        tr.appendChild(mkEl("td", "num-col", fmtSigned(r.delta_polarization, 4)));
        tbody.appendChild(tr);
      });
      tbl.appendChild(tbody);
      host.appendChild(tbl);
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
    btn_refresh: "Refresh",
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
    status_ready: "Offline deterministic.",
    title_param_deck: "Twin-World Parameter Deck",
    chk_auto_preview: "Auto-preview on change",
    btn_run_preview: "Run Twin-World Preview",
    btn_export_traj: "Export Trajectory SVG",
    status_preview: "Ready.",
    title_trajectory: "Twin-World Polarization Trajectory",
    empty_trajectory: "Run a preview or open a recorded run to view the polarization trajectory.",
    title_deliberation: "Paired Deliberation Cards",
    empty_deliberation: "Deliberation turns appear here after a simulation runs.",
    title_salience: "\u0394Frame Salience",
    empty_salience: "Frame salience shifts appear here after a simulation runs.",
    title_network: "Discourse Belief Network & Agent Inspector",
    btn_export_net: "Export Network SVG",
    status_network: "Select a run.",
    empty_network: "No discourse network loaded yet. Run or open a study in Studio.",
    empty_inspector: "Click any actor or frame node, or pick an agent below, to inspect parameters and source quotes.",
    title_roster: "Grounded Agent Roster",
    empty_roster: "No grounded agents loaded for the active run.",
    title_adjudication: "IRR Adjudication Queue & Immutable Re-Simulation",
    btn_save_adj: "Save Adjudications",
    btn_resim: "Re-compile & Re-simulate",
    hint_child_run: "Writes a new child run.",
    status_adj: "Select a run.",
    empty_adj: "No coding annotations loaded. Run or open a study to begin IRR adjudication.",
    title_eval: "Coding Evaluation Harness",
    btn_run_eval: "Run Offline Evaluation",
    status_eval: "F1 \u00b7 \u03ba \u00b7 \u03b1 \u00b7 span fidelity",
    title_ablation: "Ablation Study (95% CI & Matrix)",
    btn_run_ablation: "Run Multi-Seed Ablation",
    btn_export_ablation: "Export Ablation SVG",
    status_ablation: "Grounded vs. ungrounded sweep",
    empty_ablation: "Run an ablation study to view the 95% CI error-bar chart and heatmap.",
    title_compare_scenarios: "Side-by-Side Scenario Comparison",
    btn_compare_scenarios: "Compare Scenarios",
    status_compare_scenarios: "Ready.",
    title_compare_runs: "Run-vs-Run / Parent-vs-Child Comparison",
    btn_compare_runs: "Compare Stored Runs",
    status_compare_runs: "Pick two runs.",
    val_none: "none",
    val_yes: "yes",
    val_no: "no",
    llm_configured: "configured",
    llm_offline: "offline",
    opt_dataset_docs: "{id} ({count} docs)",
    run_child_tag: "[child of {parent}]",
    ds_default_desc: "Empirical CSS corpus.",
    ds_meta_line: "({count} documents, license: {license}{gold})",
    ds_gold_suffix: ", gold codes included",
    lbl_groups: "Groups:",
    lbl_codebook: "Codebook:",
    btn_load_runner: "Load in Runner",
    btn_open_sandbox: "Open in Sandbox",
    status_selected_dataset: "Selected dataset {id} for pipeline run.",
    empty_datasets: "No built-in datasets available.",
    col_dataset_id: "Dataset ID",
    col_domain: "Domain",
    col_docs: "Docs",
    col_license: "License",
    col_run_lineage: "Run ID & Lineage",
    col_goal: "Goal",
    col_status: "Status",
    col_flags: "Flags",
    col_topology: "Topology",
    col_inspect_export: "Inspect & Export",
    col_code_id: "Code ID",
    col_f1_score: "F1 Score",
    col_condition: "Condition",
    col_grounded: "Grounded",
    col_mean_dpol: "Mean \u0394Pol.",
    col_run_id: "Run ID",
    col_parent_run: "Parent Run",
    lbl_parent: "Parent: {id}",
    lbl_child_of: "Child of {parent}",
    btn_inspect: "Inspect",
    btn_network: "Network",
    btn_adjudicate: "Adjudicate",
    btn_export: "Export",
    irb_summary_title: "IRB ingest summary",
    irb_warn_on: "warn-names on",
    irb_redact_on: "redact-names on",
    irb_ocr_pdfs: "OCR fallback: {count} PDF(s)",
    irb_name_hits: "person-name-like hits: {count}",
    irb_quality_docs: "quality-flagged docs: {count}",
    irb_no_flags: "No IRB flags",
    irb_quality_signals: "Quality signals: {codes}",
    irb_sample_spans: "Sample spans",
    irb_by_doc: "By document",
    irb_doc_hits: "{doc}: {count} hit(s)",
    irb_no_doc_samples: "(no sample spans for this document)",
    btn_dl_candidates: "Download name candidates",
    empty_delib_sim: "No deliberation turns recorded for this simulation.",
    delib_snapshot_status: "Showing deliberation snapshot at tick {nearest} (active cursor: tick {tick})",
    empty_delib_tick: "No turns at this tick.",
    world_baseline: "Baseline World",
    world_counterfactual: "Counterfactual World",
    empty_salience_sim: "No frame salience shifts recorded for this simulation.",
    kpi_dynamics: "Dynamics",
    kpi_strategy: "Strategy",
    kpi_delta_pol: "\u0394Polarization",
    kpi_delta_mean: "\u0394Mean Opinion",
    kpi_peak_div: "Peak Divergence",
    kpi_cf_clusters: "CF Clusters",
    kpi_agents: "Agents",
    kpi_agreement: "% Agreement",
    kpi_review_items: "Review Items",
    kpi_disagreements: "Flagged Disagreements",
    kpi_adj_saved: "Adjudications Saved",
    kpi_stance_mae: "Stance MAE",
    kpi_span_fidelity: "Span Fidelity",
    kpi_left_model: "Left Model",
    kpi_left_dpol: "Left \u0394Pol.",
    kpi_right_model: "Right Model",
    kpi_right_dpol: "Right \u0394Pol.",
    kpi_diff_rl: "Diff (R \u2212 L)",
    m_mean_stance: "Mean Stance",
    m_degree_cent: "Degree Centrality",
    m_incident_edges: "Incident Edges",
    m_node_weight: "Node Weight",
    m_init_opinion: "Initial Opinion",
    m_bounded_conf: "Bounded Conf.",
    m_conviction: "Conviction",
    m_connections: "Connections",
    lbl_quotes: "Quotes",
    empty_quotes: "No verbatim quotes linked to this node.",
    status_no_graph: "No discourse graph available for the selected run.",
    status_network_loaded: "Run {run} \u2014 {nodes} nodes, {edges} edges, {agents} grounded agents.",
    empty_adj_run: "No dual-coder annotations found on disk for run {run}.",
    status_adj_none: "Run {run} has no annotation items to adjudicate.",
    status_adj_loaded: "Loaded {total} coded spans ({flagged} flagged, {saved} persisted) for run {run}.",
    badge_disagreement: "Disagreement / Review",
    badge_agreement: "Coder Agreement",
    badge_saved: "Saved: {decision}",
    badge_draft: "Draft: {decision}",
    badge_pending: "Pending",
    lbl_coder_a: "Coder A",
    lbl_coder_b: "Coder B",
    lbl_not_coded: "Not coded by {coder}.",
    lbl_stance_conf: "Stance: {stance} \u00b7 Conf: {conf}",
    ph_adj_note: "Adjudicator rationale note (optional)",
    lbl_resolved_stance: "Resolved Stance (-1..1)",
    lbl_researcher_note: "Researcher Note",
    dec_accept_coder_a: "Accept Coder A",
    dec_accept_coder_b: "Accept Coder B",
    dec_accept_both: "Accept Both",
    dec_reject: "Reject",
    dec_custom: "Custom Stance",
    badge_ocr_count: "OCR FALLBACK ({count})",
    badge_ocr_title: "{count} PDF(s) used Indra OCR because the embedded text layer was empty or near-empty",
    title_source_bundles: "Source bundles & public URL fetch",
    title_bundle_templates: "Source Bundle Templates",
    status_bundles_ready: "Snapshot-fetches into read-only local study folders.",
    empty_bundles: "Loading source bundles...",
    title_custom_bundle: "Add Custom Bundle or Local API Key",
    lbl_bundle_id: "Bundle ID",
    lbl_bundle_name: "Bundle Name",
    lbl_source_type: "Source Type",
    opt_direct_url: "Direct public URL",
    opt_openalex: "OpenAlex scholarly API",
    opt_govinfo: "GovInfo hearings API",
    opt_custom_json: "Custom JSON endpoint",
    lbl_api_key_env: "API Key Env (optional)",
    lbl_source_target: "Public URL or Search Query",
    lbl_reader: "Page Reader",
    opt_reader_local: "Local (stays on this machine)",
    reader_note_third_party: "This reader is a third-party service. It receives the page URL and its terms of use apply. Choose Local to keep everything on this machine.",
    btn_save_bundle: "Save Custom Bundle",
    lbl_secret_env: "Local API Key Name",
    lbl_secret_val: "API Key Value (local only)",
    btn_save_secret: "Save Local API Key",
    btn_fetch_bundle: "Activate & Fetch",
    btn_delete_bundle: "Delete",
    badge_builtin: "Built-in",
    badge_custom: "Custom",
    status_bundle_fetched: "Fetched {count} read-only file(s) \u2192 {dir}",
    status_secret_saved: "Configured keys: {keys}",
    btn_clear_fetched: "Use built-in dataset",
    title_selected_run: "Selected run",
    empty_selected_run: "Click any row in the ledger to inspect metrics and export artifacts.",
    lbl_live_sandbox: "Live Sandbox",
    status_traj_ready: "Trajectory ready.",
    status_simulating: "Simulating twin worlds...",
    lbl_node_actor: "Actor",
    lbl_node_frame: "Frame",
    lbl_persona_chip: "Persona: {name}",
    lbl_doc_chip: "Doc: {doc}",
    lbl_primary_frames: "Primary Frames",
    badge_agents_count: "{count} agents",
    empty_doc_text: "(Corpus document text unavailable.)",
    badge_unsaved_drafts: "{count} unsaved",
    flt_adj_all: "All",
    flt_adj_disagreements: "Disagreements",
    flt_adj_pending: "Pending",
    flt_adj_saved: "Saved",
    status_eval_done: "Evaluation persisted ({count} docs).",
    status_abl_done: "Completed {count} ablation runs.",
    status_cmp_done: "\u0394Polarization diff (Right \u2212 Left): {diff}",
    status_cmp_runs_done: "Compared {count} runs (\u0394Pol spread: {spread}).",
    flt_ledger_all: "All",
    flt_ledger_lineage: "Lineage",
    flt_ledger_flagged: "Flagged",
    ph_ledger_search: "Search runs...",
    empty_ledger_filter: "No runs match the current filter or search query.",
    pill_fetched_target: "Snapshot: {dir}",
    notice_using_snapshot: "Target folder: {dir}",
    btn_open_setup: "Open Study Setup",
    btn_bundle_active: "Snapshot Active",
    status_bundle_saved: "Saved custom bundle {id}.",
    status_bundle_fetching: "Fetching {name}...",
    bnd_name_municipal_ai_governance: "Municipal AI Governance Starter",
    bnd_desc_municipal_ai_governance: "Zero-key starter pairing OpenAlex municipal AI governance literature with customizable public hearing URLs.",
    bnd_name_us_federal_hearings: "US Federal Hearings (GovInfo)",
    bnd_desc_us_federal_hearings: "Congressional hearing summaries via GovInfo API. Works with DEMO_KEY or your own free GOVINFO_API_KEY.",
    bnd_name_open_literature_starter: "OpenAlex Literature Starter",
    bnd_desc_open_literature_starter: "Zero-key open scholarly works bundle for codebook background and framing references.",
    lbl_linked_edges: "Linked Edges"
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
    btn_refresh: "\u5237\u65b0",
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
    status_ready: "\u672c\u5730\u79bb\u7ebf\u53ef\u590d\u73b0\u3002",
    title_param_deck: "\u5e73\u884c\u4e16\u754c\u53c2\u6570\u53f0",
    chk_auto_preview: "\u6539\u53c2\u6570\u65f6\u81ea\u52a8\u9884\u6f14",
    btn_run_preview: "\u8fd0\u884c\u5e73\u884c\u4e16\u754c\u9884\u6f14",
    btn_export_traj: "\u5bfc\u51fa\u8f68\u8ff9 SVG",
    status_preview: "\u5df2\u5c31\u7eea\u3002",
    title_trajectory: "\u5e73\u884c\u4e16\u754c\u6781\u5316\u8f68\u8ff9",
    empty_trajectory: "\u8fd0\u884c\u9884\u6f14\u6216\u6253\u5f00\u4e00\u6761\u5386\u53f2\u8bb0\u5f55\uff0c\u5373\u53ef\u67e5\u770b\u6781\u5316\u8f68\u8ff9\u56fe\u3002",
    title_deliberation: "\u5bf9\u7167\u534f\u5546\u53d1\u8a00\u5361",
    empty_deliberation: "\u5b8c\u6210\u4e00\u6b21\u63a8\u6f14\u540e\uff0c\u8fd9\u91cc\u4f1a\u663e\u793a\u667a\u80fd\u4f53\u7684\u5bf9\u7167\u53d1\u8a00\u3002",
    title_salience: "\u6846\u67b6\u663e\u8457\u5ea6\u53d8\u5316 (\u0394)",
    empty_salience: "\u5b8c\u6210\u4e00\u6b21\u63a8\u6f14\u540e\uff0c\u8fd9\u91cc\u4f1a\u663e\u793a\u5404\u8bdd\u8bed\u6846\u67b6\u7684\u6743\u91cd\u53d8\u5316\u3002",
    title_network: "\u8bdd\u8bed\u4fe1\u5ff5\u7f51\u7edc\u4e0e\u667a\u80fd\u4f53\u68c0\u67e5\u5668",
    btn_export_net: "\u5bfc\u51fa\u7f51\u7edc SVG",
    status_network: "\u8bf7\u9009\u62e9\u8fd0\u884c\u3002",
    empty_network: "\u5c1a\u672a\u52a0\u8f7d\u8bdd\u8bed\u7f51\u7edc\u3002\u8bf7\u5148\u5728\u5de5\u4f5c\u53f0\u8fd0\u884c\u6216\u6253\u5f00\u4e00\u9879\u7814\u7a76\u3002",
    empty_inspector: "\u70b9\u51fb\u56fe\u4e2d\u7684\u53d1\u8a00\u8005\u6216\u6846\u67b6\u8282\u70b9\uff0c\u6216\u5728\u4e0b\u65b9\u9009\u62e9\u667a\u80fd\u4f53\uff0c\u67e5\u770b\u53c2\u6570\u4e0e\u539f\u8bdd\u5f15\u7528\u3002",
    title_roster: "\u5b9e\u8bc1\u667a\u80fd\u4f53\u540d\u5355",
    empty_roster: "\u5f53\u524d\u8fd0\u884c\u6ca1\u6709\u52a0\u8f7d\u667a\u80fd\u4f53\u3002",
    title_adjudication: "\u7f16\u7801\u4e00\u81f4\u6027\u88c1\u5b9a\u4e0e\u4e0d\u53ef\u53d8\u91cd\u8dd1",
    btn_save_adj: "\u4fdd\u5b58\u88c1\u5b9a\u7ed3\u679c",
    btn_resim: "\u91cd\u65b0\u7f16\u8bd1\u5e76\u91cd\u8dd1",
    hint_child_run: "\u4f1a\u751f\u6210\u65b0\u7684\u5b50\u8fd0\u884c\u3002",
    status_adj: "\u8bf7\u9009\u62e9\u8fd0\u884c\u3002",
    empty_adj: "\u5c1a\u672a\u52a0\u8f7d\u7f16\u7801\u6807\u6ce8\u3002\u8bf7\u5148\u8fd0\u884c\u6216\u6253\u5f00\u4e00\u9879\u7814\u7a76\u3002",
    title_eval: "\u7f16\u7801\u8d28\u91cf\u8bc4\u4f30",
    btn_run_eval: "\u8fd0\u884c\u79bb\u7ebf\u8bc4\u4f30",
    status_eval: "F1 \u00b7 \u03ba \u00b7 \u03b1 \u00b7 \u6eaf\u6e90\u7387",
    title_ablation: "\u6d88\u878d\u5b9e\u9a8c\uff0895% \u7f6e\u4fe1\u533a\u95f4\u4e0e\u77e9\u9635\uff09",
    btn_run_ablation: "\u8fd0\u884c\u591a\u79cd\u5b50\u6d88\u878d",
    btn_export_ablation: "\u5bfc\u51fa\u6d88\u878d\u56fe SVG",
    status_ablation: "\u951a\u5b9a\u4e0e\u975e\u951a\u5b9a\u5bf9\u6bd4",
    empty_ablation: "\u8fd0\u884c\u6d88\u878d\u5b9e\u9a8c\u540e\uff0c\u8fd9\u91cc\u4f1a\u663e\u793a 95% \u7f6e\u4fe1\u533a\u95f4\u8bef\u5dee\u68d2\u56fe\u548c\u70ed\u529b\u56fe\u3002",
    title_compare_scenarios: "\u53cc\u65b9\u6848\u5e76\u6392\u5bf9\u6bd4",
    btn_compare_scenarios: "\u5bf9\u6bd4\u65b9\u6848",
    status_compare_scenarios: "\u5df2\u5c31\u7eea\u3002",
    title_compare_runs: "\u5386\u53f2\u8fd0\u884c / \u7236\u5b50\u8fd0\u884c\u5bf9\u6bd4",
    btn_compare_runs: "\u5bf9\u6bd4\u5df2\u5b58\u8fd0\u884c",
    status_compare_runs: "\u8bf7\u9009\u62e9\u4e24\u6761\u8fd0\u884c\u3002",
    val_none: "\u65e0",
    val_yes: "\u662f",
    val_no: "\u5426",
    llm_configured: "\u5df2\u914d\u7f6e",
    llm_offline: "\u79bb\u7ebf",
    opt_dataset_docs: "{id}\uff08{count} \u7bc7\u6587\u6863\uff09",
    run_child_tag: "[\u7236\u8fd0\u884c {parent}]",
    ds_default_desc: "\u5b9e\u8bc1\u8ba1\u7b97\u793e\u4f1a\u79d1\u5b66\u8bed\u6599\u3002",
    ds_meta_line: "\uff08{count} \u7bc7\u6587\u6863\uff0c\u534f\u8bae {license}{gold}\uff09",
    ds_gold_suffix: "\uff0c\u542b\u6807\u51c6\u7f16\u7801",
    lbl_groups: "\u53d1\u8a00\u7fa4\u4f53\uff1a",
    lbl_codebook: "\u7f16\u7801\u8868\uff1a",
    btn_load_runner: "\u8f7d\u5165\u8fd0\u884c\u5668",
    btn_open_sandbox: "\u5728\u6c99\u76d2\u6253\u5f00",
    status_selected_dataset: "\u5df2\u9009\u62e9\u6570\u636e\u96c6 {id} \u7528\u4e8e\u6d41\u6c34\u7ebf\u8fd0\u884c\u3002",
    empty_datasets: "\u6682\u65e0\u53ef\u7528\u7684\u5185\u7f6e\u6570\u636e\u96c6\u3002",
    col_dataset_id: "\u6570\u636e\u96c6 ID",
    col_domain: "\u7814\u7a76\u9886\u57df",
    col_docs: "\u6587\u6863\u6570",
    col_license: "\u534f\u8bae",
    col_run_lineage: "\u8fd0\u884c ID \u4e0e\u8c31\u7cfb",
    col_goal: "\u7814\u7a76\u76ee\u6807",
    col_status: "\u72b6\u6001",
    col_flags: "\u6807\u8bb0",
    col_topology: "\u7f51\u7edc\u7ed3\u6784",
    col_inspect_export: "\u67e5\u770b\u4e0e\u5bfc\u51fa",
    col_code_id: "\u7f16\u7801 ID",
    col_f1_score: "F1 \u5206\u6570",
    col_condition: "\u5b9e\u9a8c\u6761\u4ef6",
    col_grounded: "\u5b9e\u8bc1\u951a\u5b9a",
    col_mean_dpol: "\u5e73\u5747 \u0394\u6781\u5316",
    col_run_id: "\u8fd0\u884c ID",
    col_parent_run: "\u7236\u8fd0\u884c",
    lbl_parent: "\u7236\u8fd0\u884c\uff1a{id}",
    lbl_child_of: "\u6d3e\u751f\u81ea {parent}",
    btn_inspect: "\u67e5\u770b",
    btn_network: "\u7f51\u7edc",
    btn_adjudicate: "\u88c1\u5b9a",
    btn_export: "\u5bfc\u51fa",
    irb_summary_title: "IRB \u6444\u5165\u6458\u8981",
    irb_warn_on: "\u5df2\u5f00\u542f\u59d3\u540d\u9884\u8b66",
    irb_redact_on: "\u5df2\u5f00\u542f\u59d3\u540d\u8131\u654f",
    irb_ocr_pdfs: "OCR \u8865\u5168\uff1a{count} \u4efd PDF",
    irb_name_hits: "\u7591\u4f3c\u59d3\u540d\u547d\u4e2d\uff1a{count}",
    irb_quality_docs: "\u8d28\u91cf\u6807\u8bb0\u6587\u6863\uff1a{count}",
    irb_no_flags: "\u65e0 IRB \u6807\u8bb0",
    irb_quality_signals: "\u8d28\u91cf\u4fe1\u53f7\uff1a{codes}",
    irb_sample_spans: "\u6837\u672c\u7247\u6bb5",
    irb_by_doc: "\u6309\u6587\u6863\u5c55\u5f00",
    irb_doc_hits: "{doc}\uff1a{count} \u5904\u547d\u4e2d",
    irb_no_doc_samples: "\uff08\u8be5\u6587\u6863\u65e0\u6837\u672c\u7247\u6bb5\uff09",
    btn_dl_candidates: "\u4e0b\u8f7d\u59d3\u540d\u5019\u9009\u8868",
    empty_delib_sim: "\u672c\u6b21\u63a8\u6f14\u6ca1\u6709\u8bb0\u5f55\u534f\u5546\u53d1\u8a00\u3002",
    delib_snapshot_status: "\u5f53\u524d\u5c55\u793a\u7b2c {nearest} \u6b65\u534f\u5546\u5feb\u7167\uff08\u65f6\u95f4\u8f74\u4f4d\u7f6e\uff1a\u7b2c {tick} \u6b65\uff09",
    empty_delib_tick: "\u8be5\u65f6\u95f4\u6b65\u65e0\u53d1\u8a00\u3002",
    world_baseline: "\u57fa\u7ebf\u4e16\u754c",
    world_counterfactual: "\u53cd\u4e8b\u5b9e\u4e16\u754c",
    empty_salience_sim: "\u672c\u6b21\u63a8\u6f14\u6ca1\u6709\u8bb0\u5f55\u6846\u67b6\u663e\u8457\u5ea6\u53d8\u5316\u3002",
    kpi_dynamics: "\u6f14\u5316\u6a21\u578b",
    kpi_strategy: "\u5e72\u9884\u7b56\u7565",
    kpi_delta_pol: "\u0394\u6781\u5316\u5ea6",
    kpi_delta_mean: "\u0394\u89c2\u70b9\u5747\u503c",
    kpi_peak_div: "\u5cf0\u503c\u5206\u5316",
    kpi_cf_clusters: "\u53cd\u4e8b\u5b9e\u805a\u7c7b",
    kpi_agents: "\u667a\u80fd\u4f53\u6570",
    kpi_agreement: "\u4e00\u81f4\u7387",
    kpi_review_items: "\u5f85\u5ba1\u6761\u76ee",
    kpi_disagreements: "\u5206\u6b67\u6807\u8bb0",
    kpi_adj_saved: "\u5df2\u4fdd\u5b58\u88c1\u5b9a",
    kpi_stance_mae: "\u7acb\u573a MAE",
    kpi_span_fidelity: "\u539f\u6587\u6eaf\u6e90\u7387",
    kpi_left_model: "\u5de6\u4fa7\u6a21\u578b",
    kpi_left_dpol: "\u5de6\u4fa7 \u0394\u6781\u5316",
    kpi_right_model: "\u53f3\u4fa7\u6a21\u578b",
    kpi_right_dpol: "\u53f3\u4fa7 \u0394\u6781\u5316",
    kpi_diff_rl: "\u5dee\u503c (\u53f3 \u2212 \u5de6)",
    m_mean_stance: "\u5e73\u5747\u7acb\u573a",
    m_degree_cent: "\u5ea6\u4e2d\u5fc3\u6027",
    m_incident_edges: "\u5173\u8054\u8fb9\u6570",
    m_node_weight: "\u8282\u70b9\u6743\u91cd",
    m_init_opinion: "\u521d\u59cb\u89c2\u70b9",
    m_bounded_conf: "\u6709\u754c\u4fe1\u4efb",
    m_conviction: "\u56fa\u6267\u5ea6",
    m_connections: "\u8fde\u63a5\u6570",
    lbl_quotes: "\u539f\u8bdd\u5f15\u7528",
    empty_quotes: "\u8be5\u8282\u70b9\u6682\u65e0\u5173\u8054\u539f\u8bdd\u3002",
    status_no_graph: "\u5f53\u524d\u8fd0\u884c\u6ca1\u6709\u8bdd\u8bed\u7f51\u7edc\u56fe\u3002",
    status_network_loaded: "\u8fd0\u884c {run}\uff1a{nodes} \u4e2a\u8282\u70b9\uff0c{edges} \u6761\u8fb9\uff0c{agents} \u4e2a\u5b9e\u8bc1\u667a\u80fd\u4f53\u3002",
    empty_adj_run: "\u8fd0\u884c {run} \u672a\u627e\u5230\u53cc\u7f16\u7801\u5458\u6807\u6ce8\u3002",
    status_adj_none: "\u8fd0\u884c {run} \u6ca1\u6709\u5f85\u88c1\u5b9a\u6761\u76ee\u3002",
    status_adj_loaded: "\u5df2\u52a0\u8f7d\u8fd0\u884c {run} \u7684 {total} \u6761\u6807\u6ce8\uff08{flagged} \u6761\u5206\u6b67\uff0c{saved} \u6761\u5df2\u4fdd\u5b58\uff09\u3002",
    badge_disagreement: "\u5206\u6b67 / \u5f85\u5ba1",
    badge_agreement: "\u7f16\u7801\u4e00\u81f4",
    badge_saved: "\u5df2\u4fdd\u5b58\uff1a{decision}",
    badge_draft: "\u8349\u7a3f\uff1a{decision}",
    badge_pending: "\u5f85\u88c1\u5b9a",
    lbl_coder_a: "\u7f16\u7801\u5458 A",
    lbl_coder_b: "\u7f16\u7801\u5458 B",
    lbl_not_coded: "{coder} \u672a\u6807\u6ce8\u3002",
    lbl_stance_conf: "\u7acb\u573a\uff1a{stance} \u00b7 \u7f6e\u4fe1\u5ea6\uff1a{conf}",
    ph_adj_note: "\u88c1\u5b9a\u7406\u7531\u5907\u6ce8\uff08\u53ef\u9009\uff09",
    lbl_resolved_stance: "\u88c1\u5b9a\u7acb\u573a (-1..1)",
    lbl_researcher_note: "\u7814\u7a76\u8005\u5907\u6ce8",
    dec_accept_coder_a: "\u91c7\u7eb3\u7f16\u7801\u5458 A",
    dec_accept_coder_b: "\u91c7\u7eb3\u7f16\u7801\u5458 B",
    dec_accept_both: "\u540c\u65f6\u91c7\u7eb3",
    dec_reject: "\u62d2\u7edd\u6807\u6ce8",
    dec_custom: "\u81ea\u5b9a\u4e49\u7acb\u573a",
    badge_ocr_count: "OCR \u8865\u5168 ({count})",
    badge_ocr_title: "\u5171 {count} \u4efd PDF \u56e0\u5185\u5d4c\u6587\u672c\u5c42\u4e3a\u7a7a\u800c\u542f\u7528\u4e86 Indra OCR",
    title_source_bundles: "\u8bed\u6599\u6a21\u677f\u5305\u4e0e\u516c\u5f00\u94fe\u63a5\u62c9\u53d6",
    title_bundle_templates: "\u8bed\u6599\u6e90\u6a21\u677f\u5305",
    status_bundles_ready: "\u5feb\u7167\u62c9\u53d6\u5230\u672c\u5730\u53ea\u8bfb\u7814\u7a76\u6587\u4ef6\u5939\u3002",
    empty_bundles: "\u6b63\u5728\u52a0\u8f7d\u8bed\u6599\u6a21\u677f\u5305...",
    title_custom_bundle: "\u65b0\u5efa\u81ea\u5b9a\u4e49\u6a21\u677f\u6216\u672c\u5730 API Key",
    lbl_bundle_id: "\u6a21\u677f ID",
    lbl_bundle_name: "\u6a21\u677f\u540d\u79f0",
    lbl_source_type: "\u6570\u636e\u6e90\u7c7b\u578b",
    opt_direct_url: "\u516c\u5f00\u6587\u6863\u76f4\u94fe",
    opt_openalex: "OpenAlex \u5b66\u672f\u63a5\u53e3",
    opt_govinfo: "GovInfo \u542c\u8bc1\u4f1a\u63a5\u53e3",
    opt_custom_json: "\u81ea\u5b9a\u4e49 JSON \u63a5\u53e3",
    lbl_api_key_env: "API Key \u73af\u5883\u53d8\u91cf\u540d\uff08\u53ef\u9009\uff09",
    lbl_source_target: "\u516c\u5f00\u7f51\u5740\u6216\u68c0\u7d22\u5173\u952e\u8bcd",
    lbl_reader: "\u7f51\u9875\u8bfb\u53d6\u65b9\u5f0f",
    opt_reader_local: "\u672c\u5730\uff08\u4e0d\u79bb\u5f00\u672c\u673a\uff09",
    reader_note_third_party: "\u8be5\u8bfb\u53d6\u65b9\u5f0f\u662f\u7b2c\u4e09\u65b9\u670d\u52a1\uff0c\u4f1a\u6536\u5230\u9875\u9762\u7f51\u5740\uff0c\u5e76\u9002\u7528\u5176\u4f7f\u7528\u6761\u6b3e\u3002\u9009\u62e9\u201c\u672c\u5730\u201d\u53ef\u8ba9\u4e00\u5207\u7559\u5728\u672c\u673a\u3002",
    btn_save_bundle: "\u4fdd\u5b58\u81ea\u5b9a\u4e49\u6a21\u677f",
    lbl_secret_env: "\u672c\u5730 API Key \u540d\u79f0",
    lbl_secret_val: "API Key \u503c\uff08\u4ec5\u5b58\u672c\u673a\uff09",
    btn_save_secret: "\u4fdd\u5b58\u672c\u5730 Key",
    btn_fetch_bundle: "\u6fc0\u6d3b\u5e76\u62c9\u53d6",
    btn_delete_bundle: "\u5220\u9664",
    badge_builtin: "\u5185\u7f6e",
    badge_custom: "\u81ea\u5b9a\u4e49",
    status_bundle_fetched: "\u5df2\u62c9\u53d6 {count} \u4efd\u53ea\u8bfb\u6587\u4ef6 \u2192 {dir}",
    status_secret_saved: "\u5df2\u914d\u7f6e\u7684 Key\uff1a{keys}",
    btn_clear_fetched: "\u5207\u56de\u5185\u7f6e\u6570\u636e\u96c6",
    title_selected_run: "\u5f53\u524d\u9009\u4e2d\u8fd0\u884c",
    empty_selected_run: "\u70b9\u51fb\u5de6\u4fa7\u8d26\u672c\u4efb\u610f\u4e00\u884c\uff0c\u5373\u53ef\u67e5\u770b\u6307\u6807\u5e76\u5bfc\u51fa\u4ea7\u7269\u3002",
    lbl_live_sandbox: "\u5b9e\u65f6\u6c99\u76d2",
    status_traj_ready: "\u8f68\u8ff9\u5df2\u5c31\u7eea\u3002",
    status_simulating: "\u6b63\u5728\u63a8\u6f14\u5e73\u884c\u4e16\u754c...",
    lbl_node_actor: "\u53d1\u8a00\u8005",
    lbl_node_frame: "\u8bdd\u8bed\u6846\u67b6",
    lbl_persona_chip: "\u89d2\u8272\uff1a{name}",
    lbl_doc_chip: "\u6587\u6863\uff1a{doc}",
    lbl_primary_frames: "\u4e3b\u5bfc\u6846\u67b6",
    badge_agents_count: "{count} \u4e2a\u667a\u80fd\u4f53",
    empty_doc_text: "\uff08\u6682\u65e0\u8bed\u6599\u6b63\u6587\uff09",
    badge_unsaved_drafts: "{count} \u6761\u672a\u4fdd\u5b58",
    flt_adj_all: "\u5168\u90e8",
    flt_adj_disagreements: "\u4ec5\u770b\u5206\u6b67",
    flt_adj_pending: "\u5f85\u88c1\u5b9a",
    flt_adj_saved: "\u5df2\u88c1\u5b9a",
    status_eval_done: "\u5df2\u5b8c\u6210\u5e76\u4fdd\u5b58\u8bc4\u4f30\uff08{count} \u7bc7\u6587\u6863\uff09\u3002",
    status_abl_done: "\u5df2\u5b8c\u6210 {count} \u6b21\u6d88\u878d\u8fd0\u884c\u3002",
    status_cmp_done: "\u0394\u6781\u5316\u5dee\u503c\uff08\u53f3 \u2212 \u5de6\uff09\uff1a{diff}",
    status_cmp_runs_done: "\u5df2\u5bf9\u6bd4 {count} \u6761\u8fd0\u884c\uff08\u0394\u6781\u5316\u8de8\u5ea6\uff1a{spread}\uff09\u3002",
    flt_ledger_all: "\u5168\u90e8",
    flt_ledger_lineage: "\u5b50\u8fd0\u884c",
    flt_ledger_flagged: "\u542b\u6807\u8bb0",
    ph_ledger_search: "\u641c\u7d22\u8fd0\u884c...",
    empty_ledger_filter: "\u6ca1\u6709\u5339\u914d\u5f53\u524d\u7b5b\u9009\u6216\u641c\u7d22\u8bcd\u7684\u8fd0\u884c\u8bb0\u5f55\u3002",
    pill_fetched_target: "\u5feb\u7167\uff1a{dir}",
    notice_using_snapshot: "\u76ee\u6807\u76ee\u5f55\uff1a{dir}",
    btn_open_setup: "\u5c55\u5f00\u7814\u7a76\u914d\u7f6e",
    btn_bundle_active: "\u5feb\u7167\u5df2\u6fc0\u6d3b",
    status_bundle_saved: "\u5df2\u4fdd\u5b58\u81ea\u5b9a\u4e49\u6a21\u677f {id}\u3002",
    status_bundle_fetching: "\u6b63\u5728\u62c9\u53d6 {name}...",
    bnd_name_municipal_ai_governance: "\u5e02\u653f AI \u6cbb\u7406\u5165\u95e8\u5305",
    bnd_desc_municipal_ai_governance: "\u514d Key \u5165\u95e8\u8bed\u6599\u5305\uff0c\u7ec4\u5408 OpenAlex \u5e02\u653f AI \u6cbb\u7406\u6587\u732e\u4e0e\u53ef\u5b9a\u5236\u516c\u5f00\u542c\u8bc1\u4f1a\u94fe\u63a5\u3002",
    bnd_name_us_federal_hearings: "\u7f8e\u56fd\u8054\u90a6\u542c\u8bc1\u4f1a (GovInfo)",
    bnd_desc_us_federal_hearings: "\u901a\u8fc7 GovInfo \u63a5\u53e3\u62c9\u53d6\u56fd\u4f1a\u542c\u8bc1\u4f1a\u6458\u8981\uff0c\u652f\u6301 DEMO_KEY \u6216\u81ea\u6709\u514d\u8d39 GOVINFO_API_KEY\u3002",
    bnd_name_open_literature_starter: "OpenAlex \u5f00\u653e\u6587\u732e\u5165\u95e8\u5305",
    bnd_desc_open_literature_starter: "\u514d Key \u5f00\u653e\u5b66\u672f\u6587\u732e\u5305\uff0c\u7528\u4e8e\u7f16\u7801\u8868\u80cc\u666f\u68b3\u7406\u4e0e\u8bdd\u8bed\u6846\u67b6\u53c2\u7167\u3002",
    lbl_linked_edges: "\u5173\u8054\u8fb9"
  };

  function lockDarkTheme() {
    document.documentElement.setAttribute("data-theme", "dark");
    if (window.AgoraCharts && window.AgoraCharts.applyTheme) {
      window.AgoraCharts.applyTheme("dark");
    }
  }

  function rerenderActiveViews() {
    var keyEl = document.getElementById("llm-key-label");
    if (keyEl && state.hasLlmKey !== null) {
      keyEl.textContent = state.hasLlmKey ? t("llm_configured") : t("llm_offline");
    }
    var wsEl = document.getElementById("workspace-label");
    if (wsEl && state.rawWorkspace) {
      wsEl.textContent = shortPath(state.rawWorkspace);
      wsEl.title = state.rawWorkspace;
    }
    var searchEl = document.getElementById("ledger-search");
    if (searchEl) {
      searchEl.placeholder = t("ph_ledger_search");
      searchEl.setAttribute("aria-label", t("ph_ledger_search"));
    }
    updateTopbarActiveRun(state.activeRun);
    updateOcrBadge(state.activeRun);
    if (state.datasets.length) {
      populateDatasetSelects(state.datasets);
      renderDatasetsTable(state.datasets);
    }
    syncSetupCorpusPill();
    populateRunSelects(state.runs);
    renderRunsTable(state.runs);
    renderIrbPanel(state.activeRun);
    renderSourceBundles();
    if (state.lastSim) {
      renderSimulationView(state.lastSim, state.lastSimSource);
    }
    if (state.lastEval) {
      renderEvalReport(state.lastEval);
    }
    if (state.lastAblation) {
      renderAblationReport(state.lastAblation);
    }
    if (state.lastScenarioCmp) {
      renderScenarioComparison(state.lastScenarioCmp);
    }
    if (state.lastRunsCmp) {
      renderRunsComparison(state.lastRunsCmp);
    }
    if (state.activeRun) {
      renderNetworkView(state.activeRun);
      var draftSnapshot = Object.keys(state.adjDrafts).map(function (k) {
        return state.adjDrafts[k];
      });
      var savedList = Array.isArray(state.activeRun.adjudications)
        ? state.activeRun.adjudications
        : [];
      renderAdjudicationView(
        state.activeRun,
        draftSnapshot.length ? draftSnapshot : savedList
      );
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
    rerenderActiveViews();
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
  }

  function renderFetchedDirBanner() {
    var banner = document.getElementById("fetched-dir-banner");
    if (!banner) return;
    clearEl(banner);
    if (!state.fetchedTargetDir) {
      banner.hidden = true;
      return;
    }
    banner.hidden = false;
    var msg = mkEl(
      "span",
      "mono-wrap",
      t("status_bundle_fetched", {
        count: state.lastFetchedCount || 0,
        dir: shortPath(state.fetchedTargetDir)
      })
    );
    msg.title = state.fetchedTargetDir;
    banner.appendChild(msg);

    var actRow = mkEl("div", "actions-row");
    var openBtn = mkEl("button", "btn-sm btn-sm-accent", t("btn_open_setup"));
    openBtn.type = "button";
    openBtn.addEventListener("click", function () {
      var setup = document.getElementById("studio-setup");
      if (setup) setup.setAttribute("open", "");
      var goalEl = document.getElementById("run-goal");
      if (goalEl) goalEl.focus();
    });
    actRow.appendChild(openBtn);

    var clr = mkEl("button", "exp-btn", t("btn_clear_fetched"));
    clr.type = "button";
    clr.addEventListener("click", function () {
      state.fetchedTargetDir = null;
      state.activeBundleId = null;
      renderSourceBundles();
      syncSetupCorpusPill();
    });
    actRow.appendChild(clr);
    banner.appendChild(actRow);
  }

  function renderSourceBundles() {
    var host = document.getElementById("source-bundles-list");
    var secSt = document.getElementById("secret-status");
    if (secSt && state.configuredSecrets.length) {
      secSt.textContent = t("status_secret_saved", {
        keys: state.configuredSecrets.join(", ")
      });
    }
    if (!host) return;
    clearEl(host);
    if (!state.sourceBundles.length) {
      host.className = "bundle-shelf empty-state";
      host.textContent = t("empty_bundles");
      return;
    }
    host.className = "bundle-shelf";
    state.sourceBundles.forEach(function (b) {
      var isActive = Boolean(state.fetchedTargetDir && state.activeBundleId === b.id);
      var card = mkEl("div", "bundle-card" + (isActive ? " is-active" : ""));
      var slug = String(b.id || "").replace(/-/g, "_");
      var nameKey = "bnd_name_" + slug;
      var descKey = "bnd_desc_" + slug;
      var displayTitle = b.builtin && Object.prototype.hasOwnProperty.call(I18N_EN, nameKey)
        ? t(nameKey)
        : (b.name || b.id);
      var displayDesc = b.builtin && Object.prototype.hasOwnProperty.call(I18N_EN, descKey)
        ? t(descKey)
        : (b.description || b.id);

      var head = mkEl("div", "bundle-card-head");
      head.appendChild(mkEl("div", "agent-card-name", displayTitle));
      head.appendChild(
        mkEl(
          "span",
          "chip" + (b.builtin ? "" : " chip-cf"),
          b.builtin ? t("badge_builtin") : t("badge_custom")
        )
      );
      card.appendChild(head);
      card.appendChild(mkEl("div", "agent-card-meta", displayDesc));

      var row = mkEl("div", "actions-row");
      var fetchBtn = mkEl(
        "button",
        isActive ? "primary-btn" : "exp-btn",
        isActive ? t("btn_bundle_active") : t("btn_fetch_bundle")
      );
      fetchBtn.type = "button";
      fetchBtn.addEventListener("click", async function () {
        var st = document.getElementById("bundle-status");
        fetchBtn.disabled = true;
        if (st) st.textContent = t("status_bundle_fetching", { name: displayTitle });
        try {
          var res = await apiJson("/api/sources/fetch", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ bundle_id: b.id })
          });
          state.activeBundleId = b.id;
          state.fetchedTargetDir = res.target_directory;
          state.lastFetchedCount = (res.files || []).length;
          if (st) {
            st.textContent = t("status_bundle_fetched", {
              count: state.lastFetchedCount,
              dir: shortPath(res.target_directory)
            });
          }
          renderSourceBundles();
          syncSetupCorpusPill();
        } catch (err) {
          if (st) st.textContent = "Error: " + err.message;
        } finally {
          fetchBtn.disabled = false;
        }
      });
      row.appendChild(withIcon(fetchBtn, "download"));
      if (!b.builtin) {
        var delBtn = mkEl("button", "exp-btn", t("btn_delete_bundle"));
        delBtn.type = "button";
        delBtn.addEventListener("click", async function () {
          await apiJson("/api/sources/bundles/" + encodeURIComponent(b.id), {
            method: "DELETE"
          });
          if (state.activeBundleId === b.id) {
            state.activeBundleId = null;
            state.fetchedTargetDir = null;
            syncSetupCorpusPill();
          }
          await refreshSourceBundles();
        });
        row.appendChild(delBtn);
      }
      card.appendChild(row);
      host.appendChild(card);
    });
    renderFetchedDirBanner();
  }

  async function refreshSourceBundles() {
    try {
      var resp = await apiJson("/api/sources/bundles");
      state.sourceBundles = Array.isArray(resp.bundles) ? resp.bundles : [];
      state.configuredSecrets = Array.isArray(resp.configured_secrets)
        ? resp.configured_secrets
        : [];
      renderSourceBundles();
    } catch (_err) {
      // Ignore if endpoint is unavailable.
    }
  }

  function bindSourceBundleActions() {
    var saveBundleBtn = document.getElementById("save-bundle-btn");
    if (saveBundleBtn) {
      saveBundleBtn.addEventListener("click", async function () {
        var st = document.getElementById("bundle-status");
        var inlineSt = document.getElementById("custom-bundle-status");
        var idEl = document.getElementById("bundle-id");
        var nameEl = document.getElementById("bundle-name");
        var targetEl = document.getElementById("bundle-source-target");
        var idVal = (idEl.value || "").trim();
        var nameVal = (nameEl.value || "").trim();
        var typeVal = document.getElementById("bundle-source-type").value;
        var targetVal = (targetEl.value || "").trim();
        var envVal = (document.getElementById("bundle-api-env").value || "").trim();
        var readerVal = document.getElementById("bundle-reader").value;
        var src = {
          type: typeVal,
          label: nameVal || idVal || "Custom Source",
          api_key_env: envVal || null
        };
        if (typeVal === "direct_url") {
          src.url = targetVal;
          src.reader = readerVal;
        } else if (typeVal === "custom_json") {
          src.url = targetVal;
        } else {
          src.query = targetVal;
        }
        try {
          await apiJson("/api/sources/bundles", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              id: idVal,
              name: nameVal || idVal,
              description: targetVal,
              sources: [src]
            })
          });
          var okMsg = t("status_bundle_saved", { id: idVal });
          if (st) st.textContent = okMsg;
          if (inlineSt) inlineSt.textContent = okMsg;
          idEl.value = "";
          nameEl.value = "";
          targetEl.value = "";
          await refreshSourceBundles();
        } catch (err) {
          var errMsg = "Error: " + err.message;
          if (st) st.textContent = errMsg;
          if (inlineSt) inlineSt.textContent = errMsg;
        }
      });
    }

    // Readers apply to Direct URLs only; the note shows before a
    // third-party reader is saved.
    var readerSel = document.getElementById("bundle-reader");
    var typeSel = document.getElementById("bundle-source-type");
    var syncReader = function () {
      if (!readerSel || !typeSel) return;
      var isUrl = typeSel.value === "direct_url";
      readerSel.disabled = !isUrl;
      if (!isUrl) readerSel.value = "local";
      var note = document.getElementById("bundle-reader-note");
      if (note) note.hidden = readerSel.value === "local";
    };
    if (readerSel && typeSel) {
      readerSel.addEventListener("change", syncReader);
      typeSel.addEventListener("change", syncReader);
      syncReader();
    }

    var saveSecretBtn = document.getElementById("save-secret-btn");
    if (saveSecretBtn) {
      saveSecretBtn.addEventListener("click", async function () {
        var st = document.getElementById("secret-status");
        var envName = (document.getElementById("secret-env-name").value || "").trim();
        var valEl = document.getElementById("secret-env-val");
        var secVal = (valEl.value || "").trim();
        try {
          var resp = await apiJson("/api/sources/secrets", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ env_name: envName, secret_value: secVal })
          });
          valEl.value = "";
          state.configuredSecrets = resp.configured_secrets || [];
          if (st) {
            st.textContent = t("status_secret_saved", {
              keys: state.configuredSecrets.join(", ") || "\u2014"
            });
          }
        } catch (err) {
          if (st) st.textContent = "Error: " + err.message;
        }
      });
    }
  }

  lockDarkTheme();
  initLangToggle();
  bindTabs();
  bindActions();
  bindSourceBundleActions();
  refreshAll().catch(function () {});
  refreshSourceBundles().catch(function () {});
})();
