import React, { useEffect, useState } from "react";
import {
  Sparkles,
  Download,
  Printer,
  CheckCircle,
  AlertTriangle,
  Search,
  Edit3,
  FileSpreadsheet,
} from "lucide-react";
import api, { downloadRosterFile } from "../api/client";
import LoadingSpinner from "../components/LoadingSpinner";
import StatusBadge from "../components/StatusBadge";
import Modal from "../components/Modal";
import EmptyState from "../components/EmptyState";
import { getYearOptions, MONTH_OPTIONS } from "../utils/dateOptions";

const VIEW_TABS = [
  { id: "company", label: "Company-Wide" },
  { id: "pod", label: "Pod-Wise" },
  { id: "brand", label: "Brand-Wise" },
  { id: "process", label: "Process-Wise" },
  { id: "employee", label: "Employee-Wise" },
];

const CELL_STYLES = {
  WORKING: "bg-emerald-50 text-emerald-800 border-emerald-200 hover:bg-emerald-100",
  WEEKLY_OFF: "bg-slate-100 text-slate-600 border-slate-200 hover:bg-slate-200",
  PUBLIC_HOLIDAY: "bg-amber-50 text-amber-800 border-amber-200 hover:bg-amber-100",
  LEAVE: "bg-rose-50 text-rose-700 border-rose-200 hover:bg-rose-100",
  COMP_OFF: "bg-violet-50 text-violet-700 border-violet-200 hover:bg-violet-100",
  UNAVAILABLE: "bg-red-100 text-red-800 border-red-300 hover:bg-red-200",
  UNSCHEDULED: "bg-white text-slate-400 border-slate-200",
};

