import React, { useEffect, useMemo, useState } from 'react';
import { CheckCircle2, PackageCheck, Plus, ShoppingCart, Truck, XCircle } from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { facilitiesApi, medicinesApi, procurementApi } from '../services/api';
import {
  ConfirmDialog,
  DataTable,
  ErrorBanner,
  LoadingState,
  Modal,
  SearchBar,
  StatusBadge,
} from '../components/common/UI';

export default function ProcurementPage() {
  const { user, selectedFacility } = useAuth();
  const [recommendations, setRecommendations] = useState([]);
  const [orders, setOrders] = useState([]);
  const [suppliers, setSuppliers] = useState([]);
  const [facilities, setFacilities] = useState([]);
  const [medicines, setMedicines] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('ALL');

  const [createOpen, setCreateOpen] = useState(false);
  const [form, setForm] = useState({
    facility_id: 'fac-a',
    medicine_id: 'med-04',
    supplier_id: 'sup-01',
    ordered_quantity: 50,
    reason: 'Replenishment against predicted stockout',
  });
  const [confirmPo, setConfirmPo] = useState(null); // { po, action }
  const [processing, setProcessing] = useState(false);

  const canManagePO = user?.role === 'ADMIN' || user?.role === 'PROCUREMENT_OFFICER';

  const loadData = async () => {
    setLoading(true);
    setError('');
    try {
      const [pData, fData, mData] = await Promise.all([
        procurementApi.list(selectedFacility),
        facilitiesApi.list(),
        medicinesApi.list(),
      ]);
      setRecommendations(pData.recommendations || []);
      setOrders(pData.purchase_orders || []);
      setSuppliers(pData.suppliers || []);
      setFacilities(fData.facilities || []);
      setMedicines(mData.medicines || []);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to load procurement module.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [selectedFacility]);

  const filteredOrders = useMemo(() => {
    const q = search.toLowerCase();
    return orders.filter((po) => {
      if (statusFilter !== 'ALL' && po.status !== statusFilter) return false;
      if (!q) return true;
      return (
        po.po_number.toLowerCase().includes(q) ||
        po.medicine_name.toLowerCase().includes(q) ||
        po.facility_name.toLowerCase().includes(q) ||
        po.supplier_name.toLowerCase().includes(q)
      );
    });
  }, [orders, search, statusFilter]);

  const handleCreateFromRec = async (rec) => {
    setProcessing(true);
    setError('');
    try {
      await procurementApi.createOrder({
        facility_id: rec.facility_id,
        medicine_id: rec.medicine_id,
        supplier_id: rec.suggested_supplier_id,
        ordered_quantity: rec.recommended_purchase_quantity,
        reason: rec.rationale,
        submit_for_approval: true,
      });
      await loadData();
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to create purchase order.');
    } finally {
      setProcessing(false);
    }
  };

  const handleCreateCustom = async (e) => {
    e.preventDefault();
    setProcessing(true);
    setError('');
    try {
      await procurementApi.createOrder({
        ...form,
        ordered_quantity: Number(form.ordered_quantity),
        submit_for_approval: true,
      });
      setCreateOpen(false);
      await loadData();
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to create purchase order.');
    } finally {
      setProcessing(false);
    }
  };

  const executePoAction = async () => {
    if (!confirmPo) return;
    setProcessing(true);
    setError('');
    try {
      await procurementApi.actOnOrder(confirmPo.po.id, confirmPo.action, {});
      setConfirmPo(null);
      await loadData();
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to update purchase order.');
    } finally {
      setProcessing(false);
    }
  };

  const poColumns = [
    { key: 'po_number', label: 'PO Number', render: (po) => <span className="font-semibold text-[#174D3A]">{po.po_number}</span> },
    { key: 'facility_code', label: 'Facility' },
    {
      key: 'medicine_name',
      label: 'Medicine & Supplier',
      render: (po) => (
        <div>
          <p className="font-semibold text-[#25312B]">{po.medicine_name}</p>
          <p className="text-[11px] text-[#77827B]">{po.supplier_name}</p>
        </div>
      ),
    },
    { key: 'ordered_quantity', label: 'Ordered / Rec.', render: (po) => <span className="font-bold tabular-nums">{po.ordered_quantity} / {po.received_quantity} {po.unit_of_measurement}</span> },
    { key: 'total_estimated_cost', label: 'Est. Cost', render: (po) => <span className="tabular-nums font-medium">${Number(po.total_estimated_cost).toFixed(2)}</span> },
    { key: 'expected_delivery_date', label: 'Expected Delivery' },
    { key: 'status', label: 'Status', render: (po) => <StatusBadge status={po.status} size="xs" /> },
    {
      key: 'actions',
      label: 'Actions',
      render: (po) =>
        canManagePO ? (
          <div className="flex items-center gap-1.5 flex-wrap">
            {['Recommended', 'Pending Approval'].includes(po.status) && (
              <>
                <button
                  type="button"
                  onClick={() => setConfirmPo({ po, action: 'approve' })}
                  className="inline-flex items-center gap-1 px-2 py-1 rounded bg-[#174D3A] text-white text-xs font-medium"
                >
                  <CheckCircle2 className="w-3 h-3" /> Approve
                </button>
                <button
                  type="button"
                  onClick={() => setConfirmPo({ po, action: 'reject' })}
                  className="inline-flex items-center gap-1 px-2 py-1 rounded bg-[#FDECEC] text-[#D9534F] text-xs font-medium"
                >
                  <XCircle className="w-3 h-3" /> Reject
                </button>
              </>
            )}
            {po.status === 'Approved' && (
              <button
                type="button"
                onClick={() => setConfirmPo({ po, action: 'order' })}
                className="inline-flex items-center gap-1 px-2 py-1 rounded border border-[#299D78] text-[#174D3A] text-xs font-medium"
              >
                <Truck className="w-3 h-3" /> Place Order
              </button>
            )}
            {['Approved', 'Ordered'].includes(po.status) && (
              <button
                type="button"
                onClick={() => setConfirmPo({ po, action: 'receive' })}
                className="inline-flex items-center gap-1 px-2 py-1 rounded bg-[#1D7B5C] text-white text-xs font-medium hover:bg-[#17644b]"
              >
                <PackageCheck className="w-3 h-3" /> Record Received
              </button>
            )}
          </div>
        ) : (
          <span className="text-xs text-[#77827B]">View only</span>
        ),
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-[#25312B]">Intelligent Procurement Planning</h1>
          <p className="text-xs text-[#77827B] mt-0.5">
            Balances external supplier orders against existing stock, open POs, and feasible timely redistributions.
          </p>
        </div>
        {canManagePO && (
          <button
            type="button"
            onClick={() => setCreateOpen(true)}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#174D3A] hover:bg-[#123d2e] text-white text-xs font-semibold"
          >
            <Plus className="w-4 h-4" /> Create Purchase Order
          </button>
        )}
      </div>

      <ErrorBanner message={error} onDismiss={() => setError('')} />

      {/* Recommendations */}
      <div className="space-y-3">
        <h2 className="text-sm font-bold uppercase tracking-wider text-[#68756E]">
          AI Procurement & Redistribution Trade-Off Analysis ({recommendations.length})
        </h2>
        {loading ? (
          <LoadingState />
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {recommendations.slice(0, 8).map((rec) => (
              <div key={rec.id} className="bg-white border border-[#E5EBE6] rounded-xl p-5 shadow-card space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2 mb-1">
                      <StatusBadge status={rec.risk_category} size="xs" />
                      <span className="text-[11px] font-semibold text-[#174D3A] bg-[#DCECE3] px-2 py-0.5 rounded-full">
                        {rec.decision_type.replace(/_/g, ' ')}
                      </span>
                    </div>
                    <h3 className="text-sm font-bold text-[#25312B]">
                      {rec.medicine_name} — {rec.facility_name}
                    </h3>
                  </div>
                  {canManagePO && rec.recommended_purchase_quantity > 0 && (
                    <button
                      type="button"
                      disabled={processing}
                      onClick={() => handleCreateFromRec(rec)}
                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-[#174D3A] text-white text-xs font-semibold shrink-0 hover:bg-[#123d2e]"
                    >
                      <ShoppingCart className="w-3.5 h-3.5" /> Create PO ({rec.recommended_purchase_quantity})
                    </button>
                  )}
                </div>

                <p className="text-xs text-[#68756E] leading-relaxed">{rec.rationale}</p>

                <div className="grid grid-cols-3 sm:grid-cols-6 gap-2 pt-2 border-t border-[#E5EBE6] text-[11px]">
                  <div><span className="text-[#77827B] block">Stock</span><strong>{rec.current_stock}</strong></div>
                  <div><span className="text-[#77827B] block">ADC</span><strong>{rec.average_daily_consumption}/d</strong></div>
                  <div><span className="text-[#77827B] block">Lead Time</span><strong>{rec.supplier_lead_time_days}d</strong></div>
                  <div><span className="text-[#77827B] block">Redist.</span><strong>{rec.redistributable_quantity}</strong></div>
                  <div><span className="text-[#77827B] block">Rec. PO Qty</span><strong className="text-[#174D3A]">{rec.recommended_purchase_quantity}</strong></div>
                  <div><span className="text-[#77827B] block">Est. Cost</span><strong>${rec.estimated_cost.toFixed(0)}</strong></div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Purchase Orders Table */}
      <div className="space-y-3 pt-2">
        <h2 className="text-sm font-bold uppercase tracking-wider text-[#68756E]">
          Purchase Orders ({orders.length})
        </h2>
        <div className="flex flex-wrap items-center gap-3">
          <SearchBar value={search} onChange={setSearch} placeholder="Search PO number, medicine, facility, or supplier..." />
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-3 py-2 text-sm bg-white border border-[#E5EBE6] rounded-lg"
          >
            <option value="ALL">All PO Statuses</option>
            <option value="Recommended">Recommended</option>
            <option value="Pending Approval">Pending Approval</option>
            <option value="Approved">Approved</option>
            <option value="Ordered">Ordered</option>
            <option value="Received">Received</option>
            <option value="Rejected">Rejected</option>
          </select>
        </div>
        <DataTable columns={poColumns} rows={filteredOrders} />
      </div>

      {/* Custom PO Modal */}
      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Create Purchase Order">
        <form onSubmit={handleCreateCustom} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold mb-1">Facility</label>
              <select value={form.facility_id} onChange={(e) => setForm({ ...form, facility_id: e.target.value })} className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg">
                {facilities.map((f) => <option key={f.id} value={f.id}>{f.code} — {f.name}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Medicine</label>
              <select value={form.medicine_id} onChange={(e) => setForm({ ...form, medicine_id: e.target.value })} className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg">
                {medicines.map((m) => <option key={m.id} value={m.id}>{m.medicine_code} — {m.name}</option>)}
              </select>
            </div>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold mb-1">Supplier</label>
              <select value={form.supplier_id} onChange={(e) => setForm({ ...form, supplier_id: e.target.value })} className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg">
                {suppliers.map((s) => <option key={s.id} value={s.id}>{s.name} ({s.average_lead_time_days}d lead)</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Order Quantity</label>
              <input type="number" min="1" required value={form.ordered_quantity} onChange={(e) => setForm({ ...form, ordered_quantity: e.target.value })} className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg" />
            </div>
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Justification</label>
            <textarea rows={2} required value={form.reason} onChange={(e) => setForm({ ...form, reason: e.target.value })} className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg" />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setCreateOpen(false)} className="px-4 py-2 text-xs font-semibold border border-[#E5EBE6] rounded-lg">Cancel</button>
            <button type="submit" disabled={processing} className="px-4 py-2 text-xs font-semibold bg-[#174D3A] text-white rounded-lg">Create Purchase Order</button>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        open={Boolean(confirmPo)}
        onClose={() => setConfirmPo(null)}
        onConfirm={executePoAction}
        title={`Confirm PO ${confirmPo?.action?.toUpperCase()}`}
        message={
          confirmPo?.action === 'receive'
            ? `Record receipt of ${confirmPo.po.ordered_quantity} ${confirmPo.po.unit_of_measurement} of ${confirmPo.po.medicine_name} for ${confirmPo.po.facility_name}? This will add a new batch and update facility inventory.`
            : `Proceed with '${confirmPo?.action}' on Purchase Order ${confirmPo?.po?.po_number}?`
        }
        confirmLabel="Confirm"
        danger={confirmPo?.action === 'reject'}
        loading={processing}
      />
    </div>
  );
}

