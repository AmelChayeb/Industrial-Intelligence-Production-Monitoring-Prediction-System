import React, { useEffect, useRef, useState } from "react";
import {
  fetchGrafanaDashboardVersions,
  preRenderGrafanaPanels,
  startGrafanaReportRender,
  getGrafanaRenderJobStatus,
  getGrafanaRenderJobDownloadUrl,
} from "../services/api";
import NotificationBell from "../components/NotificationBell";

function formatDateISO(date) {
  return date.toISOString().slice(0, 10);
}

function OpenIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M7 17 17 7" />
      <path d="M9 7h8v8" />
      <path d="M5 19h14" />
    </svg>
  );
}

function RefreshIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M3 12a9 9 0 0 1 15.3-6.4L21 8" />
      <path d="M21 3v5h-5" />
      <path d="M21 12a9 9 0 0 1-15.3 6.4L3 16" />
      <path d="M3 21v-5h5" />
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

const COCKPIT_DASHBOARD_UID = "demo-cockpit";
const COCKPIT_DASHBOARD_PATH = "/grafana/d/demo-cockpit/production-overview";
const COCKPIT_DASHBOARD_QUERY =
  "orgId=1&from=now-7d&to=now&timezone=browser&theme=light";
const GRAFANA_VERSION_POLL_MS = 5000;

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

