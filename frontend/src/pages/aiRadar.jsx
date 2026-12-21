import React, { useEffect, useRef, useState } from "react";
import api from "../services/api";
import {
  Chart as ChartJS,
  BarElement,
  CategoryScale,
  LinearScale,
  Tooltip,
  Legend,
} from "chart.js";
import { Bar } from "react-chartjs-2";

ChartJS.register(BarElement, CategoryScale, LinearScale, Tooltip, Legend);

// ─── Grafana dashboards config ───────────────────────────────────────────────
const RADAR_DASHBOARDS = [
  {
    id: "production-group-a",
    uid: "demo-anomaly-a",
    path: "/grafana/d/demo-anomaly-a/anomaly-overview",
    icon: "📈",
    eyebrow: "Radar IA",
    title: "Production Group A",
    subtitle: "Anomaly scores, recurring patterns, and efficiency trends.",
    accent: "violet",
  },
  {
    id: "production-group-b",
    uid: "demo-anomaly-b",
    path: "/grafana/d/demo-anomaly-b/anomaly-overview",
    icon: "📦",
    eyebrow: "Radar IA",
    title: "Production Group B",
    subtitle: "Anomaly detection and operational trend monitoring.",
    accent: "gold",
  },
  {
    id: "production-group-c",
    uid: "demo-anomaly-c",
    path: "/grafana/d/demo-anomaly-c/anomaly-overview",
    icon: "📊",
    eyebrow: "Radar IA",
    title: "Production Group C",
    subtitle: "Production anomaly and performance monitoring.",
    accent: "rose",
    comingSoon: true,
  },
];

const RADAR_QUERY = "orgId=1&from=now-6h&to=now&timezone=browser&theme=light";

// Grafana is proxied by nginx under the same origin as the React app, so the
// iframe is readable cross-frame. Prefer whatever time range / view the user
// currently has live in the embed over the base query -- otherwise "Actualiser"
// would discard in-iframe changes (Viewer-only anonymous access means the
// user can't "Save" the dashboard to persist them).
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

const WATCH_CARDS = [
  {
    icon: "📉",
    label: "Unexpected efficiency change",
    note: "A production efficiency value moves outside its recent historical pattern.",
  },
  {
    icon: "⏱️",
    label: "Unusual downtime trend",
    note: "Downtime differs from the expected operating pattern.",
  },
  {
    icon: "🔧",
    label: "Maintenance pattern change",
    note: "Maintenance indicators change from their usual pattern.",
  },
  {
    icon: "🔁",
    label: "Recurring stoppage pattern",
    note: "Repeated stoppages may warrant operational review.",
  },
  {
    icon: "📣",
    label: "Recurring quality concern",
    note: "Repeated quality signals may warrant further investigation.",
  },
];

// ─── Helpers ─────────────────────────────────────────────────────────────────
function trsEmoji(trs) {
  if (trs >= 80) return "🟢";
  if (trs >= 65) return "🟡";
  return "🔴";
}

function modelLabel(type) {
  if (type === "random_forest") return "🤖 RandomForest";
  if (type === "baseline_dow") return "📅 Baseline";
  return type;
}

// ─── PC Bar chart ─────────────────────────────────────────────────────────────
function PcBarChart({ lines }) {
  const labels = lines.map((l) => l.ligne_code);
  const values = lines.map((l) => l.predicted_trs);
  const colors = lines.map((l) =>
    l.predicted_trs >= 80
      ? "rgba(74,222,128,0.85)"
      : l.predicted_trs >= 65
      ? "rgba(251,191,36,0.85)"
      : "rgba(248,113,113,0.85)"
  );

  const data = {
    labels,
    datasets: [
      {
        label: "TRS prédit % (J+1)",
        data: values,
        backgroundColor: colors,
        borderRadius: 8,
        borderSkipped: false,
      },
    ],
  };

  const options = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: { display: false },
      tooltip: {
        callbacks: {
          label: (ctx) => {
            const line = lines[ctx.dataIndex];
            const ci =
              line.ci_low != null
                ? ` [${line.ci_low}–${line.ci_high}%]`
                : "";
            return `${ctx.parsed.y}%${ci}`;
          },
        },
      },
    },
    scales: {
      y: {
        min: 0,
        max: 100,
        ticks: {
          callback: (v) => `${v}%`,
          color: "#94a3b8",
        },
        grid: { color: "rgba(148,163,184,0.15)" },
      },
      x: {
        ticks: { color: "#94a3b8", font: { weight: "600" } },
        grid: { display: false },
      },
    },
  };

  return (
    <div style={{ height: 220 }}>
      <Bar data={data} options={options} />
    </div>
  );
}

