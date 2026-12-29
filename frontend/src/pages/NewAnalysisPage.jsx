import React, { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  UploadCloud,
  FileText,
  X,
  CheckCircle2,
  Loader2,
  AlertCircle,
  Play,
} from 'lucide-react';
import { statementsAPI } from '../services/api';
import { formatFileSize } from '../utils/formatters';

const ALLOWED_EXTS = ['pdf', 'csv', 'xlsx', 'xls'];
const MAX_MB = 25;

const PIPELINE_STAGES = [
  { key: 'UPLOADED', label: '1. Uploading document', minProgress: 10 },
  { key: 'EXTRACTING', label: '2. Extracting text', minProgress: 20 },
  { key: 'PARSING', label: '3. Reading transactions', minProgress: 38 },
  { key: 'VALIDATING', label: '4. Validating transactions', minProgress: 55 },
  { key: 'CATEGORISING', label: '5. Categorising transactions', minProgress: 68 },
  { key: 'ANALYSING', label: '6. Calculating financial indicators', minProgress: 80 },
  { key: 'AI_INTERPRETING', label: '7. Generating AI observations', minProgress: 92 },
  { key: 'COMPLETED', label: '8. Analysis completed', minProgress: 100 },
];

export default function NewAnalysisPage() {
  const navigate = useNavigate();
  const fileInputRef = useRef(null);
  const pollRef = useRef(null);

  const [form, setForm] = useState({
    customer_reference: '',
    customer_name: '',
    application_reference: '',
    bank_name: '',
    account_type: 'SAVINGS',
    statement_period: '',
  });
  const [file, setFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState(null);
  const [dragOver, setDragOver] = useState(false);
  const [error, setError] = useState('');

  const [uploading, setUploading] = useState(false);
  const [uploadPct, setUploadPct] = useState(0);
  const [processingState, setProcessingState] = useState(null);

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, [previewUrl]);

  const selectFile = (candidate) => {
    setError('');
    if (!candidate) return;
    const ext = candidate.name.split('.').pop()?.toLowerCase();
    if (!ALLOWED_EXTS.includes(ext)) {
      setError(`Unsupported file format (.${ext}). Please upload PDF, CSV, or XLSX.`);
      return;
    }
    if (candidate.size > MAX_MB * 1024 * 1024) {
      setError(`File exceeds ${MAX_MB} MB limit.`);
      return;
    }
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setFile(candidate);
    if (ext === 'pdf') {
      setPreviewUrl(URL.createObjectURL(candidate));
    } else {
      setPreviewUrl(null);
    }
  };

  const removeFile = () => {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setFile(null);
    setPreviewUrl(null);
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    if (!form.customer_reference.trim()) {
      setError('Customer name or internal customer reference is required.');
      return;
    }
    if (!file) {
      setError('Please select a bank statement file to upload.');
      return;
    }

    const fd = new FormData();
    Object.entries(form).forEach(([k, v]) => fd.append(k, v));
    fd.append('file', file);
    fd.append('auto_process', 'false');

    setUploading(true);
    setUploadPct(0);
    try {
      const upRes = await statementsAPI.upload(fd, (evt) => {
        if (evt.total) setUploadPct(Math.round((evt.loaded / evt.total) * 100));
      });
      const stmt = upRes.data.statement;
      setUploading(false);
      setProcessingState({
        id: stmt.id,
        processing_status: 'UPLOADED',
        processing_stage: 'Starting extraction pipeline...',
        processing_progress: 12,
      });

      await statementsAPI.process(stmt.id, { sync: false, run_llm: true });

      pollRef.current = setInterval(async () => {
        try {
          const stRes = await statementsAPI.status(stmt.id);
          const s = stRes.data;
          setProcessingState(s);
          if (['COMPLETED', 'NEEDS_REVIEW', 'FAILED'].includes(s.processing_status)) {
            clearInterval(pollRef.current);
            pollRef.current = null;
          }
        } catch {
          // keep polling briefly
        }
      }, 900);
    } catch (err) {
      setUploading(false);
      setError(err.response?.data?.error || 'Upload or processing failed. Please try again.');
    }
  };

  const isDone = processingState && ['COMPLETED', 'NEEDS_REVIEW'].includes(processingState.processing_status);
  const isFailed = processingState?.processing_status === 'FAILED';

  return (
    <div className="space-y-6 max-w-5xl">
      <div>
        <h1 className="text-2xl font-bold text-navy-900">New Bank Statement Analysis</h1>
        <p className="text-sm text-slate-500 mt-0.5">
          Upload a customer bank statement in PDF, scanned PDF, CSV, or XLSX format. Multiple statements can be uploaded under the same Customer Reference.
        </p>
      </div>

      {error && (
        <div className="flex items-start gap-2 p-3.5 rounded-lg bg-red-50 border border-red-200 text-red-700 text-sm">
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {!processingState ? (
        <form onSubmit={handleSubmit} className="grid grid-cols-1 lg:grid-cols-5 gap-6">
          {/* Form Fields */}
          <div className="lg:col-span-3 card p-6 space-y-4">
            <h2 className="text-base font-semibold text-navy-900 border-b border-slate-100 pb-3">
              Customer & Statement Metadata
            </h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">
                  Customer Reference *
                </label>
                <input
                  type="text"
                  required
                  className="input-field"
                  placeholder="e.g., CUST-AAVAS-1042"
                  value={form.customer_reference}
                  onChange={(e) => setForm({ ...form, customer_reference: e.target.value })}
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">
                  Customer Name
                </label>
                <input
                  type="text"
                  className="input-field"
                  placeholder="e.g., Rajesh Sharma"
                  value={form.customer_name}
                  onChange={(e) => setForm({ ...form, customer_name: e.target.value })}
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">
                  Application / Loan Reference
                </label>
                <input
                  type="text"
                  className="input-field"
                  placeholder="e.g., APP-HL-2026-0891"
                  value={form.application_reference}
                  onChange={(e) => setForm({ ...form, application_reference: e.target.value })}
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">
                  Bank Name
                </label>
                <input
                  type="text"
                  className="input-field"
                  placeholder="Auto-detected if blank (e.g., HDFC Bank)"
                  value={form.bank_name}
                  onChange={(e) => setForm({ ...form, bank_name: e.target.value })}
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">
                  Account Type
                </label>
                <select
                  className="input-field"
                  value={form.account_type}
                  onChange={(e) => setForm({ ...form, account_type: e.target.value })}
                >
                  <option value="SAVINGS">Savings</option>
                  <option value="CURRENT">Current</option>
                  <option value="OD">Overdraft (OD)</option>
                  <option value="CC">Cash Credit (CC)</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">
                  Statement Period
                </label>
                <input
                  type="text"
                  className="input-field"
                  placeholder="e.g., Jan 2026 – Jun 2026"
                  value={form.statement_period}
                  onChange={(e) => setForm({ ...form, statement_period: e.target.value })}
                />
              </div>
            </div>

            {/* Drag and Drop Upload */}
            <div className="pt-2">
              <label className="block text-xs font-medium text-slate-700 mb-1.5">
                Upload Bank Statement *
              </label>
              <div
                onDragOver={(e) => {
                  e.preventDefault();
                  setDragOver(true);
                }}
                onDragLeave={() => setDragOver(false)}
                onDrop={(e) => {
                  e.preventDefault();
                  setDragOver(false);
                  selectFile(e.dataTransfer.files?.[0]);
                }}
                onClick={() => fileInputRef.current?.click()}
                className={`border-2 border-dashed rounded-xl p-6 text-center cursor-pointer transition-colors ${
                  dragOver
                    ? 'border-brand-600 bg-brand-50'
                    : 'border-slate-300 hover:border-brand-500 hover:bg-slate-50'
                }`}
              >
                <UploadCloud className="w-8 h-8 text-brand-600 mx-auto mb-2" />
                <p className="text-sm font-medium text-slate-800">
                  Drag & drop your bank statement here, or{' '}
                  <span className="text-brand-600 underline">browse files</span>
                </p>
                <p className="text-xs text-slate-500 mt-1">
                  Supported: PDF, Scanned PDF (OCR), CSV, XLSX • Max {MAX_MB} MB
                </p>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".pdf,.csv,.xlsx,.xls"
                  className="hidden"
                  onChange={(e) => selectFile(e.target.files?.[0])}
                />
              </div>

              {file && (
                <div className="mt-3 p-3 rounded-lg bg-slate-50 border border-slate-200 flex items-center justify-between">
                  <div className="flex items-center gap-3 min-w-0">
                    <FileText className="w-5 h-5 text-brand-600 shrink-0" />
                    <div className="min-w-0">
                      <div className="text-sm font-medium text-slate-800 truncate">{file.name}</div>
                      <div className="text-xs text-slate-500">{formatFileSize(file.size)}</div>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={removeFile}
                    className="p-1.5 rounded-lg text-slate-400 hover:text-red-600 hover:bg-red-50"
                    title="Remove file"
                  >
                    <X className="w-4 h-4" />
                  </button>
                </div>
              )}
            </div>

            {uploading && (
              <div className="space-y-1">
                <div className="flex justify-between text-xs text-slate-600">
                  <span>Uploading document...</span>
                  <span>{uploadPct}%</span>
                </div>
                <div className="w-full h-2 bg-slate-200 rounded-full overflow-hidden">
                  <div
                    className="h-full bg-brand-600 transition-all"
                    style={{ width: `${uploadPct}%` }}
                  />
                </div>
              </div>
            )}

            <div className="pt-2 flex justify-end">
              <button type="submit" disabled={uploading || !file} className="btn-primary px-6 py-2.5">
                <Play className="w-4 h-4" />
                {uploading ? 'Uploading...' : 'Start Analysis'}
              </button>
            </div>
          </div>

          {/* Preview Panel */}
          <div className="lg:col-span-2 card p-6 flex flex-col">
            <h2 className="text-base font-semibold text-navy-900 border-b border-slate-100 pb-3 mb-4">
              Document Preview
            </h2>
            {previewUrl ? (
              <iframe
                src={previewUrl}
                title="PDF Preview"
                className="w-full h-96 rounded-lg border border-slate-200 bg-slate-50"
              />
            ) : file ? (
              <div className="flex-1 flex flex-col items-center justify-center text-center p-6 bg-slate-50 rounded-lg border border-slate-200">
                <FileText className="w-12 h-12 text-slate-400 mb-3" />
                <div className="text-sm font-medium text-slate-700">{file.name}</div>
                <p className="text-xs text-slate-500 mt-1">
                  Spreadsheet/CSV selected ({formatFileSize(file.size)}). Ready for structured table extraction.
                </p>
              </div>
            ) : (
              <div className="flex-1 flex flex-col items-center justify-center text-center p-6 bg-slate-50 rounded-lg border border-dashed border-slate-200 text-slate-400">
                <FileText className="w-10 h-10 mb-2" />
                <p className="text-xs">Select a PDF to preview it here before starting analysis.</p>
              </div>
            )}
          </div>
        </form>
      ) : (
        /* 8-Stage Processing Pipeline Card */
        <div className="card p-6 space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h2 className="text-lg font-semibold text-navy-900">
                {isDone
                  ? 'Analysis Pipeline Completed'
                  : isFailed
                  ? 'Processing Failed'
                  : 'Processing Bank Statement...'}
              </h2>
              <p className="text-sm text-slate-500 mt-0.5">{processingState.processing_stage}</p>
            </div>
            <div className="text-right">
              <div className="text-2xl font-bold text-brand-600">
                {processingState.processing_progress || 0}%
              </div>
              {processingState.is_ocr_used && (
                <span className="text-xs font-medium text-amber-700">OCR Fallback Active</span>
              )}
            </div>
          </div>

          <div className="w-full h-2.5 bg-slate-200 rounded-full overflow-hidden">
            <div
              className={`h-full transition-all duration-300 ${
                isFailed ? 'bg-red-600' : isDone ? 'bg-emerald-600' : 'bg-brand-600'
              }`}
              style={{ width: `${processingState.processing_progress || 0}%` }}
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {PIPELINE_STAGES.map((stage) => {
              const prog = processingState.processing_progress || 0;
              const completed = prog >= stage.minProgress && (isDone || prog > stage.minProgress);
              const active = !isDone && !isFailed && prog >= stage.minProgress - 15 && prog < stage.minProgress + 1;
              return (
                <div
                  key={stage.key}
                  className={`flex items-center gap-3 p-3 rounded-lg border text-sm ${
                    completed
                      ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
                      : active
                      ? 'bg-brand-50 border-brand-200 text-brand-800'
                      : 'bg-slate-50 border-slate-200 text-slate-500'
                  }`}
                >
                  {completed ? (
                    <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                  ) : active ? (
                    <Loader2 className="w-4 h-4 text-brand-600 animate-spin shrink-0" />
                  ) : (
                    <div className="w-4 h-4 rounded-full border-2 border-slate-300 shrink-0" />
                  )}
                  <span className="font-medium">{stage.label}</span>
                </div>
              );
            })}
          </div>

          {processingState.error_message && (
            <div className="p-3.5 rounded-lg bg-amber-50 border border-amber-200 text-amber-800 text-sm">
              {processingState.error_message}
            </div>
          )}

          <div className="flex flex-wrap justify-end gap-3 pt-2 border-t border-slate-100">
            <button
              className="btn-secondary"
              onClick={() => {
                setProcessingState(null);
                removeFile();
              }}
            >
              Upload Another Statement
            </button>
            {(isDone || isFailed) && (
              <button
                className="btn-primary"
                onClick={() => navigate(`/analysis/${processingState.id}`)}
              >
                View Analysis Dashboard
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
