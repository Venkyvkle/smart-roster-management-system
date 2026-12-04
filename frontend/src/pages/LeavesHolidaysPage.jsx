import React, { useEffect, useState } from "react";
import { CalendarOff, Plus, Check, X, Trash2 } from "lucide-react";
import api from "../api/client";
import LoadingSpinner from "../components/LoadingSpinner";
import StatusBadge from "../components/StatusBadge";
import Modal from "../components/Modal";

export default function LeavesHolidaysPage() {
  const [leaves, setLeaves] = useState([]);
  const [compOffs, setCompOffs] = useState([]);
  const [holidays, setHolidays] = useState([]);
  const [employees, setEmployees] = useState([]);
  const [loading, setLoading] = useState(true);
  const [banner, setBanner] = useState(null);

  const [leaveModal, setLeaveModal] = useState(false);
  const [compModal, setCompModal] = useState(false);
  const [holModal, setHolModal] = useState(false);

  const todayStr = new Date().toISOString().slice(0, 10);
  const [leaveForm, setLeaveForm] = useState({ employee_id: "", start_date: todayStr, end_date: todayStr, leave_type: "planned", reason: "" });
  const [compForm, setCompForm] = useState({ employee_id: "", earned_date: todayStr, comp_off_date: todayStr, status: "scheduled", reason: "" });
  const [holForm, setHolForm] = useState({ holiday_date: todayStr, name: "", holiday_type: "national" });

  const loadAll = async () => {
    setLoading(true);
    try {
      const [lRes, cRes, hRes, eRes] = await Promise.all([
        api.get("/api/leaves"),
        api.get("/api/comp-offs"),
        api.get("/api/holidays"),
        api.get("/api/employees"),
      ]);
      setLeaves(lRes.data);
      setCompOffs(cRes.data);
      setHolidays(hRes.data);
      setEmployees(eRes.data);
      if (!leaveForm.employee_id && eRes.data.length > 0) {
        setLeaveForm((f) => ({ ...f, employee_id: String(eRes.data[0].id) }));
        setCompForm((f) => ({ ...f, employee_id: String(eRes.data[0].id) }));
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleLeaveAction = async (id, status) => {
    const res = await api.put(`/api/leaves/${id}/action`, { status });
    setBanner(`Leave #${id} ${status}. Revalidated ${res.data.revalidated_rosters?.length || 0} active roster month(s) for conflicts.`);
    await loadAll();
  };

  const handleApplyLeave = async (e) => {
    e.preventDefault();
    await api.post("/api/leaves", { ...leaveForm, employee_id: Number(leaveForm.employee_id) });
    setLeaveModal(false);
    await loadAll();
  };

  const handleCreateComp = async (e) => {
    e.preventDefault();
    await api.post("/api/comp-offs", { ...compForm, employee_id: Number(compForm.employee_id) });
    setCompModal(false);
    await loadAll();
  };

  const handleCreateHoliday = async (e) => {
    e.preventDefault();
    await api.post("/api/holidays", holForm);
    setHolModal(false);
    await loadAll();
  };

  if (loading) return <LoadingSpinner label="Loading leaves & holiday calendars..." />;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Leaves, Comp-Offs & Public Holidays</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Approving or rejecting leave automatically revalidates affected rosters for coverage conflicts.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            onClick={() => setLeaveModal(true)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 bg-indigo-600 text-white text-sm font-semibold rounded-lg"
          >
            <Plus className="w-4 h-4" /> Apply Leave
          </button>
          <button
            onClick={() => setCompModal(true)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 bg-white border border-slate-300 text-slate-700 text-sm font-semibold rounded-lg"
          >
            <Plus className="w-4 h-4" /> Grant Comp-Off
          </button>
          <button
            onClick={() => setHolModal(true)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 bg-white border border-slate-300 text-slate-700 text-sm font-semibold rounded-lg"
          >
            <Plus className="w-4 h-4" /> Add Holiday
          </button>
        </div>
      </div>

      {banner && (
        <div className="p-3.5 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-sm flex justify-between">
          <span>{banner}</span>
          <button onClick={() => setBanner(null)} className="text-xs underline">Dismiss</button>
        </div>
      )}

      {/* Leave Requests */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-200 bg-slate-50 font-semibold text-sm text-slate-800 flex items-center gap-2">
          <CalendarOff className="w-4 h-4 text-rose-500" />
          Planned Leave Requests ({leaves.length})
        </div>
        <div className="overflow-x-auto">
          <table className="min-w-full text-sm divide-y divide-slate-200">
            <thead className="bg-slate-50 text-xs font-semibold text-slate-600 uppercase">
              <tr>
                <th className="px-4 py-3 text-left">Employee</th>
                <th className="px-4 py-3 text-left">Dates</th>
                <th className="px-4 py-3 text-left">Type</th>
                <th className="px-4 py-3 text-left">Reason</th>
                <th className="px-4 py-3 text-left">Status</th>
                <th className="px-4 py-3 text-right">Review</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {leaves.map((l) => (
                <tr key={l.id}>
                  <td className="px-4 py-3 font-medium text-slate-900">
                    {l.employee_name} <span className="text-xs text-slate-500">({l.employee_code})</span>
                  </td>
                  <td className="px-4 py-3 text-xs font-medium">{l.start_date} to {l.end_date}</td>
                  <td className="px-4 py-3 text-xs capitalize">{l.leave_type}</td>
                  <td className="px-4 py-3 text-xs text-slate-600">{l.reason}</td>
                  <td className="px-4 py-3"><StatusBadge value={l.status} /></td>
                  <td className="px-4 py-3 text-right space-x-1.5">
                    {l.status === "pending" && (
                      <>
                        <button
                          onClick={() => handleLeaveAction(l.id, "approved")}
                          className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-semibold bg-emerald-600 text-white rounded-md hover:bg-emerald-700"
                        >
                          <Check className="w-3.5 h-3.5" /> Approve
                        </button>
                        <button
                          onClick={() => handleLeaveAction(l.id, "rejected")}
                          className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-semibold bg-rose-600 text-white rounded-md hover:bg-rose-700"
                        >
                          <X className="w-3.5 h-3.5" /> Reject
                        </button>
                      </>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Comp-Offs & Holidays */}
      <div className="grid lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
          <div className="px-5 py-3.5 border-b border-slate-200 bg-slate-50 font-semibold text-sm text-slate-800">
            Compensatory Offs ({compOffs.length})
          </div>
          <div className="divide-y divide-slate-200">
            {compOffs.map((c) => (
              <div key={c.id} className="px-5 py-3 flex items-center justify-between text-xs">
                <div>
                  <div className="font-semibold text-slate-900">{c.employee_name} ({c.employee_code})</div>
                  <div className="text-slate-500">
                    Earned: {c.earned_date} • Scheduled Off: {c.comp_off_date || "Unscheduled"}
                  </div>
                </div>
                <StatusBadge value={c.status} />
              </div>
            ))}
          </div>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
          <div className="px-5 py-3.5 border-b border-slate-200 bg-slate-50 font-semibold text-sm text-slate-800">
            Configured Public Holidays ({holidays.length})
          </div>
          <div className="divide-y divide-slate-200">
            {holidays.map((h) => (
              <div key={h.id} className="px-5 py-3 flex items-center justify-between text-xs">
                <div>
                  <div className="font-semibold text-slate-900">{h.name}</div>
                  <div className="text-slate-500">{h.holiday_date}</div>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge value={h.holiday_type} />
                  <button
                    onClick={async () => {
                      await api.delete(`/api/holidays/${h.id}`);
                      await loadAll();
                    }}
                    className="p-1 text-slate-400 hover:text-rose-600"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Modals */}
      <Modal isOpen={leaveModal} onClose={() => setLeaveModal(false)} title="Apply Planned Leave" size="sm">
        <form onSubmit={handleApplyLeave} className="space-y-3">
          <select
            value={leaveForm.employee_id}
            onChange={(e) => setLeaveForm({ ...leaveForm, employee_id: e.target.value })}
            className="w-full px-3 py-2 text-sm border rounded-lg bg-white"
          >
            {employees.map((e) => (
              <option key={e.id} value={e.id}>{e.employee_code} - {e.name}</option>
            ))}
          </select>
          <div className="grid grid-cols-2 gap-2">
            <input type="date" required value={leaveForm.start_date} onChange={(e) => setLeaveForm({ ...leaveForm, start_date: e.target.value })} className="px-3 py-2 text-sm border rounded-lg" />
            <input type="date" required value={leaveForm.end_date} onChange={(e) => setLeaveForm({ ...leaveForm, end_date: e.target.value })} className="px-3 py-2 text-sm border rounded-lg" />
          </div>
          <select value={leaveForm.leave_type} onChange={(e) => setLeaveForm({ ...leaveForm, leave_type: e.target.value })} className="w-full px-3 py-2 text-sm border rounded-lg bg-white">
            <option value="planned">Planned Leave</option>
            <option value="sick">Sick Leave</option>
            <option value="emergency">Emergency Leave</option>
          </select>
          <input type="text" placeholder="Reason" value={leaveForm.reason} onChange={(e) => setLeaveForm({ ...leaveForm, reason: e.target.value })} className="w-full px-3 py-2 text-sm border rounded-lg" />
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setLeaveModal(false)} className="px-3 py-2 text-sm border rounded-lg">Cancel</button>
            <button type="submit" className="px-3 py-2 text-sm font-semibold bg-indigo-600 text-white rounded-lg">Submit Request</button>
          </div>
        </form>
      </Modal>

      <Modal isOpen={compModal} onClose={() => setCompModal(false)} title="Schedule Compensatory Off" size="sm">
        <form onSubmit={handleCreateComp} className="space-y-3">
          <select value={compForm.employee_id} onChange={(e) => setCompForm({ ...compForm, employee_id: e.target.value })} className="w-full px-3 py-2 text-sm border rounded-lg bg-white">
            {employees.map((e) => <option key={e.id} value={e.id}>{e.employee_code} - {e.name}</option>)}
          </select>
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="text-[11px] font-semibold text-slate-600">Earned Date</label>
              <input type="date" required value={compForm.earned_date} onChange={(e) => setCompForm({ ...compForm, earned_date: e.target.value })} className="w-full px-3 py-2 text-sm border rounded-lg" />
            </div>
            <div>
              <label className="text-[11px] font-semibold text-slate-600">Comp-Off Date</label>
              <input type="date" required value={compForm.comp_off_date} onChange={(e) => setCompForm({ ...compForm, comp_off_date: e.target.value })} className="w-full px-3 py-2 text-sm border rounded-lg" />
            </div>
          </div>
          <input type="text" placeholder="Reason" value={compForm.reason} onChange={(e) => setCompForm({ ...compForm, reason: e.target.value })} className="w-full px-3 py-2 text-sm border rounded-lg" />
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setCompModal(false)} className="px-3 py-2 text-sm border rounded-lg">Cancel</button>
            <button type="submit" className="px-3 py-2 text-sm font-semibold bg-indigo-600 text-white rounded-lg">Save Comp-Off</button>
          </div>
        </form>
      </Modal>

      <Modal isOpen={holModal} onClose={() => setHolModal(false)} title="Add Public Holiday" size="sm">
        <form onSubmit={handleCreateHoliday} className="space-y-3">
          <input type="date" required value={holForm.holiday_date} onChange={(e) => setHolForm({ ...holForm, holiday_date: e.target.value })} className="w-full px-3 py-2 text-sm border rounded-lg" />
          <input type="text" required placeholder="Holiday Name" value={holForm.name} onChange={(e) => setHolForm({ ...holForm, name: e.target.value })} className="w-full px-3 py-2 text-sm border rounded-lg" />
          <select value={holForm.holiday_type} onChange={(e) => setHolForm({ ...holForm, holiday_type: e.target.value })} className="w-full px-3 py-2 text-sm border rounded-lg bg-white">
            <option value="national">National</option>
            <option value="regional">Regional</option>
            <option value="company">Company</option>
          </select>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setHolModal(false)} className="px-3 py-2 text-sm border rounded-lg">Cancel</button>
            <button type="submit" className="px-3 py-2 text-sm font-semibold bg-indigo-600 text-white rounded-lg">Add Holiday</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
