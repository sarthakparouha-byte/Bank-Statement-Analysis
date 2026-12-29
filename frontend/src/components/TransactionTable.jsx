import React, { useCallback, useEffect, useState } from 'react';
import {
  Search,
  Edit3,
  Flag,
  ChevronLeft,
  ChevronRight,
  RefreshCw,
  X,
  Check,
  ArrowUpDown,
} from 'lucide-react';
import { transactionsAPI } from '../services/api';
import { formatCategory, formatDate, formatINR } from '../utils/formatters';
import StatusBadge from './StatusBadge';

export default function TransactionTable({ statementId, onDataChanged }) {
  const [items, setItems] = useState([]);
  const [categories, setCategories] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pages, setPages] = useState(1);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  // Filters & sorting
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('ALL');
  const [txType, setTxType] = useState('ALL');
  const [valStatus, setValStatus] = useState('ALL');
  const [sortBy, setSortBy] = useState('transaction_date');
  const [sortDir, setSortDir] = useState('asc');

  // Edit modal
  const [editing, setEditing] = useState(null);
  const [editForm, setEditForm] = useState({});
  const [saving, setSaving] = useState(false);
  const [saveMsg, setSaveMsg] = useState('');

  useEffect(() => {
    transactionsAPI.categories().then((res) => setCategories(res.data.categories || [])).catch(() => {});
  }, []);

  const loadTransactions = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const res = await transactionsAPI.list(statementId, {
        search: search || undefined,
        category: category !== 'ALL' ? category : undefined,
        type: txType !== 'ALL' ? txType : undefined,
        validation_status: valStatus !== 'ALL' ? valStatus : undefined,
        sort_by: sortBy,
        sort_dir: sortDir,
        page,
        per_page: 25,
      });
      setItems(res.data.items || []);
      setTotal(res.data.total || 0);
      setPages(res.data.pages || 1);
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to load transactions.');
    } finally {
      setLoading(false);
    }
  }, [statementId, search, category, txType, valStatus, sortBy, sortDir, page]);

  useEffect(() => {
    loadTransactions();
  }, [loadTransactions]);

  const toggleSort = (col) => {
    if (sortBy === col) {
      setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortBy(col);
      setSortDir('asc');
    }
    setPage(1);
  };

  const openEdit = (tx) => {
    setEditing(tx);
    setEditForm({
      transaction_date: tx.transaction_date || '',
      narration: tx.narration || '',
      reference_number: tx.reference_number || '',
      debit: tx.debit ?? 0,
      credit: tx.credit ?? 0,
      balance: tx.balance ?? '',
      category: tx.category || 'UNCLASSIFIED',
      is_flagged: !!tx.is_flagged,
      validation_status: tx.validation_status || 'VALID',
      edit_notes: tx.edit_notes || '',
    });
    setSaveMsg('');
  };

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    setSaveMsg('');
    try {
      await transactionsAPI.update(editing.id, {
        transaction_date: editForm.transaction_date || undefined,
        narration: editForm.narration,
        reference_number: editForm.reference_number,
        debit: Number(editForm.debit) || 0,
        credit: Number(editForm.credit) || 0,
        balance: editForm.balance === '' ? null : Number(editForm.balance),
        category: editForm.category,
        is_flagged: editForm.is_flagged,
        validation_status: editForm.validation_status,
        edit_notes: editForm.edit_notes,
      });
      setEditing(null);
      await loadTransactions();
      if (onDataChanged) onDataChanged('Transaction updated. Re-run analysis to refresh metrics.');
    } catch (err) {
      setSaveMsg(err.response?.data?.error || 'Could not save correction.');
    } finally {
      setSaving(false);
    }
  };

  const toggleFlag = async (tx) => {
    try {
      await transactionsAPI.update(tx.id, {
        is_flagged: !tx.is_flagged,
        validation_status: !tx.is_flagged ? 'FLAGGED' : 'VALID',
      });
      await loadTransactions();
      if (onDataChanged) onDataChanged('Transaction flag updated.');
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to update flag.');
    }
  };

  return (
    <div className="space-y-4">
      {/* Filter Toolbar */}
      <div className="flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            className="input-field pl-9"
            placeholder="Search narration, reference or counterparty..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
          />
        </div>
        <select
          className="input-field w-auto min-w-[160px]"
          value={category}
          onChange={(e) => {
            setCategory(e.target.value);
            setPage(1);
          }}
        >
          <option value="ALL">All Categories</option>
          {categories.map((c) => (
            <option key={c} value={c}>
              {formatCategory(c)}
            </option>
          ))}
        </select>
        <select
          className="input-field w-auto min-w-[120px]"
          value={txType}
          onChange={(e) => {
            setTxType(e.target.value);
            setPage(1);
          }}
        >
          <option value="ALL">All Types</option>
          <option value="CREDIT">Credits</option>
          <option value="DEBIT">Debits</option>
        </select>
        <select
          className="input-field w-auto min-w-[150px]"
          value={valStatus}
          onChange={(e) => {
            setValStatus(e.target.value);
            setPage(1);
          }}
        >
          <option value="ALL">All Statuses</option>
          <option value="VALID">Valid</option>
          <option value="WARNING">Warning</option>
          <option value="NEEDS_REVIEW">Needs Review</option>
          <option value="FLAGGED">Flagged</option>
          <option value="INVALID">Invalid</option>
        </select>
        <button className="btn-secondary" onClick={loadTransactions} title="Refresh">
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
        </button>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-sm">
          {error}
        </div>
      )}

      {/* Table */}
      <div className="card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="min-w-full text-sm">
            <thead className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-600 uppercase tracking-wider">
              <tr>
                <th className="px-4 py-3 text-left">
                  <button className="inline-flex items-center gap-1 hover:text-navy-900" onClick={() => toggleSort('transaction_date')}>
                    Date <ArrowUpDown className="w-3 h-3" />
                  </button>
                </th>
                <th className="px-4 py-3 text-left min-w-[260px]">Narration</th>
                <th className="px-4 py-3 text-right">
                  <button className="inline-flex items-center gap-1 hover:text-navy-900" onClick={() => toggleSort('debit')}>
                    Debit <ArrowUpDown className="w-3 h-3" />
                  </button>
                </th>
                <th className="px-4 py-3 text-right">
                  <button className="inline-flex items-center gap-1 hover:text-navy-900" onClick={() => toggleSort('credit')}>
                    Credit <ArrowUpDown className="w-3 h-3" />
                  </button>
                </th>
                <th className="px-4 py-3 text-right">Balance</th>
                <th className="px-4 py-3 text-left">
                  <button className="inline-flex items-center gap-1 hover:text-navy-900" onClick={() => toggleSort('category')}>
                    Category <ArrowUpDown className="w-3 h-3" />
                  </button>
                </th>
                <th className="px-4 py-3 text-center">Conf.</th>
                <th className="px-4 py-3 text-left">Status</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {items.length === 0 ? (
                <tr>
                  <td colSpan={9} className="px-4 py-10 text-center text-slate-500">
                    {loading ? 'Loading transactions...' : 'No transactions match your filters.'}
                  </td>
                </tr>
              ) : (
                items.map((tx) => (
                  <tr
                    key={tx.id}
                    className={`hover:bg-slate-50/80 transition-colors ${
                      tx.is_flagged ? 'bg-orange-50/40' : tx.validation_status === 'NEEDS_REVIEW' ? 'bg-amber-50/30' : ''
                    }`}
                  >
                    <td className="px-4 py-2.5 whitespace-nowrap text-slate-700">
                      {formatDate(tx.transaction_date)}
                    </td>
                    <td className="px-4 py-2.5">
                      <div className="text-slate-800 font-medium line-clamp-2" title={tx.narration}>
                        {tx.narration}
                      </div>
                      <div className="text-xs text-slate-400 flex flex-wrap gap-2 mt-0.5">
                        {tx.reference_number && <span>Ref: {tx.reference_number}</span>}
                        {tx.is_edited && <span className="text-brand-600 font-medium">Edited</span>}
                        {tx.is_duplicate && <span className="text-amber-600 font-medium">Duplicate?</span>}
                        {tx.validation_notes && (
                          <span className="text-amber-700">{tx.validation_notes}</span>
                        )}
                      </div>
                    </td>
                    <td className="px-4 py-2.5 text-right whitespace-nowrap font-medium text-red-700">
                      {tx.debit > 0 ? formatINR(tx.debit) : '—'}
                    </td>
                    <td className="px-4 py-2.5 text-right whitespace-nowrap font-medium text-emerald-700">
                      {tx.credit > 0 ? formatINR(tx.credit) : '—'}
                    </td>
                    <td className="px-4 py-2.5 text-right whitespace-nowrap text-slate-700">
                      {tx.balance !== null ? formatINR(tx.balance) : '—'}
                    </td>
                    <td className="px-4 py-2.5 whitespace-nowrap">
                      <span className="inline-flex px-2 py-0.5 rounded bg-slate-100 text-slate-700 text-xs font-medium">
                        {formatCategory(tx.category)}
                      </span>
                    </td>
                    <td className="px-4 py-2.5 text-center whitespace-nowrap text-xs text-slate-600">
                      {Math.round((tx.confidence || 0) * 100)}%
                    </td>
                    <td className="px-4 py-2.5 whitespace-nowrap">
                      <StatusBadge status={tx.validation_status} />
                    </td>
                    <td className="px-4 py-2.5 text-right whitespace-nowrap">
                      <div className="inline-flex items-center gap-1">
                        <button
                          onClick={() => openEdit(tx)}
                          className="p-1.5 rounded-lg text-slate-500 hover:text-brand-600 hover:bg-brand-50"
                          title="Edit transaction"
                        >
                          <Edit3 className="w-4 h-4" />
                        </button>
                        <button
                          onClick={() => toggleFlag(tx)}
                          className={`p-1.5 rounded-lg ${
                            tx.is_flagged
                              ? 'text-orange-600 bg-orange-100'
                              : 'text-slate-400 hover:text-orange-600 hover:bg-orange-50'
                          }`}
                          title={tx.is_flagged ? 'Unflag extraction' : 'Flag incorrect extraction'}
                        >
                          <Flag className="w-4 h-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        <div className="px-4 py-3 border-t border-slate-200 flex items-center justify-between text-xs text-slate-600 bg-slate-50">
          <span>
            Showing {items.length} of {total} transaction(s) • Page {page} of {pages}
          </span>
          <div className="flex items-center gap-2">
            <button
              className="btn-secondary px-2.5 py-1.5 text-xs"
              disabled={page <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
            >
              <ChevronLeft className="w-4 h-4" /> Prev
            </button>
            <button
              className="btn-secondary px-2.5 py-1.5 text-xs"
              disabled={page >= pages}
              onClick={() => setPage((p) => Math.min(pages, p + 1))}
            >
              Next <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>

      {/* Edit Modal */}
      {editing && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="bg-white rounded-xl shadow-xl w-full max-w-xl border border-slate-200 overflow-hidden">
            <div className="px-5 py-4 bg-navy-900 text-white flex items-center justify-between">
              <h3 className="font-semibold text-sm">Edit Transaction #{editing.id}</h3>
              <button onClick={() => setEditing(null)} className="text-slate-300 hover:text-white">
                <X className="w-5 h-5" />
              </button>
            </div>
            <form onSubmit={handleSave} className="p-5 space-y-4">
              {editing.original_values && (
                <div className="text-xs bg-slate-50 border border-slate-200 rounded-lg p-3 text-slate-600">
                  <span className="font-semibold text-slate-700">Original Extracted: </span>
                  {editing.original_values.transaction_date} | Dr ₹{editing.original_values.debit} | Cr ₹{editing.original_values.credit} |{' '}
                  {formatCategory(editing.original_values.category)}
                </div>
              )}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">Date</label>
                  <input
                    type="date"
                    className="input-field"
                    value={editForm.transaction_date}
                    onChange={(e) => setEditForm({ ...editForm, transaction_date: e.target.value })}
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">Category</label>
                  <select
                    className="input-field"
                    value={editForm.category}
                    onChange={(e) => setEditForm({ ...editForm, category: e.target.value })}
                  >
                    {categories.map((c) => (
                      <option key={c} value={c}>
                        {formatCategory(c)}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Narration</label>
                <textarea
                  rows={2}
                  className="input-field"
                  value={editForm.narration}
                  onChange={(e) => setEditForm({ ...editForm, narration: e.target.value })}
                />
              </div>
              <div className="grid grid-cols-3 gap-3">
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">Debit (₹)</label>
                  <input
                    type="number"
                    step="0.01"
                    min="0"
                    className="input-field"
                    value={editForm.debit}
                    onChange={(e) => setEditForm({ ...editForm, debit: e.target.value })}
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">Credit (₹)</label>
                  <input
                    type="number"
                    step="0.01"
                    min="0"
                    className="input-field"
                    value={editForm.credit}
                    onChange={(e) => setEditForm({ ...editForm, credit: e.target.value })}
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">Balance (₹)</label>
                  <input
                    type="number"
                    step="0.01"
                    className="input-field"
                    value={editForm.balance}
                    onChange={(e) => setEditForm({ ...editForm, balance: e.target.value })}
                  />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">Validation Status</label>
                  <select
                    className="input-field"
                    value={editForm.validation_status}
                    onChange={(e) => setEditForm({ ...editForm, validation_status: e.target.value })}
                  >
                    <option value="VALID">Valid</option>
                    <option value="WARNING">Warning</option>
                    <option value="NEEDS_REVIEW">Needs Review</option>
                    <option value="FLAGGED">Flagged</option>
                    <option value="INVALID">Invalid</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">Correction Note</label>
                  <input
                    type="text"
                    className="input-field"
                    placeholder="Reason for correction"
                    value={editForm.edit_notes}
                    onChange={(e) => setEditForm({ ...editForm, edit_notes: e.target.value })}
                  />
                </div>
              </div>
              <label className="inline-flex items-center gap-2 text-xs text-slate-700 cursor-pointer">
                <input
                  type="checkbox"
                  checked={editForm.is_flagged}
                  onChange={(e) => setEditForm({ ...editForm, is_flagged: e.target.checked })}
                />
                Flag as incorrect extraction for supervisor review
              </label>

              {saveMsg && <div className="text-xs text-red-600">{saveMsg}</div>}

              <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
                <button type="button" className="btn-secondary" onClick={() => setEditing(null)}>
                  Cancel
                </button>
                <button type="submit" className="btn-primary" disabled={saving}>
                  <Check className="w-4 h-4" />
                  {saving ? 'Saving...' : 'Save Correction'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
