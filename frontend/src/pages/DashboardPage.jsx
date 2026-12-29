import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  FileText,
  ListChecks,
  AlertTriangle,
  CheckCircle2,
  Plus,
  ArrowRight,
  RefreshCw,
} from 'lucide-react';
import { dashboardAPI } from '../services/api';
import { formatDate, formatINRCompact } from '../utils/formatters';
import StatusBadge from '../components/StatusBadge';

export default function DashboardPage() {
  const [stats, setStats] = useState(null);
  const [recent, setRecent] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadData = async () => {
    setLoading(true);
    setError('');
    try {
      const [sRes, rRes] = await Promise.all([dashboardAPI.stats(), dashboardAPI.recent()]);
      setStats(sRes.data);
      setRecent(rRes.data.items || []);
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to load dashboard data.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const kpis = [
    {
      label: 'Statements Analysed',
      value: stats?.total_statements ?? '—',
      icon: FileText,
      color: 'text-brand-600 bg-brand-50',
    },
    {
      label: 'Transactions Processed',
      value: stats?.total_transactions ?? '—',
      icon: ListChecks,
      color: 'text-navy-900 bg-navy-50',
    },
    {
      label: 'Awaiting Review',
      value: stats?.awaiting_review ?? '—',
      icon: AlertTriangle,
      color: 'text-amber-600 bg-amber-50',
    },
    {
      label: 'Completed Analyses',
      value: stats?.completed_analyses ?? '—',
      icon: CheckCircle2,
      color: 'text-emerald-600 bg-emerald-50',
    },
  ];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">BSA Overview Dashboard</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Monitor uploaded customer bank statements, extraction quality, and completed financial analyses.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button onClick={loadData} className="btn-secondary">
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
          <Link to="/new-analysis" className="btn-primary">
            <Plus className="w-4 h-4" />
            New BSA Analysis
          </Link>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-sm">
          {error}
        </div>
      )}

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {kpis.map((k) => {
          const Icon = k.icon;
          return (
            <div key={k.label} className="card p-5 flex items-center justify-between">
              <div>
                <div className="text-xs font-medium text-slate-500 uppercase tracking-wide">
                  {k.label}
                </div>
                <div className="text-2xl font-bold text-navy-900 mt-1.5">{k.value}</div>
              </div>
              <div className={`w-11 h-11 rounded-xl flex items-center justify-center ${k.color}`}>
                <Icon className="w-5 h-5" />
              </div>
            </div>
          );
        })}
      </div>

      {/* Recent Analyses */}
      <div className="card overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
          <div>
            <h2 className="text-base font-semibold text-navy-900">Recent Analysis History</h2>
            <p className="text-xs text-slate-500">Latest bank statements uploaded for credit review.</p>
          </div>
          <Link to="/history" className="text-xs font-medium text-brand-600 hover:underline inline-flex items-center gap-1">
            View all <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>
        <div className="overflow-x-auto">
          <table className="min-w-full text-sm">
            <thead className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-600 uppercase">
              <tr>
                <th className="px-6 py-3 text-left">Customer Ref</th>
                <th className="px-6 py-3 text-left">Bank</th>
                <th className="px-6 py-3 text-left">Period</th>
                <th className="px-6 py-3 text-right">Txns</th>
                <th className="px-6 py-3 text-right">Total Credits</th>
                <th className="px-6 py-3 text-center">Returns</th>
                <th className="px-6 py-3 text-left">Status</th>
                <th className="px-6 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {recent.length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-6 py-12 text-center text-slate-500">
                    {loading
                      ? 'Loading recent statements...'
                      : 'No bank statements analysed yet. Click "New BSA Analysis" to upload your first statement.'}
                  </td>
                </tr>
              ) : (
                recent.map((s) => (
                  <tr key={s.id} className="hover:bg-slate-50">
                    <td className="px-6 py-3">
                      <div className="font-medium text-navy-900">{s.customer_reference}</div>
                      <div className="text-xs text-slate-500">{s.customer_name || s.original_filename}</div>
                    </td>
                    <td className="px-6 py-3 text-slate-700">
                      <div>{s.bank_name}</div>
                      <div className="text-xs text-slate-400">{s.account_type}</div>
                    </td>
                    <td className="px-6 py-3 text-xs text-slate-600 whitespace-nowrap">
                      {s.statement_start_date ? `${formatDate(s.statement_start_date)} – ${formatDate(s.statement_end_date)}` : s.expected_period || 'Pending'}
                    </td>
                    <td className="px-6 py-3 text-right font-medium text-slate-700">
                      {s.transaction_count ?? 0}
                    </td>
                    <td className="px-6 py-3 text-right font-medium text-emerald-700">
                      {s.total_credits !== undefined ? formatINRCompact(s.total_credits) : '—'}
                    </td>
                    <td className="px-6 py-3 text-center">
                      {s.bounce_count > 0 ? (
                        <span className="px-2 py-0.5 rounded-full text-xs font-semibold bg-red-50 text-red-700 border border-red-200">
                          {s.bounce_count}
                        </span>
                      ) : (
                        <span className="text-xs text-slate-400">0</span>
                      )}
                    </td>
                    <td className="px-6 py-3">
                      <StatusBadge status={s.processing_status} />
                    </td>
                    <td className="px-6 py-3 text-right">
                      <Link
                        to={`/analysis/${s.id}`}
                        className="text-xs font-medium text-brand-600 hover:text-brand-700 hover:underline"
                      >
                        Open Results
                      </Link>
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
