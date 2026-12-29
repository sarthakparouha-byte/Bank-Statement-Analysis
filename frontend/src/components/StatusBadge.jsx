import React from 'react';

const STATUS_STYLES = {
  COMPLETED: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  VALID: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  RECONCILED: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  AVAILABLE: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  NEEDS_REVIEW: 'bg-amber-50 text-amber-700 border-amber-200',
  WARNING: 'bg-amber-50 text-amber-700 border-amber-200',
  FLAGGED: 'bg-orange-50 text-orange-700 border-orange-200',
  DISCREPANCIES_FOUND: 'bg-amber-50 text-amber-700 border-amber-200',
  FAILED: 'bg-red-50 text-red-700 border-red-200',
  INVALID: 'bg-red-50 text-red-700 border-red-200',
  ERROR: 'bg-red-50 text-red-700 border-red-200',
  UNAVAILABLE: 'bg-slate-100 text-slate-600 border-slate-200',
  SKIPPED: 'bg-slate-100 text-slate-600 border-slate-200',
  UPLOADED: 'bg-blue-50 text-blue-700 border-blue-200',
  EXTRACTING: 'bg-blue-50 text-blue-700 border-blue-200',
  PARSING: 'bg-blue-50 text-blue-700 border-blue-200',
  VALIDATING: 'bg-blue-50 text-blue-700 border-blue-200',
  CATEGORISING: 'bg-blue-50 text-blue-700 border-blue-200',
  ANALYSING: 'bg-blue-50 text-blue-700 border-blue-200',
  AI_INTERPRETING: 'bg-indigo-50 text-indigo-700 border-indigo-200',
  High: 'bg-red-50 text-red-700 border-red-200',
  Medium: 'bg-amber-50 text-amber-700 border-amber-200',
  Low: 'bg-blue-50 text-blue-700 border-blue-200',
};

export default function StatusBadge({ status, label }) {
  const cls = STATUS_STYLES[status] || 'bg-slate-100 text-slate-700 border-slate-200';
  const text = label || (status ? String(status).replace(/_/g, ' ') : 'Unknown');
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${cls}`}>
      {text}
    </span>
  );
}