// ─── Prediction card per line ─────────────────────────────────────────────────
function PredictionCard({ line }) {
  const emoji = trsEmoji(line.predicted_trs);
  const ci =
    line.ci_low != null
      ? `${line.ci_low} – ${line.ci_high} %`
      : "—";

  return (
    <div className="trs-pred-card">
      <div className="trs-pred-card-top">
        <span className="trs-pred-emoji">{emoji}</span>
        <span className="trs-pred-ligne">{line.ligne_code}</span>
        <span className="trs-pred-value">{line.predicted_trs} %</span>
      </div>
      <div className="trs-pred-card-meta">
        <span title="Intervalle de confiance (P10–P90)">📏 {ci}</span>
        {line.mae != null && (
          <span title="Erreur moyenne sur 30 jours de test">
            🎯 MAE {line.mae} pts
          </span>
        )}
        <span className="trs-pred-badge">{modelLabel(line.model_type)}</span>
      </div>
    </div>
  );
}

// ─── Placeholder section (EMP / PS not ready yet) ────────────────────────────
function PredictionPlaceholder({ icon, title, accent, lines, comingSoon }) {
  const hasData = !comingSoon && lines && lines.length > 0;
  const rfCount = hasData ? lines.filter((l) => l.model_type === "random_forest").length : 0;
  const allRf = hasData && rfCount === lines.length;
  const someRf = hasData && rfCount > 0 && !allRf;

  return (
    <div className={`trs-pred-placeholder trs-pred-placeholder--${accent}`}>
      <div className="trs-pred-placeholder-top">
        <span className="trs-pred-placeholder-icon">{icon}</span>
        <div>
          <div className="trs-pred-placeholder-title-row">
            <h3 className="trs-pred-placeholder-title">{title}</h3>
            {comingSoon && <span className="coming-soon-badge">Bientôt disponible</span>}
            {allRf && (
              <span className={`trs-pred-dept-badge trs-pred-dept-badge--${accent}`}>
                RandomForest ✅
              </span>
            )}
          </div>
          {allRf ? (
            <p className="trs-pred-placeholder-note">
              {lines.length} ligne{lines.length > 1 ? "s" : ""} prédites · modèle RandomForest 🤖 (historique suffisant, entraîné automatiquement)
            </p>
          ) : someRf ? (
            <p className="trs-pred-placeholder-note">
              {rfCount}/{lines.length} lignes en RandomForest 🤖 · le reste encore en Baseline (historique insuffisant)
            </p>
          ) : hasData ? (
            <p className="trs-pred-placeholder-note">
              {lines.length} ligne{lines.length > 1 ? "s" : ""} prédites · modèle Baseline (données insuffisantes pour RandomForest)
            </p>
          ) : comingSoon ? (
            <p className="trs-pred-placeholder-note">
              Pr&eacute;visions IA en pause le temps de v&eacute;rifier que les
              donn&eacute;es P&acirc;tes Sp&eacute;ciales sont compl&egrave;tes. Elles
              seront r&eacute;activ&eacute;es d&egrave;s que tout sera confirm&eacute;.
            </p>
          ) : (
            <p className="trs-pred-placeholder-note">
              ⏳ En attente de données — le modèle s'activera automatiquement
              dès que chaque ligne aura accumulé 90 jours d'historique.
            </p>
          )}
        </div>
      </div>
      {allRf && <PcBarChart lines={lines} />}
      {hasData && (
        <div className="trs-pred-grid">
          {lines.map((l) => (
            <PredictionCard key={l.ligne_code} line={l} />
          ))}
        </div>
      )}
      {!hasData && (
        <div className="trs-pred-placeholder-bar">
          <div className="trs-pred-placeholder-bar-fill" />
        </div>
      )}
    </div>
  );
}

