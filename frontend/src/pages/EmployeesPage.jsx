import React, { useEffect, useState } from "react";
import { Plus, Search, Edit2, Trash2, CalendarClock } from "lucide-react";
import api from "../api/client";
import LoadingSpinner from "../components/LoadingSpinner";
import StatusBadge from "../components/StatusBadge";
import Modal from "../components/Modal";
import ConfirmDialog from "../components/ConfirmDialog";

const DAYS_OF_WEEK = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];

export default function EmployeesPage() {
  const [employees, setEmployees] = useState([]);
  const [pods, setPods] = useState([]);
  const [brands, setBrands] = useState([]);
  const [processes, setProcesses] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [podFilter, setPodFilter] = useState("");

  const [modalOpen, setModalOpen] = useState(false);
  const [editingEmp, setEditingEmp] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [availTarget, setAvailTarget] = useState(null);
  const [availForm, setAvailForm] = useState({ date: "", is_available: false, availability_type: "unavailable", reason: "" });
  const [error, setError] = useState("");

  const [form, setForm] = useState({
    employee_code: "",
    name: "",
    email: "",
    phone: "",
    designation: "CX Specialist",
    pod_id: "",
    is_pod_lead: false,
    preferred_weekly_off: "Sunday",
    weekly_off_pattern: "1_day_fixed",
    employment_status: "active",
    max_brands_capacity: 2,
    assignments: [],
  });

  const loadAll = async () => {
    setLoading(true);
    try {
      const [eRes, pRes, bRes, prRes] = await Promise.all([
        api.get("/api/employees"),
        api.get("/api/pods"),
        api.get("/api/brands"),
        api.get("/api/processes"),
      ]);
      setEmployees(eRes.data);
      setPods(pRes.data);
      setBrands(bRes.data);
      setProcesses(prRes.data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const openCreate = () => {
    setEditingEmp(null);
    setError("");
    setForm({
      employee_code: `EMP-${String(employees.length + 1).padStart(3, "0")}`,
      name: "",
      email: "",
      phone: "",
      designation: "Dedicated Brand Specialist",
      pod_id: pods[0]?.id || "",
      is_pod_lead: false,
      preferred_weekly_off: "Sunday",
      weekly_off_pattern: "1_day_fixed",
      employment_status: "active",
      max_brands_capacity: 2,
      assignments: [],
    });
    setModalOpen(true);
  };

  const openEdit = (emp) => {
    setEditingEmp(emp);
    setError("");
    setForm({
      employee_code: emp.employee_code,
      name: emp.name,
      email: emp.email,
      phone: emp.phone || "",
      designation: emp.designation,
      pod_id: emp.pod_id || "",
      is_pod_lead: emp.is_pod_lead,
      preferred_weekly_off: emp.preferred_weekly_off || "Sunday",
      weekly_off_pattern: emp.weekly_off_pattern,
      employment_status: emp.employment_status,
      max_brands_capacity: emp.max_brands_capacity,
      assignments: emp.assignments.map((a) => ({
        brand_id: a.brand_id,
        process_ids: a.processes.map((p) => p.process_id),
        is_primary: a.is_primary,
        handles_all_processes: a.handles_all_processes,
      })),
    });
    setModalOpen(true);
  };

  const addAssignmentRow = () => {
    if (brands.length === 0) return;
    setForm({
      ...form,
      assignments: [
        ...form.assignments,
        { brand_id: brands[0].id, process_ids: processes.slice(0, 1).map((p) => p.id), is_primary: true, handles_all_processes: false },
      ],
    });
  };

  const updateAssignmentRow = (idx, patch) => {
    const next = [...form.assignments];
    next[idx] = { ...next[idx], ...patch };
    setForm({ ...form, assignments: next });
  };

  const toggleProcessInRow = (idx, procId) => {
    const row = form.assignments[idx];
    const exists = row.process_ids.includes(procId);
    const nextIds = exists ? row.process_ids.filter((id) => id !== procId) : [...row.process_ids, procId];
    updateAssignmentRow(idx, { process_ids: nextIds });
  };

  const handleSave = async (e) => {
    e.preventDefault();
    setError("");
    try {
      const payload = {
        ...form,
        pod_id: form.pod_id ? Number(form.pod_id) : null,
        max_brands_capacity: Number(form.max_brands_capacity),
      };
      if (editingEmp) {
        await api.put(`/api/employees/${editingEmp.id}`, payload);
      } else {
        await api.post("/api/employees", payload);
      }
      setModalOpen(false);
      await loadAll();
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to save employee");
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    await api.delete(`/api/employees/${deleteTarget.id}`);
    setDeleteTarget(null);
    await loadAll();
  };

  const handleSaveAvailability = async (e) => {
    e.preventDefault();
    await api.post(`/api/employees/${availTarget.id}/availability`, availForm);
    setAvailTarget(null);
    await loadAll();
  };

  const filtered = employees.filter((e) => {
    if (podFilter && String(e.pod_id) !== podFilter) return false;
    if (!search) return true;
    const q = search.toLowerCase();
    return e.name.toLowerCase().includes(q) || e.employee_code.toLowerCase().includes(q) || e.email.toLowerCase().includes(q);
  });

  if (loading) return <LoadingSpinner label="Loading employee directory..." />;

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Employee Management</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            {employees.length} total team members across pods, brands, and operational processes.
          </p>
        </div>
        <button
          onClick={openCreate}
          className="inline-flex items-center gap-2 px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold rounded-lg shadow-sm"
        >
          <Plus className="w-4 h-4" />
          Add Employee
        </button>
      </div>

      {/* Filters */}
      <div className="bg-white rounded-xl border border-slate-200 p-4 flex flex-wrap gap-3 items-center shadow-sm">
        <div className="relative flex-1 min-w-[220px] max-w-sm">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            placeholder="Search by name, code, email..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-9 pr-3 py-1.5 text-sm border border-slate-300 rounded-lg"
          />
        </div>
        <select
          value={podFilter}
          onChange={(e) => setPodFilter(e.target.value)}
          className="px-3 py-1.5 text-sm border border-slate-300 rounded-lg bg-white"
        >
          <option value="">All Operational Pods</option>
          {pods.map((p) => (
            <option key={p.id} value={p.id}>{p.name}</option>
          ))}
        </select>
      </div>

      {/* Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="min-w-full text-sm divide-y divide-slate-200">
            <thead className="bg-slate-50 text-xs font-semibold text-slate-600 uppercase">
              <tr>
                <th className="px-4 py-3 text-left">Employee</th>
                <th className="px-4 py-3 text-left">Pod & Lead</th>
                <th className="px-4 py-3 text-left">Assigned Brands & Processes</th>
                <th className="px-4 py-3 text-left">Weekly Off Pref</th>
                <th className="px-4 py-3 text-left">Status</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {filtered.map((emp) => (
                <tr key={emp.id} className="hover:bg-slate-50/70">
                  <td className="px-4 py-3">
                    <div className="font-semibold text-slate-900">
                      {emp.name}{" "}
                      {emp.is_pod_lead && (
                        <span className="ml-1 text-[10px] px-1.5 py-0.5 rounded bg-indigo-100 text-indigo-700 font-bold">
                          POD LEAD
                        </span>
                      )}
                    </div>
                    <div className="text-xs text-slate-500">
                      {emp.employee_code} • {emp.designation}
                    </div>
                    <div className="text-[11px] text-slate-400">
                      {emp.email} • {emp.phone}
                    </div>
                  </td>
                  <td className="px-4 py-3 text-xs">
                    <div className="font-medium text-slate-800">{emp.pod_name || "Unassigned"}</div>
                    <div className="text-slate-500">Lead: {emp.pod_lead_name || "-"}</div>
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex flex-wrap gap-1.5">
                      {emp.assignments.length === 0 ? (
                        <span className="text-xs text-slate-400">Floater / Unassigned</span>
                      ) : (
                        emp.assignments.map((a) => (
                          <span
                            key={a.brand_id}
                            className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-slate-100 border border-slate-200 text-xs"
                          >
                            <span className="font-semibold text-slate-800">{a.brand_code}</span>
                            <span className="text-slate-500">
                              ({a.processes.map((p) => p.process_code).join(", ")})
                            </span>
                          </span>
                        ))
                      )}
                    </div>
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-700">
                    <div className="font-medium">{emp.preferred_weekly_off || "Rotational"}</div>
                    <div className="text-[11px] text-slate-400">{emp.weekly_off_pattern.replace(/_/g, " ")}</div>
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge value={emp.employment_status} />
                  </td>
                  <td className="px-4 py-3 text-right space-x-1 whitespace-nowrap">
                    <button
                      onClick={() => {
                        setAvailTarget(emp);
                        setAvailForm({ date: new Date().toISOString().slice(0, 10), is_available: false, availability_type: "unavailable", reason: "" });
                      }}
                      title="Set Date Availability"
                      className="p-1.5 text-slate-500 hover:text-amber-600 hover:bg-amber-50 rounded-lg"
                    >
                      <CalendarClock className="w-4 h-4" />
                    </button>
                    <button
                      onClick={() => openEdit(emp)}
                      title="Edit Employee"
                      className="p-1.5 text-slate-500 hover:text-indigo-600 hover:bg-indigo-50 rounded-lg"
                    >
                      <Edit2 className="w-4 h-4" />
                    </button>
                    <button
                      onClick={() => setDeleteTarget(emp)}
                      title="Delete Employee"
                      className="p-1.5 text-slate-500 hover:text-rose-600 hover:bg-rose-50 rounded-lg"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Add/Edit Employee Modal */}
      <Modal
        isOpen={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editingEmp ? `Edit Employee: ${editingEmp.name}` : "Add New Employee"}
        size="lg"
      >
        <form onSubmit={handleSave} className="space-y-4">
          {error && <div className="p-3 bg-rose-50 text-rose-700 text-xs rounded-lg border border-rose-200">{error}</div>}
          <div className="grid sm:grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Employee ID</label>
              <input
                required
                disabled={Boolean(editingEmp)}
                value={form.employee_code}
                onChange={(e) => setForm({ ...form, employee_code: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg disabled:bg-slate-100"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Full Name</label>
              <input
                required
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Email</label>
              <input
                type="email"
                required
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Phone</label>
              <input
                value={form.phone}
                onChange={(e) => setForm({ ...form, phone: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Designation</label>
              <input
                required
                value={form.designation}
                onChange={(e) => setForm({ ...form, designation: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Operational Pod</label>
              <select
                value={form.pod_id}
                onChange={(e) => setForm({ ...form, pod_id: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
              >
                <option value="">Unassigned</option>
                {pods.map((p) => (
                  <option key={p.id} value={p.id}>{p.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Preferred Weekly Off</label>
              <select
                value={form.preferred_weekly_off}
                onChange={(e) => setForm({ ...form, preferred_weekly_off: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
              >
                {DAYS_OF_WEEK.map((d) => (
                  <option key={d} value={d}>{d}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Employment Status</label>
              <select
                value={form.employment_status}
                onChange={(e) => setForm({ ...form, employment_status: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
              >
                <option value="active">Active</option>
                <option value="on_notice">On Notice</option>
                <option value="inactive">Inactive</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Max Brands Capacity</label>
              <input
                type="number"
                min={1}
                max={6}
                value={form.max_brands_capacity}
                onChange={(e) => setForm({ ...form, max_brands_capacity: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
              />
            </div>
          </div>

          <div className="border-t border-slate-200 pt-3">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-bold text-slate-700">Brand & Process Assignments</span>
              <button
                type="button"
                onClick={addAssignmentRow}
                className="text-xs font-semibold text-indigo-600 hover:text-indigo-800"
              >
                + Assign Brand
              </button>
            </div>
            <div className="space-y-2">
              {form.assignments.map((row, idx) => (
                <div key={idx} className="p-3 bg-slate-50 rounded-lg border border-slate-200 space-y-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <select
                      value={row.brand_id}
                      onChange={(e) => updateAssignmentRow(idx, { brand_id: Number(e.target.value) })}
                      className="px-2.5 py-1.5 text-xs border border-slate-300 rounded-md bg-white"
                    >
                      {brands.map((b) => (
                        <option key={b.id} value={b.id}>{b.name} ({b.code})</option>
                      ))}
                    </select>
                    <label className="flex items-center gap-1.5 text-xs text-slate-700">
                      <input
                        type="checkbox"
                        checked={row.handles_all_processes}
                        onChange={(e) => updateAssignmentRow(idx, { handles_all_processes: e.target.checked })}
                      />
                      Handles all brand processes
                    </label>
                    <button
                      type="button"
                      onClick={() =>
                        setForm({ ...form, assignments: form.assignments.filter((_, i) => i !== idx) })
                      }
                      className="ml-auto text-xs text-rose-600 hover:underline"
                    >
                      Remove
                    </button>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {processes.map((p) => (
                      <label key={p.id} className="inline-flex items-center gap-1 text-xs bg-white px-2 py-1 rounded border border-slate-200">
                        <input
                          type="checkbox"
                          checked={row.process_ids.includes(p.id)}
                          onChange={() => toggleProcessInRow(idx, p.id)}
                        />
                        {p.code}
                      </label>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="flex justify-end gap-2 pt-3">
            <button type="button" onClick={() => setModalOpen(false)} className="px-4 py-2 text-sm border rounded-lg">
              Cancel
            </button>
            <button type="submit" className="px-4 py-2 text-sm font-semibold bg-indigo-600 text-white rounded-lg">
              Save Employee
            </button>
          </div>
        </form>
      </Modal>

      {/* Availability Modal */}
      <Modal
        isOpen={Boolean(availTarget)}
        onClose={() => setAvailTarget(null)}
        title={`Configure Availability: ${availTarget?.name}`}
        size="sm"
      >
        <form onSubmit={handleSaveAvailability} className="space-y-3">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Date</label>
            <input
              type="date"
              required
              value={availForm.date}
              onChange={(e) => setAvailForm({ ...availForm, date: e.target.value })}
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Availability</label>
            <select
              value={String(availForm.is_available)}
              onChange={(e) =>
                setAvailForm({
                  ...availForm,
                  is_available: e.target.value === "true",
                  availability_type: e.target.value === "true" ? "available" : "unavailable",
                })
              }
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
            >
              <option value="false">Unavailable</option>
              <option value="true">Available</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Reason</label>
            <input
              type="text"
              value={availForm.reason}
              onChange={(e) => setAvailForm({ ...availForm, reason: e.target.value })}
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
              placeholder="Optional note..."
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setAvailTarget(null)} className="px-3 py-2 text-sm border rounded-lg">
              Cancel
            </button>
            <button type="submit" className="px-3 py-2 text-sm font-semibold bg-indigo-600 text-white rounded-lg">
              Save Availability
            </button>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        isOpen={Boolean(deleteTarget)}
        title="Delete Employee"
        message={`Are you sure you want to remove ${deleteTarget?.name} (${deleteTarget?.employee_code})?`}
        confirmLabel="Delete"
        onConfirm={handleDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
