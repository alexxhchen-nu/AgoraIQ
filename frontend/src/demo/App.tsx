// React port of src/agoraiq/demo_assets/demo.js: same data, same copy, same
// text on the page. Rendering goes through React (no HTML strings).
import { NumberTicker } from "@/components/motion/number-ticker";
import {
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
} from "@/components/motion/tabs";
import { Button, Glass, SegmentedControl } from "glisse";
import { motion } from "motion/react";
import { useEffect, useMemo, useState } from "react";
import { Field } from "./Field";
import type { DemoData, Lang, Quote, Role, Run } from "./types";

type T = (key: string, vars?: Record<string, string | number>) => string;

function pickLang(): Lang {
  return (navigator.language || "").toLowerCase().startsWith("zh")
    ? "zh"
    : "en";
}

function makeT(copy: DemoData["copy"], lang: Lang): T {
  return (key, vars) => {
    let text = copy[lang][key];
    if (text === undefined) return key;
    for (const [name, value] of Object.entries(vars ?? {})) {
      text = text.split(`{${name}}`).join(String(value));
    }
    return text;
  };
}

function place(role: Role, t: T): string {
  const district = role.district && /(\d+)/.exec(role.district);
  if (district) return t("ui.place_district", { n: district[1] });
  const session = role.session && /(\d+)/.exec(role.session);
  if (session) return t("ui.place_session", { n: session[1] });
  return "";
}

function roleText(role: Role, t: T): string {
  const who = t(`group.${role.group}`);
  const where = place(role, t);
  return where ? `${who} \u00b7 ${where}` : who;
}

function QuoteBlock({ quote, t }: { quote: Quote; t: T }) {
  // Excerpts can stop mid-sentence; an ellipsis says the source goes on.
  const cut = /[A-Za-z0-9,]$/.test(quote.text) ? "\u2026" : "";
  return (
    <figure className="quote">
      <blockquote>{`\u201c${quote.text}${cut}\u201d`}</blockquote>
      <figcaption>
        <span className="who">{roleText(quote.role, t)}</span>
        <span className="src">
          {t("ui.source", {
            doc: quote.doc_id,
            start: quote.start,
            end: quote.end,
          })}
        </span>
      </figcaption>
    </figure>
  );
}

const mean = (values: number[]) =>
  values.reduce((a, b) => a + b, 0) / values.length;

function pct(value: number): string {
  // Whole percent for display; a real but tiny effect reads "<1".
  const rounded = Math.round(value);
  return rounded === 0 && value > 0 ? "<1" : String(rounded);
}

function resultSentence(runs: Run[], t: T): string {
  // Positive = groups end up closer together (polarization falls).
  const rel = runs.map((r) => ((r.baseline - r.treatment) / r.baseline) * 100);
  const lo = Math.min(...rel);
  const hi = Math.max(...rel);
  const n = runs.length;
  if (lo > 0) {
    return t("ui.result_closer", { low: pct(lo), high: pct(hi), runs: n });
  }
  if (hi < 0) {
    return t("ui.result_apart", { low: pct(-hi), high: pct(-lo), runs: n });
  }
  // Mixed: most-closer run first, then most-further-apart run.
  return t("ui.result_mixed", { low: pct(hi), high: pct(-lo), runs: n });
}

function Meter({ label, value }: { label: string; value: number }) {
  const width = `${Math.max(0, Math.min(100, value * 100))}%`;
  return (
    <div className="meter">
      <span className="meter-label">{label}</span>
      <span className="track">
        <motion.span
          className="fill"
          initial={{ width: 0 }}
          animate={{ width }}
          transition={{ type: "spring", stiffness: 140, damping: 22 }}
        />
      </span>
    </div>
  );
}

/** Mean change across runs, only when every run points the same way. */
function headline(runs: Run[]): number | null {
  const rel = runs.map((r) => ((r.baseline - r.treatment) / r.baseline) * 100);
  const same = rel.every((v) => v > 0) || rel.every((v) => v < 0);
  const size = Math.abs(mean(rel));
  // Under 1% would roll to a misleading "0%"; the sentence says it.
  return same && size >= 1 ? size : null;
}

