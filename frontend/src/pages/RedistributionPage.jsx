import React, { useEffect, useMemo, useState } from 'react';
import {
  ArrowRight,
  CheckCircle2,
  Eye,
  Plus,
  Send,
  Truck,
  XCircle,
} from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { facilitiesApi, medicinesApi, redistributionApi } from '../services/api';
import {
  DataTable,
  ErrorBanner,
  LoadingState,
  Modal,
  SearchBar,
  StatusBadge,
} from '../components/common/UI';

export default function RedistributionPage() {
  const { user, selectedFacility } = useAuth();
  const [recommendations, setRecommendations] = useState([]);
  const [transfers, setTransfers] = useState([]);
  const [facilities, setFacilities] = useState([]);
  const [medicines, setMedicines] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('ALL');

  const [detailTrf, setDetailTrf] = useState(null);
  const [confirmAction, setConfirmAction] = useState(null); // { type, transfer }
  const [actionReason, setActionReason] = useState('');
  const [processing, setProcessing] = useState(false);

  const [createOpen, setCreateOpen] = useState(false);
  const [form, setForm] = useState({
    source_facility_id: 'fac-b',
    destination_facility_id: 'fac-a',
    medicine_id: 'med-01',
    quantity: 15,
    recommendation_reason: '',
    submit_for_approval: true,
  });

  const canCreate = user?.role === 'ADMIN' || user?.role === 'FACILITY_MANAGER';
  const isAdmin = user?.role === 'ADMIN';

  const loadData = async () => {
    setLoading(true);
    setError('');
    try {
      const [redData, facData, medData] = await Promise.all([
        redistributionApi.list(selectedFacility),
        facilitiesApi.list(),
        medicinesApi.list(),
      ]);
      setRecommendations(redData.recommendations || []);
      setTransfers(redData.transfers || []);
      setFacilities(facData.facilities || []);
      setMedicines(medData.medicines || []);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to load redistribution intelligence.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [selectedFacility]);

  const filteredTransfers = useMemo(() => {
    const q = search.toLowerCase();
    return transfers.filter((t) => {
      if (statusFilter !== 'ALL' && t.status !== statusFilter) return false;
      if (!q) return true;
      return (
        t.transfer_code.toLowerCase().includes(q) ||
        t.medicine_name.toLowerCase().includes(q) ||
        t.source_facility_name.toLowerCase().includes(q) ||
        t.destination_facility_name.toLowerCase().includes(q)
      );
    });
  }, [transfers, search, statusFilter]);

  const handleProposeFromRec = async (rec) => {
    setProcessing(true);
    setError('');
    try {
      await redistributionApi.createTransfer({
        source_facility_id: rec.best_source.source_facility_id,
        destination_facility_id: rec.destination_facility_id,
        medicine_id: rec.medicine_id,
        quantity: rec.best_source.recommended_quantity,
        batch_id: rec.best_source.recommended_batch_id,
        recommendation_reason: rec.reason,
        submit_for_approval: true,
      });
      await loadData();
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to create transfer proposal.');
    } finally {
      setProcessing(false);
    }
  };

  const handleCreateCustom = async (e) => {
    e.preventDefault();
    setProcessing(true);
    setError('');
    try {
      await redistributionApi.createTransfer({
        ...form,
        quantity: Number(form.quantity),
      });
      setCreateOpen(false);
      await loadData();
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to create transfer.');
    } finally {
      setProcessing(false);
    }
  };

  const executeTransferAction = async () => {
    if (!confirmAction) return;
    const { type, transfer } = confirmAction;
    setProcessing(true);
    setError('');
    try {
      if (type === 'submit') await redistributionApi.submit(transfer.id);
      else if (type === 'approve') await redistributionApi.approve(transfer.id, { notes: actionReason || 'Approved by Admin' });
      else if (type === 'dispatch') await redistributionApi.dispatch(transfer.id, { notes: actionReason || 'Dispatched in transit' });
      else if (type === 'complete') await redistributionApi.complete(transfer.id, { notes: actionReason || 'Received and verified' });
      else if (type === 'reject') await redistributionApi.reject(transfer.id, { reason: actionReason || 'Rejected by Admin' });
      else if (type === 'cancel') await redistributionApi.cancel(transfer.id, { reason: actionReason || 'Cancelled by user' });

      setConfirmAction(null);
      setActionReason('');
      setDetailTrf(null);
      await loadData();
    } catch (err) {
      setError(err.response?.data?.detail || 'Transfer action failed.');
    } finally {
      setProcessing(false);
    }
  };

  const canCompleteTransfer = (t) =>
    ['Approved', 'In Transit'].includes(t.status) &&
    (isAdmin || (user?.role === 'FACILITY_MANAGER' && user?.assigned_facility_id === t.destination_facility_id));

  const canDispatchTransfer = (t) =>
    t.status === 'Approved' &&
    (isAdmin || (user?.role === 'FACILITY_MANAGER' && user?.assigned_facility_id === t.source_facility_id));

  const canInvolvedManageTransfer = (t) =>
    isAdmin ||
    (user?.role === 'FACILITY_MANAGER' &&
      (user?.assigned_facility_id === t.source_facility_id ||
        user?.assigned_facility_id === t.destination_facility_id));

  const columns = [
    { key: 'transfer_code', label: 'Transfer ID', render: (t) => <span className="font-semibold text-[#174D3A]">{t.transfer_code}</span> },
    {
      key: 'route',
      label: 'Source → Destination',
      render: (t) => (
        <div className="flex items-center gap-1.5 text-xs font-medium">
          <span>{t.source_facility_code}</span>
          <ArrowRight className="w-3.5 h-3.5 text-[#299D78]" />
          <span>{t.destination_facility_code}</span>
        </div>
      ),
    },
    {
      key: 'medicine_name',
      label: 'Medicine & Batch',
      render: (t) => (
        <div>
          <p className="font-semibold text-[#25312B]">{t.medicine_name}</p>
          <p className="text-[11px] text-[#77827B]">Batch: {t.batch_number} · Exp: {t.expiry_date}</p>
        </div>
      ),
    },
    { key: 'quantity', label: 'Qty', render: (t) => <span className="font-bold tabular-nums">{t.quantity} {t.unit_of_measurement}</span> },
    { key: 'transport_time_days', label: 'Transit', render: (t) => <span>{t.transport_time_days}d</span> },
    { key: 'status', label: 'Status', render: (t) => <StatusBadge status={t.status} size="xs" /> },
    {
      key: 'actions',
      label: 'Actions',
      render: (t) => (
        <div className="flex items-center gap-1.5 flex-wrap">
          <button
            type="button"
            onClick={() => setDetailTrf(t)}
            className="inline-flex items-center gap-1 px-2 py-1 rounded border border-[#E5EBE6] text-xs hover:bg-[#F5F8F5]"
          >
            <Eye className="w-3.5 h-3.5" /> Details
          </button>
          {t.status === 'Pending Approval' && isAdmin && (
            <>
              <button
                type="button"
                onClick={() => setConfirmAction({ type: 'approve', transfer: t })}
                className="px-2 py-1 rounded bg-[#174D3A] text-white text-xs font-medium hover:bg-[#123d2e]"
              >
                Approve
              </button>
              <button
                type="button"
                onClick={() => setConfirmAction({ type: 'reject', transfer: t })}
                className="px-2 py-1 rounded bg-[#FDECEC] text-[#D9534F] text-xs font-medium border border-[#f5c2c0]"
              >
                Reject
              </button>
            </>
          )}
          {canCompleteTransfer(t) && (
            <button
              type="button"
              onClick={() => setConfirmAction({ type: 'complete', transfer: t })}
              className="px-2 py-1 rounded bg-[#1D7B5C] text-white text-xs font-medium hover:bg-[#17644b]"
            >
              Complete
            </button>
          )}
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-[#25312B]">Smart Redistribution Centre</h1>
          <p className="text-xs text-[#77827B] mt-0.5">
            Matches shortage facilities with verified transferable surplus: Available - Safety Stock - Transit Demand, enforcing FEFO & non-expired batches.
          </p>
        </div>
        {canCreate && (
          <button
            type="button"
            onClick={() => setCreateOpen(true)}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#174D3A] hover:bg-[#123d2e] text-white text-xs font-semibold"
          >
            <Plus className="w-4 h-4" /> New Transfer Request
          </button>
        )}
      </div>

      <ErrorBanner message={error} onDismiss={() => setError('')} />

      {/* Smart Recommendations Section */}
      <div className="space-y-3">
        <h2 className="text-sm font-bold uppercase tracking-wider text-[#68756E]">
          AI-Calculated Redistribution Opportunities ({recommendations.length})
        </h2>
        {loading ? (
          <LoadingState />
        ) : recommendations.length === 0 ? (
          <div className="bg-white border border-[#E5EBE6] rounded-xl p-6 text-xs text-[#77827B]">
            No additional urgent redistribution matches found under current safety stock and transit constraints.
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {recommendations.map((rec) => {
              const bs = rec.best_source;
              return (
                <div key={rec.id} className="bg-white border border-[#E5EBE6] rounded-xl p-5 shadow-card space-y-3">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <div className="flex items-center gap-2 mb-1">
                        <StatusBadge status={rec.severity} size="xs" />
                        <span className="text-xs font-semibold text-[#299D78]">
                          {bs.arrives_before_shortage ? 'Prevents Shortage in Time' : 'Late Arrival Warning'}
                        </span>
                      </div>
                      <h3 className="text-sm font-bold text-[#25312B]">
                        {rec.medicine_name}: {bs.source_facility_code} → {rec.destination_facility_code} ({bs.recommended_quantity} {rec.unit_of_measurement})
                      </h3>
                    </div>
                    {canCreate && (
                      <button
                        type="button"
                        disabled={processing}
                        onClick={() => handleProposeFromRec(rec)}
                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-[#174D3A] hover:bg-[#123d2e] text-white text-xs font-semibold shrink-0 disabled:opacity-60"
                      >
                        <Send className="w-3.5 h-3.5" /> Recommend Transfer
                      </button>
                    )}
                  </div>

                  <p className="text-xs text-[#68756E] leading-relaxed">{rec.reason}</p>

                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 pt-2 border-t border-[#E5EBE6] text-xs">
                    <div className="p-2 rounded bg-[#F5F8F5]">
                      <span className="text-[10px] text-[#77827B] block">Source Surplus</span>
                      <strong>{bs.transferable_surplus} {rec.unit_of_measurement}</strong>
                    </div>
                    <div className="p-2 rounded bg-[#F5F8F5]">
                      <span className="text-[10px] text-[#77827B] block">Safety Protected</span>
                      <strong>{bs.source_safety_stock} → {bs.post_transfer_source_stock}</strong>
                    </div>
                    <div className="p-2 rounded bg-[#F5F8F5]">
                      <span className="text-[10px] text-[#77827B] block">Batch & Expiry</span>
                      <strong>{bs.recommended_batch_number}</strong>
                    </div>
                    <div className="p-2 rounded bg-[#F5F8F5]">
                      <span className="text-[10px] text-[#77827B] block">Transit / Post-Runway</span>
                      <strong>{bs.transport_time_days}d · {bs.post_transfer_destination_days ?? 'N/A'}d</strong>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Transfers Pipeline Table */}
      <div className="space-y-3 pt-2">
        <h2 className="text-sm font-bold uppercase tracking-wider text-[#68756E]">
          Redistribution Transfer Requests ({transfers.length})
        </h2>
        <div className="flex flex-wrap items-center gap-3">
          <SearchBar value={search} onChange={setSearch} placeholder="Search transfer ID, medicine, or facility..." />
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-3 py-2 text-sm bg-white border border-[#E5EBE6] rounded-lg"
          >
            <option value="ALL">All Transfer Statuses</option>
            <option value="Draft">Draft</option>
            <option value="Pending Approval">Pending Approval</option>
            <option value="Approved">Approved</option>
            <option value="In Transit">In Transit</option>
            <option value="Completed">Completed</option>
            <option value="Rejected">Rejected</option>
            <option value="Cancelled">Cancelled</option>
          </select>
        </div>

        <DataTable columns={columns} rows={filteredTransfers} emptyTitle="No transfer requests match the filter" />
      </div>

      {/* Transfer Details Modal */}
      <Modal
        open={Boolean(detailTrf)}
        onClose={() => setDetailTrf(null)}
        title={`Transfer Details — ${detailTrf?.transfer_code}`}
        subtitle={`${detailTrf?.source_facility_name} → ${detailTrf?.destination_facility_name}`}
        maxWidth="max-w-2xl"
      >
        {detailTrf && (
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <StatusBadge status={detailTrf.status} />
              <span className="text-xs text-[#77827B]">Transit Lead Time: {detailTrf.transport_time_days} day(s)</span>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs bg-[#F5F8F5] p-3.5 rounded-lg border border-[#E5EBE6]">
              <div><span className="text-[#77827B] block">Medicine</span><strong>{detailTrf.medicine_name}</strong></div>
              <div><span className="text-[#77827B] block">Quantity</span><strong>{detailTrf.quantity} {detailTrf.unit_of_measurement}</strong></div>
              <div><span className="text-[#77827B] block">Batch</span><strong>{detailTrf.batch_number}</strong></div>
              <div><span className="text-[#77827B] block">Expiry Date</span><strong>{detailTrf.expiry_date}</strong></div>
            </div>

            <div className="text-xs">
              <p className="font-semibold text-[#25312B] mb-1">Recommendation / Transfer Reason</p>
              <p className="text-[#68756E] bg-white border border-[#E5EBE6] p-3 rounded-lg">{detailTrf.recommendation_reason}</p>
            </div>

            <div>
              <p className="text-xs font-semibold text-[#25312B] mb-2">Status & Authorization History</p>
              <div className="space-y-2 border-l-2 border-[#DCECE3] pl-3">
                {detailTrf.status_history?.map((h, i) => (
                  <div key={i} className="text-xs">
                    <div className="flex items-center gap-2">
                      <StatusBadge status={h.status} size="xs" />
                      <span className="font-medium text-[#25312B]">{h.by}</span>
                      <span className="text-[#77827B]">{new Date(h.at).toLocaleString()}</span>
                    </div>
                    <p className="text-[#68756E] mt-0.5">{h.note}</p>
                  </div>
                ))}
              </div>
            </div>

            {/* Role-aware Action Bar */}
            <div className="flex flex-wrap justify-end gap-2 pt-3 border-t border-[#E5EBE6]">
              {detailTrf.status === 'Draft' && canInvolvedManageTransfer(detailTrf) && (
                <button
                  type="button"
                  onClick={() => setConfirmAction({ type: 'submit', transfer: detailTrf })}
                  className="px-3.5 py-2 rounded-lg bg-[#174D3A] text-white text-xs font-semibold"
                >
                  Submit for Approval
                </button>
              )}
              {detailTrf.status === 'Pending Approval' && isAdmin && (
                <>
                  <button
                    type="button"
                    onClick={() => setConfirmAction({ type: 'reject', transfer: detailTrf })}
                    className="inline-flex items-center gap-1 px-3.5 py-2 rounded-lg bg-[#FDECEC] text-[#D9534F] text-xs font-semibold"
                  >
                    <XCircle className="w-3.5 h-3.5" /> Reject
                  </button>
                  <button
                    type="button"
                    onClick={() => setConfirmAction({ type: 'approve', transfer: detailTrf })}
                    className="inline-flex items-center gap-1 px-3.5 py-2 rounded-lg bg-[#174D3A] text-white text-xs font-semibold"
                  >
                    <CheckCircle2 className="w-3.5 h-3.5" /> Approve Transfer
                  </button>
                </>
              )}
              {canDispatchTransfer(detailTrf) && (
                <button
                  type="button"
                  onClick={() => setConfirmAction({ type: 'dispatch', transfer: detailTrf })}
                  className="inline-flex items-center gap-1 px-3.5 py-2 rounded-lg border border-[#299D78] text-[#174D3A] text-xs font-semibold"
                >
                  <Truck className="w-3.5 h-3.5" /> Mark In Transit
                </button>
              )}
              {canCompleteTransfer(detailTrf) && (
                <button
                  type="button"
                  onClick={() => setConfirmAction({ type: 'complete', transfer: detailTrf })}
                  className="inline-flex items-center gap-1 px-3.5 py-2 rounded-lg bg-[#299D78] text-white text-xs font-semibold"
                >
                  <CheckCircle2 className="w-3.5 h-3.5" /> Complete & Update Inventories
                </button>
              )}
              {['Draft', 'Pending Approval', 'Approved'].includes(detailTrf.status) && canInvolvedManageTransfer(detailTrf) && (
                <button
                  type="button"
                  onClick={() => setConfirmAction({ type: 'cancel', transfer: detailTrf })}
                  className="px-3.5 py-2 rounded-lg border border-[#E5EBE6] text-[#68756E] text-xs font-semibold"
                >
                  Cancel Transfer
                </button>
              )}
            </div>
          </div>
        )}
      </Modal>

      {/* Custom Transfer Modal */}
      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Create Stock Transfer Request">
        <form onSubmit={handleCreateCustom} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold mb-1">Source Facility (Surplus)</label>
              <select
                value={form.source_facility_id}
                onChange={(e) => setForm({ ...form, source_facility_id: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg"
              >
                {facilities.map((f) => (
                  <option key={f.id} value={f.id}>{f.code} — {f.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Destination Facility</label>
              <select
                value={form.destination_facility_id}
                onChange={(e) => setForm({ ...form, destination_facility_id: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg"
              >
                {facilities.map((f) => (
                  <option key={f.id} value={f.id}>{f.code} — {f.name}</option>
                ))}
              </select>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold mb-1">Medicine</label>
              <select
                value={form.medicine_id}
                onChange={(e) => setForm({ ...form, medicine_id: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg"
              >
                {medicines.map((m) => (
                  <option key={m.id} value={m.id}>{m.medicine_code} — {m.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Quantity</label>
              <input
                type="number"
                min="1"
                required
                value={form.quantity}
                onChange={(e) => setForm({ ...form, quantity: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg"
              />
            </div>
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Reason</label>
            <textarea
              rows={2}
              value={form.recommendation_reason}
              onChange={(e) => setForm({ ...form, recommendation_reason: e.target.value })}
              placeholder="Clinical justification for stock transfer"
              className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg"
            />
          </div>
          <div className="flex items-center justify-between pt-1">
            <label className="inline-flex items-center gap-2 text-xs text-[#68756E]">
              <input
                type="checkbox"
                checked={form.submit_for_approval}
                onChange={(e) => setForm({ ...form, submit_for_approval: e.target.checked })}
              />
              <span>Submit immediately for Admin approval (reserves stock)</span>
            </label>
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setCreateOpen(false)} className="px-4 py-2 text-xs font-semibold border border-[#E5EBE6] rounded-lg">Cancel</button>
            <button type="submit" disabled={processing} className="px-4 py-2 text-xs font-semibold bg-[#174D3A] text-white rounded-lg">
              {processing ? 'Submitting...' : form.submit_for_approval ? 'Submit Transfer Request' : 'Save as Draft'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Action Confirmation */}
      <Modal
        open={Boolean(confirmAction)}
        onClose={() => { setConfirmAction(null); setActionReason(''); }}
        title={`Confirm ${confirmAction?.type?.toUpperCase()} — ${confirmAction?.transfer?.transfer_code}`}
        maxWidth="max-w-md"
      >
        <div className="space-y-4">
          <p className="text-xs text-[#25312B] leading-relaxed">
            {confirmAction?.type === 'complete'
              ? `Completing this transfer will deduct ${confirmAction.transfer.quantity} units from ${confirmAction.transfer.source_facility_name} and add them to ${confirmAction.transfer.destination_facility_name} using immutable ledger transactions.`
              : `Confirm action '${confirmAction?.type}' on transfer ${confirmAction?.transfer?.transfer_code} (${confirmAction?.transfer?.quantity} ${confirmAction?.transfer?.medicine_name})?`}
          </p>
          <div>
            <label className="block text-xs font-semibold mb-1">Notes / Reason (Optional)</label>
            <input
              value={actionReason}
              onChange={(e) => setActionReason(e.target.value)}
              placeholder="Add authorization or delivery note..."
              className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => { setConfirmAction(null); setActionReason(''); }}
              className="px-4 py-2 text-xs font-semibold border border-[#E5EBE6] rounded-lg"
            >
              Cancel
            </button>
            <button
              type="button"
              disabled={processing}
              onClick={executeTransferAction}
              className={`px-4 py-2 text-xs font-semibold text-white rounded-lg ${
                confirmAction?.type === 'reject' || confirmAction?.type === 'cancel' ? 'bg-[#D9534F]' : 'bg-[#174D3A]'
              }`}
            >
              {processing ? 'Processing...' : 'Confirm'}
            </button>
          </div>
        </div>
      </Modal>
    </div>
  );
}

