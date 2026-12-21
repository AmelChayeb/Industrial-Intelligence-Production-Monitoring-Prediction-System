import React, { useEffect, useState } from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";

import Navbar from "./components/navbar";
import Login from "./pages/login";
import Cockpit from "./pages/cockpit";
import Dashboard from "./pages/dashboard";
import AiRadarPage from "./pages/aiRadar";
import "./styles.css";
import SessionExpiredToast from "./components/SessionExpiredToast";
import { fetchMe, logout as apiLogout } from "./services/api";

function PrivateRoute({ authChecked, isAuthenticated, children }) {
  if (!authChecked) {
    return null;
  }
  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }
  return children;
}

function AppShell() {
  const [user, setUser] = useState(null);
  const [authChecked, setAuthChecked] = useState(false);
  const [sessionExpired, setSessionExpired] = useState(false);

  useEffect(() => {
    let cancelled = false;
    fetchMe()
      .then((data) => {
        if (!cancelled) setUser(data.user);
      })
      .catch(() => {
        if (!cancelled) setUser(null);
      })
      .finally(() => {
        if (!cancelled) setAuthChecked(true);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    const onExpired = () => setSessionExpired(true);
    window.addEventListener("session:expired", onExpired);
    return () => window.removeEventListener("session:expired", onExpired);
  }, []);

  const handleLoginSuccess = (data) => {
    setUser(data.user);
    setAuthChecked(true);
  };

  const handleLogout = async () => {
    await apiLogout();
    setUser(null);
  };

  return (
    <div className="app-root">
      {sessionExpired && (
        <SessionExpiredToast onDismiss={() => { setSessionExpired(false); setUser(null); }} />
      )}
      {user && <Navbar user={user} onLogout={handleLogout} />}
      <div className="app-main">
        <Routes>
          <Route
            path="/login"
            element={<Login onLoginSuccess={handleLoginSuccess} />}
          />
          <Route
            path="/cockpit"
            element={
              <PrivateRoute authChecked={authChecked} isAuthenticated={!!user}>
                <Cockpit user={user} />
              </PrivateRoute>
            }
          />
          <Route
            path="/dashboard"
            element={
              <PrivateRoute authChecked={authChecked} isAuthenticated={!!user}>
                <Dashboard user={user} />
              </PrivateRoute>
            }
          />
          <Route
            path="/ai-radar"
            element={
              <PrivateRoute authChecked={authChecked} isAuthenticated={!!user}>
                <AiRadarPage />
              </PrivateRoute>
            }
          />
          <Route path="*" element={<Navigate to="/cockpit" replace />} />
        </Routes>
      </div>
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AppShell />
    </BrowserRouter>
  );
}
