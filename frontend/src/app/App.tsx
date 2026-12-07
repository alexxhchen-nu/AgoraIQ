import { useEffect, useState } from "react";
import { usePrefs } from "./prefs";
import { StudiesPage } from "./StudiesPage";
import { SECTIONS, TopBar, type Section } from "./TopBar";

function fromHash(): Section {
  const id = location.hash.replace(/^#\/?/, "");
  return SECTIONS.some((s) => s.id === id) ? (id as Section) : "studies";
}

/** Whether the server's default model is the offline one. */
function useOffline(): boolean {
  const [offline, setOffline] = useState(true);
  useEffect(() => {
    let live = true;
    fetch("/api/health")
      .then((r) => (r.ok ? r.json() : null))
      .then((h) => live && h && setOffline(h.offline_default !== false))
      .catch(() => undefined);
    return () => {
      live = false;
    };
  }, []);
  return offline;
}

export function App() {
  const prefs = usePrefs();
  const offline = useOffline();
  const [section, setSection] = useState<Section>(fromHash);
  const { t } = prefs;

  useEffect(() => {
    const on = () => setSection(fromHash());
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);

  const go = (s: Section) => {
    location.hash = `/${s}`;
    setSection(s);
  };

  return (
    <div className="wrap">
      <a className="skip" href="#main">
        {t("nav.skip")}
      </a>
      <TopBar
        t={t}
        section={section}
        onSection={go}
        offline={offline}
        lang={prefs.lang}
        onLang={prefs.setLang}
        theme={prefs.theme}
        onTheme={prefs.setTheme}
        contrast={prefs.contrast}
        onContrast={prefs.setContrast}
      />
      <main id="main" tabIndex={-1} className="page">
        {section === "studies" ? (
          <StudiesPage t={t} lang={prefs.lang} />
        ) : (
          <>
            <h1>{t(`page.${section}.title`)}</h1>
            <p className="empty">{t(`page.${section}.empty`)}</p>
          </>
        )}
      </main>
    </div>
  );
}
