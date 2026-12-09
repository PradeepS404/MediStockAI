import React, { useEffect, useState } from 'react';
import { RotateCcw, Save } from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { useToast } from '../hooks/useToast';
import { facilitiesApi, getFriendlyErrorMessage, settingsApi } from '../services/api';
import { ConfirmDialog, EmptyState, ErrorBanner, LoadingState } from '../components/common/UI';

export default function SettingsPage() {
  const { user, setSelectedFacility } = useAuth();
  const { showToast } = useToast();
  const [settings, setSettings] = useState(null);
  const [facilities, setFacilities] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [resetOpen, setResetOpen] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');

  const isAdmin = user?.role === 'ADMIN';

  const loadSettings = () => {
    setLoading(true);
    setError('');
    Promise.all([settingsApi.get(), facilitiesApi.list()])
      .then(([s, f]) => {
        setSettings(s.settings);
        setFacilities(f.facilities || []);
      })
      .catch((err) => {
        const msg = getFriendlyErrorMessage(err, 'Unable to load settings. Please try again.');
        setError(msg);
        showToast(msg, 'error');
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadSettings();
  }, []);

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    setMessage('');
    setError('');
    try {
      const res = await settingsApi.update({
        ...settings,
        risk_critical_days: Number(settings.risk_critical_days),
        risk_high_days: Number(settings.risk_high_days),
        risk_medium_days: Number(settings.risk_medium_days),
        safety_stock_multiplier: Number(settings.safety_stock_multiplier),
        expiry_alert_days: Number(settings.expiry_alert_days),
      });
      setSettings(res.settings);
      setMessage('Configuration saved and applied to live forecasting engines.');
      showToast('Configuration saved.', 'success');
    } catch (err) {
      const msg = getFriendlyErrorMessage(err, 'Unable to save settings. Please try again.');
      setError(msg);
      showToast(msg, 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleResetDemo = async () => {
    setSaving(true);
    try {
      await settingsApi.resetDemo();
      setResetOpen(false);
      setSelectedFacility('all');
      setMessage('Baseline supply dataset restored.');
      showToast('Baseline supply dataset restored.', 'success');
    } catch (err) {
      const msg = getFriendlyErrorMessage(err, 'Unable to reset dataset. Please try again.');
      setError(msg);
      showToast(msg, 'error');
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <LoadingState />;
  if (!settings) {
    return (
      <EmptyState
        title="Settings temporarily unavailable"
        description="Unable to load configuration right now. Please try again."
        action={
          <button
            type="button"
            onClick={loadSettings}
            className="px-4 py-2 rounded-lg bg-[#174D3A] text-white text-xs font-semibold"
          >
            Retry
          </button>
        }
      />
    );
  }

  return (
    <div className="space-y-6 max-w-4xl">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-[#25312B]">System Settings & Thresholds</h1>
          <p className="text-xs text-[#77827B] mt-0.5">
            Configure predictive stockout thresholds, safety stock multipliers, and alert rules.
          </p>
        </div>
        {isAdmin && (
          <button
            type="button"
            onClick={() => setResetOpen(true)}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg border border-[#f5c2c0] bg-[#FDECEC] text-[#D9534F] text-xs font-semibold hover:bg-[#fbdada]"
          >
            <RotateCcw className="w-4 h-4" /> Reset Demo Data
          </button>
        )}
      </div>

      <ErrorBanner message={error} onDismiss={() => setError('')} />
      {message && (
        <div className="p-3 rounded-xl bg-[#E4F6EE] border border-[#b7e4d1] text-[#174D3A] text-xs font-semibold">
          {message}
        </div>
      )}

      <form onSubmit={handleSave} className="bg-white border border-[#E5EBE6] rounded-xl p-6 shadow-card space-y-5">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold mb-1">Organization / Network Name</label>
            <input
              disabled={!isAdmin}
              value={settings.organization_name}
              onChange={(e) => setSettings({ ...settings, organization_name: e.target.value })}
              className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg disabled:bg-[#F5F8F5]"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Default Facility Scope</label>
            <select
              disabled={!isAdmin}
              value={settings.default_facility_id}
              onChange={(e) => setSettings({ ...settings, default_facility_id: e.target.value })}
              className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg disabled:bg-[#F5F8F5]"
            >
              <option value="all">All Facilities</option>
              {facilities.map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}
            </select>
          </div>
        </div>

        <div className="pt-4 border-t border-[#E5EBE6]">
          <h3 className="text-sm font-bold text-[#25312B] mb-3">Stockout Risk Thresholds (Days Remaining)</h3>
          <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
            <div>
              <label className="block text-xs font-semibold mb-1 text-[#D9534F]">Critical (&le; days)</label>
              <input type="number" min="1" max="30" disabled={!isAdmin} value={settings.risk_critical_days} onChange={(e) => setSettings({ ...settings, risk_critical_days: e.target.value })} className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg disabled:bg-[#F5F8F5]" />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1 text-[#B8741B]">High (&le; days)</label>
              <input type="number" min="2" max="60" disabled={!isAdmin} value={settings.risk_high_days} onChange={(e) => setSettings({ ...settings, risk_high_days: e.target.value })} className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg disabled:bg-[#F5F8F5]" />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1 text-[#174D3A]">Medium (&le; days)</label>
              <input type="number" min="3" max="90" disabled={!isAdmin} value={settings.risk_medium_days} onChange={(e) => setSettings({ ...settings, risk_medium_days: e.target.value })} className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg disabled:bg-[#F5F8F5]" />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Safety Stock Multiplier</label>
              <input type="number" step="0.1" min="0.5" max="3.0" disabled={!isAdmin} value={settings.safety_stock_multiplier} onChange={(e) => setSettings({ ...settings, safety_stock_multiplier: e.target.value })} className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg disabled:bg-[#F5F8F5]" />
            </div>
          </div>
        </div>

        <div className="pt-4 border-t border-[#E5EBE6] space-y-3">
          <h3 className="text-sm font-bold text-[#25312B]">Alert & Notification Preferences</h3>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <label className="flex items-center gap-2 text-xs text-[#25312B]">
              <input type="checkbox" disabled={!isAdmin} checked={settings.critical_alerts_enabled} onChange={(e) => setSettings({ ...settings, critical_alerts_enabled: e.target.checked })} />
              <span>Enable real-time critical shortage & expiry alerts</span>
            </label>
            <label className="flex items-center gap-2 text-xs text-[#25312B]">
              <input type="checkbox" disabled={!isAdmin} checked={settings.email_notifications_enabled} onChange={(e) => setSettings({ ...settings, email_notifications_enabled: e.target.checked })} />
              <span>Email dispatch integration (Requires SMTP credentials in .env)</span>
            </label>
          </div>
        </div>

        {isAdmin && (
          <div className="flex justify-end pt-2">
            <button type="submit" disabled={saving} className="inline-flex items-center gap-1.5 px-5 py-2.5 rounded-lg bg-[#174D3A] text-white text-xs font-semibold hover:bg-[#123d2e]">
              <Save className="w-4 h-4" /> {saving ? 'Saving...' : 'Save Configuration'}
            </button>
          </div>
        )}
      </form>

      <ConfirmDialog
        open={resetOpen}
        onClose={() => setResetOpen(false)}
        onConfirm={handleResetDemo}
        title="Reset Demonstration Dataset"
        message="This will restore all facilities, medicines, batches, transfers, purchase orders, and 90-day consumption history back to the initial demonstration baseline. Continue?"
        confirmLabel="Reset Demo Data"
        danger
        loading={saving}
      />
    </div>
  );
}

