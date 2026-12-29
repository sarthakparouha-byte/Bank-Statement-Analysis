import React, { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  Download,
  FileSpreadsheet,
  RefreshCw,
  AlertTriangle,
  Sparkles,
  ShieldAlert,
  CheckCircle2,
  Building2,
  Info,
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  LineChart,
  Line,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from 'recharts';
import { analysisAPI, reportsAPI, statementsAPI } from '../services/api';
import {
  CATEGORY_COLORS,
  formatCategory,
  formatDate,
  formatINR,
  formatINRCompact,
} from '../utils/formatters';
import StatusBadge from '../components/StatusBadge';
import TransactionTable from '../components/TransactionTable';

const TABS = [
  { id: 'overview', label: 'Overview & Cash Flow' },
  { id: 'income', label: 'Income Analysis' },
  { id: 'expenses', label: 'Expenditure' },
  { id: 'emi', label: 'EMIs & Obligations' },
  { id: 'returns', label: 'Bounces & Returns' },
  { id: 'risks', label: 'Risk & AI Insights' },
  { id: 'transactions', label: 'Transactions Review' },
  { id: 'validation', label: 'Validation Summary' },
];

export default function AnalysisResultsPage() {
  const { id } = useParams();
  const [statement, setStatement] = useState(null);
  const [analysisRecord, setAnalysisRecord] = useState(null);
  const [activeTab, setActiveTab] = useState('overview');
  const [loading, setLoading] = useState(true);
  const [rerunning, setRerunning] = useState(false);
  const [toast, setToast] = useState('');
  const [error, setError] = useState('');

  const loadData = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const sRes = await statementsAPI.get(id);
      setStatement(sRes.data.statement);
      try {
        const aRes = await analysisAPI.get(id);
        setAnalysisRecord(aRes.data.analysis_result);
      } catch {
        setAnalysisRecord(null);
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to load statement analysis.');
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleRerun = async () => {
    setRerunning(true);
    setError('');
    setToast('');
    try {
      await analysisAPI.run(id, { run_llm: true });
      await loadData();
      setToast('Financial analysis and AI observations refreshed with latest transaction data.');
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to re-run analysis.');
    } finally {
      setRerunning(false);
    }
  };

  if (loading && !statement) {
    return (
      <div className="p-12 text-center text-slate-500 text-sm">
        Loading bank statement analysis...
      </div>
    );
  }

  if (error && !statement) {
    return (
      <div className="card p-8 text-center space-y-3">
        <p className="text-red-600 font-medium">{error}</p>
        <Link to="/dashboard" className="btn-secondary inline-flex">
          <ArrowLeft className="w-4 h-4" /> Back to Dashboard
        </Link>
      </div>
    );
  }

  const analysis = analysisRecord?.analysis || {};
  const ov = analysis.overview || {};
  const monthly = analysis.monthly_cash_flow || [];
  const income = analysis.income_analysis || {};
  const exp = analysis.expenditure_analysis || {};
  const emi = analysis.emi_analysis || {};
  const ret = analysis.return_analysis || {};
  const behaviour = analysis.balance_behaviour || {};
  const risks = analysis.risk_indicators || [];
  const llm = analysis.llm_observations || {};
  const val = analysis.validation_summary || statement?.validation_summary || {};

  const kpiCards = [
    { label: 'Total Credits', value: formatINR(ov.total_credits), accent: 'text-emerald-700' },
    { label: 'Total Debits', value: formatINR(ov.total_debits), accent: 'text-red-700' },
    { label: 'Avg Monthly Credits', value: formatINR(ov.average_monthly_credits), accent: 'text-navy-900' },
    { label: 'Avg Monthly Debits', value: formatINR(ov.average_monthly_debits), accent: 'text-navy-900' },
    { label: 'Avg Monthly Closing Bal', value: formatINR(ov.average_monthly_closing_balance), accent: 'text-brand-700' },
    { label: 'Minimum Balance', value: formatINR(ov.min_balance), accent: ov.min_balance < 5000 ? 'text-amber-700' : 'text-slate-800' },
    { label: 'Maximum Balance', value: formatINR(ov.max_balance), accent: 'text-slate-800' },
    { label: 'Identified Monthly EMI', value: formatINR(ov.total_emi_obligations), accent: 'text-navy-900' },
    {
      label: 'Cash Withdrawals',
      value: `${formatINRCompact(ov.total_cash_withdrawals)} (${ov.cash_withdrawal_ratio_pct ?? 0}%)`,
      accent: 'text-slate-800',
    },
    {
      label: 'Cheque / NACH Returns',
      value: String(ov.total_return_instances ?? 0),
      accent: (ov.total_return_instances || 0) > 0 ? 'text-red-700' : 'text-emerald-700',
    },
  ];

  return (
    <div className="space-y-6">
      {/* Header & Action Bar */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <Link to="/history" className="inline-flex items-center gap-1 text-xs font-medium text-brand-600 hover:underline mb-1.5">
            <ArrowLeft className="w-3.5 h-3.5" /> Back to Analysis History
          </Link>
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="text-2xl font-bold text-navy-900">
              {statement?.customer_name || statement?.customer_reference}
            </h1>
            <StatusBadge status={statement?.processing_status} />
            {statement?.is_ocr_used && <StatusBadge status="WARNING" label="OCR Used" />}
          </div>
          <p className="text-xs text-slate-500 mt-1">
            Customer Ref: <strong className="text-slate-700">{statement?.customer_reference}</strong>
            {statement?.application_reference && ` • App Ref: ${statement.application_reference}`}
            {` • File: ${statement?.original_filename}`}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button onClick={handleRerun} disabled={rerunning} className="btn-secondary">
            <RefreshCw className={`w-4 h-4 ${rerunning ? 'animate-spin' : ''}`} />
            {rerunning ? 'Recalculating...' : 'Re-run Analysis'}
          </button>
          {analysisRecord && (
            <>
              <button
                onClick={() => reportsAPI.downloadPdf(id, statement?.customer_reference)}
                className="btn-primary"
              >
                <Download className="w-4 h-4" /> PDF Report
              </button>
              <button
                onClick={() => reportsAPI.downloadExcel(id, statement?.customer_reference)}
                className="btn-secondary border-emerald-300 text-emerald-700 hover:bg-emerald-50"
              >
                <FileSpreadsheet className="w-4 h-4" /> Excel Report
              </button>
            </>
          )}
        </div>
      </div>

      {toast && (
        <div className="flex items-center justify-between p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800 text-sm">
          <span className="inline-flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4" /> {toast}
          </span>
          <button onClick={handleRerun} className="text-xs font-semibold underline">
            Refresh Analysis Now
          </button>
        </div>
      )}

      {error && (
        <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-sm">
          {error}
        </div>
      )}

      {/* A. Customer & Account Information Bar */}
      <div className="card p-5 grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-4 text-xs">
        <div>
          <div className="text-slate-500">Account Holder</div>
          <div className="font-semibold text-navy-900 mt-0.5 truncate">
            {statement?.account_holder_name || statement?.customer_name || 'Not extracted'}
          </div>
        </div>
        <div>
          <div className="text-slate-500">Bank & Account Type</div>
          <div className="font-semibold text-navy-900 mt-0.5">
            {statement?.bank_name} ({statement?.account_type})
          </div>
        </div>
        <div>
          <div className="text-slate-500">Masked Account No.</div>
          <div className="font-semibold text-navy-900 mt-0.5">
            {statement?.masked_account_number || 'Not extracted'}
          </div>
        </div>
        <div>
          <div className="text-slate-500">IFSC Code</div>
          <div className="font-semibold text-navy-900 mt-0.5">{statement?.ifsc_code || 'Not extracted'}</div>
        </div>
        <div>
          <div className="text-slate-500">Statement Period ({statement?.transaction_count ?? 0} txns)</div>
          <div className="font-semibold text-navy-900 mt-0.5">
            {statement?.statement_start_date
              ? `${formatDate(statement.statement_start_date)} – ${formatDate(statement.statement_end_date)}`
              : statement?.expected_period || 'N/A'}
          </div>
        </div>
      </div>

      {/* Section Tabs */}
      <div className="border-b border-slate-200 overflow-x-auto">
        <div className="flex gap-1 min-w-max">
          {TABS.map((t) => (
            <button
              key={t.id}
              onClick={() => setActiveTab(t.id)}
              className={`px-4 py-2.5 text-sm font-medium border-b-2 transition-colors whitespace-nowrap ${
                activeTab === t.id
                  ? 'border-brand-600 text-brand-700'
                  : 'border-transparent text-slate-600 hover:text-navy-900'
              }`}
            >
              {t.label}
              {t.id === 'returns' && (ov.total_return_instances || 0) > 0 && (
                <span className="ml-1.5 px-1.5 py-0.5 rounded-full text-[10px] bg-red-100 text-red-700 font-semibold">
                  {ov.total_return_instances}
                </span>
              )}
              {t.id === 'risks' && risks.length > 0 && (
                <span className="ml-1.5 px-1.5 py-0.5 rounded-full text-[10px] bg-amber-100 text-amber-800 font-semibold">
                  {risks.length}
                </span>
              )}
            </button>
          ))}
        </div>
      </div>

      {/* No Analysis Fallback */}
      {!analysisRecord && activeTab !== 'transactions' && activeTab !== 'validation' ? (
        <div className="card p-8 text-center space-y-3">
          <AlertTriangle className="w-8 h-8 text-amber-500 mx-auto" />
          <div className="text-base font-semibold text-navy-900">No financial analysis generated yet</div>
          <p className="text-sm text-slate-500">
            {statement?.error_message || 'Inspect the Transactions Review tab or click Re-run Analysis.'}
          </p>
          <button onClick={handleRerun} className="btn-primary inline-flex">
            Run Analysis Now
          </button>
        </div>
      ) : (
        <>
          {/* TAB 1: OVERVIEW & MONTHLY CASH FLOW */}
          {activeTab === 'overview' && (
            <div className="space-y-6">
              {/* B. Financial Overview Cards */}
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3.5">
                {kpiCards.map((c) => (
                  <div key={c.label} className="card p-4">
                    <div className="text-[11px] font-medium text-slate-500 uppercase tracking-wide">
                      {c.label}
                    </div>
                    <div className={`text-base font-bold mt-1.5 truncate ${c.accent}`} title={c.value}>
                      {c.value}
                    </div>
                  </div>
                ))}
              </div>

              {analysis.coverage?.methodology && (
                <div className="flex items-start gap-2 text-xs bg-navy-50 border border-navy-100 rounded-lg p-3 text-navy-900">
                  <Info className="w-4 h-4 shrink-0 mt-0.5 text-brand-600" />
                  <div>
                    <strong>Calculation Methodology:</strong> {analysis.coverage.methodology}
                    {behaviour.adb_methodology && (
                      <span className="block text-slate-600 mt-0.5">
                        <strong>Average Daily Balance:</strong> {formatINR(behaviour.average_daily_balance)} — {behaviour.adb_methodology}
                      </span>
                    )}
                  </div>
                </div>
              )}

              {/* C. Charts */}
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                <div className="card p-5">
                  <h3 className="text-sm font-semibold text-navy-900 mb-4">
                    Monthly Credits vs Debits
                  </h3>
                  <div className="h-72">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={monthly}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                        <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                        <YAxis tickFormatter={(v) => formatINRCompact(v)} tick={{ fontSize: 11 }} />
                        <Tooltip formatter={(val) => formatINR(val)} />
                        <Legend wrapperStyle={{ fontSize: 12 }} />
                        <Bar dataKey="total_credits" name="Credits" fill="#059669" radius={[4, 4, 0, 0]} />
                        <Bar dataKey="total_debits" name="Debits" fill="#dc2626" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                <div className="card p-5">
                  <h3 className="text-sm font-semibold text-navy-900 mb-4">
                    Monthly Balance Trend
                  </h3>
                  <div className="h-72">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={monthly}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                        <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                        <YAxis tickFormatter={(v) => formatINRCompact(v)} tick={{ fontSize: 11 }} />
                        <Tooltip formatter={(val) => formatINR(val)} />
                        <Legend wrapperStyle={{ fontSize: 12 }} />
                        <Line type="monotone" dataKey="closing_balance" name="Closing Balance" stroke="#1d4ed8" strokeWidth={2.5} dot={{ r: 4 }} />
                        <Line type="monotone" dataKey="avg_balance" name="Avg Balance" stroke="#0f294a" strokeWidth={1.8} strokeDasharray="4 4" />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              </div>

              <div className="card p-5">
                <h3 className="text-sm font-semibold text-navy-900 mb-4">
                  Income Consistency (Genuine Income vs Internal Transfers)
                </h3>
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={monthly}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                      <YAxis tickFormatter={(v) => formatINRCompact(v)} tick={{ fontSize: 11 }} />
                      <Tooltip formatter={(val) => formatINR(val)} />
                      <Legend wrapperStyle={{ fontSize: 12 }} />
                      <Bar dataKey="genuine_income" name="Genuine Income" fill="#1d4ed8" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="internal_transfers_in" name="Internal Transfers (Excluded)" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              {/* Monthly Breakdown Table */}
              <div className="card overflow-hidden">
                <div className="px-5 py-3.5 border-b border-slate-200 flex items-center justify-between">
                  <h3 className="text-sm font-semibold text-navy-900">Monthly Cash Flow Breakdown</h3>
                  <span className="text-xs text-slate-500">
                    Income Regularity Score:{' '}
                    <strong>{ov.income_regularity_score !== null && ov.income_regularity_score !== undefined ? `${ov.income_regularity_score}/100` : 'N/A'}</strong>
                  </span>
                </div>
                <div className="overflow-x-auto">
                  <table className="min-w-full text-sm">
                    <thead className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-600 uppercase">
                      <tr>
                        <th className="px-4 py-2.5 text-left">Month</th>
                        <th className="px-4 py-2.5 text-right">Opening Bal</th>
                        <th className="px-4 py-2.5 text-right">Total Credits</th>
                        <th className="px-4 py-2.5 text-right">Total Debits</th>
                        <th className="px-4 py-2.5 text-right">Closing Bal</th>
                        <th className="px-4 py-2.5 text-right">Net Cash Flow</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {monthly.map((m) => (
                        <tr key={m.month} className="hover:bg-slate-50">
                          <td className="px-4 py-2.5 font-medium text-navy-900">
                            {m.label}
                            {m.is_partial_month && (
                              <span className="ml-2 text-[10px] px-1.5 py-0.5 rounded bg-amber-100 text-amber-800">
                                Partial
                              </span>
                            )}
                          </td>
                          <td className="px-4 py-2.5 text-right">{formatINR(m.opening_balance)}</td>
                          <td className="px-4 py-2.5 text-right text-emerald-700 font-medium">{formatINR(m.total_credits)}</td>
                          <td className="px-4 py-2.5 text-right text-red-700 font-medium">{formatINR(m.total_debits)}</td>
                          <td className="px-4 py-2.5 text-right">{formatINR(m.closing_balance)}</td>
                          <td className={`px-4 py-2.5 text-right font-semibold ${m.net_cash_flow >= 0 ? 'text-emerald-700' : 'text-red-700'}`}>
                            {formatINR(m.net_cash_flow)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}

          {/* TAB 2: INCOME ANALYSIS */}
          {activeTab === 'income' && (
            <div className="space-y-6">
              <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
                <div className="card p-4">
                  <div className="text-xs text-slate-500">Genuine Income Total</div>
                  <div className="text-lg font-bold text-emerald-700 mt-1">{formatINR(income.genuine_income_total)}</div>
                </div>
                <div className="card p-4">
                  <div className="text-xs text-slate-500">Internal Transfers Excluded</div>
                  <div className="text-lg font-bold text-slate-700 mt-1">{formatINR(income.internal_transfers_excluded)}</div>
                </div>
                <div className="card p-4">
                  <div className="text-xs text-slate-500">Cash Deposits</div>
                  <div className="text-lg font-bold text-amber-700 mt-1">{formatINR(income.cash_deposits_total)}</div>
                </div>
                <div className="card p-4">
                  <div className="text-xs text-slate-500">Unclassified Credits</div>
                  <div className="text-lg font-bold text-slate-700 mt-1">{formatINR(income.unclassified_credits_total)}</div>
                </div>
              </div>

              <div className="card overflow-hidden">
                <div className="px-5 py-3.5 border-b border-slate-200">
                  <h3 className="text-sm font-semibold text-navy-900">Identified Recurring Income Sources</h3>
                  <p className="text-xs text-slate-500">Internal self-transfers and refunds are excluded from genuine recurring income.</p>
                </div>
                <div className="overflow-x-auto">
                  <table className="min-w-full text-sm">
                    <thead className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-600 uppercase">
                      <tr>
                        <th className="px-4 py-2.5 text-left">Source / Counterparty</th>
                        <th className="px-4 py-2.5 text-left">Category</th>
                        <th className="px-4 py-2.5 text-right">Avg Amount</th>
                        <th className="px-4 py-2.5 text-left">Frequency</th>
                        <th className="px-4 py-2.5 text-center">Obs.</th>
                        <th className="px-4 py-2.5 text-left">First – Last Observed</th>
                        <th className="px-4 py-2.5 text-left">Confidence</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {(income.recurring_sources || []).length === 0 ? (
                        <tr>
                          <td colSpan={7} className="px-4 py-8 text-center text-slate-500">
                            No recurring external income streams detected with sufficient evidence.
                          </td>
                        </tr>
                      ) : (
                        income.recurring_sources.map((s, idx) => (
                          <tr key={idx} className="hover:bg-slate-50">
                            <td className="px-4 py-2.5 font-medium text-navy-900">{s.source}</td>
                            <td className="px-4 py-2.5">{formatCategory(s.category)}</td>
                            <td className="px-4 py-2.5 text-right font-semibold text-emerald-700">{formatINR(s.average_amount)}</td>
                            <td className="px-4 py-2.5">{s.frequency}</td>
                            <td className="px-4 py-2.5 text-center">{s.occurrence_count}</td>
                            <td className="px-4 py-2.5 text-xs text-slate-600">
                              {formatDate(s.first_observed_date)} – {formatDate(s.last_observed_date)}
                            </td>
                            <td className="px-4 py-2.5">
                              <StatusBadge status={s.confidence} />
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="card overflow-hidden">
                <div className="px-5 py-3.5 border-b border-slate-200">
                  <h3 className="text-sm font-semibold text-navy-900">All Credit Categories</h3>
                </div>
                <table className="min-w-full text-sm">
                  <thead className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-600 uppercase">
                    <tr>
                      <th className="px-4 py-2.5 text-left">Category</th>
                      <th className="px-4 py-2.5 text-right">Total Amount</th>
                      <th className="px-4 py-2.5 text-center">Transactions</th>
                      <th className="px-4 py-2.5 text-left">Income Classification</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {(income.category_breakdown || []).map((c) => (
                      <tr key={c.category}>
                        <td className="px-4 py-2.5 font-medium">{formatCategory(c.category)}</td>
                        <td className="px-4 py-2.5 text-right font-medium text-emerald-700">{formatINR(c.total_amount)}</td>
                        <td className="px-4 py-2.5 text-center">{c.count}</td>
                        <td className="px-4 py-2.5 text-xs">
                          {c.is_internal_transfer
                            ? 'Excluded (Internal Transfer)'
                            : c.is_genuine_income
                            ? 'Counted as Genuine Income'
                            : 'Requires Verification'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* TAB 3: EXPENDITURE */}
          {activeTab === 'expenses' && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <div className="card p-5">
                <h3 className="text-sm font-semibold text-navy-900 mb-4">Expenditure Distribution</h3>
                <div className="h-80">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={(exp.category_breakdown || []).slice(0, 8)}
                        dataKey="total_amount"
                        nameKey="category"
                        cx="50%"
                        cy="50%"
                        outerRadius={105}
                        label={({ share_pct }) => `${share_pct}%`}
                      >
                        {(exp.category_breakdown || []).slice(0, 8).map((entry, idx) => (
                          <Cell key={entry.category} fill={CATEGORY_COLORS[idx % CATEGORY_COLORS.length]} />
                        ))}
                      </Pie>
                      <Tooltip formatter={(val) => formatINR(val)} labelFormatter={(l) => formatCategory(l)} />
                      <Legend formatter={(v) => formatCategory(v)} wrapperStyle={{ fontSize: 11 }} />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="card overflow-hidden">
                <div className="px-5 py-3.5 border-b border-slate-200 flex justify-between items-center">
                  <h3 className="text-sm font-semibold text-navy-900">Category-Wise Debits</h3>
                  <span className="text-xs text-slate-500">Total: {formatINR(exp.total_debits)}</span>
                </div>
                <div className="overflow-y-auto max-h-96">
                  <table className="min-w-full text-sm">
                    <thead className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-600 uppercase sticky top-0">
                      <tr>
                        <th className="px-4 py-2.5 text-left">Category</th>
                        <th className="px-4 py-2.5 text-right">Amount</th>
                        <th className="px-4 py-2.5 text-center">Count</th>
                        <th className="px-4 py-2.5 text-right">Share</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {(exp.category_breakdown || []).map((c) => (
                        <tr key={c.category}>
                          <td className="px-4 py-2.5 font-medium">{formatCategory(c.category)}</td>
                          <td className="px-4 py-2.5 text-right font-medium text-red-700">{formatINR(c.total_amount)}</td>
                          <td className="px-4 py-2.5 text-center">{c.count}</td>
                          <td className="px-4 py-2.5 text-right text-slate-600">{c.share_pct}%</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}

          {/* TAB 4: EMI & OBLIGATIONS */}
          {activeTab === 'emi' && (
            <div className="space-y-6">
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div className="card p-4">
                  <div className="text-xs text-slate-500">Confirmed Loan Obligations / mo</div>
                  <div className="text-lg font-bold text-navy-900 mt-1">{formatINR(emi.confirmed_monthly_emi)}</div>
                  <div className="text-xs text-slate-400">{emi.confirmed_count ?? 0} obligation(s)</div>
                </div>
                <div className="card p-4">
                  <div className="text-xs text-slate-500">Potential EMI-like Payments / mo</div>
                  <div className="text-lg font-bold text-amber-700 mt-1">{formatINR(emi.potential_monthly_emi)}</div>
                  <div className="text-xs text-slate-400">{emi.potential_count ?? 0} item(s)</div>
                </div>
                <div className="card p-4">
                  <div className="text-xs text-slate-500">Combined Identified Obligations</div>
                  <div className="text-lg font-bold text-brand-700 mt-1">{formatINR(emi.total_identified_emi)}</div>
                </div>
              </div>

              <div className="card overflow-hidden">
                <div className="px-5 py-3.5 border-b border-slate-200 flex items-center gap-2">
                  <Building2 className="w-4 h-4 text-navy-900" />
                  <h3 className="text-sm font-semibold text-navy-900">Detected EMI & Recurring Loan Payments</h3>
                </div>
                <div className="overflow-x-auto">
                  <table className="min-w-full text-sm">
                    <thead className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-600 uppercase">
                      <tr>
                        <th className="px-4 py-2.5 text-left">Institution / Counterparty</th>
                        <th className="px-4 py-2.5 text-left">Classification</th>
                        <th className="px-4 py-2.5 text-right">Monthly Amt</th>
                        <th className="px-4 py-2.5 text-left">Frequency</th>
                        <th className="px-4 py-2.5 text-center">Payments</th>
                        <th className="px-4 py-2.5 text-left">Last Payment</th>
                        <th className="px-4 py-2.5 text-left">Confidence</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {(emi.obligations || []).length === 0 ? (
                        <tr>
                          <td colSpan={7} className="px-4 py-8 text-center text-slate-500">
                            No recurring EMI or loan obligations detected.
                          </td>
                        </tr>
                      ) : (
                        emi.obligations.map((o, idx) => (
                          <tr key={idx} className="hover:bg-slate-50">
                            <td className="px-4 py-2.5 font-medium text-navy-900">{o.institution}</td>
                            <td className="px-4 py-2.5">
                              <StatusBadge
                                status={o.status === 'CONFIRMED_LOAN_OBLIGATION' ? 'COMPLETED' : 'WARNING'}
                                label={o.status === 'CONFIRMED_LOAN_OBLIGATION' ? 'Confirmed Loan' : 'Potential EMI'}
                              />
                            </td>
                            <td className="px-4 py-2.5 text-right font-semibold text-navy-900">{formatINR(o.monthly_amount)}</td>
                            <td className="px-4 py-2.5">{o.payment_frequency}</td>
                            <td className="px-4 py-2.5 text-center">{o.observed_payments}</td>
                            <td className="px-4 py-2.5 text-xs text-slate-600">{formatDate(o.last_payment_date)}</td>
                            <td className="px-4 py-2.5"><StatusBadge status={o.confidence} /></td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}

          {/* TAB 5: BOUNCES & RETURNS */}
          {activeTab === 'returns' && (
            <div className="space-y-6">
              <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
                <div className="card p-4">
                  <div className="text-xs text-slate-500">Distinct Return Instances</div>
                  <div className={`text-xl font-bold mt-1 ${(ret.distinct_return_instances || 0) > 0 ? 'text-red-700' : 'text-emerald-700'}`}>
                    {ret.distinct_return_instances ?? 0}
                  </div>
                </div>
                <div className="card p-4">
                  <div className="text-xs text-slate-500">Failed Payments</div>
                  <div className="text-xl font-bold text-slate-800 mt-1">{ret.failed_payment_count ?? 0}</div>
                </div>
                <div className="card p-4">
                  <div className="text-xs text-slate-500">Return Charges (Deduped)</div>
                  <div className="text-xl font-bold text-slate-800 mt-1">
                    {ret.return_charge_count ?? 0} ({ret.linked_charges_deduplicated ?? 0} linked)
                  </div>
                </div>
                <div className="card p-4">
                  <div className="text-xs text-slate-500">Total Return Charges</div>
                  <div className="text-xl font-bold text-red-700 mt-1">{formatINR(ret.total_return_charges_amount)}</div>
                </div>
              </div>

              <div className="card overflow-hidden">
                <div className="px-5 py-3.5 border-b border-slate-200">
                  <h3 className="text-sm font-semibold text-navy-900">Cheque Bounces, ECS/NACH Returns & Charges</h3>
                  <p className="text-xs text-slate-500">
                    Associated return charges occurring within 3 days of a failed payment are linked to avoid double-counting return instances.
                  </p>
                </div>
                <div className="overflow-x-auto">
                  <table className="min-w-full text-sm">
                    <thead className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-600 uppercase">
                      <tr>
                        <th className="px-4 py-2.5 text-left">Date</th>
                        <th className="px-4 py-2.5 text-right">Amount</th>
                        <th className="px-4 py-2.5 text-left">Failure Type</th>
                        <th className="px-4 py-2.5 text-left">Role</th>
                        <th className="px-4 py-2.5 text-left">Narration</th>
                        <th className="px-4 py-2.5 text-left">Confidence</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {(ret.events || []).length === 0 ? (
                        <tr>
                          <td colSpan={6} className="px-4 py-8 text-center text-emerald-700">
                            No cheque bounces, ECS/NACH returns, or payment failures detected in this statement.
                          </td>
                        </tr>
                      ) : (
                        ret.events.map((ev, idx) => (
                          <tr key={idx} className="hover:bg-red-50/30">
                            <td className="px-4 py-2.5 whitespace-nowrap">{formatDate(ev.date)}</td>
                            <td className="px-4 py-2.5 text-right font-semibold text-red-700">{formatINR(ev.amount)}</td>
                            <td className="px-4 py-2.5 font-medium">{ev.failure_type}</td>
                            <td className="px-4 py-2.5 text-xs">
                              {ev.is_charge ? 'Return Charge' : 'Failed Payment'}
                            </td>
                            <td className="px-4 py-2.5 text-xs text-slate-700">{ev.narration}</td>
                            <td className="px-4 py-2.5"><StatusBadge status={ev.confidence} /></td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}

          {/* TAB 6: RISK INDICATORS & AI OBSERVATIONS */}
          {activeTab === 'risks' && (
            <div className="space-y-6">
              {/* Local Ollama LLM Panel */}
              <div className="card p-6 space-y-4 border-l-4 border-l-brand-600">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Sparkles className="w-5 h-5 text-brand-600" />
                    <h3 className="text-base font-semibold text-navy-900">
                      Local AI Financial Observations (Ollama)
                    </h3>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={analysisRecord?.llm_status || 'UNAVAILABLE'} />
                    {analysisRecord?.llm_model && (
                      <span className="text-xs text-slate-500">Model: {analysisRecord.llm_model}</span>
                    )}
                  </div>
                </div>
                <p className="text-sm text-slate-700 leading-relaxed">
                  {llm.financial_summary || 'AI narrative not available. Deterministic metrics remain complete.'}
                </p>
                {llm.overall_assessment && (
                  <div className="p-3 rounded-lg bg-navy-50 border border-navy-100 text-xs text-navy-900">
                    <strong>Analyst Conclusion:</strong> {llm.overall_assessment}
                  </div>
                )}
                {(llm.manual_review_required || []).length > 0 && (
                  <div>
                    <div className="text-xs font-semibold text-slate-700 uppercase mb-2">
                      Recommended Manual Verification Items
                    </div>
                    <ul className="list-disc pl-5 text-sm text-slate-700 space-y-1">
                      {llm.manual_review_required.map((item, i) => (
                        <li key={i}>{item}</li>
                      ))}
                    </ul>
                  </div>
                )}
                <p className="text-[11px] text-slate-400">
                  Disclaimer: Observations are for analyst investigation only and never make automatic loan approval or rejection decisions.
                </p>
              </div>

              {/* Rule-based Risk Indicators */}
              <div className="card p-6 space-y-4">
                <div className="flex items-center gap-2">
                  <ShieldAlert className="w-5 h-5 text-amber-600" />
                  <h3 className="text-base font-semibold text-navy-900">
                    Explainable Financial Risk Indicators ({risks.length})
                  </h3>
                </div>
                {risks.length === 0 ? (
                  <p className="text-sm text-emerald-700">No major rule-based risk indicators triggered.</p>
                ) : (
                  <div className="space-y-3">
                    {risks.map((rk, i) => (
                      <div key={i} className="p-4 rounded-lg border border-slate-200 bg-slate-50/70 space-y-1.5">
                        <div className="flex items-center justify-between gap-2">
                          <div className="font-semibold text-navy-900 text-sm">{rk.title}</div>
                          <StatusBadge status={rk.severity} label={`${rk.severity} Severity`} />
                        </div>
                        <p className="text-xs text-slate-700 leading-relaxed">{rk.explanation}</p>
                        {(rk.evidence_refs || []).length > 0 && (
                          <div className="pt-1 text-[11px] text-slate-500">
                            Supporting evidence:{' '}
                            {rk.evidence_refs.map((ev, j) => (
                              <span key={j} className="inline-block mr-2 px-2 py-0.5 bg-white border border-slate-200 rounded">
                                {ev.date}: {ev.narration?.slice(0, 35)} (₹{ev.debit || ev.credit})
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Balance Behaviour Summary */}
              {behaviour.min_balance !== undefined && (
                <div className="card p-6 space-y-3">
                  <h3 className="text-sm font-semibold text-navy-900">Balance & Liquidity Behaviour</h3>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-xs">
                    <div>
                      <div className="text-slate-500">Balance Volatility (CV)</div>
                      <div className="font-semibold text-navy-900 mt-0.5">{behaviour.balance_volatility_cv ?? 'N/A'}</div>
                    </div>
                    <div>
                      <div className="text-slate-500">Low Balance Events (&lt; ₹5k)</div>
                      <div className="font-semibold text-navy-900 mt-0.5">{behaviour.low_balance_count ?? 0}</div>
                    </div>
                    <div>
                      <div className="text-slate-500">Below Largest EMI</div>
                      <div className="font-semibold text-navy-900 mt-0.5">{behaviour.insufficient_for_emi_count ?? 0}</div>
                    </div>
                    <div>
                      <div className="text-slate-500">Large Credits Flagged</div>
                      <div className="font-semibold text-navy-900 mt-0.5">{(behaviour.unusually_large_credits || []).length}</div>
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* TAB 7: EDITABLE TRANSACTIONS */}
          {activeTab === 'transactions' && (
            <TransactionTable
              statementId={id}
              onDataChanged={(msg) => setToast(msg)}
            />
          )}

          {/* TAB 8: VALIDATION SUMMARY */}
          {activeTab === 'validation' && (
            <div className="space-y-6">
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
                <div className="card p-4">
                  <div className="text-xs text-slate-500">Total Extracted</div>
                  <div className="text-xl font-bold text-navy-900 mt-1">{val.total_transactions ?? 0}</div>
                </div>
                <div className="card p-4">
                  <div className="text-xs text-slate-500">Valid Transactions</div>
                  <div className="text-xl font-bold text-emerald-700 mt-1">{val.valid_transactions ?? 0}</div>
                </div>
                <div className="card p-4">
                  <div className="text-xs text-slate-500">Requiring Review</div>
                  <div className="text-xl font-bold text-amber-700 mt-1">{val.transactions_requiring_review ?? 0}</div>
                </div>
                <div className="card p-4">
                  <div className="text-xs text-slate-500">Reconciliation Status</div>
                  <div className="mt-1.5">
                    <StatusBadge status={val.reconciliation_status || 'INSUFFICIENT_BALANCE_DATA'} />
                  </div>
                  {val.reconciliation_rate_pct !== null && val.reconciliation_rate_pct !== undefined && (
                    <div className="text-xs text-slate-500 mt-1">
                      {val.reconciled_pairs}/{val.checked_pairs} pairs ({val.reconciliation_rate_pct}%)
                    </div>
                  )}
                </div>
              </div>

              {(val.warnings || []).length > 0 && (
                <div className="card p-5 space-y-2">
                  <h3 className="text-sm font-semibold text-navy-900">Extraction & Validation Warnings</h3>
                  <ul className="list-disc pl-5 text-xs text-amber-800 space-y-1">
                    {val.warnings.map((w, i) => (
                      <li key={i}>{w}</li>
                    ))}
                  </ul>
                </div>
              )}

              {(val.discrepancies || []).length > 0 && (
                <div className="card overflow-hidden">
                  <div className="px-5 py-3.5 border-b border-slate-200">
                    <h3 className="text-sm font-semibold text-navy-900">Running Balance Reconciliation Discrepancies</h3>
                  </div>
                  <div className="overflow-x-auto">
                    <table className="min-w-full text-xs">
                      <thead className="bg-slate-50 border-b border-slate-200 font-semibold text-slate-600 uppercase">
                        <tr>
                          <th className="px-4 py-2 text-left">Date</th>
                          <th className="px-4 py-2 text-left">Narration</th>
                          <th className="px-4 py-2 text-right">Prev Bal</th>
                          <th className="px-4 py-2 text-right">Expected Bal</th>
                          <th className="px-4 py-2 text-right">Actual Bal</th>
                          <th className="px-4 py-2 text-right">Diff</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {val.discrepancies.map((d, i) => (
                          <tr key={i}>
                            <td className="px-4 py-2">{formatDate(d.transaction_date)}</td>
                            <td className="px-4 py-2">{d.narration}</td>
                            <td className="px-4 py-2 text-right">{formatINR(d.previous_balance)}</td>
                            <td className="px-4 py-2 text-right">{formatINR(d.expected_balance)}</td>
                            <td className="px-4 py-2 text-right">{formatINR(d.actual_balance)}</td>
                            <td className="px-4 py-2 text-right font-semibold text-red-700">{formatINR(d.difference)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}