export default function RosterWorkspacePage() {
  const now = new Date();
  const [year, setYear] = useState(now.getFullYear());
  const [month, setMonth] = useState(now.getMonth() + 1);
  const [viewMode, setViewMode] = useState("company");
  const [selectedPod, setSelectedPod] = useState("");
  const [selectedBrand, setSelectedBrand] = useState("");
  const [selectedProcess, setSelectedProcess] = useState("");
  const [selectedEmployee, setSelectedEmployee] = useState("");
  const [searchTerm, setSearchTerm] = useState("");

  const [pods, setPods] = useState([]);
  const [brands, setBrands] = useState([]);
  const [processes, setProcesses] = useState([]);
  const [employeesList, setEmployeesList] = useState([]);

  const [roster, setRoster] = useState(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [message, setMessage] = useState(null);

  // Edit modal state
  const [editCell, setEditCell] = useState(null);
  const [editForm, setEditForm] = useState({
    entry_status: "WORKING",
    brand_id: "",
    process_id: "",
    notes: "",
  });
  const [savingEdit, setSavingEdit] = useState(false);

  useEffect(() => {
    Promise.all([
      api.get("/api/pods"),
      api.get("/api/brands"),
      api.get("/api/processes"),
      api.get("/api/employees"),
    ]).then(([pRes, bRes, prRes, eRes]) => {
      setPods(pRes.data);
      setBrands(bRes.data);
      setProcesses(prRes.data);
      setEmployeesList(eRes.data);
    });
  }, []);

  const loadRoster = async () => {
    setLoading(true);
    try {
      const params = {};
      if (viewMode === "pod" && selectedPod) params.pod_id = selectedPod;
      if (viewMode === "brand" && selectedBrand) params.brand_id = selectedBrand;
      if (viewMode === "process" && selectedProcess) params.process_id = selectedProcess;
      if (viewMode === "employee" && selectedEmployee) params.employee_id = selectedEmployee;

      const res = await api.get(`/api/roster/${year}/${month}`, { params });
      setRoster(res.data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadRoster();
  }, [year, month, viewMode, selectedPod, selectedBrand, selectedProcess, selectedEmployee]);

  const handleGenerate = async (overwriteManual = false) => {
    setGenerating(true);
    setMessage(null);
    try {
      const res = await api.post("/api/roster/generate", {
        year,
        month,
        respect_preferences: true,
        overwrite_manual: overwriteManual,
      });
      setMessage({
        type: res.data.total_conflicts > 0 ? "warning" : "success",
        text: `Roster generated for ${month}/${year}. Coverage: ${res.data.coverage_score}%. Hard conflicts: ${res.data.total_conflicts}.`,
      });
      await loadRoster();
    } catch (err) {
      setMessage({ type: "error", text: err.response?.data?.detail || "Failed to generate roster" });
    } finally {
      setGenerating(false);
    }
  };

  const handlePublish = async () => {
    setMessage(null);
    try {
      await api.post(`/api/roster/${year}/${month}/publish`);
      setMessage({ type: "success", text: "Roster validated and published successfully!" });
      await loadRoster();
    } catch (err) {
      setMessage({ type: "error", text: err.response?.data?.detail || "Publish failed" });
    }
  };

  const openEditModal = (row, dateObj) => {
    const cell = row.days[dateObj.date] || { status: "WEEKLY_OFF", assignments: [] };
    const firstAssign = cell.assignments?.[0];
    setEditCell({ row, dateObj, cell });
    setEditForm({
      entry_status: cell.status === "UNSCHEDULED" ? "WORKING" : cell.status,
      brand_id: firstAssign?.brand_id || "",
      process_id: firstAssign?.process_id || "",
      notes: cell.notes || "",
    });
  };

  const handleSaveEdit = async (e) => {
    e.preventDefault();
    setSavingEdit(true);
    setMessage(null);
    try {
      const res = await api.put(`/api/roster/${year}/${month}/entry`, {
        roster_date: editCell.dateObj.date,
        employee_id: editCell.row.employee_id,
        entry_status: editForm.entry_status,
        brand_id: editForm.brand_id ? Number(editForm.brand_id) : null,
        process_id: editForm.process_id ? Number(editForm.process_id) : null,
        notes: editForm.notes,
        revalidate: true,
      });
      const newConflicts = res.data.date_conflicts || [];
      setMessage({
        type: newConflicts.some((c) => c.is_hard_constraint) ? "warning" : "success",
        text:
          newConflicts.length > 0
            ? `Schedule updated & validated: ${newConflicts.length} conflict/alert(s) detected on ${editCell.dateObj.date}.`
            : `Schedule updated & validated cleanly for ${editCell.row.name} on ${editCell.dateObj.date}.`,
      });
      setEditCell(null);
      await loadRoster();
    } catch (err) {
      setMessage({ type: "error", text: err.response?.data?.detail || "Failed to update entry" });
    } finally {
      setSavingEdit(false);
    }
  };

  const filteredRows = (roster?.rows || []).filter((r) => {
    if (!searchTerm) return true;
    const q = searchTerm.toLowerCase();
    return (
      r.name.toLowerCase().includes(q) ||
      r.employee_code.toLowerCase().includes(q) ||
      r.pod_name.toLowerCase().includes(q)
    );
  });

  const renderCellLabel = (cell) => {
    if (!cell || cell.status === "UNSCHEDULED") return "-";
    if (cell.status === "WORKING") {
      if (!cell.assignments || cell.assignments.length === 0) return "WRK";
      const uniqueBrands = [...new Set(cell.assignments.map((a) => a.brand_code))];
      return uniqueBrands.join("/");
    }
    return {
      WEEKLY_OFF: "WO",
      PUBLIC_HOLIDAY: "PH",
      LEAVE: "LV",
      COMP_OFF: "CO",
      UNAVAILABLE: "UNAV",
    }[cell.status] || cell.status;
  };

  return (
    <div className="space-y-5">
      {/* Header & Actions */}
      <div className="flex flex-col xl:flex-row xl:items-center xl:justify-between gap-4 no-print">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Monthly Roster Workspace</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Click any schedule cell to modify shifts, weekly offs, or assignments with instant validation.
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
            {getYearOptions().map((y) => (
              <option key={y} value={y}>{y}</option>
            ))}
          </select>
          <button
            onClick={() => handleGenerate(false)}
            disabled={generating}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold rounded-lg shadow-sm disabled:opacity-60"
          >
            <Sparkles className="w-4 h-4" />
            {generating ? "Generating..." : "Generate Roster"}
          </button>
          {roster?.exists && (
            <>
              <button
                onClick={handlePublish}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-semibold rounded-lg shadow-sm"
              >
                <CheckCircle className="w-4 h-4" />
                Publish
              </button>
              <button
                onClick={() => downloadRosterFile(year, month, "excel")}
                className="inline-flex items-center gap-1.5 px-3 py-2 bg-white border border-slate-300 hover:bg-slate-50 text-slate-700 text-sm font-medium rounded-lg"
              >
                <FileSpreadsheet className="w-4 h-4 text-emerald-600" />
                Excel
              </button>
              <button
                onClick={() => downloadRosterFile(year, month, "csv")}
                className="inline-flex items-center gap-1.5 px-3 py-2 bg-white border border-slate-300 hover:bg-slate-50 text-slate-700 text-sm font-medium rounded-lg"
              >
                <Download className="w-4 h-4 text-slate-600" />
                CSV
              </button>
              <button
                onClick={() => window.print()}
                className="inline-flex items-center gap-1.5 px-3 py-2 bg-white border border-slate-300 hover:bg-slate-50 text-slate-700 text-sm font-medium rounded-lg"
              >
                <Printer className="w-4 h-4 text-slate-600" />
                Print
              </button>
            </>
          )}
        </div>
      </div>

      {/* Feedback Banner */}
      {message && (
        <div
          className={`p-3.5 rounded-xl border text-sm flex items-center justify-between ${
            message.type === "error"
              ? "bg-rose-50 border-rose-200 text-rose-800"
              : message.type === "warning"
              ? "bg-amber-50 border-amber-200 text-amber-800"
              : "bg-emerald-50 border-emerald-200 text-emerald-800"
          }`}
        >
          <span>{message.text}</span>
          <button onClick={() => setMessage(null)} className="text-xs underline ml-4">
            Dismiss
          </button>
        </div>
      )}

      {/* Stakeholder View Tabs & Filters */}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-4 no-print">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap gap-1.5 bg-slate-100 p-1 rounded-lg">
            {VIEW_TABS.map((t) => (
              <button
                key={t.id}
                onClick={() => setViewMode(t.id)}
                className={`px-3 py-1.5 rounded-md text-xs font-semibold transition ${
                  viewMode === t.id
                    ? "bg-white text-indigo-700 shadow-sm"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>

          {roster?.exists && (
            <div className="flex items-center gap-3 text-xs">
              <StatusBadge value={roster.status} />
              <span className="font-semibold text-slate-700">
                Coverage: <span className="text-emerald-700">{roster.coverage_score}%</span>
              </span>
              <span className="font-semibold text-slate-700">
                Hard Conflicts:{" "}
                <span className={roster.total_conflicts > 0 ? "text-rose-600" : "text-emerald-700"}>
                  {roster.total_conflicts}
                </span>
              </span>
            </div>
          )}
        </div>

        {/* Dynamic Filter Controls */}
        <div className="flex flex-wrap items-center gap-3">
          <div className="relative flex-1 min-w-[220px] max-w-xs">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              type="text"
              placeholder="Search employee name or code..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="w-full pl-9 pr-3 py-1.5 text-sm border border-slate-300 rounded-lg"
            />
          </div>

          {viewMode === "pod" && (
            <select
              value={selectedPod}
              onChange={(e) => setSelectedPod(e.target.value)}
              className="px-3 py-1.5 text-sm border border-slate-300 rounded-lg bg-white"
            >
              <option value="">All Operational Pods</option>
              {pods.map((p) => (
                <option key={p.id} value={p.id}>{p.name} (Lead: {p.pod_lead?.name || "Unassigned"})</option>
              ))}
            </select>
          )}

          {viewMode === "brand" && (
            <select
              value={selectedBrand}
              onChange={(e) => setSelectedBrand(e.target.value)}
              className="px-3 py-1.5 text-sm border border-slate-300 rounded-lg bg-white"
            >
              <option value="">All D2C Brands</option>
              {brands.map((b) => (
                <option key={b.id} value={b.id}>{b.name} ({b.code})</option>
              ))}
            </select>
          )}

          {viewMode === "process" && (
            <select
              value={selectedProcess}
              onChange={(e) => setSelectedProcess(e.target.value)}
              className="px-3 py-1.5 text-sm border border-slate-300 rounded-lg bg-white"
            >
              <option value="">All Processes</option>
              {processes.map((p) => (
                <option key={p.id} value={p.id}>{p.name} ({p.code})</option>
              ))}
            </select>
          )}

          {viewMode === "employee" && (
            <select
              value={selectedEmployee}
              onChange={(e) => setSelectedEmployee(e.target.value)}
              className="px-3 py-1.5 text-sm border border-slate-300 rounded-lg bg-white"
            >
              <option value="">Select Employee...</option>
              {employeesList.map((emp) => (
                <option key={emp.id} value={emp.id}>{emp.employee_code} - {emp.name}</option>
              ))}
            </select>
          )}

          <div className="flex flex-wrap items-center gap-2 ml-auto text-[11px] text-slate-600">
            <span className="px-2 py-0.5 rounded bg-emerald-50 border border-emerald-200 text-emerald-700 font-medium">BRAND = Working</span>
            <span className="px-2 py-0.5 rounded bg-slate-100 border border-slate-200 font-medium">WO = Weekly Off</span>
            <span className="px-2 py-0.5 rounded bg-amber-50 border border-amber-200 text-amber-800 font-medium">PH = Public Holiday</span>
            <span className="px-2 py-0.5 rounded bg-rose-50 border border-rose-200 text-rose-700 font-medium">LV = Leave</span>
            <span className="px-2 py-0.5 rounded bg-violet-50 border border-violet-200 text-violet-700 font-medium">CO = Comp-Off</span>
          </div>
        </div>
      </div>

      {/* Main Content */}
      {loading ? (
        <LoadingSpinner label="Loading roster matrix..." />
      ) : !roster?.exists ? (
        <EmptyState
          title={`No Roster Generated for ${month}/${year}`}
          description="Click 'Generate Roster' to compute an automated, constraint-validated monthly schedule for all active employees and brands."
          action={
            <button
              onClick={() => handleGenerate(false)}
              className="px-4 py-2 bg-indigo-600 text-white text-sm font-semibold rounded-lg"
            >
              Generate {month}/{year} Roster Now
            </button>
          }
        />
      ) : (
        <div className="space-y-6">
          {/* Brand Coverage Health Matrix (always highlighted in brand/process views or collapsible) */}
          {(viewMode === "brand" || viewMode === "process") && roster.brand_coverage?.length > 0 && (
            <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
              <div className="px-4 py-3 border-b border-slate-200 bg-slate-50 flex items-center justify-between">
                <h3 className="text-sm font-semibold text-slate-900">Brand & Process Daily Coverage Matrix</h3>
                <span className="text-xs text-slate-500">Green = Required Staff Met | Red = Coverage Gap</span>
              </div>
              <div className="overflow-x-auto">
                <table className="min-w-full text-xs border-collapse">
                  <thead>
                    <tr className="bg-slate-50 border-b border-slate-200">
                      <th className="sticky left-0 z-10 bg-slate-50 px-3 py-2 text-left font-semibold text-slate-700 min-w-[200px] border-r border-slate-200">
                        Brand (Calendar)
                      </th>
                      {roster.dates.map((d) => (
                        <th
                          key={d.date}
                          className={`px-1.5 py-1.5 text-center font-medium min-w-[46px] ${
                            d.is_holiday ? "bg-amber-50 text-amber-800" : d.is_sunday ? "bg-slate-100 text-slate-700" : "text-slate-600"
                          }`}
                        >
                          <div>{d.day}</div>
                          <div className="text-[10px] opacity-75">{d.weekday}</div>
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200">
                    {roster.brand_coverage.map((bc) => (
                      <tr key={bc.brand_id}>
                        <td className="sticky left-0 z-10 bg-white px-3 py-2 border-r border-slate-200">
                          <div className="font-semibold text-slate-900">{bc.brand_name}</div>
                          <div className="text-[10px] text-slate-500">
                            {bc.brand_code} • {bc.operating_calendar.replace(/_/g, " ")}
                          </div>
                        </td>
                        {roster.dates.map((d) => {
                          const dc = bc.days[d.date];
                          if (!dc || !dc.operating) {
                            return (
                              <td key={d.date} className="px-1 py-1.5 text-center bg-slate-50 text-slate-400">
                                OFF
                              </td>
                            );
                          }
                          return (
                            <td
                              key={d.date}
                              title={dc.processes.map((p) => `${p.process_code}: ${p.actual}/${p.required}`).join(", ")}
                              className={`px-1 py-1.5 text-center font-semibold border-l border-slate-100 ${
                                dc.ok ? "bg-emerald-50 text-emerald-700" : "bg-rose-100 text-rose-800"
                              }`}
                            >
                              {dc.covered}/{dc.required}
                            </td>
                          );
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Employee Monthly Roster Grid */}
          <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
            <div className="px-4 py-3 border-b border-slate-200 bg-slate-50 flex items-center justify-between">
              <h3 className="text-sm font-semibold text-slate-900">
                Employee Schedule Matrix ({filteredRows.length} employees)
              </h3>
              <span className="text-xs text-slate-500 flex items-center gap-1">
                <Edit3 className="w-3.5 h-3.5" /> Click any cell to edit & revalidate
              </span>
            </div>
            <div className="overflow-x-auto">
              <table className="min-w-full text-xs border-collapse">
                <thead>
                  <tr className="bg-slate-50 border-b border-slate-200">
                    <th className="sticky left-0 z-10 bg-slate-50 px-3 py-2 text-left font-semibold text-slate-700 min-w-[210px] border-r border-slate-200">
                      Employee / Pod
                    </th>
                    {roster.dates.map((d) => (
                      <th
                        key={d.date}
                        className={`px-1 py-1.5 text-center font-medium min-w-[54px] border-l border-slate-100 ${
                          d.is_holiday
                            ? "bg-amber-50 text-amber-800"
                            : d.is_sunday
                            ? "bg-slate-100 text-slate-700"
                            : "text-slate-600"
                        }`}
                      >
                        <div>{d.day}</div>
                        <div className="text-[10px] opacity-75">{d.weekday}</div>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200">
                  {filteredRows.map((row) => (
                    <tr key={row.employee_id} className="hover:bg-slate-50/70">
                      <td className="sticky left-0 z-10 bg-white px-3 py-2 border-r border-slate-200">
                        <div className="font-semibold text-slate-900 truncate">{row.name}</div>
                        <div className="text-[10px] text-slate-500">
                          {row.employee_code} • {row.pod_code} • Pref: {row.preferred_weekly_off || "None"}
                        </div>
                      </td>
                      {roster.dates.map((d) => {
                        const cell = row.days[d.date];
                        const st = cell?.status || "UNSCHEDULED";
                        const cls = CELL_STYLES[st] || CELL_STYLES.UNSCHEDULED;
                        const tooltipText =
                          st === "WORKING"
                            ? cell.assignments
                                ?.map((a) => `${a.brand_name} (${a.process_code})${a.is_backup ? " [Backup]" : ""}`)
                                .join("\n")
                            : `${st}${cell?.notes ? `: ${cell.notes}` : ""}`;
                        return (
                          <td key={d.date} className="p-0.5 border-l border-slate-100 text-center">
                            <button
                              type="button"
                              onClick={() => openEditModal(row, d)}
                              title={tooltipText}
                              className={`w-full py-1.5 px-1 rounded border text-[10px] font-semibold transition relative ${cls}`}
                            >
                              {renderCellLabel(cell)}
                              {cell?.is_manual && (
                                <span className="absolute top-0.5 right-0.5 w-1.5 h-1.5 rounded-full bg-indigo-600" />
                              )}
                            </button>
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Inline Open Conflicts Preview */}
          {roster.open_conflicts?.length > 0 && (
            <div className="bg-rose-50/60 border border-rose-200 rounded-xl p-4">
              <div className="flex items-center gap-2 text-rose-800 font-semibold text-sm mb-2">
                <AlertTriangle className="w-4 h-4" />
                Detected Scheduling Conflicts & Alerts ({roster.open_conflicts.length})
              </div>
              <div className="space-y-2 max-h-60 overflow-y-auto">
                {roster.open_conflicts.slice(0, 10).map((c) => (
                  <div key={c.id} className="bg-white p-2.5 rounded-lg border border-rose-200 text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                    <div>
                      <span className="font-semibold text-slate-900 mr-2">{c.date}</span>
                      <StatusBadge value={c.severity} className="mr-2" />
                      <span className="text-slate-800">{c.description}</span>
                      {c.suggested_resolution && (
                        <div className="text-indigo-700 mt-1 font-medium">Suggested: {c.suggested_resolution}</div>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Manual Schedule Edit Modal */}
      <Modal
        isOpen={Boolean(editCell)}
        onClose={() => setEditCell(null)}
        title={`Edit Schedule: ${editCell?.row?.name}`}
        subtitle={`Date: ${editCell?.dateObj?.date} (${editCell?.dateObj?.weekday}) • Automatic conflict validation runs on save`}
        size="md"
      >
        <form onSubmit={handleSaveEdit} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Schedule Status</label>
            <select
              value={editForm.entry_status}
              onChange={(e) => setEditForm({ ...editForm, entry_status: e.target.value })}
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
            >
              <option value="WORKING">WORKING</option>
              <option value="WEEKLY_OFF">WEEKLY_OFF</option>
              <option value="PUBLIC_HOLIDAY">PUBLIC_HOLIDAY</option>
              <option value="LEAVE">LEAVE</option>
              <option value="COMP_OFF">COMP_OFF</option>
              <option value="UNAVAILABLE">UNAVAILABLE</option>
            </select>
          </div>

          {editForm.entry_status === "WORKING" && (
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Brand (optional if keeping assigned)
                </label>
                <select
                  value={editForm.brand_id}
                  onChange={(e) => setEditForm({ ...editForm, brand_id: e.target.value })}
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
                >
                  <option value="">Use Assigned Brand(s)</option>
                  {brands.map((b) => (
                    <option key={b.id} value={b.id}>{b.name}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Process
                </label>
                <select
                  value={editForm.process_id}
                  onChange={(e) => setEditForm({ ...editForm, process_id: e.target.value })}
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
                >
                  <option value="">All Assigned Processes</option>
                  {processes.map((p) => (
                    <option key={p.id} value={p.id}>{p.name}</option>
                  ))}
                </select>
              </div>
            </div>
          )}

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Manager Notes</label>
            <input
              type="text"
              value={editForm.notes}
              onChange={(e) => setEditForm({ ...editForm, notes: e.target.value })}
              placeholder="Reason for manual adjustment..."
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setEditCell(null)}
              className="px-4 py-2 text-sm font-medium border border-slate-300 rounded-lg"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={savingEdit}
              className="px-4 py-2 text-sm font-semibold bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg"
            >
              {savingEdit ? "Validating..." : "Save & Validate Immediately"}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
