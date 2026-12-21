import React, { useEffect, useRef, useState } from "react";
import { fetchDashboardAlerts } from "../services/api";

const POLL_INTERVAL_MS = 30000;
const SEEN_STORAGE_PREFIX = "industrial_seen_alert_ids_";

function loadSeenIds(userId) {
  if (!userId) return new Set();
  try {
    const raw = window.localStorage.getItem(`${SEEN_STORAGE_PREFIX}${userId}`);
    return raw ? new Set(JSON.parse(raw)) : new Set();
  } catch {
    return new Set();
  }
}

function saveSeenIds(userId, seenIds) {
  if (!userId) return;
  try {
    window.localStorage.setItem(`${SEEN_STORAGE_PREFIX}${userId}`, JSON.stringify(Array.from(seenIds)));
  } catch {
    // localStorage unavailable — seen state just won't persist
  }
}

function formatAlertDate(value) {
  if (!value) return "-";
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return "-";
  return parsed.toISOString().slice(0, 16).replace("T", " ");
}

function formatMetricValue(metric, value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return null;
  if (metric === "trs_jour") return `${(Number(value) * 100).toFixed(1)}%`;
  if (metric === "quantite_kg") return `${Number(value).toFixed(1)} kg`;
  if (metric === "reclamations") return `${Number(value).toFixed(0)}`;
  return `${Number(value)}`;
}

function formatPctChange(value, baseline) {
  if (
    value === null || value === undefined ||
    baseline === null || baseline === undefined ||
    Number(baseline) === 0 || Number.isNaN(Number(value)) || Number.isNaN(Number(baseline))
  ) {
    return null;
  }
  const pct = ((Number(value) - Number(baseline)) / Number(baseline)) * 100;
  return `${pct > 0 ? "+" : ""}${pct.toFixed(1)}%`;
}

function AlertMetricLine({ alert }) {
  const valueText = formatMetricValue(alert.metric, alert.value);
  if (!valueText) return null;
  const baselineText = formatMetricValue(alert.metric, alert.baseline);
  const pctText = formatPctChange(alert.value, alert.baseline);
  return (
    <p className="notification-bell-item-metric">
      {valueText}
      {baselineText && ` (référence ${baselineText}`}
      {baselineText && pctText && `, ${pctText}`}
      {baselineText && ")"}
    </p>
  );
}

function BellIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path
        d="M12 4a5 5 0 0 0-5 5v3.2c0 .5-.17.98-.48 1.37L5 15.5c-.6.75-.08 1.85.9 1.85h12.2c.98 0 1.5-1.1.9-1.85l-1.52-1.93A2.2 2.2 0 0 1 17 12.2V9a5 5 0 0 0-5-5Z"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinejoin="round"
      />
      <path d="M9.5 19a2.5 2.5 0 0 0 5 0" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
    </svg>
  );
}

export default function NotificationBell({ role, userId }) {
  const [alerts, setAlerts] = useState([]);
  const [open, setOpen] = useState(false);
  const [seenIds, setSeenIds] = useState(() => loadSeenIds(userId));
  const wrapRef = useRef(null);

  const normalizedRole = (role || "").toLowerCase();
  const canSeeAlerts = normalizedRole === "admin" || normalizedRole === "director";

  useEffect(() => {
    setSeenIds(loadSeenIds(userId));
  }, [userId]);

  useEffect(() => {
    if (!canSeeAlerts) return undefined;

    let cancelled = false;

    const load = async () => {
      try {
        const data = await fetchDashboardAlerts();
        if (!cancelled) setAlerts(Array.isArray(data) ? data : []);
      } catch {
        // keep last known alerts on a transient fetch error
      }
    };

    load();
    const intervalId = window.setInterval(load, POLL_INTERVAL_MS);
    return () => {
      cancelled = true;
      window.clearInterval(intervalId);
    };
  }, [canSeeAlerts]);

  useEffect(() => {
    if (!open) return undefined;
    const handleClickOutside = (event) => {
      if (wrapRef.current && !wrapRef.current.contains(event.target)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, [open]);

  if (!canSeeAlerts) return null;

  const unseenCount = alerts.filter((alert) => !seenIds.has(alert.id)).length;

  const handleToggle = () => {
    setOpen((wasOpen) => {
      const willOpen = !wasOpen;
      if (willOpen && alerts.length > 0) {
        setSeenIds((prev) => {
          const next = new Set(prev);
          alerts.forEach((alert) => next.add(alert.id));
          saveSeenIds(userId, next);
          return next;
        });
      }
      return willOpen;
    });
  };

  return (
    <div className="notification-bell" ref={wrapRef}>
      <button
        type="button"
        className="notification-bell-btn"
        aria-label="Notifications"
        aria-expanded={open}
        onClick={handleToggle}
      >
        <BellIcon />
        {unseenCount > 0 && (
          <span className="notification-bell-badge">{unseenCount > 99 ? "99+" : unseenCount}</span>
        )}
      </button>

      {open && (
        <div className="notification-bell-dropdown" role="menu">
          <div className="notification-bell-dropdown-heading">Alertes actives</div>
          {alerts.length === 0 ? (
            <p className="notification-bell-empty">Aucune alerte active.</p>
          ) : (
            <ul className="notification-bell-list">
              {alerts.map((alert) => (
                <li key={alert.id} className={`notification-bell-item alert-${alert.severity}`}>
                  <div className="notification-bell-item-top">
                    <strong>
                      {seenIds.has(alert.id) && (
                        <span className="notification-bell-seen" title="Vu" aria-label="Vu">
                          ✅
                        </span>
                      )}
                      {alert.title}
                    </strong>
                    <span className="notification-bell-item-date">{formatAlertDate(alert.detected_at)}</span>
                  </div>
                  {alert.department && (
                    <span className="notification-bell-item-dept">{alert.department}</span>
                  )}
                  <p>{alert.message}</p>
                  <AlertMetricLine alert={alert} />
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