// ─── Main predictions section ─────────────────────────────────────────────────
function TrsPrevisions() {
  const [data, setData] = useState(null); // { PC: [...], EMP: [...], PS: [...] }
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    api
      .get("/api/warda/ai/trs-predictions")
      .then((res) => setData(res.data))
      .catch(() => setError("Impossible de charger les prévisions."))
      .finally(() => setLoading(false));
  }, []);

  const pc = data?.PC ?? [];
  const emp = data?.EMP ?? [];
  const ps = data?.PS ?? [];
  const predDate = pc[0]?.prediction_date ?? emp[0]?.prediction_date ?? ps[0]?.prediction_date;

  return (
    <section className="panel trs-pred-section">
      {/* Header */}
      <div className="trs-pred-header">
        <div>
          <span className="dashboard-section-kicker">IA · Prévisions</span>
          <h2 className="panel-title">🔮 Prévisions TRS — Demain</h2>
          <p className="trs-pred-subtitle">
            Prediction J+1 par ligne · RandomForest (200 arbres) pour Pâtes
            Standard, Baseline jour-de-semaine pour EMP &amp; PS.
          </p>
        </div>
        <div className="trs-pred-header-right">
          {predDate && (
            <span className="trs-pred-date-chip">
              📅{" "}
              {new Date(predDate).toLocaleDateString("fr-FR", {
                weekday: "long",
                day: "numeric",
                month: "long",
              })}
            </span>
          )}
          <span className="ai-chip">Mise à jour quotidienne</span>
        </div>
      </div>

      {/* Legend */}
      <div className="trs-pred-legend">
        <span>🟢 ≥ 80 % Bon</span>
        <span>🟡 65–79 % À surveiller</span>
        <span>🔴 &lt; 65 % Critique</span>
      </div>

      {loading && (
        <div className="trs-pred-loading">
          <span className="trs-pred-spinner" />
          Chargement des prévisions…
        </div>
      )}

      {error && (
        <div className="trs-pred-error">
          ⚠️ {error}
        </div>
      )}

      {!loading && !error && (
        <>
          {/* ── Pâtes Standard (PC) — Full RF section ── */}
          <div className="trs-pred-dept trs-pred-dept--violet">
            <div className="trs-pred-dept-header">
              <span className="trs-pred-dept-icon">🌾</span>
              <div>
                <h3 className="trs-pred-dept-title">Pâtes Standard</h3>
                <p className="trs-pred-dept-note">
                  {pc.length} lignes · RandomForest 🤖 · Confiance P10–P90
                </p>
              </div>
              <span className="trs-pred-dept-badge trs-pred-dept-badge--violet">
                RandomForest ✅
              </span>
            </div>

            {pc.length > 0 ? (
              <>
                <PcBarChart lines={pc} />
                <div className="trs-pred-grid">
                  {pc.map((l) => (
                    <PredictionCard key={l.ligne_code} line={l} />
                  ))}
                </div>
              </>
            ) : (
              <p className="trs-pred-empty">
                Aucune prévision disponible pour aujourd'hui.
              </p>
            )}
          </div>

          {/* ── Empaquetage (EMP) — Placeholder / Baseline ── */}
          <PredictionPlaceholder
            icon="📦"
            title="Empaquetage"
            accent="gold"
            lines={emp}
          />

          {/* ── Pâtes Spéciales (PS) — Placeholder / Baseline ── */}
          <PredictionPlaceholder
            icon="🍝"
            title="Pâtes Spéciales"
            accent="rose"
            lines={ps}
            comingSoon
          />
        </>
      )}
    </section>
  );
}

