import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Bell, CheckCheck, ExternalLink } from 'lucide-react';
import { getFriendlyErrorMessage, notificationsApi } from '../services/api';
import { useToast } from '../hooks/useToast';
import { ErrorBanner, LoadingState, StatusBadge } from '../components/common/UI';

export default function NotificationsPage() {
  const navigate = useNavigate();
  const { showToast } = useToast();
  const [notifications, setNotifications] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [sevFilter, setSevFilter] = useState('ALL');
  const [catFilter, setCatFilter] = useState('ALL');

  const loadNotifications = async () => {
    setLoading(true);
    try {
      const d = await notificationsApi.list();
      setNotifications(d.notifications || []);
    } catch (err) {
      const msg = getFriendlyErrorMessage(err, 'Unable to load notifications. Please try again.');
      setError(msg);
      showToast(msg, 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadNotifications();
  }, []);

  const filtered = useMemo(() => {
    return notifications.filter((n) => {
      if (sevFilter !== 'ALL' && n.severity !== sevFilter) return false;
      if (catFilter !== 'ALL' && n.category !== catFilter) return false;
      return true;
    });
  }, [notifications, sevFilter, catFilter]);

  const handleMarkRead = async (id) => {
    try {
      await notificationsApi.markRead(id);
      await loadNotifications();
    } catch {
      // ignore
    }
  };

  const handleMarkAll = async () => {
    try {
      await notificationsApi.markAllRead();
      await loadNotifications();
    } catch {
      // ignore
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-[#25312B]">Notifications & Alerts</h1>
          <p className="text-xs text-[#77827B] mt-0.5">
            Simulated in-app clinical alerts for stockouts, expiring batches, transfers, and procurement updates (SMTP email ready).
          </p>
        </div>
        <button
          type="button"
          onClick={handleMarkAll}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg border border-[#E5EBE6] bg-white hover:bg-[#F5F8F5] text-xs font-semibold text-[#174D3A]"
        >
          <CheckCheck className="w-4 h-4" /> Mark All as Read
        </button>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError('')} />

      <div className="flex flex-wrap items-center gap-3">
        <select value={sevFilter} onChange={(e) => setSevFilter(e.target.value)} className="px-3 py-2 text-sm bg-white border border-[#E5EBE6] rounded-lg">
          <option value="ALL">All Severities</option>
          <option value="CRITICAL">CRITICAL</option>
          <option value="HIGH">HIGH</option>
          <option value="MEDIUM">MEDIUM</option>
          <option value="INFO">INFO</option>
        </select>
        <select value={catFilter} onChange={(e) => setCatFilter(e.target.value)} className="px-3 py-2 text-sm bg-white border border-[#E5EBE6] rounded-lg">
          <option value="ALL">All Categories</option>
          <option value="STOCKOUT">STOCKOUT</option>
          <option value="EXPIRY">EXPIRY</option>
          <option value="REDISTRIBUTION">REDISTRIBUTION</option>
          <option value="PROCUREMENT">PROCUREMENT</option>
        </select>
      </div>

      {loading ? (
        <LoadingState />
      ) : (
        <div className="space-y-3">
          {filtered.map((n) => (
            <div
              key={n.id}
              className={`bg-white border rounded-xl p-4 shadow-card flex flex-col sm:flex-row sm:items-center justify-between gap-3 ${n.is_read ? 'border-[#E5EBE6] opacity-85' : 'border-[#299D78] bg-[#F5F8F5]/40'
                }`}
            >
              <div className="space-y-1">
                <div className="flex items-center gap-2 flex-wrap">
                  <StatusBadge status={n.severity} size="xs" />
                  <span className="text-[11px] font-semibold text-[#68756E]">{n.category}</span>
                  {!n.is_read && <span className="w-2 h-2 rounded-full bg-[#299D78]" />}
                  <span className="text-[11px] text-[#77827B]">{new Date(n.created_at).toLocaleString()}</span>
                </div>
                <p className="text-sm font-bold text-[#25312B] flex items-center gap-1.5">
                  <Bell className="w-3.5 h-3.5 text-[#174D3A]" /> {n.title}
                </p>
                <p className="text-xs text-[#68756E]">{n.message}</p>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                {!n.is_read && (
                  <button
                    type="button"
                    onClick={() => handleMarkRead(n.id)}
                    className="px-3 py-1.5 rounded-lg border border-[#E5EBE6] text-xs font-medium hover:bg-[#F5F8F5]"
                  >
                    Mark Read
                  </button>
                )}
                {n.related_route && (
                  <button
                    type="button"
                    onClick={() => {
                      handleMarkRead(n.id);
                      navigate(n.related_route);
                    }}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-[#174D3A] text-white text-xs font-medium"
                  >
                    Open Record <ExternalLink className="w-3 h-3" />
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

