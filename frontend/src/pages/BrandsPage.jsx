import React, { useEffect, useState } from "react";
import { Plus, Trash2, Edit2, Store, Users } from "lucide-react";
import api from "../api/client";
import LoadingSpinner from "../components/LoadingSpinner";
import StatusBadge from "../components/StatusBadge";
import Modal from "../components/Modal";
import ConfirmDialog from "../components/ConfirmDialog";

export default function BrandsPage() {
  const [brands, setBrands] = useState([]);
  const [pods, setPods] = useState([]);
  const [processes, setProcesses] = useState([]);
  const [employees, setEmployees] = useState([]);
  const [loading, setLoading] = useState(true);

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [assignTarget, setAssignTarget] = useState(null);
  const [assignRows, setAssignRows] = useState([]);
  const [form, setForm] = useState({
    name: "",
    code: "",
    category: "D2C Consumer",
    pod_id: "",
    operating_calendar_type: "365_days",
    staffing_tier: "single_dedicated",
    process_rules: [],
  });

  const loadAll = async () => {
    setLoading(true);
    try {
      const [bRes, pRes, prRes, eRes] = await Promise.all([
        api.get("/api/brands"),
        api.get("/api/pods"),
        api.get("/api/processes"),
        api.get("/api/employees"),
      ]);
      setBrands(bRes.data);
      setPods(pRes.data);
      setProcesses(prRes.data);
      setEmployees(eRes.data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const openCreate = () => {
    setEditing(null);
    setForm({
      name: "",
      code: "",
      category: "D2C Skincare",
      pod_id: pods[0]?.id || "",
      operating_calendar_type: "365_days",
      staffing_tier: "single_dedicated",
      process_rules: processes.slice(0, 2).map((p) => ({
        process_id: p.id,
        rule_type: "365_days",
        operates_sundays: true,
        operates_public_holidays: true,
        min_daily_staff: 1,
        employee_ids: [],
      })),
    });
    setModalOpen(true);
  };

  const openEdit = (brand) => {
    setEditing(brand);
    setForm({
      name: brand.name,
      code: brand.code,
      category: brand.category || "",
      pod_id: brand.pod_id || "",
      operating_calendar_type: brand.operating_calendar_type,
      staffing_tier: brand.staffing_tier,
      process_rules: [],
    });
    setModalOpen(true);
  };

  const handleSave = async (e) => {
    e.preventDefault();
    const payload = {
      ...form,
      pod_id: form.pod_id ? Number(form.pod_id) : null,
    };
    if (editing) {
      await api.put(`/api/brands/${editing.id}`, payload);
    } else {
      await api.post("/api/brands", payload);
    }
    setModalOpen(false);
    await loadAll();
  };

  const handleDelete = async () => {
    await api.delete(`/api/brands/${deleteTarget.id}`);
    setDeleteTarget(null);
    await loadAll();
  };

  const openAssignModal = (brand) => {
    setAssignTarget(brand);
    setAssignRows(
      brand.assigned_employees.map((ae) => ({
        employee_id: ae.employee_id,
        process_ids: ae.processes.map((p) => p.process_id),
        is_primary: ae.is_primary,
        handles_all_processes: ae.handles_all_processes,
      }))
    );
  };

  const handleSaveAssignments = async (e) => {
    e.preventDefault();
    await api.put(`/api/brands/${assignTarget.id}/assignments`, assignRows);
    setAssignTarget(null);
    await loadAll();
  };

  if (loading) return <LoadingSpinner label="Loading D2C brands..." />;

  const singleCount = brands.filter((b) => b.staffing_tier === "single_dedicated").length;

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Brand & Coverage Management</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            {brands.length} D2C brands ({singleCount} single-dedicated ={" "}
            {brands.length ? Math.round((singleCount / brands.length) * 100) : 0}%,{" "}
            {brands.length - singleCount} multi-employee).
          </p>
        </div>
        <button
          onClick={openCreate}
          className="inline-flex items-center gap-2 px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold rounded-lg shadow-sm"
        >
          <Plus className="w-4 h-4" />
          Add Brand
        </button>
      </div>

      <div className="grid md:grid-cols-2 xl:grid-cols-3 gap-4">
        {brands.map((brand) => (
          <div key={brand.id} className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm flex flex-col justify-between space-y-4">
            <div className="space-y-3">
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <div className="p-2 rounded-lg bg-indigo-50 text-indigo-600">
                    <Store className="w-4 h-4" />
                  </div>
                  <div>
                    <h3 className="text-sm font-bold text-slate-900">{brand.name}</h3>
                    <div className="text-xs text-slate-500">
                      {brand.code} • {brand.pod_name || "No Pod"}
                    </div>
                  </div>
                </div>
                <div className="flex gap-1">
                  <button
                    onClick={() => openAssignModal(brand)}
                    title="Assign Staff & Processes"
                    className="p-1 text-slate-400 hover:text-emerald-600"
                  >
                    <Users className="w-3.5 h-3.5" />
                  </button>
                  <button onClick={() => openEdit(brand)} title="Edit Brand" className="p-1 text-slate-400 hover:text-indigo-600">
                    <Edit2 className="w-3.5 h-3.5" />
                  </button>
                  <button onClick={() => setDeleteTarget(brand)} title="Delete Brand" className="p-1 text-slate-400 hover:text-rose-600">
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>

              <div className="flex flex-wrap gap-1.5">
                <StatusBadge value={brand.staffing_tier} />
                <StatusBadge value={brand.operating_calendar_type} />
              </div>

              <div>
                <div className="text-[11px] font-semibold text-slate-500 uppercase mb-1">Assigned Staff</div>
                <div className="space-y-1">
                  {brand.assigned_employees.map((ae) => (
                    <div key={ae.employee_id} className="text-xs flex items-center justify-between bg-slate-50 px-2.5 py-1.5 rounded-lg">
                      <span className="font-medium text-slate-800">
                        {ae.name} {ae.is_primary ? "" : "(Backup)"}
                      </span>
                      <span className="text-[11px] text-slate-500">
                        {ae.processes.map((p) => p.process_code).join(", ")}
                      </span>
                    </div>
                  ))}
                </div>
              </div>

              <div>
                <div className="text-[11px] font-semibold text-slate-500 uppercase mb-1">Process Rules</div>
                <div className="flex flex-wrap gap-1.5">
                  {brand.working_rules.map((r) => (
                    <span key={r.id} className="text-[11px] px-2 py-0.5 rounded bg-slate-100 text-slate-700 border border-slate-200">
                      {r.process_code}: {r.rule_type.replace(/_/g, " ")} (min {r.min_daily_staff})
                    </span>
                  ))}
                </div>
              </div>
            </div>
          </div>
        ))}
      </div>

      <Modal
        isOpen={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editing ? `Edit Brand: ${editing.name}` : "Create D2C Brand"}
        size="md"
      >
        <form onSubmit={handleSave} className="space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Brand Name</label>
              <input
                required
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Short Code (4-6 chars)</label>
              <input
                required
                value={form.code}
                onChange={(e) => setForm({ ...form, code: e.target.value.toUpperCase() })}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Pod</label>
              <select
                value={form.pod_id}
                onChange={(e) => setForm({ ...form, pod_id: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
              >
                {pods.map((p) => (
                  <option key={p.id} value={p.id}>{p.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Staffing Tier</label>
              <select
                value={form.staffing_tier}
                onChange={(e) => setForm({ ...form, staffing_tier: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
              >
                <option value="single_dedicated">Single Dedicated Employee</option>
                <option value="multi_employee">Multi-Employee (2-3 Staff)</option>
              </select>
            </div>
            <div className="col-span-2">
              <label className="block text-xs font-semibold text-slate-700 mb-1">Default Operating Calendar</label>
              <select
                value={form.operating_calendar_type}
                onChange={(e) => setForm({ ...form, operating_calendar_type: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
              >
                <option value="365_days">365-Day Operations (Sundays & Public Holidays included)</option>
                <option value="daily_except_holidays">Daily Operations with Public Holidays Off</option>
                <option value="sundays_and_holidays_off">Sundays & Public Holidays Off</option>
              </select>
            </div>
          </div>

          {!editing && (
            <div className="border-t border-slate-200 pt-3 space-y-2">
              <div className="text-xs font-bold text-slate-700">Initial Process & Employee Assignment</div>
              {form.process_rules.map((pr, idx) => (
                <div key={pr.process_id} className="p-2.5 bg-slate-50 rounded-lg border border-slate-200 grid grid-cols-3 gap-2 items-center">
                  <div className="text-xs font-semibold">
                    {processes.find((p) => p.id === pr.process_id)?.name}
                  </div>
                  <select
                    value={pr.employee_ids[0] || ""}
                    onChange={(e) => {
                      const next = [...form.process_rules];
                      next[idx].employee_ids = e.target.value ? [Number(e.target.value)] : [];
                      setForm({ ...form, process_rules: next });
                    }}
                    className="px-2 py-1 text-xs border border-slate-300 rounded bg-white"
                  >
                    <option value="">Select Employee...</option>
                    {employees.map((emp) => (
                      <option key={emp.id} value={emp.id}>{emp.name}</option>
                    ))}
                  </select>
                  <input
                    type="number"
                    min={1}
                    value={pr.min_daily_staff}
                    onChange={(e) => {
                      const next = [...form.process_rules];
                      next[idx].min_daily_staff = Number(e.target.value);
                      setForm({ ...form, process_rules: next });
                    }}
                    className="px-2 py-1 text-xs border border-slate-300 rounded"
                    title="Min Daily Staff"
                  />
                </div>
              ))}
            </div>
          )}

          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setModalOpen(false)} className="px-4 py-2 text-sm border rounded-lg">
              Cancel
            </button>
            <button type="submit" className="px-4 py-2 text-sm font-semibold bg-indigo-600 text-white rounded-lg">
              Save Brand
            </button>
          </div>
        </form>
      </Modal>

      <Modal
        isOpen={Boolean(assignTarget)}
        onClose={() => setAssignTarget(null)}
        title={`Assign Staff & Processes: ${assignTarget?.name}`}
        size="md"
      >
        <form onSubmit={handleSaveAssignments} className="space-y-3">
          <div className="flex justify-between items-center">
            <span className="text-xs text-slate-500">Configure which employees handle which processes for this brand.</span>
            <button
              type="button"
              onClick={() =>
                employees.length > 0 &&
                setAssignRows([
                  ...assignRows,
                  {
                    employee_id: employees[0].id,
                    process_ids: processes.slice(0, 1).map((p) => p.id),
                    is_primary: true,
                    handles_all_processes: false,
                  },
                ])
              }
              className="text-xs font-semibold text-indigo-600 hover:underline"
            >
              + Add Employee
            </button>
          </div>
          <div className="space-y-2.5">
            {assignRows.map((row, idx) => (
              <div key={idx} className="p-3 bg-slate-50 rounded-lg border border-slate-200 space-y-2">
                <div className="flex flex-wrap items-center gap-2">
                  <select
                    value={row.employee_id}
                    onChange={(e) => {
                      const next = [...assignRows];
                      next[idx].employee_id = Number(e.target.value);
                      setAssignRows(next);
                    }}
                    className="px-2.5 py-1.5 text-xs border border-slate-300 rounded-md bg-white"
                  >
                    {employees.map((emp) => (
                      <option key={emp.id} value={emp.id}>{emp.employee_code} - {emp.name}</option>
                    ))}
                  </select>
                  <label className="inline-flex items-center gap-1 text-xs">
                    <input
                      type="checkbox"
                      checked={row.is_primary}
                      onChange={(e) => {
                        const next = [...assignRows];
                        next[idx].is_primary = e.target.checked;
                        setAssignRows(next);
                      }}
                    />
                    Primary
                  </label>
                  <label className="inline-flex items-center gap-1 text-xs">
                    <input
                      type="checkbox"
                      checked={row.handles_all_processes}
                      onChange={(e) => {
                        const next = [...assignRows];
                        next[idx].handles_all_processes = e.target.checked;
                        setAssignRows(next);
                      }}
                    />
                    All Processes
                  </label>
                  <button
                    type="button"
                    onClick={() => setAssignRows(assignRows.filter((_, i) => i !== idx))}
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
                        onChange={() => {
                          const next = [...assignRows];
                          const exists = next[idx].process_ids.includes(p.id);
                          next[idx].process_ids = exists
                            ? next[idx].process_ids.filter((id) => id !== p.id)
                            : [...next[idx].process_ids, p.id];
                          setAssignRows(next);
                        }}
                      />
                      {p.code}
                    </label>
                  ))}
                </div>
              </div>
            ))}
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setAssignTarget(null)} className="px-4 py-2 text-sm border rounded-lg">
              Cancel
            </button>
            <button type="submit" className="px-4 py-2 text-sm font-semibold bg-indigo-600 text-white rounded-lg">
              Save Assignments
            </button>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        isOpen={Boolean(deleteTarget)}
        title="Delete Brand"
        message={`Delete brand '${deleteTarget?.name}' and its process assignments?`}
        confirmLabel="Delete"
        onConfirm={handleDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
