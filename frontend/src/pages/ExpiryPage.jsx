import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AlertOctagon, Trash2 } from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { expiryApi } from '../services/api';
import {
  ConfirmDialog,
  DataTable,
  ErrorBanner,
  LoadingState,
  SearchBar,
  StatusBadge,
} from '../components/common/UI';

export default function ExpiryPage() {
  const { user, selectedFacility } = useAuth();
  const navigate = useNavigate();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [catFilter, setCatFilter] = useState('ALL');
  const [disposeTarget, setDisposeTarget] = useState(null);
  const [disposing, setDisposing] = useState(false);

  const loadExpiry = async () => {
    setLoading(true);
    setError('');
    try {
      const d = await expiryApi.list(selectedFacility);
      setData(d);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to load expiry intelligence.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadExpiry();
  }, [selectedFacility]);

  const filtered = useMemo(() => {
    if (!data?.batches) return [];
    const q = search.toLowerCase();
    return data.batches.filter((b) => {
      if (catFilter !== 'ALL' && b.expiry_category !== catFilter) return false;
      if (!q) return true;
      return (
        b.medicine_name.toLowerCase().includes(q) ||
        b.batch_number.toLowerCase().includes(q) ||
        b.facility_name.toLowerCase().includes(q)
      );
    });
  }, [data, search, catFilter]);

  const handleDispose = async () => {
    if (!disposeTarget) return;
    setDisposing(true);
    try {
      await expiryApi.disposeBatch(disposeTarget.batch_id);
      setDisposeTarget(null);
      await loadExpiry();
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to dispose batch.');
    } finally {
      setDisposing(false);
    }
  };

  const canDispose = (b) =>
    (user?.role === 'ADMIN' ||
      (user?.role === 'FACILITY_MANAGER' && user?.assigned_facility_id === b.facility_id)) &&
    b.expiry_category === 'Expired';

  const columns = [
    { key: 'expiry_category', label: 'Window', render: (b) => <StatusBadge status={b.expiry_category} size="xs" /> },
    { key: 'facility_code', label: 'Facility', render: (b) => <span className="font-semibold text-[#174D3A]">{b.facility_code}</span> },
    {
      key: 'medicine_name',
      label: 'Medicine & Batch',
      render: (b) => (
        <div>
          <p className="font-semibold text-[#25312B]">{b.medicine_name}</p>
          <p className="text-[11px] text-[#77827B]">{b.batch_number}</p>
        </div>
      ),
    },
    { key: 'available_quantity', label: 'Available Qty', render: (b) => <span className="font-bold tabular-nums">{b.available_quantity} {b.unit_of_measurement}</span> },
    { key: 'expiry_date', label: 'Expiry Date' },
    {
      key: 'days_remaining',
      label: 'Days Left',
      render: (b) => (
        <span className={`font-bold tabular-nums ${b.days_remaining < 0 ? 'text-[#D9534F]' : b.days_remaining <= 30 ? 'text-[#B8741B]' : 'text-[#299D78]'}`}>
          {b.days_remaining < 0 ? `${Math.abs(b.days_remaining)}d ago` : `${b.days_remaining}d`}
        </span>
      ),
    },
    { key: 'estimated_consumption_before_expiry', label: 'Est. Cons. Before Exp', render: (b) => <span className="tabular-nums">{b.estimated_consumption_before_expiry}</span> },
    {
      key: 'at_risk_quantity',
      label: 'At-Risk Qty',
      render: (b) => (
        <span className={`font-bold tabular-nums ${b.at_risk_quantity > 0 ? 'text-[#D9534F]' : 'text-[#68756E]'}`}>
          {b.at_risk_quantity}
        </span>
      ),
    },
    { key: 'recommendation', label: 'FEFO / Action Recommendation', render: (b) => <p className="text-xs text-[#68756E] max-w-xs">{b.recommendation}</p> },
    {
      key: 'actions',
      label: 'Action',
      render: (b) => (
        <div className="flex items-center gap-1.5">
          {canDispose(b) && (
            <button
              type="button"
              onClick={() => setDisposeTarget(b)}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-[#FDECEC] text-[#D9534F] border border-[#f5c2c0] text-xs font-semibold hover:bg-[#fbd9d9]"
            >
              <Trash2 className="w-3.5 h-3.5" /> Dispose
            </button>
          )}
          {b.action_type === 'FEFO_AND_REDISTRIBUTE' && (
            <button
              type="button"
              onClick={() => navigate('/redistribution')}
              className="px-2.5 py-1 rounded bg-[#DCECE3] text-[#174D3A] text-xs font-semibold"
            >
              Redistribute
            </button>
          )}
        </div>
      ),
    },
  ];

  const sum = data?.summary || {};

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-[#25312B]">Medicine Expiry Intelligence</h1>
        <p className="text-xs text-[#77827B] mt-0.5">
          Batch-level shelf-life monitoring, FEFO consumption prioritization, and quarantine enforcement. Expired batches are never eligible for transfer.
        </p>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError('')} />

      {data && (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="bg-[#FDECEC] border border-[#f5c2c0] rounded-xl p-4">
            <p className="text-xs font-semibold text-[#D9534F] flex items-center gap-1.5"><AlertOctagon className="w-4 h-4" /> Expired (Quarantined)</p>
            <p className="text-2xl font-bold text-[#25312B] mt-1">{sum.expired_units || 0} units</p>
            <p className="text-[11px] text-[#77827B]">{sum.expired_batches || 0} batch(es) flagged for disposal</p>
          </div>
          <div className="bg-[#FDF4E7] border border-[#f5d8ad] rounded-xl p-4">
            <p className="text-xs font-semibold text-[#B8741B]">Expiring &le; 7 Days</p>
            <p className="text-2xl font-bold text-[#25312B] mt-1">{sum.expiring_7_days_units || 0} units</p>
            <p className="text-[11px] text-[#77827B]">Immediate FEFO priority</p>
          </div>
          <div className="bg-white border border-[#E5EBE6] rounded-xl p-4">
            <p className="text-xs font-semibold text-[#174D3A]">Expiring &le; 30 Days</p>
            <p className="text-2xl font-bold text-[#25312B] mt-1">{sum.expiring_30_days_units || 0} units</p>
            <p className="text-[11px] text-[#77827B]">Includes &le;7d and &le;15d batches</p>
          </div>
          <div className="bg-white border border-[#E5EBE6] rounded-xl p-4">
            <p className="text-xs font-semibold text-[#68756E]">Estimated At-Risk Qty</p>
            <p className="text-2xl font-bold text-[#D9534F] mt-1">{sum.total_at_risk_units || 0} units</p>
            <p className="text-[11px] text-[#77827B]">Exceeds projected consumption before expiry</p>
          </div>
        </div>
      )}

      <div className="flex flex-wrap items-center gap-3">
        <SearchBar value={search} onChange={setSearch} placeholder="Search batch number, medicine, or facility..." />
        <select
          value={catFilter}
          onChange={(e) => setCatFilter(e.target.value)}
          className="px-3 py-2 text-sm bg-white border border-[#E5EBE6] rounded-lg"
        >
          <option value="ALL">All Expiry Categories</option>
          <option value="Expired">Expired</option>
          <option value="Expiring within 7 days">Expiring within 7 days</option>
          <option value="Expiring within 30 days">Expiring within 30 days</option>
          <option value="Expiring within 90 days">Expiring within 90 days</option>
          <option value="Safe">Safe</option>
        </select>
      </div>

      {loading ? <LoadingState /> : <DataTable columns={columns} rows={filtered} />}

      <ConfirmDialog
        open={Boolean(disposeTarget)}
        onClose={() => setDisposeTarget(null)}
        onConfirm={handleDispose}
        title="Authorize Quarantine & Disposal"
        message={`Confirm authorized pharmaceutical disposal of expired batch ${disposeTarget?.batch_number} (${disposeTarget?.available_quantity} ${disposeTarget?.unit_of_measurement} of ${disposeTarget?.medicine_name}) at ${disposeTarget?.facility_name}? This will zero out the expired batch and record an immutable DISPOSAL transaction.`}
        confirmLabel="Confirm Disposal"
        danger
        loading={disposing}
      />
    </div>
  );
}