// ─── Grafana iframe section ───────────────────────────────────────────────────
function GrafanaDashboardSection({ dashboard }) {
  const [dashboardQuery, setDashboardQuery] = useState(RADAR_QUERY);
  const [refreshKey, setRefreshKey] = useState(() => Date.now());
  const iframeRef = useRef(null);

  const embedUrl = `${dashboard.path}?${dashboardQuery}&kiosk`;
  const openUrl = `${window.location.origin}${dashboard.path}?${dashboardQuery}`;

  const withRefresh = (url) => {
    const separator = url.includes("?") ? "&" : "?";
    return `${url}${separator}_refresh=${refreshKey}`;
  };

  const refreshGrafanaDashboard = () => {
    // Capture whatever the viewer currently has live in the iframe (date
    // range, panel view, ...) before forcing a reload.
    const liveQuery = getLiveIframeQuery(iframeRef.current);
    if (liveQuery) {
      setDashboardQuery(liveQuery);
    }
    setRefreshKey(Date.now());
  };

  return (
    <section
      id={dashboard.id}
      className={`panel grafana-panel ai-radar-grafana-panel ai-radar-grafana-panel--${dashboard.accent}`}
    >
      <div className="grafana-panel-header ai-radar-panel-header">
        <div className="ai-radar-panel-heading">
          <span
            className={`ai-radar-panel-icon ai-radar-panel-icon--${dashboard.accent}`}
            aria-hidden="true"
          >
            {dashboard.icon}
          </span>
          <div>
            <span className="dashboard-section-kicker">{dashboard.eyebrow}</span>
            <h2 className="panel-title">{dashboard.title}</h2>
            <p className="grafana-panel-subtitle">{dashboard.subtitle}</p>
          </div>
        </div>
        <div className="grafana-panel-badges">
          <span className={`grafana-badge ai-radar-badge-pill ai-radar-badge-pill--${dashboard.accent}`}>
            Grafana
          </span>
          {dashboard.comingSoon && (
            <span className="coming-soon-badge">Bientôt disponible</span>
          )}
        </div>
      </div>

      {dashboard.comingSoon ? (
        <div className="coming-soon-wrap">
          <div className="coming-soon-blur">
            <div className="grafana-panel-actions">
              <button type="button" className="imports-upload-button dashboard-action-button">
                <span>Ouvrir le dashboard {dashboard.title}</span>
              </button>
              <button
                type="button"
                className="imports-upload-button dashboard-action-button dashboard-refresh-button"
              >
                <span>Actualiser Grafana</span>
              </button>
            </div>
            <div className="grafana-embed-wrapper ai-radar-embed-wrapper">
              <iframe
                ref={iframeRef}
                src={withRefresh(embedUrl)}
                title={`Grafana Radar IA — ${dashboard.title}`}
                className="grafana-iframe ai-radar-iframe"
                loading="lazy"
              />
            </div>
          </div>
          <div className="coming-soon-overlay">
            <div className="coming-soon-card">
              <span className="coming-soon-icon" aria-hidden="true">
                {dashboard.icon}
              </span>
              <h3 className="coming-soon-title">Bientôt disponible</h3>
              <p className="coming-soon-note">
                Le radar IA {dashboard.title} est en pause le temps de vérifier
                que les données sont complètes. Il sera réactivé dès que tout
                sera confirmé.
              </p>
              <div className="coming-soon-bar">
                <div className="coming-soon-bar-fill" />
              </div>
            </div>
          </div>
        </div>
      ) : (
        <>
          <div className="grafana-panel-actions">
            <button
              type="button"
              className="imports-upload-button dashboard-action-button"
              onClick={() => window.open(openUrl, "_blank", "noopener,noreferrer")}
            >
              <span>Ouvrir le dashboard {dashboard.title}</span>
            </button>
            <button
              type="button"
              className="imports-upload-button dashboard-action-button dashboard-refresh-button"
              onClick={refreshGrafanaDashboard}
            >
              <span>Actualiser Grafana</span>
            </button>
          </div>

          <div className="grafana-embed-wrapper ai-radar-embed-wrapper">
            <iframe
              ref={iframeRef}
              src={withRefresh(embedUrl)}
              title={`Grafana Radar IA — ${dashboard.title}`}
              className="grafana-iframe ai-radar-iframe"
              loading="lazy"
            />
          </div>
        </>
      )}
    </section>
  );
}

// ─── Page root ────────────────────────────────────────────────────────────────
export default function AiRadarPage() {
  return (
    <div className="dashboard dashboard-warda-page ai-radar-page">
      <div className="dashboard-header ai-radar-header">
        <div>
          <span className="dashboard-section-kicker">Intelligence artificielle</span>
          <h1 className="dashboard-title">🔍 Radar IA</h1>
          <p className="dashboard-subtitle">
            Anomalies TRS, arrêts et réclamations répétitifs détectés
            automatiquement, ligne par ligne — sur les trois ateliers.
          </p>
          <p className="dashboard-date-role">
            Pâtes Standard · Empaquetage · Pâtes Spéciales
          </p>
        </div>
        <div className="dashboard-badge ai-radar-badge">
          <span className="ai-chip ai-radar-chip">IA · Phase 1</span>
        </div>
      </div>

      {/* Intro cards — what the radar watches */}
      <section className="panel ai-panel ai-radar-intro">
        <div className="ai-panel-header">
          <div>
            <h2 className="panel-title">Ce que le radar surveille</h2>
            <p className="ai-panel-subtitle">
              Un modèle IsolationForest par ligne, plus deux règles de
              répétition (arrêts et réclamations) — recalculés à la demande.
            </p>
          </div>
          <span className="ai-chip">5 détecteurs</span>
        </div>
        <div className="ai-grid">
          {WATCH_CARDS.map((card) => (
            <div className="ai-card" key={card.label}>
              <div className="ai-card-label">
                <span aria-hidden="true">{card.icon} </span>
                {card.label}
              </div>
              <p className="ai-card-note">{card.note}</p>
            </div>
          ))}
        </div>
      </section>

      {/* 🔮 TRS Predictions section */}
      <TrsPrevisions />

      {/* Grafana tabs nav */}
      <nav className="ai-radar-tabs" aria-label="Ateliers Radar IA">
        {RADAR_DASHBOARDS.map((dashboard) => (
          <a
            key={dashboard.id}
            href={`#${dashboard.id}`}
            className={`ai-radar-tab ai-radar-tab--${dashboard.accent}`}
          >
            <span aria-hidden="true">{dashboard.icon}</span>
            {dashboard.title}
          </a>
        ))}
      </nav>

      {/* Grafana iframes */}
      {RADAR_DASHBOARDS.map((dashboard) => (
        <GrafanaDashboardSection key={dashboard.id} dashboard={dashboard} />
      ))}
    </div>
  );
}
