import React, { useEffect, useState } from 'react';
import { Server, Cpu, HardDrive, Shield, RefreshCw } from 'lucide-react';
import { settingsAPI } from '../services/api';
import { useAuth } from '../context/AuthContext';
import StatusBadge from '../components/StatusBadge';

export default function SettingsPage() {
  const { user } = useAuth();
  const [status, setStatus] = useState(null);
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    try {
      const res = await settingsAPI.status();
      setStatus(res.data);
      if (user?.role === 'admin') {
        const logRes = await settingsAPI.auditLogs(30);
        setLogs(logRes.data.items || []);
      }
    } catch {
      // handled silently
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  return (
    <div className="space-y-6 max-w-5xl">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">System Settings & Status</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Local AI (Ollama) connectivity, OCR availability, storage policy, and security audit trail.
          </p>
        </div>
        <button onClick={load} className="btn-secondary">
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          Check Status
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        {/* Ollama Card */}
        <div className="card p-5 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 font-semibold text-navy-900 text-sm">
              <Cpu className="w-4 h-4 text-brand-600" /> Local LLM (Ollama)
            </div>
            <StatusBadge
              status={status?.ollama?.reachable && status?.ollama?.model_available ? 'AVAILABLE' : 'UNAVAILABLE'}
              label={status?.ollama?.reachable ? (status?.ollama?.model_available ? 'Connected' : 'Model Missing') : 'Offline'}
            />
          </div>
          <div className="text-xs text-slate-600 space-y-1">
            <div><strong>Endpoint:</strong> {status?.ollama_base_url || '—'}</div>
            <div><strong>Configured Model:</strong> {status?.ollama_model || '—'}</div>
            <div>
              <strong>Installed Models:</strong>{' '}
              {(status?.ollama?.installed_models || []).length > 0
                ? status.ollama.installed_models.join(', ')
                : 'None detected'}
            </div>
          </div>
          {!status?.ollama?.reachable && (
            <p className="text-[11px] text-amber-700 bg-amber-50 p-2 rounded border border-amber-200">
              Ollama is offline. Deterministic financial calculations remain 100% operational. Start Ollama locally to enable AI narratives.
            </p>
          )}
        </div>

        {/* OCR Card */}
        <div className="card p-5 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 font-semibold text-navy-900 text-sm">
              <Server className="w-4 h-4 text-brand-600" /> OCR Engine (Tesseract)
            </div>
            <StatusBadge
              status={status?.ocr?.tesseract_available ? 'AVAILABLE' : 'UNAVAILABLE'}
              label={status?.ocr?.tesseract_available ? 'Ready' : 'Not Found'}
            />
          </div>
          <div className="text-xs text-slate-600 space-y-1">
            <div><strong>Scan DPI:</strong> {status?.ocr?.dpi ?? '—'}</div>
            <div><strong>Preprocessing:</strong> OpenCV Grayscale + Denoise + Adaptive Threshold</div>
          </div>
        </div>

        {/* Storage Card */}
        <div className="card p-5 space-y-3">
          <div className="flex items-center gap-2 font-semibold text-navy-900 text-sm">
            <HardDrive className="w-4 h-4 text-brand-600" /> Database & Retention
          </div>
          <div className="text-xs text-slate-600 space-y-1">
            <div><strong>DB Engine:</strong> {(status?.storage?.database_engine || 'sqlite').toUpperCase()}</div>
            <div><strong>Max Upload Size:</strong> {status?.storage?.max_upload_mb ?? 25} MB</div>
            <div><strong>Retention Policy:</strong> {status?.storage?.retention_days ?? 90} days</div>
          </div>
        </div>
      </div>

      {/* Audit Logs (Admin Only) */}
      {user?.role === 'admin' && (
        <div className="card overflow-hidden">
          <div className="px-5 py-3.5 border-b border-slate-200 flex items-center gap-2">
            <Shield className="w-4 h-4 text-navy-900" />
            <h2 className="text-sm font-semibold text-navy-900">Recent Audit Logs (Admin Only)</h2>
          </div>
          <div className="overflow-x-auto max-h-96">
            <table className="min-w-full text-xs">
              <thead className="bg-slate-50 border-b border-slate-200 font-semibold text-slate-600 uppercase">
                <tr>
                  <th className="px-4 py-2 text-left">Timestamp</th>
                  <th className="px-4 py-2 text-left">User</th>
                  <th className="px-4 py-2 text-left">Action</th>
                  <th className="px-4 py-2 text-left">Resource</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {logs.map((l) => (
                  <tr key={l.id}>
                    <td className="px-4 py-2 whitespace-nowrap text-slate-500">
                      {new Date(l.timestamp).toLocaleString('en-IN')}
                    </td>
                    <td className="px-4 py-2 font-medium text-navy-900">{l.username}</td>
                    <td className="px-4 py-2">{l.action}</td>
                    <td className="px-4 py-2 text-slate-600">
                      {l.resource_type} {l.resource_id ? `#${l.resource_id}` : ''}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
