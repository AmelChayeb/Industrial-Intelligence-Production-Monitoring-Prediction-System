import { Link, useLocation } from "react-router-dom";

export default function Navbar({ user, onLogout }) {
  const location = useLocation();
  const isAdmin = user?.role?.toLowerCase() === "admin";
  const currentHash = location.hash || "#pates-standard-section";

  const cockpitClass =
    location.pathname === "/cockpit" ? "nav-button nav-button-active" : "nav-button";
  const dashboardClass =
    location.pathname === "/dashboard" && currentHash === "#pates-standard-section"
      ? "nav-button nav-button-active"
      : "nav-button";
  const aiRadarClass =
    location.pathname === "/ai-radar" ? "nav-button nav-button-active nav-button-ai" : "nav-button nav-button-ai";

  const scrollToSection = (event, sectionId) => {
    if (location.pathname !== "/dashboard" || currentHash !== `#${sectionId}`) return;

    event.preventDefault();
    document
      .getElementById(sectionId)
      ?.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  return (
    <aside className="navbar">
      <div className="navbar-brand">
        <div>
          <div className="navbar-title">Industrial Intelligence</div>
          <div className="navbar-subtitle">Production Monitoring</div>
        </div>
      </div>

      <nav className="navbar-menu">
        <div className="nav-section-label">Cockpit</div>
        <Link to="/cockpit" className={cockpitClass}>
          Cockpit de pilotage
        </Link>

        <div className="nav-section-label">Dashboard</div>
        <Link
          to="/dashboard#pates-standard-section"
          className={dashboardClass}
          onClick={(event) => scrollToSection(event, "pates-standard-section")}
        >
          Production Overview
        </Link>

        <div className="nav-section-label">Intelligence</div>
        <Link to="/ai-radar" className={aiRadarClass}>
          <span>🔍 Radar IA</span>
          <span className="nav-button-ai-badge">IA</span>
        </Link>

      </nav>

      {user && (
        <div className="navbar-account">
          <div className="navbar-user">
            <span className="navbar-user-name">{user.username}</span>
            <span className="navbar-user-role">{isAdmin ? "Administrator" : user.role}</span>
          </div>
          <button className="navbar-logout" onClick={onLogout}>
            Logout
          </button>
        </div>
      )}
    </aside>
  );
}