export function App({ data }: { data: DemoData }) {
  const { payload, copy } = data;
  const [lang, setLang] = useState<Lang>(pickLang);
  const [group, setGroup] = useState(0);
  const [scenario, setScenario] = useState(0);
  const t = useMemo(() => makeT(copy, lang), [copy, lang]);

  useEffect(() => {
    document.documentElement.lang = lang === "zh" ? "zh-CN" : "en";
    document.title = `AgoraIQ \u00b7 ${t("ui.whatif_title")}`;
  }, [lang, t]);

  // Public hearing data and the curated example are labelled differently.
  const suffix = payload.dataset.kind === "public_hearing" ? "_public" : "";
  const sc = payload.scenarios[scenario];

  return (
    <>
      <section className="hero">
        <Field count={payload.dataset.document_count} />
        <Glass variant="regular" className="topbar">
          <span className="brand">AgoraIQ</span>
          <SegmentedControl
            size="sm"
            aria-label="Language / 语言"
            items={[
              { value: "en", label: "EN" },
              { value: "zh", label: "中文" },
            ]}
            value={lang}
            onValueChange={(v) => setLang(v === "zh" ? "zh" : "en")}
          />
        </Glass>
        <Glass variant="regular" className="hero-card">
          <h1>{t("ui.hero_title")}</h1>
          <p className="lead">{t("ui.hero_body")}</p>
          <div className="study">
            <h2>{t(`ui.study_title${suffix}`)}</h2>
            <p className="meta">
              {t(`ui.study_meta${suffix}`, {
                count: payload.dataset.document_count,
              })}
            </p>
            <Button
              variant="filled"
              onClick={() =>
                document
                  .getElementById("said")
                  ?.scrollIntoView({ behavior: "smooth" })
              }
            >
              {t("ui.explore")}
            </Button>
          </div>
        </Glass>
      </section>
      <p className="note trust">{t(`ui.trust_note${suffix}`)}</p>

      <section className="said" id="said">
        <h2>{t("ui.said_title")}</h2>
        <p className="lead">{t("ui.said_body")}</p>
        <Tabs
          value={String(group)}
          onValueChange={(v) => setGroup(Number(v))}
          variant="pill"
          className="picker"
        >
          <TabsList aria-label={t("ui.said_title")}>
            {payload.groups.map((g, i) => (
              <TabsTrigger key={g.code_id} value={String(i)}>
                {`${t(`code.${g.code_id}`)} (${t("ui.speakers", {
                  count: g.quotes.length,
                })})`}
              </TabsTrigger>
            ))}
          </TabsList>
          {payload.groups.map((g, i) => (
            <TabsContent key={g.code_id} value={String(i)}>
              {/* Class on an inner box: a display rule on the panel itself
                  would override the hidden attribute of inactive panels. */}
              <div className="quotes">
                {g.quotes.map((q) => (
                  <QuoteBlock key={`${q.doc_id}:${q.start}`} quote={q} t={t} />
                ))}
              </div>
            </TabsContent>
          ))}
        </Tabs>
        <p className="note">
          {t("ui.agreement", { pct: payload.agreement.percent_agreement })}
        </p>
        <details className="how">
          <summary>{t("ui.how_checked")}</summary>
          <p className="note">
            {t("note.coders", { kappa: payload.agreement.cohens_kappa })}
          </p>
        </details>
      </section>

      <section className="whatif">
        <h2>{t("ui.whatif_title")}</h2>
        <p className="lead">{t("ui.whatif_body")}</p>
        <Tabs
          value={String(scenario)}
          onValueChange={(v) => setScenario(Number(v))}
          variant="segment"
          className="picker"
        >
          <TabsList aria-label={t("ui.whatif_title")}>
            {payload.scenarios.map((s, i) => (
              <TabsTrigger key={s.strategy} value={String(i)}>
                {t(`strategy.${s.strategy}`)}
              </TabsTrigger>
            ))}
          </TabsList>
        </Tabs>
        <p className="detail">{t(`strategy_detail.${sc.strategy}`)}</p>
        <Meter
          key={`today-${sc.strategy}`}
          label={t("ui.today")}
          value={mean(sc.runs.map((r) => r.baseline))}
        />
        <Meter
          key={`change-${sc.strategy}`}
          label={t("ui.with_change")}
          value={mean(sc.runs.map((r) => r.treatment))}
        />
        {headline(sc.runs) !== null && (
          // Decorative: the sentence below carries the same result.
          <div className="figure" aria-hidden="true" data-ui-extra="">
            <NumberTicker
              key={sc.strategy}
              value={Math.round(headline(sc.runs) ?? 0)}
              suffix="%"
              locale={false}
            />
          </div>
        )}
        <p className="result">{resultSentence(sc.runs, t)}</p>
        <div className="why">
          <p>{t("ui.why")}</p>
          {sc.why.map((q) => (
            <QuoteBlock key={`${q.doc_id}:${q.start}`} quote={q} t={t} />
          ))}
        </div>
        <p className="note">{t("note.predictions")}</p>
      </section>
    </>
  );
}
