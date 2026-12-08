import { useEffect, useState } from "react";
import { useActiveJobs } from "./jobs";
import { usePrefs } from "./prefs";
import { StudiesPage } from "./StudiesPage";
import { StudyPage } from "./StudyPage";
import { SECTIONS, TopBar, type Section } from "./TopBar";

interface Route {
  section: Section;
  studyId: string | null;
}

function fromHash(): Route {
  const [first = "", second = ""] = location.hash
    .replace(/^#\/?/, "")
    .split("/");
  const section = SECTIONS.some((s) => s.id === first)
    ? (first as Section)
    : "studies";
  return {
    section,
    studyId:
      section === "studies" && /^[0-9a-z-]{1,40}$/.test(second)
        ? second
        : null,
  };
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
  const jobs = useActiveJobs();
  const [route, setRoute] = useState<Route>(fromHash);
  const section = route.section;
  const { t } = prefs;

  useEffect(() => {
    const on = () => setRoute(fromHash());
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);

  const go = (s: Section) => {
    location.hash = `/${s}`;
    setRoute({ section: s, studyId: null });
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
        jobs={jobs}
        lang={prefs.lang}
        onLang={prefs.setLang}
        theme={prefs.theme}
        onTheme={prefs.setTheme}
        contrast={prefs.contrast}
        onContrast={prefs.setContrast}
      />
      <main id="main" tabIndex={-1} className="page">
        {section === "studies" ? (
          route.studyId ? (
            <StudyPage id={route.studyId} t={t} />
          ) : (
            <StudiesPage t={t} lang={prefs.lang} />
          )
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
