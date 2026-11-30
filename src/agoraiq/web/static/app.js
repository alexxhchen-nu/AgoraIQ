(function () {
  "use strict";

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

  function mkSvg(tag, attrs) {
    var el = document.createElementNS("http://www.w3.org/2000/svg", tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        el.setAttribute(k, String(attrs[k]));
      });
    }
    return el;
  }

  async function apiJson(url, opts) {
    var resp = await fetch(url, opts || {});
    var data = await resp.json();
    if (!resp.ok) {
      throw new Error(data.detail || "Request failed (" + resp.status + ")");
    }
    return data;
  }

  function bindTabs() {
    var buttons = document.querySelectorAll(".tab-btn");
    buttons.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var target = btn.getAttribute("data-tab");
        buttons.forEach(function (b) {
          b.classList.toggle("active", b === btn);
        });
        document.querySelectorAll(".panel").forEach(function (p) {
          p.classList.toggle("active", p.id === "tab-" + target);
        });
      });
    });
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
      clearEl(sel);
      datasets.forEach(function (ds) {
        var opt = document.createElement("option");
        opt.value = ds.dataset_id;
        opt.textContent = ds.dataset_id + " (" + ds.document_count + " docs)";
        sel.appendChild(opt);
      });
    });
  }

  function renderDatasetsTable(datasets) {
    var host = document.getElementById("datasets-table-host");
    clearEl(host);
    host.className = "";
    var tbl = mkEl("table", "data-table");
    var thead = mkEl("thead");
    var hr = mkEl("tr");
    ["Dataset ID", "Domain", "Docs", "License"].forEach(function (h) {
      hr.appendChild(mkEl("th", "", h));
    });
    thead.appendChild(hr);
    tbl.appendChild(thead);
    var tbody = mkEl("tbody");
    datasets.forEach(function (ds) {
      var tr = mkEl("tr");
      tr.appendChild(mkEl("td", "", ds.dataset_id));
      tr.appendChild(mkEl("td", "", ds.domain));
      tr.appendChild(mkEl("td", "", ds.document_count));
      tr.appendChild(mkEl("td", "", ds.license));
      tbody.appendChild(tr);
    });
    tbl.appendChild(tbody);
    host.appendChild(tbl);
  }

  function renderRunsTable(runs) {
    var countEl = document.getElementById("runs-count-label");
    if (countEl) countEl.textContent = String(runs.length);
    var host = document.getElementById("runs-table-host");
    clearEl(host);
    if (!runs.length) {
      host.className = "empty-state";
      host.textContent = "No workflow runs recorded yet.";
      return;
    }
    host.className = "";
    var tbl = mkEl("table", "data-table");
    var thead = mkEl("thead");
    var hr = mkEl("tr");
    ["Run ID", "Status", "Topology", "Cohen's k", "Delta Pol.", "Export"].forEach(
      function (h) {
        hr.appendChild(mkEl("th", "", h));
      }
    );
    thead.appendChild(hr);
    tbl.appendChild(thead);
    var tbody = mkEl("tbody");
    runs.forEach(function (r) {
      var tr = mkEl("tr");
      tr.appendChild(mkEl("td", "", r.run_id));
      tr.appendChild(mkEl("td", "", r.status));
      tr.appendChild(mkEl("td", "", r.topology));
      tr.appendChild(
        mkEl("td", "", r.cohens_kappa !== null ? r.cohens_kappa.toFixed(3) : "-")
      );
      tr.appendChild(
        mkEl(
          "td",
          "",
          r.delta_polarization !== null ? r.delta_polarization.toFixed(4) : "-"
        )
      );
      var expTd = mkEl("td", "actions-row");
      ["html", "json", "csv", "markdown"].forEach(function (fmt) {
        var a = mkEl("a", "exp-btn", fmt.toUpperCase());
        a.href = "/api/runs/" + encodeURIComponent(r.run_id) + "/export/" + fmt;
        a.target = "_blank";
        a.style.textDecoration = "none";
        expTd.appendChild(a);
      });
      tr.appendChild(expTd);
      tbody.appendChild(tr);
    });
    tbl.appendChild(tbody);
    host.appendChild(tbl);
  }

  function renderTrajectorySvg(host, sim) {
    clearEl(host);
    var base = sim.baseline_trajectory || [];
    var cf = sim.counterfactual_trajectory || [];
    if (!base.length) return;
    var w = 720;
    var h = 210;
    var pad = 34;
    var svg = mkSvg("svg", {
      viewBox: "0 0 " + w + " " + h,
      width: "100%",
      height: "210"
    });
    var maxTick = Math.max(1, base.length - 1);
    function toPath(arr) {
      return arr
        .map(function (pt, idx) {
          var x = pad + ((w - pad * 2) * idx) / maxTick;
          var y = h - pad - (h - pad * 2) * Math.min(1, Math.max(0, pt.polarization_index));
          return (idx === 0 ? "M" : "L") + x.toFixed(1) + "," + y.toFixed(1);
        })
        .join(" ");
    }
    svg.appendChild(
      mkSvg("line", {
        x1: pad,
        y1: h - pad,
        x2: w - pad,
        y2: h - pad,
        stroke: "#E4E1D9"
      })
    );
    svg.appendChild(
      mkSvg("path", {
        d: toPath(base),
        fill: "none",
        stroke: "#B45309",
        "stroke-width": 2.4
      })
    );
    svg.appendChild(
      mkSvg("path", {
        d: toPath(cf),
        fill: "none",
        stroke: "#6D28D9",
        "stroke-width": 2.6
      })
    );
    host.appendChild(svg);
  }

  function renderKpiCards(host, pairs) {
    clearEl(host);
    pairs.forEach(function (pair) {
      var card = mkEl("div", "kpi-card");
      card.appendChild(mkEl("div", "k-label", pair[0]));
      card.appendChild(mkEl("div", "k-val", pair[1]));
      host.appendChild(card);
    });
  }

  async function refreshAll() {
    var health = await apiJson("/api/health");
    document.getElementById("version-badge").textContent = "v" + health.version;
    document.getElementById("workspace-label").textContent = health.workspace;
    document.getElementById("llm-key-label").textContent = health.has_llm_key
      ? "configured"
      : "offline";

    var datasets = await apiJson("/api/datasets");
    populateDatasetSelects(datasets);
    renderDatasetsTable(datasets);

    var runs = await apiJson("/api/runs");
    renderRunsTable(runs);
  }

  function bindActions() {
    document
      .getElementById("refresh-all-btn")
      .addEventListener("click", function () {
        refreshAll().catch(function () {});
      });

    function parseIntOr(elId, fallback) {
      var raw = document.getElementById(elId).value.trim();
      if (raw === "") {
        return fallback;
      }
      var num = Number(raw);
      return Number.isFinite(num) ? Math.trunc(num) : fallback;
    }

    document
      .getElementById("launch-run-btn")
      .addEventListener("click", async function () {
        var st = document.getElementById("run-status");
        st.textContent = "Running verified 5-stage pipeline...";
        try {
          var payload = {
            goal: "Workbench pipeline study",
            dataset_id: document.getElementById("run-dataset").value,
            topology: document.getElementById("run-topology").value,
            dynamics_model: document.getElementById("run-dynamics").value,
            intervention_strategy: document.getElementById("run-intervention").value,
            ticks: parseIntOr("run-ticks", 12),
            seed: parseIntOr("run-seed", 42),
            offline: true
          };
          var res = await apiJson("/api/runs", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
          });
          st.textContent = "Completed run " + res.run_id;
          await refreshAll();
        } catch (err) {
          st.textContent = "Error: " + err.message;
        }
      });

    document
      .getElementById("run-preview-btn")
      .addEventListener("click", async function () {
        var st = document.getElementById("preview-status");
        st.textContent = "Simulating twin worlds...";
        try {
          var payload = {
            dataset_id: document.getElementById("prev-dataset").value,
            topology: document.getElementById("prev-topology").value,
            dynamics_model: document.getElementById("prev-dynamics").value,
            intervention_strategy: document.getElementById("prev-intervention").value,
            ticks: parseIntOr("prev-ticks", 15),
            seed: parseIntOr("prev-seed", 42)
          };
          var sim = await apiJson("/api/simulate/preview", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
          });
          st.textContent = sim.summary || "Preview ready.";
          renderKpiCards(document.getElementById("preview-kpis"), [
            ["Dynamics", sim.dynamics_model],
            ["Strategy", sim.intervention.strategy],
            ["Delta Pol.", sim.delta_polarization.toFixed(4)],
            ["Agents", sim.agent_count]
          ]);
          renderTrajectorySvg(document.getElementById("preview-chart"), sim);
        } catch (err) {
          st.textContent = "Error: " + err.message;
        }
      });

    document
      .getElementById("run-eval-btn")
      .addEventListener("click", async function () {
        var st = document.getElementById("eval-status");
        st.textContent = "Running evaluation harness...";
        try {
          var rep = await apiJson("/api/eval", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              dataset_id: document.getElementById("eval-dataset").value,
              offline: true
            })
          });
          st.textContent = "Evaluation persisted (" + rep.num_docs + " docs).";
          renderKpiCards(document.getElementById("eval-kpis"), [
            ["Macro F1", rep.macro_f1.toFixed(3)],
            ["Micro F1", rep.micro_f1.toFixed(3)],
            ["Cohen's k", rep.cohens_kappa.toFixed(3)],
            ["Span Fidelity", (rep.span_grounding_fidelity * 100).toFixed(1) + "%"]
          ]);
        } catch (err) {
          st.textContent = "Error: " + err.message;
        }
      });

    document
      .getElementById("run-ablation-btn")
      .addEventListener("click", async function () {
        var st = document.getElementById("ablation-status");
        st.textContent = "Running multi-seed ablation...";
        try {
          var abl = await apiJson("/api/ablation", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              dataset_id: document.getElementById("abl-dataset").value,
              seeds: [42, 43],
              topologies: ["echo_chamber"],
              dynamics_models: ["hegselmann_krause"],
              intervention_strategies: ["framing_shock"],
              include_ungrounded_baseline: true,
              ticks: Number(document.getElementById("abl-ticks").value) || 10
            })
          });
          st.textContent = "Completed " + abl.total_runs + " ablation runs.";
          var host = document.getElementById("ablation-table-host");
          clearEl(host);
          var tbl = mkEl("table", "data-table");
          var thead = mkEl("thead");
          var hr = mkEl("tr");
          ["Condition", "Grounded", "Mean Delta Pol.", "CI95"].forEach(function (h) {
            hr.appendChild(mkEl("th", "", h));
          });
          thead.appendChild(hr);
          tbl.appendChild(thead);
          var tbody = mkEl("tbody");
          (abl.cells || []).forEach(function (c) {
            var tr = mkEl("tr");
            tr.appendChild(mkEl("td", "", c.condition_id));
            tr.appendChild(mkEl("td", "", c.grounded ? "yes" : "no"));
            tr.appendChild(mkEl("td", "", c.mean_delta_polarization.toFixed(4)));
            tr.appendChild(mkEl("td", "", c.ci95_delta_polarization.toFixed(4)));
            tbody.appendChild(tr);
          });
          tbl.appendChild(tbody);
          host.appendChild(tbl);
        } catch (err) {
          st.textContent = "Error: " + err.message;
        }
      });

    document
      .getElementById("run-compare-btn")
      .addEventListener("click", async function () {
        var st = document.getElementById("compare-status");
        st.textContent = "Comparing branches...";
        try {
          var cmp = await apiJson("/api/compare", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              dataset_id: document.getElementById("cmp-dataset").value,
              ticks: Number(document.getElementById("cmp-ticks").value) || 12,
              seed: 42,
              left: { dynamics_model: document.getElementById("cmp-left-dyn").value },
              right: { dynamics_model: document.getElementById("cmp-right-dyn").value }
            })
          });
          st.textContent =
            "Delta Polarization diff (Right - Left): " +
            cmp.delta_polarization_diff.toFixed(4);
          var host = document.getElementById("compare-output");
          renderKpiCards(host, [
            ["Left Model", cmp.left.dynamics_model],
            ["Left Delta Pol.", cmp.left.delta_polarization.toFixed(4)],
            ["Right Model", cmp.right.dynamics_model],
            ["Right Delta Pol.", cmp.right.delta_polarization.toFixed(4)]
          ]);
        } catch (err) {
          st.textContent = "Error: " + err.message;
        }
      });
  }

  bindTabs();
  bindActions();
  refreshAll().catch(function () {});
})();