export default function Cockpit({ user }) {
  const [date] = useState(new Date());
  const [dashboardQuery, setDashboardQuery] = useState(COCKPIT_DASHBOARD_QUERY);
  const [refreshKey, setRefreshKey] = useState(() => Date.now());
  const [printing, setPrinting] = useState(false);
  const [pdfToast, setPdfToast] = useState(null);
  const [pdfElapsed, setPdfElapsed] = useState(0);
  const pdfElapsedTimerRef = useRef(null);
  const pdfToastTimeoutRef = useRef(null);
  const grafanaVersionRef = useRef(null);
  const grafanaIframeRef = useRef(null);

  const role = user?.role?.toLowerCase() || "invite";

  useEffect(() => {
    const timer = window.setTimeout(() => {
      const params = Object.fromEntries(new URLSearchParams(dashboardQuery).entries());
      preRenderGrafanaPanels(COCKPIT_DASHBOARD_UID, { from: params.from, to: params.to });
    }, 1000);
    return () => window.clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    let cancelled = false;

    const checkGrafanaVersion = async () => {
      try {
        const data = await fetchGrafanaDashboardVersions();
        const dashboard = (data.dashboards || []).find(
          (item) => item.uid === COCKPIT_DASHBOARD_UID
        );
        if (!dashboard || cancelled) return;

        const versionKey = `${dashboard.version}:${dashboard.updated || ""}`;
        const nextQuery = mergeDashboardSavedTime(dashboardQuery, dashboard);

        if (nextQuery && nextQuery !== dashboardQuery) {
          setDashboardQuery(nextQuery);
        }

        if (grafanaVersionRef.current === null) {
          grafanaVersionRef.current = versionKey;
          return;
        }

        if (grafanaVersionRef.current !== versionKey) {
          grafanaVersionRef.current = versionKey;
          // The dashboard's Grafana definition actually changed (an editor
          // saved it) -- keep whatever time range the viewer currently has
          // live in the iframe instead of snapping back to the saved default.
          const liveQuery = getLiveIframeQuery(grafanaIframeRef.current);
          if (liveQuery) {
            setDashboardQuery(liveQuery);
          }
          setRefreshKey(Date.now());
        }
      } catch {
        // Keep the current iframe visible if Grafana version polling is unavailable.
      }
    };

    checkGrafanaVersion();
    const intervalId = window.setInterval(checkGrafanaVersion, GRAFANA_VERSION_POLL_MS);

    return () => {
      cancelled = true;
      window.clearInterval(intervalId);
    };
  }, [dashboardQuery]);

  useEffect(() => {
    return () => {
      if (pdfToastTimeoutRef.current) {
        window.clearTimeout(pdfToastTimeoutRef.current);
      }
      if (pdfElapsedTimerRef.current) {
        window.clearInterval(pdfElapsedTimerRef.current);
      }
    };
  }, []);

  const cockpitEndpoint = `${window.location.origin}${COCKPIT_DASHBOARD_PATH}?${dashboardQuery}`;
  const cockpitEmbedUrl = `${COCKPIT_DASHBOARD_PATH}?${dashboardQuery}&kiosk`;

  const withRefresh = (url) => {
    const separator = url.includes("?") ? "&" : "?";
    return `${url}${separator}_refresh=${refreshKey}`;
  };

  const refreshGrafanaDashboard = async () => {
    // Capture whatever the viewer currently has live in the iframe (date
    // range, panel view, ...) before we touch anything -- this is the fix
    // for "Actualiser" discarding in-iframe changes, since Viewer-only
    // anonymous access means those changes can never be saved server-side.
    const liveQuery = getLiveIframeQuery(grafanaIframeRef.current);
    try {
      const data = await fetchGrafanaDashboardVersions();
      const dashboard = (data.dashboards || []).find(
        (item) => item.uid === COCKPIT_DASHBOARD_UID
      );
      setDashboardQuery((current) =>
        liveQuery || (dashboard ? mergeDashboardSavedTime(current, dashboard) : current)
      );
      if (dashboard) {
        grafanaVersionRef.current = `${dashboard.version}:${dashboard.updated || ""}`;
      }
    } catch {
      if (liveQuery) {
        setDashboardQuery(liveQuery);
      }
      // Still force the iframe to reload even if the version endpoint is unavailable.
    } finally {
      setRefreshKey(Date.now());
    }
  };

  const _stopPdfTimer = () => {
    if (pdfElapsedTimerRef.current) {
      window.clearInterval(pdfElapsedTimerRef.current);
      pdfElapsedTimerRef.current = null;
    }
    setPdfElapsed(0);
  };

  const handlePrintDashboard = async () => {
    if (printing) return;

    setPrinting(true);
    if (pdfToastTimeoutRef.current) window.clearTimeout(pdfToastTimeoutRef.current);
    _stopPdfTimer();
    setPdfElapsed(0);
    setPdfToast({ title: "Telechargement en cours", status: "loading" });
    pdfElapsedTimerRef.current = window.setInterval(() => setPdfElapsed((s) => s + 1), 1000);

    try {
      const options = Object.fromEntries(new URLSearchParams(dashboardQuery).entries());
      const { job_id } = await startGrafanaReportRender(COCKPIT_DASHBOARD_UID, options);

      const delays = [500, ...Array(89).fill(2000)];
      for (const delay of delays) {
        await new Promise((r) => window.setTimeout(r, delay));
        const job = await getGrafanaRenderJobStatus(job_id);

        if (job.status === "done") {
          _stopPdfTimer();
          const link = document.createElement("a");
          link.href = getGrafanaRenderJobDownloadUrl(job_id);
          link.download = `grafana-dashboard-${COCKPIT_DASHBOARD_UID}.pdf`;
          link.rel = "noopener noreferrer";
          document.body.appendChild(link);
          link.click();
          link.remove();
          setPdfToast({
            title: "Telechargement lance",
            message: "Votre PDF arrive dans les telechargements.",
            status: "success",
          });
          pdfToastTimeoutRef.current = window.setTimeout(() => setPdfToast(null), 4200);
          return;
        }

        if (job.status === "error") {
          _stopPdfTimer();
          setPdfToast({
            title: "Erreur de generation",
            message: job.error || "Impossible de generer le PDF.",
            status: "loading",
          });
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
      setPrinting(false);
    }
  };

  return (
    <div className="dashboard cockpit-page dashboard-warda-page">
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
                    {pdfElapsed < 90 ? `~${90 - pdfElapsed}s` : "encore quelques secondes..."}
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
          <span className="production-overview-title">Cockpit de pilotage</span>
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
          <span className="dashboard-section-kicker">Production Monitoring</span>
          <h1 className="dashboard-title cockpit-title">
            Production Performance Overview
          </h1>
          <p className="dashboard-subtitle">
            A unified view of production indicators, efficiency, and operational trends.
          </p>
          <p className="dashboard-date-role">
            {formatDateISO(date)} - connect&eacute; en tant que <strong>{role}</strong>
          </p>
        </div>
        <div className="dashboard-badge" aria-hidden="true">II</div>
      </div>

      <section className="dashboard-section-banner dashboard-section-banner-soft">
        <span className="dashboard-section-kicker">Grafana</span>
        <h2>Cockpit global en direct</h2>
      </section>

      <section className="panel grafana-panel cockpit-grafana-panel" id="cockpit-section">
        <div className="grafana-panel-header">
          <div>
            <h2 className="panel-title">Cockpit de pilotage &ndash; vue globale</h2>
            <p className="grafana-panel-subtitle">
              Suivez l&apos;ensemble des indicateurs cl&eacute;s de l&apos;usine dans un
              seul tableau de bord Grafana.
            </p>
          </div>
          <span className="grafana-badge">Grafana</span>
        </div>

        <div className="grafana-panel-actions">
          <button
            type="button"
            className="imports-upload-button dashboard-action-button"
            onClick={() => window.open(cockpitEndpoint, "_blank", "noopener,noreferrer")}
          >
            <OpenIcon />
            <span>Ouvrir le Cockpit</span>
          </button>
          <button
            type="button"
            className="imports-upload-button dashboard-action-button dashboard-refresh-button"
            onClick={refreshGrafanaDashboard}
          >
            <RefreshIcon />
            <span>Actualiser Grafana</span>
          </button>
          <button
            type="button"
            className="imports-upload-button dashboard-action-button dashboard-print-button"
            disabled={printing}
            onClick={handlePrintDashboard}
          >
            <PrintButtonIcon />
            <span>Imprimer le Cockpit</span>
          </button>
        </div>
        <div className="grafana-embed-wrapper">
          <iframe
            ref={grafanaIframeRef}
            src={withRefresh(cockpitEmbedUrl)}
            title="Grafana Cockpit Dashboard"
            className="grafana-iframe cockpit-iframe"
            loading="eager"
          />
        </div>
      </section>
    </div>
  );
}
