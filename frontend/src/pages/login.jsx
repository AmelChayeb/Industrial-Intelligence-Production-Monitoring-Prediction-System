import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { login } from "../services/api";

export default function Login({ onLoginSuccess }) {
  const navigate = useNavigate();
  const [loginValue, setLoginValue] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const data = await login(loginValue, password);
      onLoginSuccess(data);
      navigate("/cockpit", { replace: true });
    } catch (err) {
      console.error(err);
      setError(
        err?.response?.data?.msg || err?.response?.data?.error || "Login failed"
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-card">
        <h1 className="auth-title">Industrial Intelligence</h1>
        <p className="auth-subtitle">Sign in to view production performance.</p>

        <div className="auth-separator" />

        <form className="auth-form" onSubmit={handleSubmit}>
          <label className="form-label">
            Username or Email
            <input
              type="text"
              className="form-input"
              placeholder="Username or email"
              value={loginValue}
              onChange={(e) => setLoginValue(e.target.value)}
              required
            />
          </label>

          <label className="form-label">
            Password
            <input
              type="password"
              className="form-input"
              placeholder="********"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </label>

          {error && <div className="auth-error">{error}</div>}

          <button className="btn btn-primary auth-submit" disabled={loading}>
            {loading ? "Signing in..." : "Sign In"}
          </button>
        </form>

        <p className="auth-footer-note">Production monitoring and analytics</p>
      </div>
    </div>
  );
}