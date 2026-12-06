/* AgoraIQ zero-install demo. Builds the page from embedded JSON with
   createElement/textContent only. No network access, no HTML strings. */
(function () {
  "use strict";

  var data = JSON.parse(document.getElementById("demo-data").textContent);
  var payload = data.payload;
  var COPY = data.copy;
  var state = { lang: pickLang(), group: 0, scenario: 0 };
  var root = document.getElementById("app");

  function pickLang() {
    var lang = (navigator.language || "").toLowerCase();
    return lang.indexOf("zh") === 0 ? "zh" : "en";
  }

  function t(key, vars) {
    var text = COPY[state.lang][key];
    if (text === undefined) return key;
    Object.keys(vars || {}).forEach(function (name) {
      text = text.split("{" + name + "}").join(String(vars[name]));
    });
    return text;
  }

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function clear(node) {
    while (node.firstChild) node.removeChild(node.firstChild);
  }

  function place(role) {
    var m;
    if (role.district && (m = /(\d+)/.exec(role.district))) {
      return t("ui.place_district", { n: m[1] });
    }
    if (role.session && (m = /(\d+)/.exec(role.session))) {
      return t("ui.place_session", { n: m[1] });
    }
    return "";
  }

  function roleText(role) {
    var who = t("group." + role.group);
    var where = place(role);
    return where ? who + " \u00b7 " + where : who;
  }

  function quoteBlock(quote) {
    var fig = el("figure", "quote");
    // Excerpts can stop mid-sentence; an ellipsis says the source goes on.
    var cut = /[A-Za-z0-9,]$/.test(quote.text) ? "\u2026" : "";
    fig.appendChild(el("blockquote", null,
      "\u201c" + quote.text + cut + "\u201d"));
    var cap = el("figcaption");
    cap.appendChild(el("span", "who", roleText(quote.role)));
    cap.appendChild(el("span", "src", t("ui.source", {
      doc: quote.doc_id, start: quote.start, end: quote.end
    })));
    fig.appendChild(cap);
    return fig;
  }

  function choiceButton(label, pressed, onPick) {
    var btn = el("button", "choice", label);
    btn.type = "button";
    btn.setAttribute("aria-pressed", pressed ? "true" : "false");
    btn.addEventListener("click", onPick);
    return btn;
  }

  function renderHeader() {
    var bar = el("header", "bar");
    bar.appendChild(el("span", "brand", "AgoraIQ"));
    var lang = el("button", "lang", t("ui.lang_switch"));
    lang.type = "button";
    lang.addEventListener("click", function () {
      state.lang = state.lang === "zh" ? "en" : "zh";
      render();
    });
    bar.appendChild(lang);
    return bar;
  }

  function renderHero() {
    var sec = el("section", "hero");
    sec.appendChild(el("h1", null, t("ui.hero_title")));
    sec.appendChild(el("p", "lead", t("ui.hero_body")));
    // Public hearing data and the curated example are labelled differently.
    var suffix = payload.dataset.kind === "public_hearing" ? "_public" : "";
    var card = el("div", "card");
    card.appendChild(el("h2", null, t("ui.study_title" + suffix)));
    card.appendChild(el("p", "meta", t("ui.study_meta" + suffix, {
      count: payload.dataset.document_count
    })));
    var go = el("a", "cta", t("ui.explore"));
    go.href = "#said";
    card.appendChild(go);
    sec.appendChild(card);
    sec.appendChild(el("p", "note", t("ui.trust_note" + suffix)));
    return sec;
  }

  function renderSaid() {
    var sec = el("section", "said");
    sec.id = "said";
    sec.appendChild(el("h2", null, t("ui.said_title")));
    sec.appendChild(el("p", "lead", t("ui.said_body")));
    var picks = el("div", "choices");
    payload.groups.forEach(function (group, i) {
      var label = t("code." + group.code_id) + " (" +
        t("ui.speakers", { count: group.quotes.length }) + ")";
      picks.appendChild(choiceButton(label, i === state.group, function () {
        state.group = i;
        render();
      }));
    });
    sec.appendChild(picks);
    var list = el("div", "quotes");
    payload.groups[state.group].quotes.forEach(function (quote) {
      list.appendChild(quoteBlock(quote));
    });
    sec.appendChild(list);
    sec.appendChild(el("p", "note", t("ui.agreement", {
      pct: payload.agreement.percent_agreement
    })));
    var how = el("details", "how");
    how.appendChild(el("summary", null, t("ui.how_checked")));
    how.appendChild(el("p", "note", t("note.coders", {
      kappa: payload.agreement.cohens_kappa
    })));
    sec.appendChild(how);
    return sec;
  }

  function mean(values) {
    return values.reduce(function (a, b) { return a + b; }, 0) /
      values.length;
  }

  function pct(value) {
    // Whole percent for display; a real but tiny effect reads "<1".
    var rounded = Math.round(value);
    return rounded === 0 && value > 0 ? "<1" : String(rounded);
  }

  function resultSentence(runs) {
    // Positive = groups end up closer together (polarization falls).
    var rel = runs.map(function (r) {
      return (r.baseline - r.treatment) / r.baseline * 100;
    });
    var lo = Math.min.apply(null, rel);
    var hi = Math.max.apply(null, rel);
    var n = runs.length;
    if (lo > 0) {
      return t("ui.result_closer", { low: pct(lo), high: pct(hi), runs: n });
    }
    if (hi < 0) {
      return t("ui.result_apart", { low: pct(-hi), high: pct(-lo), runs: n });
    }
    // Mixed: most-closer run first, then most-further-apart run.
    return t("ui.result_mixed", { low: pct(hi), high: pct(-lo), runs: n });
  }

  function bar(label, value) {
    var row = el("div", "meter");
    row.appendChild(el("span", "meter-label", label));
    var track = el("span", "track");
    var fill = el("span", "fill");
    fill.style.width = Math.max(0, Math.min(100, value * 100)) + "%";
    track.appendChild(fill);
    row.appendChild(track);
    return row;
  }

  function renderWhatIf() {
    var sec = el("section", "whatif");
    sec.appendChild(el("h2", null, t("ui.whatif_title")));
    sec.appendChild(el("p", "lead", t("ui.whatif_body")));
    var picks = el("div", "choices");
    payload.scenarios.forEach(function (sc, i) {
      picks.appendChild(choiceButton(t("strategy." + sc.strategy),
        i === state.scenario, function () {
          state.scenario = i;
          render();
        }));
    });
    sec.appendChild(picks);
    var sc = payload.scenarios[state.scenario];
    sec.appendChild(el("p", "detail", t("strategy_detail." + sc.strategy)));
    sec.appendChild(bar(t("ui.today"),
      mean(sc.runs.map(function (r) { return r.baseline; }))));
    sec.appendChild(bar(t("ui.with_change"),
      mean(sc.runs.map(function (r) { return r.treatment; }))));
    sec.appendChild(el("p", "result", resultSentence(sc.runs)));
    var why = el("div", "why");
    why.appendChild(el("p", null, t("ui.why")));
    sc.why.forEach(function (quote) { why.appendChild(quoteBlock(quote)); });
    sec.appendChild(why);
    sec.appendChild(el("p", "note", t("note.predictions")));
    return sec;
  }

  function render() {
    document.documentElement.lang = state.lang === "zh" ? "zh-CN" : "en";
    document.title = "AgoraIQ \u00b7 " + t("ui.whatif_title");
    clear(root);
    root.appendChild(renderHeader());
    root.appendChild(renderHero());
    root.appendChild(renderSaid());
    root.appendChild(renderWhatIf());
  }

  render();
})();
