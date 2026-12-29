import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Search, Trash2, Eye, Plus, FileDown } from 'lucide-react';
import { reportsAPI, statementsAPI } from '../services/api';
import { formatDate, formatINRCompact } from '../utils/formatters';
import StatusBadge from '../components/StatusBadge';

export default function HistoryPage() {
  const [items, setItems] = useState([]);
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('ALL');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadList = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const res = await statementsAPI.list({
        search: search || undefined,
        status: status !== 'ALL' ? status : undefined,
        per_page: 50,
      });
      setItems(res.data.items || []);
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to load analysis history.');
    } finally {
      setLoading(false);
    }
  }, [search, status]);

  useEffect(() => {
    loadList();
  }, [loadList]);

  const handleDelete = async (id, ref) => {
    if (!window.confirm(`Delete statement for ${ref}? This cannot be undone.`)) return;
    try {
      await statementsAPI.remove(id);
      loadList();
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to delete statement.');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">Analysis History</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Search, inspect, download reports, or remove previously analysed customer statements.
          </p>
        </div>
        <Link to="/new-analysis" className="btn-primary">
          <Plus className="w-4 h-4" /> New Analysis
        </Link>
      </div>

      <div className="flex flex-wrap gap-3">
        <div className="relative flex-1 min-w-[240px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            className="input-field pl-9"
            placeholder="Search by customer ref, name, loan ref, bank, or filename..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <select
          className="input-field w-auto min-w-[160px]"
          value={status}
          onChange={(e) => setStatus(e.target.value)}
        >
          <option value="ALL">All Statuses</option>
          <option value="COMPLETED">Completed</option>
          <option value="NEEDS_REVIEW">Needs Review</option>
          <option value="UPLOADED">Uploaded</option>
          <option value="FAILED">Failed</option>
        </select>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-sm">
          {error}
        </div>
      )}

      <div className="card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="min-w-full text-sm">
            <thead className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-600 uppercase">
              <tr>
                <th className="px-5 py-3 text-left">Customer</th>
                <th className="px-5 py-3 text-left">Bank / Account</th>
                <th className="px-5 py-3 text-left">File</th>
                <th className="px-5 py-3 text-right">Credits</th>
                <th className="px-5 py-3 text-right">EMI / mo</th>
                <th className="px-5 py-3 text-center">Returns</th>
                <th className="px-5 py-3 text-left">Status</th>
                <th className="px-5 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {items.length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-5 py-10 text-center text-slate-500">
                    {loading ? 'Loading...' : 'No statements found.'}
                  </td>
                </tr>
              ) : (
                items.map((s) => (
                  <tr key={s.id} className="hover:bg-slate-50">
                    <td className="px-5 py-3">
                      <div className="font-semibold text-navy-900">{s.customer_reference}</div>
                      <div className="text-xs text-slate-500">
                        {s.customer_name} {s.application_reference ? `• ${s.application_reference}` : ''}
                      </div>
                    </td>
                    <td className="px-5 py-3 text-slate-700">
                      <div>{s.bank_name}</div>
                      <div className="text-xs text-slate-400">
                        {s.account_type} {s.masked_account_number ? `• ${s.masked_account_number}` : ''}
                      </div>
                    </td>
                    <td className="px-5 py-3 text-xs text-slate-600">
                      <div className="truncate max-w-[180px]" title={s.original_filename}>
                        {s.original_filename}
                      </div>
                      <div className="text-slate-400">{formatDate(s.created_at)}</div>
                    </td>
                    <td className="px-5 py-3 text-right font-medium text-emerald-700">
                      {s.total_credits !== undefined ? formatINRCompact(s.total_credits) : '—'}
                    </td>
                    <td className="px-5 py-3 text-right font-medium text-slate-700">
                      {s.total_emi !== undefined ? formatINRCompact(s.total_emi) : '—'}
                    </td>
                    <td className="px-5 py-3 text-center">
                      {s.bounce_count > 0 ? (
                        <span className="px-2 py-0.5 rounded-full text-xs font-semibold bg-red-50 text-red-700">
                          {s.bounce_count}
                        </span>
                      ) : (
                        <span className="text-xs text-slate-400">0</span>
                      )}
                    </td>
                    <td className="px-5 py-3">
                      <StatusBadge status={s.processing_status} />
                    </td>
                    <td className="px-5 py-3 text-right whitespace-nowrap">
                      <div className="inline-flex items-center gap-1">
                        <Link
                          to={`/analysis/${s.id}`}
                          className="p-1.5 rounded-lg text-slate-600 hover:text-brand-600 hover:bg-brand-50"
                          title="Open analysis"
                        >
                          <Eye className="w-4 h-4" />
                        </Link>
                        {s.latest_analysis_id && (
                          <button
                            onClick={() => reportsAPI.downloadPdf(s.id, s.customer_reference)}
                            className="p-1.5 rounded-lg text-slate-600 hover:text-emerald-600 hover:bg-emerald-50"
                            title="Download PDF Report"
                          >
                            <FileDown className="w-4 h-4" />
                          </button>
                        )}
                        <button
                          onClick={() => handleDelete(s.id, s.customer_reference)}
                          className="p-1.5 rounded-lg text-slate-400 hover:text-red-600 hover:bg-red-50"
                          title="Delete statement"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
