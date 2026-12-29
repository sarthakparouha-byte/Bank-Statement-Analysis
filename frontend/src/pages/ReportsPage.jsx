import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Download, FileSpreadsheet, FileText } from 'lucide-react';
import { reportsAPI, statementsAPI } from '../services/api';
import { formatDate } from '../utils/formatters';
import StatusBadge from '../components/StatusBadge';

export default function ReportsPage() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    statementsAPI
      .list({ per_page: 100 })
      .then((res) => setItems((res.data.items || []).filter((s) => s.latest_analysis_id)))
      .catch((err) => setError(err.response?.data?.error || 'Failed to load reports.'))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-navy-900">Generated BSA Reports</h1>
        <p className="text-sm text-slate-500 mt-0.5">
          Download executive PDF reports and multi-sheet Excel workbooks for analysed bank statements.
        </p>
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
                <th className="px-5 py-3 text-left">Customer Reference</th>
                <th className="px-5 py-3 text-left">Bank</th>
                <th className="px-5 py-3 text-left">Period</th>
                <th className="px-5 py-3 text-left">Status</th>
                <th className="px-5 py-3 text-right">Downloads</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {items.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-5 py-12 text-center text-slate-500">
                    <FileText className="w-8 h-8 text-slate-300 mx-auto mb-2" />
                    {loading ? 'Loading reports...' : 'No reports available yet. Complete an analysis to generate PDF and Excel reports.'}
                  </td>
                </tr>
              ) : (
                items.map((s) => (
                  <tr key={s.id} className="hover:bg-slate-50">
                    <td className="px-5 py-3">
                      <Link to={`/analysis/${s.id}`} className="font-semibold text-brand-700 hover:underline">
                        {s.customer_reference}
                      </Link>
                      <div className="text-xs text-slate-500">{s.customer_name}</div>
                    </td>
                    <td className="px-5 py-3 text-slate-700">{s.bank_name}</td>
                    <td className="px-5 py-3 text-xs text-slate-600">
                      {s.statement_start_date ? `${formatDate(s.statement_start_date)} – ${formatDate(s.statement_end_date)}` : 'N/A'}
                    </td>
                    <td className="px-5 py-3"><StatusBadge status={s.processing_status} /></td>
                    <td className="px-5 py-3 text-right whitespace-nowrap">
                      <div className="inline-flex gap-2">
                        <button
                          onClick={() => reportsAPI.downloadPdf(s.id, s.customer_reference)}
                          className="btn-primary py-1.5 px-3 text-xs"
                        >
                          <Download className="w-3.5 h-3.5" /> PDF
                        </button>
                        <button
                          onClick={() => reportsAPI.downloadExcel(s.id, s.customer_reference)}
                          className="btn-secondary py-1.5 px-3 text-xs border-emerald-300 text-emerald-700 hover:bg-emerald-50"
                        >
                          <FileSpreadsheet className="w-3.5 h-3.5" /> Excel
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
