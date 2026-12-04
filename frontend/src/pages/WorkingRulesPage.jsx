import React, { useEffect, useState } from "react";
import { Plus, Trash2, SlidersHorizontal } from "lucide-react";
import api from "../api/client";
import LoadingSpinner from "../components/LoadingSpinner";
import StatusBadge from "../components/StatusBadge";
import Modal from "../components/Modal";

const DAY_LABELS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

export default function WorkingRulesPage() {
  const [rules, setRules] = useState([]);
  const [covReqs, setCovReqs] = useState([]);
  const [brands, setBrands] = useState([]);
  const [processes, setProcesses] = useState([]);
  const [loading, setLoading] = useState(true);

  const [ruleModal, setRuleModal] = useState(false);
  const [covModal, setCovModal] = useState(false);

  const [ruleForm, setRuleForm] = useState({
    brand_id: "",
    process_id: "",
    rule_type: "365_days",
    operates_sundays: true,
    operates_public_holidays: true,
    active_days_mask: "1111111",
    min_daily_staff: 1,
    allow_rotational_off: true,
  });

  const [covForm, setCovForm] = useState({
    brand_id: "",
    process_id: "",
    day_of_week: "0",
    min_employees: 2,
    notes: "",
  });

  const loadAll = async () => {
    setLoading(true);
    try {
      const [rRes, cRes, bRes, pRes] = await Promise.all([
        api.get("/api/working-rules"),
        api.get("/api/coverage-requirements"),
        api.get("/api/brands"),
        api.get("/api/processes"),
      ]);
      setRules(rRes.data);
      setCovReqs(cRes.data);
      setBrands(bRes.data);
      setProcesses(pRes.data);
      if (!ruleForm.brand_id && bRes.data.length > 0) {
        setRuleForm((f) => ({ ...f, brand_id: String(bRes.data[0].id) }));
        setCovForm((f) => ({ ...f, brand_id: String(bRes.data[0].id), process_id: String(pRes.data[0]?.id || "") }));
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleRuleTypeChange = (type) => {
    if (type === "365_days") {
      setRuleForm({ ...ruleForm, rule_type: type, operates_sundays: true, operates_public_holidays: true, active_days_mask: "1111111" });
    } else if (type === "daily_except_holidays") {
      setRuleForm({ ...ruleForm, rule_type: type, operates_sundays: true, operates_public_holidays: false, active_days_mask: "1111111" });
    } else {
      setRuleForm({ ...ruleForm, rule_type: type, operates_sundays: false, operates_public_holidays: false, active_days_mask: "1111110" });
    }
  };

  const handleSaveRule = async (e) => {
    e.preventDefault();
    await api.post("/api/working-rules", {
      ...ruleForm,
      brand_id: Number(ruleForm.brand_id),
      process_id: ruleForm.process_id ? Number(ruleForm.process_id) : null,
      min_daily_staff: Number(ruleForm.min_daily_staff),
    });
    setRuleModal(false);
    await loadAll();
  };

  const handleSaveCov = async (e) => {
    e.preventDefault();
    await api.post("/api/coverage-requirements", {
      brand_id: Number(covForm.brand_id),
      process_id: Number(covForm.process_id),
      day_of_week: covForm.day_of_week === "" ? null : Number(covForm.day_of_week),
      min_employees: Number(covForm.min_employees),
      is_mandatory: true,
      notes: covForm.notes,
    });
    setCovModal(false);
    await loadAll();
  };

  if (loading) return <LoadingSpinner label="Loading working rules..." />;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Client Working Rules & Minimum Staffing</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Configure per-brand and per-process operating calendars (365-day, Sunday off, Holiday off) and daily staffing floors.
          </p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => setRuleModal(true)}
            className="inline-flex items-center gap-1.5 px-4 py-2 bg-indigo-600 text-white text-sm font-semibold rounded-lg"
          >
            <Plus className="w-4 h-4" /> Configure Working Rule
          </button>
          <button
            onClick={() => setCovModal(true)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 bg-white border border-slate-300 text-slate-700 text-sm font-semibold rounded-lg"
          >
            <SlidersHorizontal className="w-4 h-4" /> Day Staffing Override
          </button>
        </div>
      </div>

      {/* Rules Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-200 bg-slate-50 font-semibold text-sm text-slate-800">
          Brand & Process Operating Rules ({rules.length})
        </div>
        <div className="overflow-x-auto">
          <table className="min-w-full text-sm divide-y divide-slate-200">
            <thead className="bg-slate-50 text-xs font-semibold text-slate-600 uppercase">
              <tr>
                <th className="px-4 py-3 text-left">Brand</th>
                <th className="px-4 py-3 text-left">Process</th>
                <th className="px-4 py-3 text-left">Calendar Rule</th>
                <th className="px-4 py-3 text-center">Sundays</th>
                <th className="px-4 py-3 text-center">Public Holidays</th>
                <th className="px-4 py-3 text-center">Min Daily Staff</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {rules.map((r) => (
                <tr key={r.id} className="hover:bg-slate-50/70">
                  <td className="px-4 py-2.5 font-semibold text-slate-900">{r.brand_name}</td>
                  <td className="px-4 py-2.5 text-slate-700">{r.process_name}</td>
                  <td className="px-4 py-2.5"><StatusBadge value={r.rule_type} /></td>
                  <td className="px-4 py-2.5 text-center text-xs">{r.operates_sundays ? "Operating" : "Off"}</td>
                  <td className="px-4 py-2.5 text-center text-xs">{r.operates_public_holidays ? "Operating" : "Off"}</td>
                  <td className="px-4 py-2.5 text-center font-semibold">{r.min_daily_staff}</td>
                  <td className="px-4 py-2.5 text-right">
                    <button
                      onClick={async () => {
                        await api.delete(`/api/working-rules/${r.id}`);
                        await loadAll();
                      }}
                      className="p-1.5 text-slate-400 hover:text-rose-600"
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

      {/* Day-Specific Coverage Requirements */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-200 bg-slate-50 font-semibold text-sm text-slate-800">
          Minimum Staffing Overrides ({covReqs.length})
        </div>
        <div className="divide-y divide-slate-200">
          {covReqs.map((c) => (
            <div key={c.id} className="px-5 py-3 flex items-center justify-between text-sm">
              <div>
                <span className="font-semibold text-slate-900">{c.brand_name}</span> •{" "}
                <span className="text-indigo-700 font-medium">{c.process_name}</span> —{" "}
                <span>
                  {c.specific_date ? `Date ${c.specific_date}` : c.day_of_week !== null ? `Every ${DAY_LABELS[c.day_of_week]}` : "All Days"}
                </span>{" "}
                requires <span className="font-bold">{c.min_employees} staff</span>
                {c.notes && <span className="text-xs text-slate-500 ml-2">({c.notes})</span>}
              </div>
              <button
                onClick={async () => {
                  await api.delete(`/api/coverage-requirements/${c.id}`);
                  await loadAll();
                }}
                className="p-1.5 text-slate-400 hover:text-rose-600"
              >
                <Trash2 className="w-4 h-4" />
              </button>
            </div>
          ))}
        </div>
      </div>

      {/* Rule Modal */}
      <Modal isOpen={ruleModal} onClose={() => setRuleModal(false)} title="Configure Brand/Process Working Rule" size="sm">
        <form onSubmit={handleSaveRule} className="space-y-3">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Brand</label>
            <select
              value={ruleForm.brand_id}
              onChange={(e) => setRuleForm({ ...ruleForm, brand_id: e.target.value })}
              className="w-full px-3 py-2 text-sm border rounded-lg bg-white"
            >
              {brands.map((b) => (
                <option key={b.id} value={b.id}>{b.name}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Process</label>
            <select
              value={ruleForm.process_id}
              onChange={(e) => setRuleForm({ ...ruleForm, process_id: e.target.value })}
              className="w-full px-3 py-2 text-sm border rounded-lg bg-white"
            >
              <option value="">All Processes (Brand Default)</option>
              {processes.map((p) => (
                <option key={p.id} value={p.id}>{p.name}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Operating Schedule</label>
            <select
              value={ruleForm.rule_type}
              onChange={(e) => handleRuleTypeChange(e.target.value)}
              className="w-full px-3 py-2 text-sm border rounded-lg bg-white"
            >
              <option value="365_days">365-Day Operations (Sundays & Holidays ON)</option>
              <option value="daily_except_holidays">Daily Except Public Holidays</option>
              <option value="sundays_and_holidays_off">Sundays & Public Holidays Off</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Min Daily Staff</label>
            <input
              type="number"
              min={1}
              value={ruleForm.min_daily_staff}
              onChange={(e) => setRuleForm({ ...ruleForm, min_daily_staff: e.target.value })}
              className="w-full px-3 py-2 text-sm border rounded-lg"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setRuleModal(false)} className="px-3 py-2 text-sm border rounded-lg">
              Cancel
            </button>
            <button type="submit" className="px-3 py-2 text-sm font-semibold bg-indigo-600 text-white rounded-lg">
              Save Rule
            </button>
          </div>
        </form>
      </Modal>

      {/* Coverage Override Modal */}
      <Modal isOpen={covModal} onClose={() => setCovModal(false)} title="Add Minimum Staffing Override" size="sm">
        <form onSubmit={handleSaveCov} className="space-y-3">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Brand</label>
            <select
              value={covForm.brand_id}
              onChange={(e) => setCovForm({ ...covForm, brand_id: e.target.value })}
              className="w-full px-3 py-2 text-sm border rounded-lg bg-white"
            >
              {brands.map((b) => (
                <option key={b.id} value={b.id}>{b.name}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Process</label>
            <select
              value={covForm.process_id}
              onChange={(e) => setCovForm({ ...covForm, process_id: e.target.value })}
              className="w-full px-3 py-2 text-sm border rounded-lg bg-white"
            >
              {processes.map((p) => (
                <option key={p.id} value={p.id}>{p.name}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Day of Week</label>
            <select
              value={covForm.day_of_week}
              onChange={(e) => setCovForm({ ...covForm, day_of_week: e.target.value })}
              className="w-full px-3 py-2 text-sm border rounded-lg bg-white"
            >
              <option value="">All Days</option>
              {DAY_LABELS.map((d, idx) => (
                <option key={d} value={idx}>{d}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Minimum Employees Required</label>
            <input
              type="number"
              min={1}
              value={covForm.min_employees}
              onChange={(e) => setCovForm({ ...covForm, min_employees: e.target.value })}
              className="w-full px-3 py-2 text-sm border rounded-lg"
            />
          </div>
          <input
            type="text"
            placeholder="Reason / Notes"
            value={covForm.notes}
            onChange={(e) => setCovForm({ ...covForm, notes: e.target.value })}
            className="w-full px-3 py-2 text-sm border rounded-lg"
          />
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setCovModal(false)} className="px-3 py-2 text-sm border rounded-lg">
              Cancel
            </button>
            <button type="submit" className="px-3 py-2 text-sm font-semibold bg-indigo-600 text-white rounded-lg">
              Save Override
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
