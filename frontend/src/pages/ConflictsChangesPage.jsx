import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  UserX,
  UserCheck,
  RefreshCw,
  CheckCircle2,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import api from "../api/client";
import LoadingSpinner from "../components/LoadingSpinner";
import StatusBadge from "../components/StatusBadge";
import EmptyState from "../components/EmptyState";
import { getYearOptions, MONTH_OPTIONS } from "../utils/dateOptions";

export default function ConflictsChangesPage() {
  const now = new Date();
  const [year, setYear] = useState(now.getFullYear());
  const [month, setMonth] = useState(now.getMonth() + 1);
  const [rosters, setRosters] = useState([]);
  const [employees, setEmployees] = useState([]);
  const [conflicts, setConflicts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState("open");

  // Change Management Simulator State
  const [selectedEmpId, setSelectedEmpId] = useState("");
  const [targetDate, setTargetDate] = useState(
    `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-12`
  );
  const [reason, setReason] = useState("Unplanned sick leave (Single-resource brand demo)");
  const [simResult, setSimResult] = useState(null);
  const [simulating, setSimulating] = useState(false);
  const [actionMsg, setActionMsg] = useState(null);

  const activeRoster = rosters.find((r) => r.year === year && r.month === month);

  const loadData = async () => {
    setLoading(true);
    try {
      const [rmRes, empRes, confRes] = await Promise.all([
        api.get("/api/roster/months"),
        api.get("/api/employees"),
        api.get("/api/conflicts", { params: { year, month, status: statusFilter || undefined } }),
      ]);
      setRosters(rmRes.data);
      setEmployees(empRes.data);
      setConflicts(confRes.data);
      if (!selectedEmpId && empRes.data.length > 0) {
        const lumnEmp = empRes.data.find((e) => e.employee_code === "EMP-030") || empRes.data[0];
        setSelectedEmpId(String(lumnEmp.id));
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [year, month, statusFilter]);

  const handleSimulate = async (overrideEmpId = null, overrideDate = null) => {
    if (!activeRoster) {
      setActionMsg({ type: "error", text: "Please generate a roster for the selected month first." });
      return;
    }
    setSimulating(true);
    setActionMsg(null);
    try {
      const res = await api.post("/api/changes/simulate-unavailability", {
        roster_month_id: activeRoster.id,
        employee_id: Number(overrideEmpId || selectedEmpId),
        target_date: overrideDate || targetDate,
        reason,
      });
      setSimResult(res.data);
      await loadData();
    } catch (err) {
      setActionMsg({ type: "error", text: err.response?.data?.detail || "Simulation failed" });
    } finally {
      setSimulating(false);
    }
  };

  const handleOneClickSingleResourceDemo = async () => {
    const lumnEmp = employees.find((e) => e.employee_code === "EMP-030") || employees[0];
    if (!lumnEmp) return;
    const demoDate = `${year}-${String(month).padStart(2, "0")}-12`;
    setSelectedEmpId(String(lumnEmp.id));
    setTargetDate(demoDate);
    setReason("Dedicated brand owner unavailable on required 365-day working day");
    await handleSimulate(lumnEmp.id, demoDate);
  };

  const handleApproveReplacement = async (brandId, backupEmpId) => {
    if (!activeRoster || !simResult) return;
    setActionMsg(null);
    try {
      const res = await api.post("/api/changes/approve-replacement", {
        roster_month_id: activeRoster.id,
        roster_date: simResult.target_date,
        brand_id: brandId,
        unavailable_employee_id: simResult.employee_id,
        replacement_employee_id: backupEmpId,
        mark_original_unavailable: true,
        reason: "Manager approved backup via Change Management",
      });
      setActionMsg({
        type: "success",
        text: `Approved ${res.data.replacement_employee.name} as backup! Roster revalidated. Coverage: ${res.data.updated_coverage_score}%, Remaining Hard Conflicts: ${res.data.remaining_total_conflicts}.`,
      });
      setSimResult(null);
      await loadData();
    } catch (err) {
      setActionMsg({ type: "error", text: err.response?.data?.detail || "Replacement failed" });
    }
  };

  const handleRevalidateAll = async () => {
    if (!activeRoster) return;
    const res = await api.post(`/api/conflicts/revalidate/${activeRoster.id}`);
    setActionMsg({
      type: "success",
      text: `Revalidation complete. Coverage: ${res.data.coverage_score}%. Hard conflicts: ${res.data.total_hard_conflicts}.`,
    });
    await loadData();
  };

  const handleResolveConflict = async (id, newStatus) => {
    await api.put(`/api/conflicts/${id}`, { status: newStatus });
    await loadData();
  };

  if (loading && employees.length === 0) return <LoadingSpinner label="Loading conflict engine..." />;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Conflict Detection & Change Management</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Detect coverage gaps, evaluate multi-brand impact, rank backup specialists, and revalidate rosters.
          </p>
        </div>
        <div className="flex items-center gap-2">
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
          {activeRoster && (
            <button
              onClick={handleRevalidateAll}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 bg-white border border-slate-300 hover:bg-slate-50 text-slate-700 text-sm font-semibold rounded-lg"
            >
              <RefreshCw className="w-4 h-4" />
              Revalidate Month
            </button>
          )}
        </div>
      </div>

      {actionMsg && (
        <div
          className={`p-3.5 rounded-xl border text-sm flex items-center justify-between ${
            actionMsg.type === "error"
              ? "bg-rose-50 border-rose-200 text-rose-800"
              : "bg-emerald-50 border-emerald-200 text-emerald-800"
          }`}
        >
          <span>{actionMsg.text}</span>
          <button onClick={() => setActionMsg(null)} className="text-xs underline">Dismiss</button>
        </div>
      )}

      {/* Change Management Panel */}
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-5">
        <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-3 border-b border-slate-100 pb-4">
          <div className="flex items-start gap-3">
            <div className="p-2.5 rounded-xl bg-amber-50 text-amber-600">
              <UserX className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-base font-bold text-slate-900">
                Change Management: Unavailability Impact & Backup Finder
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Mark an employee unavailable on a required working day to inspect brand/process gaps and approve ranked backups.
              </p>
            </div>
          </div>
          <button
            onClick={handleOneClickSingleResourceDemo}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 bg-amber-50 hover:bg-amber-100 text-amber-800 border border-amber-200 text-xs font-semibold rounded-lg transition"
          >
            <Sparkles className="w-4 h-4" />
            Demo: Single-Resource Brand Employee Unavailable
          </button>
        </div>

        <div className="grid sm:grid-cols-4 gap-4 items-end">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Employee</label>
            <select
              value={selectedEmpId}
              onChange={(e) => setSelectedEmpId(e.target.value)}
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
            >
              {employees.map((e) => (
                <option key={e.id} value={e.id}>
                  {e.employee_code} - {e.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Target Working Date</label>
            <input
              type="date"
              value={targetDate}
              onChange={(e) => setTargetDate(e.target.value)}
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Unavailability Reason</label>
            <input
              type="text"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
            />
          </div>
          <button
            onClick={() => handleSimulate()}
            disabled={simulating}
            className="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold rounded-lg shadow-sm disabled:opacity-60"
          >
            {simulating ? "Analyzing Impact..." : "Mark Unavailable & Find Backups"}
          </button>
        </div>

        {/* Simulation Output */}
        {simResult && (
          <div className="mt-4 pt-4 border-t border-slate-200 space-y-4">
            <div className="text-sm font-semibold text-slate-900">
              Impact Report for {simResult.employee_name} ({simResult.employee_code}) on {simResult.target_date}:
            </div>

            {simResult.affected_brands.length === 0 ? (
              <p className="text-xs text-slate-500">This employee had no brand assignments on this date.</p>
            ) : (
              <div className="grid gap-4">
                {simResult.affected_brands.map((brand) => (
                  <div
                    key={brand.brand_id}
                    className={`rounded-xl border p-4 ${
                      brand.has_coverage_gap ? "bg-rose-50/50 border-rose-200" : "bg-emerald-50/50 border-emerald-200"
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                      <div className="flex items-center gap-2">
                        <span className="font-bold text-slate-900 text-sm">{brand.brand_name}</span>
                        <StatusBadge value={brand.staffing_tier} />
                      </div>
                      {brand.has_coverage_gap ? (
                        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-rose-100 text-rose-800 text-xs font-semibold">
                          <ShieldAlert className="w-3.5 h-3.5" /> Coverage Gap Detected
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-emerald-100 text-emerald-800 text-xs font-semibold">
                          <CheckCircle2 className="w-3.5 h-3.5" /> Remaining Team Maintains Coverage
                        </span>
                      )}
                    </div>

                    <div className="flex flex-wrap gap-2 mb-4">
                      {brand.processes.map((p) => (
                        <div
                          key={p.process_id}
                          className={`px-2.5 py-1 rounded-lg border text-xs ${
                            p.coverage_gap
                              ? "bg-white border-rose-300 text-rose-800"
                              : "bg-white border-slate-200 text-slate-700"
                          }`}
                        >
                          <span className="font-semibold">{p.process_name}</span>:{" "}
                          {p.operating_today
                            ? `${p.remaining_staff_count}/${p.required_staff} covered`
                            : "Not operating today"}
                        </div>
                      ))}
                    </div>

                    {brand.has_coverage_gap && (
                      <div>
                        <div className="text-xs font-semibold text-slate-700 mb-2">
                          Ranked Available Backup Employees (Click Approve to Reassign & Revalidate):
                        </div>
                        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-2.5">
                          {brand.suggested_backups.map((bk) => (
                            <div
                              key={bk.employee_id}
                              className="bg-white rounded-lg border border-slate-200 p-3 flex flex-col justify-between gap-2"
                            >
                              <div>
                                <div className="flex items-center justify-between">
                                  <span className="text-xs font-bold text-slate-900">{bk.name}</span>
                                  <span className="text-[11px] font-bold px-2 py-0.5 rounded bg-indigo-50 text-indigo-700">
                                    {bk.suitability_score}% match
                                  </span>
                                </div>
                                <div className="text-[11px] text-slate-500 mt-0.5">
                                  {bk.employee_code} • {bk.designation}
                                </div>
                                <div className="text-[11px] text-slate-600 mt-1.5 space-y-0.5">
                                  {bk.match_reasons.map((r, idx) => (
                                    <div key={idx}>• {r}</div>
                                  ))}
                                </div>
                              </div>
                              <button
                                onClick={() => handleApproveReplacement(brand.brand_id, bk.employee_id)}
                                className="w-full mt-1 inline-flex items-center justify-center gap-1.5 px-3 py-1.5 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold rounded-lg transition"
                              >
                                <UserCheck className="w-3.5 h-3.5" />
                                Approve & Revalidate
                              </button>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Conflicts Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-200 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-rose-600" />
            <h2 className="text-base font-semibold text-slate-900">
              Scheduling Conflicts & Validation Alerts ({conflicts.length})
            </h2>
          </div>
          <div className="flex gap-1.5">
            {["open", "resolved", ""].map((st) => (
              <button
                key={st || "all"}
                onClick={() => setStatusFilter(st)}
                className={`px-3 py-1 rounded-lg text-xs font-semibold border ${
                  statusFilter === st
                    ? "bg-indigo-50 text-indigo-700 border-indigo-200"
                    : "bg-white text-slate-600 border-slate-200"
                }`}
              >
                {st === "open" ? "Open" : st === "resolved" ? "Resolved" : "All"}
              </button>
            ))}
          </div>
        </div>

        {conflicts.length === 0 ? (
          <div className="p-8">
            <EmptyState
              icon={CheckCircle2}
              title="No Conflicts Found"
              description="All mandatory operational constraints and coverage requirements are currently satisfied."
            />
          </div>
        ) : (
          <div className="divide-y divide-slate-200">
            {conflicts.map((c) => (
              <div key={c.id} className="p-4 hover:bg-slate-50/70 flex flex-col lg:flex-row lg:items-center justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-xs font-bold text-slate-900">{c.conflict_date}</span>
                    <StatusBadge value={c.severity} />
                    <span className="text-xs font-semibold px-2 py-0.5 rounded bg-slate-100 text-slate-700">
                      {c.conflict_type}
                    </span>
                    <span className="text-[11px] font-medium text-slate-500">
                      {c.is_hard_constraint ? "Mandatory Constraint" : "Soft Preference"}
                    </span>
                  </div>
                  <p className="text-sm text-slate-800">{c.description}</p>
                  {c.suggested_resolution && (
                    <p className="text-xs text-indigo-700 font-medium">
                      Suggested Resolution: {c.suggested_resolution}
                    </p>
                  )}
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <StatusBadge value={c.status} />
                  {c.status === "open" && (
                    <button
                      onClick={() => handleResolveConflict(c.id, "resolved")}
                      className="px-3 py-1.5 text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200 hover:bg-emerald-100 rounded-lg"
                    >
                      Mark Resolved
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
