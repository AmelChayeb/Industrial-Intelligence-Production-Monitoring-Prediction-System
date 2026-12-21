import React, { useEffect, useRef, useState } from "react";
import { useLocation } from "react-router-dom";
import {
  fetchDailySummary,
  fetchGrafanaDashboardVersions,
  getGrafanaReportPdfUrl,
  preRenderGrafanaPanels,
  startGrafanaReportRender,
  getGrafanaRenderJobStatus,
  getGrafanaRenderJobDownloadUrl,
} from "../services/api";
import NotificationBell from "../components/NotificationBell";
import useLiveKpis from "../hooks/useLiveKpis";

function formatDateISO(date) {
  return date.toISOString().slice(0, 10);
}

function formatNumber(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return "-";
  }
  return Number(value).toLocaleString(undefined, { maximumFractionDigits: 0 });
}

function formatPercent(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return "-";
  }
  return `${(Number(value) * 100).toFixed(1)}%`;
}

function formatPercentAlready(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return "-";
  }
  return `${Number(value).toFixed(1)}%`;
}

function getDataFooter(daily) {
  return daily?.data_date ? `Donnees du ${daily.data_date}` : "Donnees indisponibles";
}

function getPeriodFooter(daily) {
  if (!daily?.period_start || !daily?.data_date) {
    return "Donnees indisponibles";
  }
  return `Periode: ${daily.period_start} -> ${daily.data_date}`;
}

function easeOutExpo(progress) {
  return progress === 1 ? 1 : 1 - Math.pow(2, -10 * progress);
}

function DashboardButtonIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M7 17 17 7" />
      <path d="M9 7h8v8" />
      <path d="M5 19h14" />
    </svg>
  );
}

function PrintButtonIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M7 8V4h10v4" />
      <path d="M7 17H5a2 2 0 0 1-2-2v-4a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v4a2 2 0 0 1-2 2h-2" />
      <path d="M7 14h10v6H7z" />
      <path d="M17 12h.01" />
    </svg>
  );
}

function DownloadToastIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M12 3v12" />
      <path d="m7 10 5 5 5-5" />
      <path d="M5 21h14" />
    </svg>
  );
}

const TRS_DASHBOARD_QUERY =
  "orgId=1&from=now-30d&to=now&timezone=browser&showCategory=Panel%20links&theme=light";

const TRS_DASHBOARD_UID = "demo-efficiency";

const PATES_DASHBOARD_QUERY =
  "orgId=1&from=now-30d&to=now&timezone=browser&theme=light";

const PATES_DASHBOARD_UID = "demo-production";

const EMPAQUETAGE_DASHBOARD_QUERY =
  "orgId=1&from=now-7d&to=now&timezone=browser&showCategory=Panel%20links&theme=light";

const EMPAQUETAGE_DASHBOARD_UID = "demo-operations";
const GRAFANA_VERSION_POLL_MS = 5000;

const DASHBOARD_QUERIES_BY_UID = {
  [TRS_DASHBOARD_UID]: TRS_DASHBOARD_QUERY,
  [PATES_DASHBOARD_UID]: PATES_DASHBOARD_QUERY,
  [EMPAQUETAGE_DASHBOARD_UID]: EMPAQUETAGE_DASHBOARD_QUERY,
};

const DASHBOARD_PATHS_BY_UID = {
  [TRS_DASHBOARD_UID]: "/grafana/d/demo-efficiency/efficiency-overview",
  [PATES_DASHBOARD_UID]: "/grafana/d/demo-production/production-trends",
  [EMPAQUETAGE_DASHBOARD_UID]: "/grafana/d/demo-operations/operations-overview",
};

