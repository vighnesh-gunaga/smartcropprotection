import React, { useState } from "react";
import { useOutletContext } from "react-router-dom";
import {
  Activity,
  LogOut,
  Moon,
  Sparkles,
  Sun,
  User,
} from "lucide-react";
import { useTheme } from "../context/ThemeContext";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { testMockDetection } from "../services/api";

export default function SettingsPage() {
  const { health, connectionStatus, lastChecked, fetchHealth } =
    useOutletContext();
  const { theme, setTheme } = useTheme();
  const { user, isAuthenticated, authLoading, login, register, logout } =
    useAuth();
  const { toast } = useToast();

  // Auth form states
  const [authMode, setAuthMode] = useState("login");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [authError, setAuthError] = useState("");

  // Preserved developer API diagnostics state
  const [detectionResult, setDetectionResult] = useState(null);
  const [loadingDetection, setLoadingDetection] = useState(false);

  const handleAuthSubmit = async (event) => {
    event.preventDefault();
    setAuthError("");

    try {
      if (authMode === "login") {
        const loggedIn = await login({ email, password });
        toast.success(`Signed in as ${loggedIn.full_name}.`, "Welcome Back");
        setPassword("");
      } else {
        await register({ full_name: fullName, email, password });
        toast.success(
          "Account created. You can now sign in with your credentials.",
          "Registration Complete"
        );
        setAuthMode("login");
        setPassword("");
      }
    } catch (err) {
      const detail =
        err.response?.data?.detail || "Authentication request failed.";
      setAuthError(
        typeof detail === "string" ? detail : "Invalid input fields."
      );
    }
  };

  const handleTestMockDetection = async () => {
    setLoadingDetection(true);
    try {
      const data = await testMockDetection();
      setDetectionResult(data);
    } catch (err) {
      console.error("Error testing mock detection:", err);
      setDetectionResult({
        error: "Failed to communicate with detection endpoint",
      });
    } finally {
      setLoadingDetection(false);
    }
  };

  return (
    <div className="page-stack">
      {/* Theme Preferences */}
      <section className="surface-card">
        <h2 style={{ margin: "0 0 6px", fontSize: "19px" }}>
          Display &amp; Field Visibility
        </h2>
        <p
          style={{
            margin: "0 0 18px",
            color: "var(--text-secondary)",
            fontSize: "13px",
          }}
        >
          Daylight Mode is optimized for outdoor farm use; Night Watch Dark Mode
          reduces glare in low-light monitoring.
        </p>

        <div className="btn-group">
          <button
            type="button"
            className={`btn ${
              theme === "light" ? "btn-primary" : "btn-secondary"
            }`}
            onClick={() => setTheme("light")}
          >
            <Sun size={16} /> Light Mode (Daylight)
          </button>
          <button
            type="button"
            className={`btn ${
              theme === "dark" ? "btn-primary" : "btn-secondary"
            }`}
            onClick={() => setTheme("dark")}
          >
            <Moon size={16} /> Dark Mode (Night Watch)
          </button>
        </div>
      </section>

      {/* Farmer Authentication */}
      <section className="surface-card">
        <h2
          style={{
            margin: "0 0 6px",
            fontSize: "19px",
            display: "flex",
            alignItems: "center",
            gap: "8px",
          }}
        >
          <User size={19} /> Farmer Account
        </h2>

        {isAuthenticated ? (
          <div style={{ marginTop: "14px" }}>
            <p style={{ margin: "0 0 8px", fontSize: "14px" }}>
              Signed in as <strong>{user.full_name}</strong> ({user.email})
            </p>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => {
                logout();
                toast.info("Local session cleared.", "Signed Out");
              }}
            >
              <LogOut size={14} /> Sign Out
            </button>
          </div>
        ) : (
          <form
            onSubmit={handleAuthSubmit}
            style={{ maxWidth: "420px", marginTop: "14px", display: "grid", gap: "12px" }}
          >
            <div className="btn-group">
              <button
                type="button"
                className={`btn btn-sm ${
                  authMode === "login" ? "btn-primary" : "btn-secondary"
                }`}
                onClick={() => {
                  setAuthMode("login");
                  setAuthError("");
                }}
              >
                Sign In
              </button>
              <button
                type="button"
                className={`btn btn-sm ${
                  authMode === "register" ? "btn-primary" : "btn-secondary"
                }`}
                onClick={() => {
                  setAuthMode("register");
                  setAuthError("");
                }}
              >
                Register Account
              </button>
            </div>

            {authMode === "register" && (
              <div className="form-field">
                <label htmlFor="auth-name" className="form-label">
                  Full Name
                </label>
                <input
                  id="auth-name"
                  type="text"
                  className="form-input"
                  required
                  minLength={2}
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Farmer full name"
                />
              </div>
            )}

            <div className="form-field">
              <label htmlFor="auth-email" className="form-label">
                Email Address
              </label>
              <input
                id="auth-email"
                type="email"
                className="form-input"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="farmer@example.com"
              />
            </div>

            <div className="form-field">
              <label htmlFor="auth-password" className="form-label">
                Password
              </label>
              <input
                id="auth-password"
                type="password"
                className="form-input"
                required
                minLength={authMode === "register" ? 8 : 1}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder={
                  authMode === "register" ? "Minimum 8 characters" : "Password"
                }
              />
            </div>

            {authError && <p className="alerts-error">{authError}</p>}

            <div>
              <button
                type="submit"
                className="btn btn-primary"
                disabled={authLoading}
              >
                {authLoading
                  ? "Submitting..."
                  : authMode === "login"
                  ? "Sign In"
                  : "Create Account"}
              </button>
            </div>
          </form>
        )}
      </section>

      {/* Preserved Developer Diagnostics */}
      <section className="verification-card" style={{ marginTop: 0 }}>
        <div className="verification-header">
          <div>
            <h3>API Contract Verification</h3>
            <p
              style={{
                color: "var(--text-secondary)",
                fontSize: "0.875rem",
                margin: "6px 0 0",
              }}
            >
              Test the modular communication between React and FastAPI endpoint
              contracts.
            </p>
          </div>

          <div className="btn-group">
            <button
              type="button"
              className="btn btn-secondary"
              onClick={fetchHealth}
            >
              <Activity size={16} /> Test Health Check
            </button>

            <button
              type="button"
              className="btn btn-primary"
              onClick={handleTestMockDetection}
              disabled={loadingDetection}
            >
              <Sparkles size={16} />
              {loadingDetection ? "Running Inference..." : "Test Mock YOLO"}
            </button>
          </div>
        </div>

        <div className="console-output">
          {detectionResult ? (
            <pre>{JSON.stringify(detectionResult, null, 2)}</pre>
          ) : (
            <div>
              {connectionStatus === "connected" ? (
                <span>
                  Backend responding normally at{" "}
                  <strong>{health?.service}</strong> (Environment:{" "}
                  {health?.environment}, Last checked:{" "}
                  {lastChecked || "just now"}). Click &quot;Test Mock
                  YOLO&quot; above to verify the detection contract.
                </span>
              ) : connectionStatus === "checking" ? (
                <span>
                  Connecting to FastAPI backend at /api/v1/health...
                </span>
              ) : (
                <span style={{ color: "var(--accent-red)" }}>
                  Unable to reach backend server. Ensure FastAPI is running.
                </span>
              )}
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
