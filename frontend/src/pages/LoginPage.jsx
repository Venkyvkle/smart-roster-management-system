import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { CalendarCheck2, Lock, Mail, ArrowRight, AlertCircle } from "lucide-react";
import { useAuth } from "../context/AuthContext";

const DEMO_ACCOUNTS = [
  { label: "Operations Manager", email: "ops@datastraw.io", pass: "Ops@123", desc: "Generate rosters, approve leaves, resolve conflicts" },
  { label: "System Admin", email: "admin@datastraw.io", pass: "Admin@123", desc: "Full access across all pods, rules & users" },
  { label: "Pod Lead (Alpha)", email: "podlead@datastraw.io", pass: "PodLead@123", desc: "Pod oversight, reviews & backup coverage" },
];

export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("ops@datastraw.io");
  const [password, setPassword] = useState("Ops@123");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await login(email, password);
      navigate("/");
    } catch (err) {
      setError(err.response?.data?.detail || "Invalid credentials. Please try again.");
    } finally {
      setSubmitting(false);
    }
  };

  const quickLogin = async (demo) => {
    setEmail(demo.email);
    setPassword(demo.pass);
    setError("");
    setSubmitting(true);
    try {
      await login(demo.email, demo.pass);
      navigate("/");
    } catch (err) {
      setError(err.response?.data?.detail || "Login failed");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 via-indigo-50/40 to-slate-100 flex items-center justify-center p-4">
      <div className="max-w-4xl w-full grid md:grid-cols-2 bg-white rounded-2xl border border-slate-200 shadow-xl overflow-hidden">
        {/* Left panel */}
        <div className="bg-slate-900 text-white p-8 flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-2.5 mb-8">
              <div className="w-9 h-9 rounded-lg bg-indigo-500 flex items-center justify-center">
                <CalendarCheck2 className="w-5 h-5 text-white" />
              </div>
              <div>
                <div className="font-bold text-base">DataStraw SmartRoster</div>
                <div className="text-xs text-slate-400">Operations Workforce Engine</div>
              </div>
            </div>
            <h1 className="text-2xl font-bold leading-snug">
              Constraint-aware monthly rostering for multi-brand D2C teams.
            </h1>
            <p className="text-sm text-slate-300 mt-3 leading-relaxed">
              Manage 30+ specialists across pods, 365-day & holiday-off calendars, single-resource
              brands, automatic conflict detection, and real-time backup resolution.
            </p>
          </div>

          <div className="mt-8 pt-6 border-t border-slate-800 space-y-2.5">
            <div className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              One-Click Role Demo Access
            </div>
            {DEMO_ACCOUNTS.map((acc) => (
              <button
                key={acc.email}
                type="button"
                onClick={() => quickLogin(acc)}
                className="w-full text-left p-3 rounded-xl bg-slate-800/70 hover:bg-slate-800 border border-slate-700/80 transition flex items-center justify-between group"
              >
                <div>
                  <div className="text-xs font-semibold text-white">{acc.label}</div>
                  <div className="text-[11px] text-slate-400">{acc.desc}</div>
                </div>
                <ArrowRight className="w-4 h-4 text-indigo-400 group-hover:translate-x-0.5 transition" />
              </button>
            ))}
          </div>
        </div>

        {/* Right panel */}
        <div className="p-8 flex flex-col justify-center">
          <h2 className="text-xl font-bold text-slate-900">Sign in to Workspace</h2>
          <p className="text-sm text-slate-500 mt-1">
            Enter your role credentials or use quick demo access on the left.
          </p>

          {error && (
            <div className="mt-4 p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-xs flex items-center gap-2">
              <AlertCircle className="w-4 h-4 shrink-0" />
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                Email Address
              </label>
              <div className="relative">
                <Mail className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full pl-9 pr-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  placeholder="ops@datastraw.io"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                Password
              </label>
              <div className="relative">
                <Lock className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full pl-9 pr-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  placeholder="••••••••"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full py-2.5 px-4 bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold rounded-lg shadow-sm transition disabled:opacity-60"
            >
              {submitting ? "Signing in..." : "Sign In"}
            </button>
          </form>

          <div className="mt-6 text-xs text-slate-500 bg-slate-50 p-3 rounded-lg border border-slate-200">
            <div className="font-semibold text-slate-700 mb-1">Credentials Reference:</div>
            <div>Ops Manager: <code>ops@datastraw.io</code> / <code>Ops@123</code></div>
            <div>Admin: <code>admin@datastraw.io</code> / <code>Admin@123</code></div>
            <div>Pod Lead: <code>podlead@datastraw.io</code> / <code>PodLead@123</code></div>
          </div>
        </div>
      </div>
    </div>
  );
}
