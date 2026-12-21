import React from "react";
import { useNavigate } from "react-router-dom";

export default function SessionExpiredToast({ onDismiss }) {
  const navigate = useNavigate();

  const handleLogin = () => {
    onDismiss();
    navigate("/login");
  };

  return (
    <div className="session-overlay" role="dialog" aria-modal="true" aria-labelledby="session-title">
      <div className="session-toast">
        <div className="session-toast-glow" />

        <div className="session-toast-icon-wrap">
          <svg className="session-toast-lock" viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <rect x="5" y="11" width="14" height="10" rx="3" fill="currentColor" opacity="0.15" />
            <rect x="5" y="11" width="14" height="10" rx="3" stroke="currentColor" strokeWidth="1.6" />
            <path d="M8 11V7.5a4 4 0 0 1 8 0V11" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
            <circle cx="12" cy="16" r="1.6" fill="currentColor" />
            <line x1="12" y1="17.6" x2="12" y2="19.2" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
          </svg>
        </div>

        <h2 id="session-title" className="session-toast-title">Session expirée</h2>

        <div className="session-toast-divider" />

        <p className="session-toast-message">
          Votre session a expiré pour des raisons de sécurité.<br />
          Veuillez vous reconnecter pour continuer.
        </p>

        <button className="session-toast-btn" onClick={handleLogin}>
          <svg className="session-btn-icon" viewBox="0 0 20 20" fill="none" aria-hidden="true">
            <path d="M3 10h12M11 6l4 4-4 4" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
          Se connecter
        </button>
      </div>
    </div>
  );
}
