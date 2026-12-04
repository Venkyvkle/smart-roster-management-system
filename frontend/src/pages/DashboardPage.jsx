import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Users,
  Store,
  Layers,
  Workflow,
  UserCheck,
  CalendarOff,
  Coffee,
  ShieldAlert,
  CheckCircle2,
  Calendar,
  ArrowRight,
  Sparkles,
} from "lucide-react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
} from "recharts";
import api from "../api/client";
import LoadingSpinner from "../components/LoadingSpinner";
import StatusBadge from "../components/StatusBadge";
import { getYearOptions, MONTH_OPTIONS } from "../utils/dateOptions";

export default function DashboardPage() {
  const now = new Date();
  const [year, setYear] = useState(now.getFullYear());
  const [month, setMonth] = useState(now.getMonth() + 1);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);

  const loadDashboard = async (y = year, m = month) => {
    setLoading(true);
    try {
      const res = await api.get("/api/dashboard", { params: { year: y, month: m } });
      setData(res.data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDashboard();
  }, [year, month]);

  const handleGenerate = async () => {
    setGenerating(true);
    try {
      await api.post("/api/roster/generate", { year, month, respect_preferences: true, overwrite_manual: false });
      await loadDashboard(year, month);
    } finally {
      setGenerating(false);
    }
  };

  if (loading && !data) return <LoadingSpinner label="Loading live operations metrics..." />;

  const kpis = [
    { label: "Total Employees", value: data?.total_employees ?? 0, icon: Users, color: "text-indigo-600 bg-indigo-50" },
    { label: "Total Brands", value: data?.total_brands ?? 0, icon: Store, color: "text-sky-600 bg-sky-50" },
    { label: "Operational Pods", value: data?.total_pods ?? 0, icon: Layers, color: "text-violet-600 bg-violet-50" },
    { label: "Active Processes", value: data?.total_processes ?? 0, icon: Workflow, color: "text-cyan-600 bg-cyan-50" },
    { label: "Working Today", value: data?.employees_working_today ?? 0, icon: UserCheck, color: "text-emerald-600 bg-emerald-50" },
    { label: "On Leave / Unavail", value: data?.employees_on_leave ?? 0, icon: CalendarOff, color: "text-rose-600 bg-rose-50" },
    { label: "Weekly Offs Today", value: data?.weekly_offs_today ?? 0, icon: Coffee, color: "text-slate-600 bg-slate-100" },
    { label: "Coverage Score", value: `${data?.coverage_percentage ?? 0}%`, icon: CheckCircle2, color: "text-emerald-600 bg-emerald-50" },
    { label: "Hard Conflicts", value: data?.scheduling_conflicts ?? 0, icon: ShieldAlert, color: (data?.scheduling_conflicts ?? 0) > 0 ? "text-rose-600 bg-rose-50" : "text-emerald-600 bg-emerald-50" },
  ];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Operations Control Dashboard</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Real-time staffing, coverage health, and monthly roster overview (Ref date: {data?.reference_date})
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <select
            value={month}
            onChange={(e) => setMonth(Number(e.target.value))}
            className="px-3 py-2 text-sm bg-white border border-slate-300 rounded-lg font-medium"
          >
            {MONTH_OPTIONS.map(({ value, label }) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
          <select
            value={year}
            onChange={(e) => setYear(Number(e.target.value))}
            className="px-3 py-2 text-sm bg-white border border-slate-300 rounded-lg font-medium"
          >
            {getYearOptions(now.getFullYear()).map((y) => (
              <option key={y} value={y}>{y}</option>
            ))}
          </select>
          <button
            onClick={handleGenerate}
            disabled={generating}
            className="inline-flex items-center gap-2 px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold rounded-lg shadow-sm transition disabled:opacity-60"
          >
            <Sparkles className="w-4 h-4" />
            {generating ? "Generating..." : data?.active_roster ? "Regenerate Roster" : "Generate Roster"}
          </button>
        </div>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-4">
        {kpis.map((item) => {
          const Icon = item.icon;
          return (
            <div key={item.label} className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-500">{item.label}</span>
                <div className={`p-1.5 rounded-lg ${item.color}`}>
                  <Icon className="w-4 h-4" />
                </div>
              </div>
              <div className="text-2xl font-bold text-slate-900 mt-2">{item.value}</div>
            </div>
          );
        })}
      </div>

      {/* Main Charts & Side Panels */}
      <div className="grid lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="text-base font-semibold text-slate-900">Monthly Workforce Distribution</h2>
              <p className="text-xs text-slate-500">Daily count of working staff, weekly offs, holidays, and leaves</p>
            </div>
            {data?.active_roster && <StatusBadge value={data.active_roster.status} />}
          </div>
          {data?.monthly_overview?.length > 0 ? (
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.monthly_overview}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="day" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Bar dataKey="working" name="Working" stackId="a" fill="#10b981" />
                  <Bar dataKey="weekly_off" name="Weekly Off" stackId="a" fill="#94a3b8" />
                  <Bar dataKey="holiday" name="Public Holiday" stackId="a" fill="#f59e0b" />
                  <Bar dataKey="leave" name="Leave / Unavail" stackId="a" fill="#f43f5e" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="h-72 flex flex-col items-center justify-center text-slate-500 text-sm">
              No roster generated for this month yet. Click "Generate Roster" above.
            </div>
          )}
        </div>

        {/* Upcoming Holidays & Quick Actions */}
        <div className="space-y-6">
          <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-base font-semibold text-slate-900">Upcoming Holidays</h2>
              <Calendar className="w-4 h-4 text-amber-500" />
            </div>
            {data?.upcoming_holidays?.length > 0 ? (
              <div className="space-y-2.5">
                {data.upcoming_holidays.map((h) => (
                  <div key={h.id} className="flex items-center justify-between p-2.5 rounded-lg bg-slate-50 border border-slate-100">
                    <div>
                      <div className="text-xs font-semibold text-slate-800">{h.name}</div>
                      <div className="text-[11px] text-slate-500">{h.date}</div>
                    </div>
                    <StatusBadge value={h.type} />
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-slate-500">No upcoming public holidays configured.</p>
            )}
          </div>

          <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-2.5">
            <h2 className="text-base font-semibold text-slate-900">Operations Shortcuts</h2>
            <div className="text-xs text-slate-500 mb-2">
              Pending leave requests: <span className="font-semibold text-amber-700">{data?.pending_leave_requests ?? 0}</span>
            </div>
            <Link
              to="/roster"
              className="flex items-center justify-between p-2.5 rounded-lg border border-slate-200 hover:bg-indigo-50 hover:border-indigo-200 text-xs font-semibold text-slate-700 transition"
            >
              <span>Open Monthly Roster Matrix</span>
              <ArrowRight className="w-4 h-4 text-indigo-600" />
            </Link>
            <Link
              to="/conflicts"
              className="flex items-center justify-between p-2.5 rounded-lg border border-slate-200 hover:bg-rose-50 hover:border-rose-200 text-xs font-semibold text-slate-700 transition"
            >
              <span>Inspect Conflicts & Change Simulator</span>
              <ArrowRight className="w-4 h-4 text-rose-600" />
            </Link>
            <Link
              to="/analytics"
              className="flex items-center justify-between p-2.5 rounded-lg border border-slate-200 hover:bg-emerald-50 hover:border-emerald-200 text-xs font-semibold text-slate-700 transition"
            >
              <span>Download Brand Coverage Reports</span>
              <ArrowRight className="w-4 h-4 text-emerald-600" />
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
