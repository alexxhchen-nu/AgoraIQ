import { useState, type ReactElement, type ReactNode } from "react";
import type { Copy } from "./copy";

export type IconFn = (p: { name: string; size?: number }) => ReactElement;

const DYNAMICS = [
  "Hegselmann–Krause",
  "Deffuant–Weisbuch",
  "Friedkin–Johnsen",
  "Backfire",
];
const READERS = ["Jina Reader", "Firecrawl", "TinyFish"];
const KEYS = [
  "GOVINFO_API_KEY",
  "FIRECRAWL_API_KEY",
  "JINA_API_KEY",
  "TINYFISH_API_KEY",
];

function Field({
  label,
  children,
}: {
  label: string;
  children: ReactNode;
}) {
  return (
    <label className="fld">
      <span>{label}</span>
      {children}
    </label>
  );
}

function LabCard({
  title,
  lead,
  run,
  Icon,
  children,
  empty,
}: {
  title: string;
  lead: string;
  run: string;
  Icon: IconFn;
  children: ReactNode;
  empty: string;
}) {
  return (
    <section className="panel">
      <h2 className="h-sm">{title}</h2>
      <p className="lead">{lead}</p>
      <div className="fields">{children}</div>
      <div className="actions">
        <button className="btn">
          <Icon name="play" size={18} />
          {run}
        </button>
      </div>
      <p className="empty">{empty}</p>
    </section>
  );
}

export function LabPage({ t, Icon }: { t: Copy; Icon: IconFn }) {
  const L = t.lab;
  const dataset = (
    <Field label={L.dataset}>
      <select>
        <option>{L.demoDataset}</option>
      </select>
    </Field>
  );
  return (
    <div className="page-stack">
      <header className="page-head">
        <h1>{L.h}</h1>
        <p className="lead">{L.lead}</p>
      </header>
      <LabCard
        Icon={Icon}
        title={L.evalH}
        lead={L.evalP}
        run={L.evalRun}
        empty={L.empty}
      >
        {dataset}
      </LabCard>
      <LabCard
        Icon={Icon}
        title={L.ablH}
        lead={L.ablP}
        run={L.ablRun}
        empty={L.empty}
      >
        {dataset}
        <Field label={L.ticks}>
          <input type="number" min={1} inputMode="numeric" />
        </Field>
      </LabCard>
      <LabCard
        Icon={Icon}
        title={L.cmpH}
        lead={L.cmpP}
        run={L.cmpRun}
        empty={L.empty}
      >
        {dataset}
        <Field label={L.ticks}>
          <input type="number" min={1} inputMode="numeric" />
        </Field>
        <Field label={L.left}>
          <select defaultValue={DYNAMICS[0]}>
            {DYNAMICS.map((d) => (
              <option key={d}>{d}</option>
            ))}
          </select>
        </Field>
        <Field label={L.right}>
          <select defaultValue={DYNAMICS[1]}>
            {DYNAMICS.map((d) => (
              <option key={d}>{d}</option>
            ))}
          </select>
        </Field>
      </LabCard>
    </div>
  );
}

export function SettingsPage({ t, Icon }: { t: Copy; Icon: IconFn }) {
  const S = t.settings;
  const [online, setOnline] = useState(false);
  const [reader, setReader] = useState("local");
  const [tested, setTested] = useState(false);
  return (
    <div className="page-stack">
      <header className="page-head">
        <h1>{S.h}</h1>
        <p className="lead">{S.lead}</p>
      </header>

      <section className="panel">
        <h2 className="h-sm">{S.modelH}</h2>
        <div className="choices" role="radiogroup" aria-label={S.modelH}>
          <button
            className="choice"
            role="radio"
            aria-checked={!online}
            aria-pressed={!online}
            onClick={() => setOnline(false)}
          >
            {!online && <Icon name="check" size={18} />}
            {S.offline}
          </button>
          <button
            className="choice"
            role="radio"
            aria-checked={online}
            aria-pressed={online}
            onClick={() => setOnline(true)}
          >
            {online && <Icon name="check" size={18} />}
            {S.online}
          </button>
        </div>
        <p className="note">{online ? S.onlineNote : S.offlineNote}</p>
        {online && (
          <div className="fields">
            <Field label={S.model}>
              <select defaultValue="">
                <option value="" disabled>
                  {S.chooseModel}
                </option>
              </select>
            </Field>
            <Field label={S.keyName}>
              <input type="text" placeholder="OPENAI_API_KEY" />
            </Field>
            <Field label={S.keyValue}>
              <input type="password" autoComplete="off" />
            </Field>
          </div>
        )}
        <div className="actions">
          <button
            className="btn"
            disabled={!online}
            onClick={() => setTested(true)}
          >
            <Icon name="shield-check" size={18} />
            {S.test}
          </button>
          <span className="note" aria-live="polite">
            {tested && online ? S.testing : S.notTested}
          </span>
        </div>
        <p className="note rule">{S.priority}</p>
      </section>

      <section className="panel">
        <h2 className="h-sm">{S.readerH}</h2>
        <p className="lead">{S.readerP}</p>
        <div className="fields">
          <Field label={S.readerLabel}>
            <select value={reader} onChange={(e) => setReader(e.target.value)}>
              <option value="local">{S.readerLocal}</option>
              {READERS.map((r) => (
                <option key={r} value={r}>
                  {r}
                </option>
              ))}
            </select>
          </Field>
        </div>
        {reader !== "local" && <p className="note">{S.readerNote}</p>}
      </section>

      <section className="panel">
        <h2 className="h-sm">{S.keysH}</h2>
        <p className="lead">{S.keysP}</p>
        <div className="fields">
          <Field label={S.keyName}>
            <input type="text" list="key-names" defaultValue={KEYS[0]} />
            <datalist id="key-names">
              {KEYS.map((k) => (
                <option key={k} value={k} />
              ))}
            </datalist>
          </Field>
          <Field label={S.keyValue}>
            <input type="password" autoComplete="off" />
          </Field>
        </div>
        <div className="actions">
          <button className="btn">
            <Icon name="key-round" size={18} />
            {S.keySave}
          </button>
        </div>
      </section>
    </div>
  );
}