function mergeDashboardSavedTime(query, dashboard) {
  const params = new URLSearchParams(query || "");
  if (dashboard?.time?.from) {
    params.set("from", dashboard.time.from);
  }
  if (dashboard?.time?.to) {
    params.set("to", dashboard.time.to);
  }
  if (dashboard?.timezone) {
    params.set("timezone", dashboard.timezone);
  }
  if (!params.get("theme")) {
    params.set("theme", "light");
  }

  return params.toString();
}

// Grafana is proxied by nginx under the same origin as the React app, so the
// iframe is readable cross-frame. Prefer whatever time range / view the user
// currently has live in the embed over the dashboard's server-saved default —
// otherwise every refresh silently discards in-iframe changes (Viewer-only
// anonymous access means the user can't "Save" the dashboard to persist them).
function getLiveIframeQuery(iframe) {
  try {
    const search = iframe?.contentWindow?.location?.search;
    if (!search) return null;
    const params = new URLSearchParams(search);
    params.delete("kiosk");
    params.delete("_refresh");
    const result = params.toString();
    return result || null;
  } catch {
    // Cross-origin (e.g. Grafana not proxied same-origin in this deployment).
    return null;
  }
}

export default function Dashboard({ user }) {
  const location = useLocation();
  const [date] = useState(new Date());
  const [daily, setDaily] = useState(null);
  const [loadingDaily, setLoadingDaily] = useState(true);
  const kpiSectionRef = useRef(null);
  const [isKpiVisible, setIsKpiVisible] = useState(false);
  const [animatedKpis, setAnimatedKpis] = useState({});
  const [printingUid, setPrintingUid] = useState(null);
  const [pdfToast, setPdfToast] = useState(null);
  const [pdfElapsed, setPdfElapsed] = useState(0);
  const pdfElapsedTimerRef = useRef(null);
  const [dashboardQueriesByUid, setDashboardQueriesByUid] = useState(
    DASHBOARD_QUERIES_BY_UID
  );
  const [grafanaRefreshKeys, setGrafanaRefreshKeys] = useState(() => {
    const now = Date.now();
    return {
      [TRS_DASHBOARD_UID]: now,
      [EMPAQUETAGE_DASHBOARD_UID]: now,
      [PATES_DASHBOARD_UID]: now,
    };
  });
  const grafanaVersionByUidRef = useRef({});
  const grafanaIframeRefs = useRef({});
  const pdfToastTimeoutRef = useRef(null);

  useEffect(() => {
    const d = formatDateISO(date);

    fetchDailySummary(d)
      .then(setDaily)
      .catch(() => setDaily(null))
      .finally(() => setLoadingDaily(false));
  }, [date]);

  // Live push on top of the initial fetch above — same payload shape as
  // fetchDailySummary(), so it just keeps `daily` fresh with zero new
  // rendering logic. If the socket never connects, the REST fetch already
  // rendered correct (non-live) data, so there's no regression.
  const liveKpis = useLiveKpis();
  useEffect(() => {
    if (liveKpis) {
      setDaily(liveKpis);
    }
  }, [liveKpis]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      [TRS_DASHBOARD_UID, EMPAQUETAGE_DASHBOARD_UID, PATES_DASHBOARD_UID].forEach((uid) => {
        const params = Object.fromEntries(new URLSearchParams(dashboardQueriesByUid[uid] || "").entries());
        preRenderGrafanaPanels(uid, { from: params.from, to: params.to });
      });
    }, 1000);
    return () => window.clearTimeout(timer);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!location.hash) return;

    window.requestAnimationFrame(() => {
      const target = document.querySelector(location.hash);
      target?.scrollIntoView({ behavior: "smooth", block: "start" });
    });
  }, [location.hash]);

  useEffect(() => {
    const section = kpiSectionRef.current;
    if (!section) return undefined;

    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setIsKpiVisible(true);
        }
      },
      { threshold: 0.28 }
    );

    observer.observe(section);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (loadingDaily || !daily || !isKpiVisible) return undefined;

    const targets = {
      productionJour: daily.production_jour,
      productionPeriode: daily.production_periode,
      realisationCumulee: daily.realisation_cumul_pct,
      objectifMois: daily.objectif_mois,
      tauxArretGlobal: daily.taux_arret_global_pct,
    };
    const numericTargets = Object.fromEntries(
      Object.entries(targets).filter(([, value]) => {
        return value !== null && value !== undefined && !Number.isNaN(Number(value));
      })
    );

    const prefersReducedMotion = window.matchMedia?.(
      "(prefers-reduced-motion: reduce)"
    ).matches;

    if (prefersReducedMotion) {
      setAnimatedKpis(numericTargets);
      return undefined;
    }

    const durationMs = 1550;
    let frameId;
    let startTime;

    const animate = (timestamp) => {
      if (!startTime) startTime = timestamp;
      const progress = Math.min((timestamp - startTime) / durationMs, 1);
      const eased = easeOutExpo(progress);
      const nextValues = {};

      Object.entries(numericTargets).forEach(([key, value]) => {
        nextValues[key] = Number(value) * eased;
      });

      setAnimatedKpis(nextValues);

      if (progress < 1) {
        frameId = window.requestAnimationFrame(animate);
      } else {
        setAnimatedKpis(numericTargets);
      }
    };

    setAnimatedKpis(
      Object.fromEntries(Object.keys(numericTargets).map((key) => [key, 0]))
    );
    frameId = window.requestAnimationFrame(animate);

    return () => {
      if (frameId) {
        window.cancelAnimationFrame(frameId);
      }
    };
  }, [daily, isKpiVisible, loadingDaily]);

  useEffect(() => {
    let cancelled = false;
    let intervalId;

    const checkGrafanaVersions = async () => {
      try {
        const data = await fetchGrafanaDashboardVersions();
        const dashboards = data.dashboards || [];
        if (!dashboards.length || cancelled) {
          return;
        }

        const changedUids = [];
        dashboards.forEach((dashboard) => {
          const versionKey = `${dashboard.version}:${dashboard.updated || ""}`;
          const previousVersionKey = grafanaVersionByUidRef.current[dashboard.uid];
          const nextQuery = mergeDashboardSavedTime(
            dashboardQueriesByUid[dashboard.uid] || DASHBOARD_QUERIES_BY_UID[dashboard.uid],
            dashboard
          );

          if (nextQuery && nextQuery !== dashboardQueriesByUid[dashboard.uid]) {
            setDashboardQueriesByUid((current) => ({
              ...current,
              [dashboard.uid]: nextQuery,
            }));
          }

          if (previousVersionKey === undefined) {
            grafanaVersionByUidRef.current[dashboard.uid] = versionKey;
            return;
          }

          if (previousVersionKey !== versionKey) {
            grafanaVersionByUidRef.current[dashboard.uid] = versionKey;
            // The dashboard's Grafana definition actually changed (an editor
            // saved it) -- keep whatever time range the viewer currently has
            // live in the iframe instead of snapping back to the saved default.
            const liveQuery = getLiveIframeQuery(grafanaIframeRefs.current[dashboard.uid]);
            if (liveQuery) {
              setDashboardQueriesByUid((current) => ({
                ...current,
                [dashboard.uid]: liveQuery,
              }));
            }
            changedUids.push(dashboard.uid);
          }
        });

        if (changedUids.length) {
          const now = Date.now();
          setGrafanaRefreshKeys((current) => {
            const next = { ...current };
            changedUids.forEach((uid) => {
              next[uid] = now;
            });
            return next;
          });
        }
      } catch {
        // Keep the current iframe visible if Grafana version polling is unavailable.
      }
    };

    checkGrafanaVersions();
    intervalId = window.setInterval(checkGrafanaVersions, GRAFANA_VERSION_POLL_MS);

    return () => {
      cancelled = true;
      window.clearInterval(intervalId);
    };
  }, [dashboardQueriesByUid]);

  useEffect(() => {
    return () => {
      if (pdfToastTimeoutRef.current) {
        window.clearTimeout(pdfToastTimeoutRef.current);
      }
    };
  }, []);

  const role = user?.role?.toLowerCase() || "invite";
  const dataFooter = getDataFooter(daily);
  const periodFooter = getPeriodFooter(daily);
  const animatedValue = (key, fallback) => {
    if (!isKpiVisible) return fallback;
    return animatedKpis[key] ?? fallback;
  };
  const kpiPanels = [
    {
      label: "Production J-1",
      value: formatNumber(animatedValue("productionJour", daily?.production_jour)),
      footer: dataFooter,
      className: "production-kpi-primary",
    },
    {
      label: "Production periode",
      value: formatNumber(animatedValue("productionPeriode", daily?.production_periode)),
      footer: periodFooter,
      className: "production-kpi-cream",
    },
    {
      label: "% realisation cumulee",
      value: formatPercent(
        animatedValue("realisationCumulee", daily?.realisation_cumul_pct)
      ),
      footer: daily?.data_date ? `Objectif au ${daily.data_date}` : "Donnees indisponibles",
      className: "production-kpi-gold",
    },
    {
      label: "Objectif mois",
      value: formatNumber(animatedValue("objectifMois", daily?.objectif_mois)),
      footer: daily?.objectif_month ? `Mois objectif: ${daily.objectif_month}` : "Donnees indisponibles",
      className: "production-kpi-light",
    },
    {
      label: "Taux d'arret global",
      value: formatPercentAlready(
        animatedValue("tauxArretGlobal", daily?.taux_arret_global_pct)
      ),
      footer: periodFooter,
      className: "production-kpi-rose",
    },
  ];

  const grafanaEndpoint =
    process.env.REACT_APP_GRAFANA_DASHBOARD_URL ||
    process.env.REACT_APP_GRAFANA_REDIRECT_ENDPOINT ||
    `${window.location.origin}${DASHBOARD_PATHS_BY_UID[TRS_DASHBOARD_UID]}?${
      dashboardQueriesByUid[TRS_DASHBOARD_UID]
    }`;

  const grafanaEmbedUrl =
    process.env.REACT_APP_GRAFANA_EMBED_URL ||
    `${DASHBOARD_PATHS_BY_UID[TRS_DASHBOARD_UID]}?${
      dashboardQueriesByUid[TRS_DASHBOARD_UID]
    }&kiosk`;

  const patesGrafanaEndpoint =
    process.env.REACT_APP_PATES_GRAFANA_DASHBOARD_URL ||
    `${window.location.origin}${DASHBOARD_PATHS_BY_UID[PATES_DASHBOARD_UID]}?${
      dashboardQueriesByUid[PATES_DASHBOARD_UID]
    }`;

  const patesGrafanaEmbedUrl =
    process.env.REACT_APP_PATES_GRAFANA_EMBED_URL ||
    `${DASHBOARD_PATHS_BY_UID[PATES_DASHBOARD_UID]}?${
      dashboardQueriesByUid[PATES_DASHBOARD_UID]
    }&kiosk`;

  const empaquetageGrafanaEndpoint =
    process.env.REACT_APP_EMPAQUETAGE_GRAFANA_DASHBOARD_URL ||
    `${window.location.origin}${DASHBOARD_PATHS_BY_UID[EMPAQUETAGE_DASHBOARD_UID]}?${
      dashboardQueriesByUid[EMPAQUETAGE_DASHBOARD_UID]
    }`;

  const empaquetageGrafanaEmbedUrl =
    process.env.REACT_APP_EMPAQUETAGE_GRAFANA_EMBED_URL ||
    `${DASHBOARD_PATHS_BY_UID[EMPAQUETAGE_DASHBOARD_UID]}?${
      dashboardQueriesByUid[EMPAQUETAGE_DASHBOARD_UID]
    }&kiosk`;

  const getDashboardPrintOptions = (uid) => {
    const params = new URLSearchParams(dashboardQueriesByUid[uid] || "");
    return Object.fromEntries(params.entries());
  };

  const withGrafanaRefresh = (url, uid) => {
    const separator = url.includes("?") ? "&" : "?";
    return `${url}${separator}_refresh=${grafanaRefreshKeys[uid] || Date.now()}`;
  };

  const refreshGrafanaDashboard = async (uid) => {
    // Capture whatever the viewer currently has live in the iframe (date
    // range, panel view, ...) before we touch anything -- this is the fix
    // for "Actualiser" discarding in-iframe changes, since Viewer-only
    // anonymous access means those changes can never be saved server-side.
    const liveQuery = getLiveIframeQuery(grafanaIframeRefs.current[uid]);
    try {
      const data = await fetchGrafanaDashboardVersions();
      const dashboard = (data.dashboards || []).find((item) => item.uid === uid);
      setDashboardQueriesByUid((current) => ({
        ...current,
        [uid]:
          liveQuery ||
          (dashboard
            ? mergeDashboardSavedTime(current[uid] || DASHBOARD_QUERIES_BY_UID[uid], dashboard)
            : current[uid] || DASHBOARD_QUERIES_BY_UID[uid]),
      }));
      if (dashboard) {
        grafanaVersionByUidRef.current[uid] = `${dashboard.version}:${dashboard.updated || ""}`;
      }
    } catch {
      if (liveQuery) {
        setDashboardQueriesByUid((current) => ({
          ...current,
          [uid]: liveQuery,
        }));
      }
      // Still force the iframe to reload even if the version endpoint is unavailable.
    } finally {
      setGrafanaRefreshKeys((current) => ({
        ...current,
        [uid]: Date.now(),
      }));
    }
  };

  const _stopPdfTimer = () => {
    if (pdfElapsedTimerRef.current) {
      window.clearInterval(pdfElapsedTimerRef.current);
      pdfElapsedTimerRef.current = null;
    }
    setPdfElapsed(0);
  };

  const handlePrintDashboard = async (uid) => {
    if (printingUid) return;

    setPrintingUid(uid);
    if (pdfToastTimeoutRef.current) window.clearTimeout(pdfToastTimeoutRef.current);
    _stopPdfTimer();
    setPdfElapsed(0);

    // Show persistent loading toast — it stays until done
    setPdfToast({ title: "Telechargement en cours", status: "loading" });

    // Tick elapsed seconds every 1s
    pdfElapsedTimerRef.current = window.setInterval(
      () => setPdfElapsed((s) => s + 1),
      1000
    );

    try {
      const options = getDashboardPrintOptions(uid);
      const { job_id } = await startGrafanaReportRender(uid, options);

      // First check at 500 ms (instant if cached)
      const delays = [500, ...Array(89).fill(2000)];
      for (const delay of delays) {
        await new Promise((r) => window.setTimeout(r, delay));
        const job = await getGrafanaRenderJobStatus(job_id);

        if (job.status === "done") {
          _stopPdfTimer();
          const link = document.createElement("a");
          link.href = getGrafanaRenderJobDownloadUrl(job_id);
          link.download = `grafana-dashboard-${uid}.pdf`;
          link.rel = "noopener noreferrer";
          document.body.appendChild(link);
          link.click();
          link.remove();
          setPdfToast({ title: "Telechargement lance", message: "Votre PDF arrive dans les telechargements.", status: "success" });
          pdfToastTimeoutRef.current = window.setTimeout(() => setPdfToast(null), 4200);
          return;
        }

        if (job.status === "error") {
          _stopPdfTimer();
          setPdfToast({ title: "Erreur de generation", message: job.error || "Impossible de generer le PDF.", status: "loading" });
          pdfToastTimeoutRef.current = window.setTimeout(() => setPdfToast(null), 5000);
          return;
        }
      }

      _stopPdfTimer();
      setPdfToast({ title: "Delai depasse", message: "La generation a pris trop de temps.", status: "loading" });
      pdfToastTimeoutRef.current = window.setTimeout(() => setPdfToast(null), 5000);
    } catch {
      _stopPdfTimer();
      setPdfToast({ title: "Erreur", message: "Impossible de lancer la generation du PDF.", status: "loading" });
      pdfToastTimeoutRef.current = window.setTimeout(() => setPdfToast(null), 5000);
    } finally {
      setPrintingUid(null);
    }
  };

  return (
    <div className="dashboard dashboard-warda-page">
      {pdfToast && (
        <div
          className={`pdf-download-toast pdf-download-toast-${pdfToast.status}`}
          role="status"
          aria-live="polite"
        >
          <span className="pdf-download-toast-icon">
            <DownloadToastIcon />
          </span>
          <span className="pdf-download-toast-copy">
            <strong>{pdfToast.title}</strong>
            {pdfToast.status === "loading" && !pdfToast.message ? (
              <span className="pdf-toast-progress">
                <span className="pdf-toast-dots" />
                {pdfElapsed > 0 && (
                  <span className="pdf-toast-elapsed">
                    {pdfElapsed < 90
                      ? `~${90 - pdfElapsed}s`
                      : "encore quelques secondes..."}
                  </span>
                )}
              </span>
            ) : (
              <span>{pdfToast.message}</span>
            )}
          </span>
        </div>
      )}

      <section className="production-overview">
        <div className="production-overview-left">
          <span className="production-overview-title">Vue production</span>
        </div>
        <div className="production-overview-right">
          <span className="production-overview-date">{formatDateISO(date)}</span>
          <NotificationBell role={role} userId={user?.id} />
          <span className="navbar-live">
            <span className="live-dot" />
            <span className="live-label">Direct</span>
          </span>
        </div>
      </section>

      <div className="dashboard-header">
        <div>
          <span className="dashboard-section-kicker">Production Overview</span>
          <h1 className="dashboard-title">Production Performance Dashboard</h1>
          <p className="dashboard-subtitle">
            Monitor production indicators, trends, and operational performance.
          </p>
          <p className="dashboard-date-role">
            {formatDateISO(date)} - connect&eacute; en tant que <strong>{role}</strong>
          </p>
        </div>
        <div className="dashboard-badge" aria-hidden="true">II</div>
      </div>

      <section
        className={`production-kpi-section ${
          isKpiVisible ? "production-kpi-section-visible" : ""
        }`}
        aria-label="Indicateurs production"
        ref={kpiSectionRef}
      >
        <div className="production-kpi-heading">
          <span className="dashboard-section-kicker">Indicateurs production</span>
          <h2>Suivi J-1 et cumul de la periode</h2>
        </div>
        <div className="production-kpi-grid">
          {kpiPanels.map((panel, index) => (
            <article
              className={`production-kpi-card ${panel.className}`}
              key={panel.label}
              style={{ "--kpi-index": index }}
            >
              <span className="production-kpi-label">{panel.label}</span>
              <strong className="production-kpi-value">
                <span>{loadingDaily ? "Chargement..." : panel.value}</span>
              </strong>
              <span className="production-kpi-footer">
                {loadingDaily ? "Chargement des donnees..." : panel.footer}
              </span>
            </article>
          ))}
        </div>
      </section>

      <section className="dashboard-section-banner dashboard-section-banner-soft">
        <span className="dashboard-section-kicker">Grafana</span>
        <h2>Dashboard Pâtes standard en direct</h2>
      </section>

      <section className="panel grafana-panel" id="pates-standard-section">
        <div className="grafana-panel-header">
          <div>
            <h2 className="panel-title">Dashboard Pâtes standard en direct</h2>
            <p className="grafana-panel-subtitle">
              Analysez le TRS, les arr&ecirc;ts, les pertes et les indicateurs de
              production directement dans Grafana.
            </p>
          </div>
          <span className="grafana-badge">Grafana</span>
        </div>
        <div className="grafana-panel-actions">
          <button
            type="button"
            className="imports-upload-button dashboard-action-button"
            onClick={() =>
              window.open(grafanaEndpoint, "_blank", "noopener,noreferrer")
            }
          >
            <DashboardButtonIcon />
            <span>Ouvrir le dashboard Pâtes Standard</span>
          </button>
          <button
            type="button"
            className="imports-upload-button dashboard-action-button dashboard-refresh-button"
            onClick={() => refreshGrafanaDashboard(TRS_DASHBOARD_UID)}
          >
            <DashboardButtonIcon />
            <span>Actualiser Grafana</span>
          </button>
          <button
            type="button"
            className="imports-upload-button dashboard-action-button dashboard-print-button"
            disabled={Boolean(printingUid)}
            onClick={() => handlePrintDashboard(TRS_DASHBOARD_UID)}
          >
            <PrintButtonIcon />
            <span>Imprimer Pâtes Standard</span>
          </button>
        </div>
        <div className="grafana-embed-wrapper">
          <iframe
            ref={(el) => {
              grafanaIframeRefs.current[TRS_DASHBOARD_UID] = el;
            }}
            src={withGrafanaRefresh(grafanaEmbedUrl, TRS_DASHBOARD_UID)}
            title="Grafana Pâtes Standard Dashboard"
            className="grafana-iframe"
            loading="eager"
          />
        </div>
      </section>

      <section className="dashboard-section-banner dashboard-section-banner-soft">
        <span className="dashboard-section-kicker">Grafana</span>
        <h2>Empaquetage</h2>
      </section>

      <section className="panel grafana-panel" id="empaquetage-section">
        <div className="grafana-panel-header">
          <div>
            <h2 className="panel-title">Dashboard Empaquetage</h2>
            <p className="grafana-panel-subtitle">
              Consultez les indicateurs d&apos;empaquetage directement dans Grafana.
            </p>
          </div>
          <span className="grafana-badge">Grafana</span>
        </div>
        <div className="grafana-panel-actions">
          <button
            type="button"
            className="imports-upload-button dashboard-action-button"
            onClick={() =>
              window.open(
                empaquetageGrafanaEndpoint,
                "_blank",
                "noopener,noreferrer"
              )
            }
          >
            <DashboardButtonIcon />
            <span>Ouvrir Empaquetage</span>
          </button>
          <button
            type="button"
            className="imports-upload-button dashboard-action-button dashboard-refresh-button"
            onClick={() => refreshGrafanaDashboard(EMPAQUETAGE_DASHBOARD_UID)}
          >
            <DashboardButtonIcon />
            <span>Actualiser Grafana</span>
          </button>
          <button
            type="button"
            className="imports-upload-button dashboard-action-button dashboard-print-button"
            disabled={Boolean(printingUid)}
            onClick={() => handlePrintDashboard(EMPAQUETAGE_DASHBOARD_UID)}
          >
            <PrintButtonIcon />
            <span>Imprimer Empaquetage</span>
          </button>
        </div>
        <div className="grafana-embed-wrapper">
          <iframe
            ref={(el) => {
              grafanaIframeRefs.current[EMPAQUETAGE_DASHBOARD_UID] = el;
            }}
            src={withGrafanaRefresh(empaquetageGrafanaEmbedUrl, EMPAQUETAGE_DASHBOARD_UID)}
            title="Grafana Empaquetage Dashboard"
            className="grafana-iframe"
            loading="lazy"
          />
        </div>
      </section>

      <section className="dashboard-section-banner dashboard-section-banner-soft">
        <span className="dashboard-section-kicker">Grafana</span>
        <h2>P&acirc;tes sp&eacute;ciales</h2>
      </section>

      <section className="panel grafana-panel" id="trs-lines-section">
        <div className="grafana-panel-header">
          <div>
            <h2 className="panel-title">Dashboard P&acirc;tes sp&eacute;ciales</h2>
            <p className="grafana-panel-subtitle">
              Consultez les performances de production des p&acirc;tes sp&eacute;ciales
              directement dans Grafana.
            </p>
          </div>
          <div className="grafana-panel-badges">
            <span className="grafana-badge">Grafana</span>
            <span className="coming-soon-badge">Bient&ocirc;t disponible</span>
          </div>
        </div>
        <div className="coming-soon-wrap">
          <div className="coming-soon-blur">
            <div className="grafana-panel-actions">
              <button
                type="button"
                className="imports-upload-button dashboard-action-button"
                onClick={() =>
                  window.open(patesGrafanaEndpoint, "_blank", "noopener,noreferrer")
                }
              >
                <DashboardButtonIcon />
                <span>Ouvrir P&acirc;tes sp&eacute;ciales</span>
              </button>
              <button
                type="button"
                className="imports-upload-button dashboard-action-button dashboard-refresh-button"
                onClick={() => refreshGrafanaDashboard(PATES_DASHBOARD_UID)}
              >
                <DashboardButtonIcon />
                <span>Actualiser Grafana</span>
              </button>
              <button
                type="button"
                className="imports-upload-button dashboard-action-button dashboard-print-button"
                disabled={Boolean(printingUid)}
                onClick={() => handlePrintDashboard(PATES_DASHBOARD_UID)}
              >
                <PrintButtonIcon />
                <span>Imprimer P&acirc;tes sp&eacute;ciales</span>
              </button>
            </div>
            <div className="grafana-embed-wrapper">
              <iframe
                ref={(el) => {
                  grafanaIframeRefs.current[PATES_DASHBOARD_UID] = el;
                }}
                src={withGrafanaRefresh(patesGrafanaEmbedUrl, PATES_DASHBOARD_UID)}
                title="Grafana Production Dashboard"
                className="grafana-iframe"
                loading="lazy"
              />
            </div>
          </div>
          <div className="coming-soon-overlay">
            <div className="coming-soon-card">
              <span className="coming-soon-icon" aria-hidden="true">
                &#127837;
              </span>
              <h3 className="coming-soon-title">Bient&ocirc;t disponible</h3>
              <p className="coming-soon-note">
                Ce dashboard est en pause le temps de v&eacute;rifier que les
                donn&eacute;es p&acirc;tes sp&eacute;ciales sont compl&egrave;tes. Il sera
                r&eacute;activ&eacute; d&egrave;s que tout sera confirm&eacute;.
              </p>
              <div className="coming-soon-bar">
                <div className="coming-soon-bar-fill" />
              </div>
            </div>
          </div>
        </div>
      </section>

      <footer className="app-footer">
        <div className="footer-grid">
          <div className="footer-card">
            <div className="footer-card-title">Support</div>
            <div className="footer-card-text">(+216) 73.211.511 - contact@rose-blanche.com</div>
          </div>

          <div className="footer-card">
            <div className="footer-card-title">Suivi TRS</div>
            <div className="footer-card-text">
              Suivez la disponibilit&eacute;, la performance et la qualit&eacute; de chaque ligne.
            </div>
          </div>

          <div className="footer-card">
            <div className="footer-card-title">Feuille de route IA</div>
            <div className="footer-card-text">
              Prochaine &eacute;tape: TRS pr&eacute;dictif, alertes arr&ecirc;ts et radar qualit&eacute;.
            </div>
          </div>
        </div>

        <div className="app-footer-bottom">
          <span>&copy; {new Date().getFullYear()} Industrial Intelligence</span>
          <span>Production performance dashboard</span>
        </div>
      </footer>
    </div>
  );
}
