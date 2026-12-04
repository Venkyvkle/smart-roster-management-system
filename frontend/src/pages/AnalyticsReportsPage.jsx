import React, { useEffect, useState } from "react";
import { Download, FileSpreadsheet, Printer } from "lucide-react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from "recharts";
import api, { downloadRosterFile } from "../api/client";
import LoadingSpinner from "../components/LoadingSpinner";
import StatusBadge from "../components/StatusBadge";
import { getYearOptions, MONTH_OPTIONS } from "../utils/dateOptions";

export default function AnalyticsReportsPage() {
  const now = new Date();
  const [year, setYear] = useState(now.getFullYear());
  const [month, setMonth] = useState(now.getMonth() + 1);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    api
      .get("/api/analytics", { params: { year, month } })
      .then((res) => setData(res.data))
      .finally(() => setLoading(false));
  }, [year, month]);

  if (loading) return <LoadingSpinner label="Computing operational analytics..." />;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 no-print">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Analytics & Operational Reports</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Attendance summaries, employee workload balance, brand/process coverage, and weekly-off fairness.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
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
          {data?.roster && (
            <>
              <button
                onClick={() => downloadRosterFile(year, month, "excel")}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 bg-emerald-600 text-white text-sm font-semibold rounded-lg"
              >
                <FileSpreadsheet className="w-4 h-4" /> Export Excel
              </button>
              <button
                onClick={() => downloadRosterFile(year, month, "csv")}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 bg-white border border-slate-300 text-slate-700 text-sm font-semibold rounded-lg"
              >
                <Download className="w-4 h-4" /> Export CSV
              </button>
              <button
                onClick={() => window.print()}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 bg-white border border-slate-300 text-slate-700 text-sm font-semibold rounded-lg"
              >
                <Printer className="w-4 h-4" /> Print Report
              </button>
            </>
          )}
        </div>
      </div>

      {/* Charts Row */}
      <div className="grid lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h2 className="text-base font-semibold text-slate-900 mb-3">Brand Coverage (%)</h2>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.brand_coverage || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="brand_code" tick={{ fontSize: 11 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="coverage_pct" name="Coverage %" fill="#4f46e5" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h2 className="text-base font-semibold text-slate-900 mb-3">Weekly-Off Day Distribution</h2>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.weekly_off_distribution || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="day" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" name="Weekly Offs" fill="#0ea5e9" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Process Coverage Cards */}
      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {(data?.process_coverage || []).map((pc) => (
          <div key={pc.process_id} className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
            <div className="text-xs font-semibold text-slate-500">{pc.process_name}</div>
            <div className="text-2xl font-bold text-slate-900 mt-1">{pc.coverage_pct}%</div>
            <div className="text-xs text-slate-500 mt-1">
              {pc.covered_slots} / {pc.required_slots} required shift-slots covered
            </div>
          </div>
        ))}
      </div>

      {/* Attendance Summary Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-200 bg-slate-50 font-semibold text-sm text-slate-800">
          Monthly Employee Attendance & Workload Distribution ({data?.attendance_summary?.length || 0})
        </div>
        <div className="overflow-x-auto max-h-[420px]">
          <table className="min-w-full text-xs divide-y divide-slate-200">
            <thead className="bg-slate-50 font-semibold text-slate-600 uppercase sticky top-0">
              <tr>
                <th className="px-4 py-2.5 text-left">Employee</th>
                <th className="px-4 py-2.5 text-left">Designation</th>
                <th className="px-4 py-2.5 text-right">Working Days</th>
                <th className="px-4 py-2.5 text-right">Weekly Offs</th>
                <th className="px-4 py-2.5 text-right">Public Holidays</th>
                <th className="px-4 py-2.5 text-right">Leaves</th>
                <th className="px-4 py-2.5 text-right">Comp-Offs</th>
                <th className="px-4 py-2.5 text-right">Unavailable</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {(data?.attendance_summary || []).map((row) => (
                <tr key={row.employee_id} className="hover:bg-slate-50">
                  <td className="px-4 py-2 font-semibold text-slate-900">
                    {row.name} <span className="text-slate-400">({row.employee_code})</span>
                  </td>
                  <td className="px-4 py-2 text-slate-600">{row.designation}</td>
                  <td className="px-4 py-2 text-right font-bold text-emerald-700">{row.working_days}</td>
                  <td className="px-4 py-2 text-right">{row.weekly_offs}</td>
                  <td className="px-4 py-2 text-right">{row.holidays}</td>
                  <td className="px-4 py-2 text-right text-rose-600">{row.leaves}</td>
                  <td className="px-4 py-2 text-right text-violet-600">{row.comp_offs}</td>
                  <td className="px-4 py-2 text-right">{row.unavailable}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Brand Coverage Report Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-200 bg-slate-50 font-semibold text-sm text-slate-800">
          Brand-Wise Monthly Coverage & Gap Summary
        </div>
        <div className="overflow-x-auto">
          <table className="min-w-full text-xs divide-y divide-slate-200">
            <thead className="bg-slate-50 font-semibold text-slate-600 uppercase">
              <tr>
                <th className="px-4 py-2.5 text-left">Brand</th>
                <th className="px-4 py-2.5 text-left">Tier</th>
                <th className="px-4 py-2.5 text-left">Calendar</th>
                <th className="px-4 py-2.5 text-right">Covered / Required</th>
                <th className="px-4 py-2.5 text-right">Coverage %</th>
                <th className="px-4 py-2.5 text-right">Gap Days</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {(data?.brand_coverage || []).map((b) => (
                <tr key={b.brand_id}>
                  <td className="px-4 py-2 font-semibold text-slate-900">{b.brand_name} ({b.brand_code})</td>
                  <td className="px-4 py-2"><StatusBadge value={b.staffing_tier} /></td>
                  <td className="px-4 py-2"><StatusBadge value={b.operating_calendar} /></td>
                  <td className="px-4 py-2 text-right">{b.covered_slots} / {b.required_slots}</td>
                  <td className="px-4 py-2 text-right font-bold">{b.coverage_pct}%</td>
                  <td className="px-4 py-2 text-right font-semibold text-rose-600">{b.gap_days}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
