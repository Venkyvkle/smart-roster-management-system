import React from "react";

const BADGE_STYLES = {
  WORKING: "bg-emerald-50 text-emerald-700 border-emerald-200",
  WEEKLY_OFF: "bg-slate-100 text-slate-700 border-slate-200",
  PUBLIC_HOLIDAY: "bg-amber-50 text-amber-700 border-amber-200",
  LEAVE: "bg-rose-50 text-rose-700 border-rose-200",
  COMP_OFF: "bg-violet-50 text-violet-700 border-violet-200",
  UNAVAILABLE: "bg-red-100 text-red-800 border-red-300",
  active: "bg-emerald-50 text-emerald-700 border-emerald-200",
  on_notice: "bg-amber-50 text-amber-700 border-amber-200",
  inactive: "bg-slate-100 text-slate-600 border-slate-200",
  approved: "bg-emerald-50 text-emerald-700 border-emerald-200",
  pending: "bg-amber-50 text-amber-700 border-amber-200",
  rejected: "bg-rose-50 text-rose-700 border-rose-200",
  critical: "bg-red-100 text-red-800 border-red-300",
  high: "bg-rose-50 text-rose-700 border-rose-200",
  medium: "bg-amber-50 text-amber-700 border-amber-200",
  low: "bg-sky-50 text-sky-700 border-sky-200",
  published: "bg-emerald-50 text-emerald-700 border-emerald-200",
  validated: "bg-indigo-50 text-indigo-700 border-indigo-200",
  draft: "bg-slate-100 text-slate-700 border-slate-200",
  needs_attention: "bg-rose-50 text-rose-700 border-rose-200",
  open: "bg-rose-50 text-rose-700 border-rose-200",
  resolved: "bg-emerald-50 text-emerald-700 border-emerald-200",
  single_dedicated: "bg-indigo-50 text-indigo-700 border-indigo-200",
  multi_employee: "bg-cyan-50 text-cyan-700 border-cyan-200",
  "365_days": "bg-emerald-50 text-emerald-700 border-emerald-200",
  daily_except_holidays: "bg-sky-50 text-sky-700 border-sky-200",
  sundays_and_holidays_off: "bg-amber-50 text-amber-700 border-amber-200",
};

const LABELS = {
  "365_days": "365 Days",
  daily_except_holidays: "Daily (Hol Off)",
  sundays_and_holidays_off: "Sun & Hol Off",
  single_dedicated: "1 Dedicated Resource",
  multi_employee: "Multi-Employee",
  needs_attention: "Needs Attention",
};

export default function StatusBadge({ value, className = "" }) {
  const style = BADGE_STYLES[value] || "bg-slate-100 text-slate-700 border-slate-200";
  const label = LABELS[value] || String(value || "").replace(/_/g, " ");
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-md text-xs font-medium border capitalize ${style} ${className}`}
    >
      {label}
    </span>
  );
}
