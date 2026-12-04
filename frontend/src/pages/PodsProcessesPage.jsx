import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Layers, Workflow, Plus, Trash2, Edit2, CalendarDays } from "lucide-react";
import api from "../api/client";
import LoadingSpinner from "../components/LoadingSpinner";
import Modal from "../components/Modal";

export default function PodsProcessesPage() {
  const [pods, setPods] = useState([]);
  const [processes, setProcesses] = useState([]);
  const [employees, setEmployees] = useState([]);
  const [loading, setLoading] = useState(true);

  const [podModal, setPodModal] = useState(false);
  const [editingPod, setEditingPod] = useState(null);
  const [procModal, setProcModal] = useState(false);
  const [podForm, setPodForm] = useState({ name: "", code: "", description: "", responsibilities: "", lead_employee_id: "" });
  const [procForm, setProcForm] = useState({ name: "", code: "", description: "" });

  const loadAll = async () => {
    setLoading(true);
    try {
      const [pRes, prRes, eRes] = await Promise.all([
        api.get("/api/pods"),
        api.get("/api/processes"),
        api.get("/api/employees"),
      ]);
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

  const openEditPod = (pod) => {
    setEditingPod(pod);
    setPodForm({
      name: pod.name,
      code: pod.code,
      description: pod.description || "",
      responsibilities: pod.responsibilities || "",
      lead_employee_id: pod.pod_lead?.employee_id ? String(pod.pod_lead.employee_id) : "",
    });
    setPodModal(true);
  };

  const handleSavePod = async (e) => {
    e.preventDefault();
    const payload = {
      ...podForm,
      lead_employee_id: podForm.lead_employee_id ? Number(podForm.lead_employee_id) : null,
    };
    if (editingPod) {
      await api.put(`/api/pods/${editingPod.id}`, payload);
    } else {
      await api.post("/api/pods", payload);
    }
    setPodModal(false);
    setEditingPod(null);
    setPodForm({ name: "", code: "", description: "", responsibilities: "", lead_employee_id: "" });
    await loadAll();
  };

  const handleCreateProcess = async (e) => {
    e.preventDefault();
    await api.post("/api/processes", procForm);
    setProcModal(false);
    setProcForm({ name: "", code: "", description: "" });
    await loadAll();
  };

  const handleDeleteProcess = async (id) => {
    await api.delete(`/api/processes/${id}`);
    await loadAll();
  };

  if (loading) return <LoadingSpinner label="Loading pods and processes..." />;

  return (
    <div className="space-y-8">
      {/* Operational Pods */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Operational Pods & Processes</h1>
            <p className="text-sm text-slate-500 mt-0.5">
              Organize specialists into pod structures under Pod Leads and configure supported CX processes.
            </p>
          </div>
          <button
            onClick={() => {
              setEditingPod(null);
              setPodForm({ name: "", code: "", description: "", responsibilities: "", lead_employee_id: "" });
              setPodModal(true);
            }}
            className="inline-flex items-center gap-1.5 px-4 py-2 bg-indigo-600 text-white text-sm font-semibold rounded-lg"
          >
            <Plus className="w-4 h-4" /> New Pod
          </button>
        </div>

        <div className="grid md:grid-cols-2 gap-4">
          {pods.map((pod) => (
            <div key={pod.id} className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
              <div className="flex items-start justify-between">
                <div className="flex items-center gap-2.5">
                  <div className="p-2 rounded-lg bg-violet-50 text-violet-600">
                    <Layers className="w-4 h-4" />
                  </div>
                  <div>
                    <h3 className="text-sm font-bold text-slate-900">{pod.name}</h3>
                    <div className="text-xs text-slate-500">
                      Pod Lead: <span className="font-semibold text-indigo-700">{pod.pod_lead?.name || "Unassigned"}</span>
                    </div>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <span className="text-xs font-bold px-2 py-0.5 rounded bg-slate-100 text-slate-700">{pod.code}</span>
                  <button
                    onClick={() => openEditPod(pod)}
                    title="Edit Pod & Pod Lead"
                    className="p-1 text-slate-400 hover:text-indigo-600"
                  >
                    <Edit2 className="w-3.5 h-3.5" />
                  </button>
                  <Link
                    to="/roster"
                    title="View Pod Schedule in Roster"
                    className="p-1 text-slate-400 hover:text-emerald-600"
                  >
                    <CalendarDays className="w-3.5 h-3.5" />
                  </Link>
                </div>
              </div>
              <p className="text-xs text-slate-600">{pod.responsibilities || pod.description}</p>
              <div className="grid grid-cols-2 gap-3 pt-2 border-t border-slate-100 text-xs">
                <div>
                  <div className="font-semibold text-slate-500 mb-1">Team ({pod.employees.length})</div>
                  <div className="space-y-0.5 max-h-28 overflow-y-auto">
                    {pod.employees.map((e) => (
                      <div key={e.id} className="text-slate-700 truncate">
                        • {e.name} ({e.employee_code})
                      </div>
                    ))}
                  </div>
                </div>
                <div>
                  <div className="font-semibold text-slate-500 mb-1">Brands ({pod.brands.length})</div>
                  <div className="space-y-0.5 max-h-28 overflow-y-auto">
                    {pod.brands.map((b) => (
                      <div key={b.id} className="text-slate-700 truncate">
                        • {b.name}
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Processes */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-bold text-slate-900">Supported Operational Processes</h2>
          <button
            onClick={() => setProcModal(true)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 bg-white border border-slate-300 hover:bg-slate-50 text-slate-700 text-sm font-semibold rounded-lg"
          >
            <Plus className="w-4 h-4" /> Add Process
          </button>
        </div>

        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {processes.map((proc) => (
            <div key={proc.id} className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between mb-2">
                  <div className="p-2 rounded-lg bg-cyan-50 text-cyan-600">
                    <Workflow className="w-4 h-4" />
                  </div>
                  <span className="text-xs font-bold px-2 py-0.5 rounded bg-slate-100 text-slate-700">{proc.code}</span>
                </div>
                <h3 className="text-sm font-bold text-slate-900">{proc.name}</h3>
                <p className="text-xs text-slate-500 mt-1">{proc.description}</p>
              </div>
              <button
                onClick={() => handleDeleteProcess(proc.id)}
                className="mt-3 text-xs text-rose-600 hover:underline self-end inline-flex items-center gap-1"
              >
                <Trash2 className="w-3 h-3" /> Remove
              </button>
            </div>
          ))}
        </div>
      </div>

      {/* Create / Edit Pod Modal */}
      <Modal
        isOpen={podModal}
        onClose={() => {
          setPodModal(false);
          setEditingPod(null);
        }}
        title={editingPod ? `Edit Pod: ${editingPod.name}` : "Create Operational Pod"}
        size="sm"
      >
        <form onSubmit={handleSavePod} className="space-y-3">
          <input
            required
            placeholder="Pod Name"
            value={podForm.name}
            onChange={(e) => setPodForm({ ...podForm, name: e.target.value })}
            className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
          />
          <input
            required
            placeholder="Pod Code (e.g. EPSILON)"
            value={podForm.code}
            onChange={(e) => setPodForm({ ...podForm, code: e.target.value.toUpperCase() })}
            className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
          />
          <select
            value={podForm.lead_employee_id}
            onChange={(e) => setPodForm({ ...podForm, lead_employee_id: e.target.value })}
            className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
          >
            <option value="">Assign Pod Lead (Optional)</option>
            {employees.map((e) => (
              <option key={e.id} value={e.id}>{e.name}</option>
            ))}
          </select>
          <textarea
            placeholder="Pod responsibilities..."
            value={podForm.responsibilities}
            onChange={(e) => setPodForm({ ...podForm, responsibilities: e.target.value })}
            className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
          />
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => {
                setPodModal(false);
                setEditingPod(null);
              }}
              className="px-3 py-2 text-sm border rounded-lg"
            >
              Cancel
            </button>
            <button type="submit" className="px-3 py-2 text-sm font-semibold bg-indigo-600 text-white rounded-lg">
              {editingPod ? "Save Pod" : "Create Pod"}
            </button>
          </div>
        </form>
      </Modal>

      {/* Create Process Modal */}
      <Modal isOpen={procModal} onClose={() => setProcModal(false)} title="Add Operational Process" size="sm">
        <form onSubmit={handleCreateProcess} className="space-y-3">
          <input
            required
            placeholder="Process Name"
            value={procForm.name}
            onChange={(e) => setProcForm({ ...procForm, name: e.target.value })}
            className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
          />
          <input
            required
            placeholder="Code (e.g. ESC)"
            value={procForm.code}
            onChange={(e) => setProcForm({ ...procForm, code: e.target.value.toUpperCase() })}
            className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
          />
          <textarea
            placeholder="Description"
            value={procForm.description}
            onChange={(e) => setProcForm({ ...procForm, description: e.target.value })}
            className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
          />
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setProcModal(false)} className="px-3 py-2 text-sm border rounded-lg">
              Cancel
            </button>
            <button type="submit" className="px-3 py-2 text-sm font-semibold bg-indigo-600 text-white rounded-lg">
              Add Process
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
