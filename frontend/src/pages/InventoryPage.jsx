import React, { useEffect, useMemo, useState } from 'react';
import {
  History,
  MinusCircle,
  PackagePlus,
  Plus,
  SlidersHorizontal,
} from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { facilitiesApi, inventoryApi, medicinesApi } from '../services/api';
import {
  DataTable,
  ErrorBanner,
  LoadingState,
  Modal,
  SearchBar,
  StatusBadge,
} from '../components/common/UI';

export default function InventoryPage() {
  const { user, selectedFacility } = useAuth();
  const [tab, setTab] = useState('stock');
  const [rows, setRows] = useState([]);
  const [transactions, setTransactions] = useState([]);
  const [facilities, setFacilities] = useState([]);
  const [medicines, setMedicines] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [sortKey, setSortKey] = useState('available_quantity');
  const [sortDir, setSortDir] = useState('asc');

  // Action Modals
  const [modalMode, setModalMode] = useState(null); // 'add' | 'consume' | 'adjust' | 'update' | 'batches'
  const [activeRow, setActiveRow] = useState(null);
  const [form, setForm] = useState({});
  const [submitting, setSubmitting] = useState(false);

  const canModifyRow = (facId) =>
    user?.role === 'ADMIN' ||
    (user?.role === 'FACILITY_MANAGER' && user?.assigned_facility_id === facId);

  const loadData = async () => {
    setLoading(true);
    setError('');
    try {
      const [invData, facData, medData] = await Promise.all([
        inventoryApi.list(selectedFacility),
        facilitiesApi.list(),
        medicinesApi.list(),
      ]);
      setRows(invData.inventory || []);
      setTransactions(invData.transactions || []);
      setFacilities(facData.facilities || []);
      setMedicines(medData.medicines || []);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to load inventory.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [selectedFacility]);

  const filtered = useMemo(() => {
    const q = search.toLowerCase();
    return rows
      .filter((r) => {
        if (statusFilter !== 'ALL' && r.stock_status !== statusFilter) return false;
        if (!q) return true;
        return (
          r.medicine_name.toLowerCase().includes(q) ||
          r.medicine_code.toLowerCase().includes(q) ||
          r.facility_name.toLowerCase().includes(q) ||
          r.nearest_batch_number.toLowerCase().includes(q)
        );
      })
      .sort((a, b) => {
        const va = a[sortKey] ?? '';
        const vb = b[sortKey] ?? '';
        if (typeof va === 'number' && typeof vb === 'number') {
          return sortDir === 'asc' ? va - vb : vb - va;
        }
        return sortDir === 'asc'
          ? String(va).localeCompare(String(vb))
          : String(vb).localeCompare(String(va));
      });
  }, [rows, search, statusFilter, sortKey, sortDir]);

  const handleSort = (key) => {
    if (sortKey === key) setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'));
    else {
      setSortKey(key);
      setSortDir('asc');
    }
  };

  const openModal = (mode, row = null) => {
    setActiveRow(row);
    setError('');
    const defaultFac =
      row?.facility_id ||
      (user?.role === 'FACILITY_MANAGER' ? user.assigned_facility_id : facilities[0]?.id || 'fac-a');
    const defaultMed = row?.medicine_id || medicines[0]?.id || 'med-01';
    const nextExp = new Date(Date.now() + 180 * 86400000).toISOString().slice(0, 10);

    if (mode === 'add') {
      setForm({
        facility_id: defaultFac,
        medicine_id: defaultMed,
        batch_number: `B-${Math.floor(1000 + Math.random() * 9000)}`,
        quantity: 20,
        expiry_date: nextExp,
        reason: 'Incoming stock delivery',
      });
    } else if (mode === 'consume') {
      setForm({
        facility_id: defaultFac,
        medicine_id: defaultMed,
        quantity: 1,
        notes: 'Routine ward dispensation',
      });
    } else if (mode === 'adjust') {
      setForm({
        facility_id: defaultFac,
        medicine_id: defaultMed,
        quantity_delta: 0,
        reason: '',
      });
    } else if (mode === 'update') {
      setForm({
        facility_id: defaultFac,
        medicine_id: defaultMed,
        new_physical_quantity: row?.physical_quantity ?? 0,
        reason: 'Physical cycle count reconciliation',
      });
    }
    setModalMode(mode);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setError('');
    try {
      if (modalMode === 'add') {
        await inventoryApi.addStock({
          ...form,
          quantity: Number(form.quantity),
        });
      } else if (modalMode === 'consume') {
        await inventoryApi.consume({
          ...form,
          quantity: Number(form.quantity),
        });
      } else if (modalMode === 'adjust') {
        await inventoryApi.adjust({
          ...form,
          quantity_delta: Number(form.quantity_delta),
        });
      } else if (modalMode === 'update') {
        await inventoryApi.updateStock({
          ...form,
          new_physical_quantity: Number(form.new_physical_quantity),
        });
      }
      setModalMode(null);
      await loadData();
    } catch (err) {
      setError(err.response?.data?.detail || 'Inventory operation failed.');
    } finally {
      setSubmitting(false);
    }
  };

  const columns = [
    { key: 'facility_code', label: 'Facility', sortable: true, render: (r) => <span className="font-medium text-[#174D3A]">{r.facility_code}</span> },
    {
      key: 'medicine_name',
      label: 'Medicine',
      sortable: true,
      render: (r) => (
        <div>
          <p className="font-semibold text-[#25312B]">{r.medicine_name}</p>
          <p className="text-[11px] text-[#77827B]">{r.medicine_code} · {r.category}</p>
        </div>
      ),
    },
    { key: 'physical_quantity', label: 'Physical', sortable: true, render: (r) => <span className="tabular-nums">{r.physical_quantity} {r.unit_of_measurement}</span> },
    { key: 'reserved_quantity', label: 'Reserved', sortable: true, render: (r) => <span className="tabular-nums text-[#B8741B]">{r.reserved_quantity}</span> },
    {
      key: 'available_quantity',
      label: 'Available',
      sortable: true,
      render: (r) => <span className="font-bold tabular-nums text-[#25312B]">{r.available_quantity}</span>,
    },
    { key: 'nearest_batch_number', label: 'Next FEFO Batch', sortable: true },
    { key: 'nearest_expiry_date', label: 'Nearest Expiry', sortable: true, render: (r) => r.nearest_expiry_date || '—' },
    { key: 'stock_status', label: 'Status', sortable: true, render: (r) => <StatusBadge status={r.stock_status} size="xs" /> },
    {
      key: 'actions',
      label: 'Actions',
      render: (r) => (
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => openModal('batches', r)}
            className="px-2 py-1 text-xs rounded border border-[#E5EBE6] hover:bg-[#F5F8F5] text-[#25312B]"
          >
            Batches ({r.batches?.length || 0})
          </button>
          {canModifyRow(r.facility_id) && (
            <>
              <button
                type="button"
                onClick={() => openModal('consume', r)}
                className="px-2 py-1 text-xs rounded border border-[#E5EBE6] hover:bg-[#FDF4E7] text-[#B8741B]"
                title="Record Consumption"
              >
                Consume
              </button>
              <button
                type="button"
                onClick={() => openModal('update', r)}
                className="px-2 py-1 text-xs rounded border border-[#E5EBE6] hover:bg-[#DCECE3] text-[#174D3A]"
                title="Update / Reconcile Stock"
              >
                Update
              </button>
            </>
          )}
        </div>
      ),
    },
  ];

  const txColumns = [
    { key: 'created_at', label: 'Timestamp', render: (t) => <span className="text-xs text-[#68756E]">{new Date(t.created_at).toLocaleString()}</span> },
    { key: 'facility_code', label: 'Facility' },
    { key: 'medicine_name', label: 'Medicine', render: (t) => <span className="font-medium">{t.medicine_name}</span> },
    { key: 'transaction_type', label: 'Type', render: (t) => <StatusBadge status={t.transaction_type} size="xs" /> },
    {
      key: 'quantity_delta',
      label: 'Delta',
      render: (t) => (
        <span className={`font-bold tabular-nums ${t.quantity_delta >= 0 ? 'text-[#299D78]' : 'text-[#D9534F]'}`}>
          {t.quantity_delta >= 0 ? `+${t.quantity_delta}` : t.quantity_delta}
        </span>
      ),
    },
    { key: 'quantity_before', label: 'Before → After', render: (t) => <span className="tabular-nums text-xs">{t.quantity_before} → {t.quantity_after}</span> },
    { key: 'reason', label: 'Reason', render: (t) => <span className="text-xs text-[#68756E]">{t.reason}</span> },
    { key: 'performed_by_name', label: 'Actor', render: (t) => <span className="text-xs">{t.performed_by_name || 'System'}</span> },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-[#25312B]">Inventory Management</h1>
          <p className="text-xs text-[#77827B] mt-0.5">
            Available Stock = Physical Stock - Reserved Stock. Consumption follows strict FEFO batch allocation.
          </p>
        </div>
        {user?.role !== 'PROCUREMENT_OFFICER' && (
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => openModal('add')}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-[#174D3A] hover:bg-[#123d2e] text-white text-xs font-semibold"
            >
              <Plus className="w-4 h-4" /> Add / Incoming Stock
            </button>
            <button
              type="button"
              onClick={() => openModal('consume')}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-[#E5EBE6] bg-white hover:bg-[#F5F8F5] text-[#25312B] text-xs font-semibold"
            >
              <MinusCircle className="w-4 h-4 text-[#E8A34B]" /> Record Consumption
            </button>
            <button
              type="button"
              onClick={() => openModal('adjust')}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-[#E5EBE6] bg-white hover:bg-[#F5F8F5] text-[#25312B] text-xs font-semibold"
            >
              <SlidersHorizontal className="w-4 h-4 text-[#299D78]" /> Adjust Stock
            </button>
          </div>
        )}
      </div>

      <ErrorBanner message={error} onDismiss={() => setError('')} />

      {/* Tabs */}
      <div className="flex items-center gap-2 border-b border-[#E5EBE6]">
        <button
          type="button"
          onClick={() => setTab('stock')}
          className={`inline-flex items-center gap-1.5 px-4 py-2.5 text-xs font-semibold border-b-2 transition-colors ${
            tab === 'stock' ? 'border-[#174D3A] text-[#174D3A]' : 'border-transparent text-[#68756E]'
          }`}
        >
          <PackagePlus className="w-4 h-4" /> Current Inventory ({rows.length})
        </button>
        <button
          type="button"
          onClick={() => setTab('history')}
          className={`inline-flex items-center gap-1.5 px-4 py-2.5 text-xs font-semibold border-b-2 transition-colors ${
            tab === 'history' ? 'border-[#174D3A] text-[#174D3A]' : 'border-transparent text-[#68756E]'
          }`}
        >
          <History className="w-4 h-4" /> Inventory Ledger ({transactions.length})
        </button>
      </div>

      {loading ? (
        <LoadingState />
      ) : tab === 'stock' ? (
        <>
          <div className="flex flex-wrap items-center gap-3">
            <SearchBar value={search} onChange={setSearch} placeholder="Search medicine, code, facility, or batch..." />
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="px-3 py-2 text-sm bg-white border border-[#E5EBE6] rounded-lg text-[#25312B]"
            >
              <option value="ALL">All Stock Statuses</option>
              <option value="Healthy Stock">Healthy Stock</option>
              <option value="Low Stock">Low Stock</option>
              <option value="Critical Stock">Critical Stock</option>
              <option value="Out of Stock">Out of Stock</option>
            </select>
          </div>
          <DataTable
            columns={columns}
            rows={filtered}
            sortKey={sortKey}
            sortDir={sortDir}
            onSort={handleSort}
          />
        </>
      ) : (
        <DataTable columns={txColumns} rows={transactions} emptyTitle="No transactions recorded yet" />
      )}

      {/* Action Modal */}
      <Modal
        open={Boolean(modalMode && modalMode !== 'batches')}
        onClose={() => setModalMode(null)}
        title={
          modalMode === 'add'
            ? 'Add / Record Incoming Stock'
            : modalMode === 'consume'
            ? 'Record Medicine Consumption (FEFO)'
            : modalMode === 'adjust'
            ? 'Adjust Inventory Stock'
            : 'Update Physical Stock Count'
        }
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold mb-1">Facility</label>
              <select
                value={form.facility_id || ''}
                disabled={user?.role === 'FACILITY_MANAGER'}
                onChange={(e) => setForm({ ...form, facility_id: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg"
              >
                {facilities.map((f) => (
                  <option key={f.id} value={f.id}>{f.code} — {f.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Medicine</label>
              <select
                value={form.medicine_id || ''}
                onChange={(e) => setForm({ ...form, medicine_id: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg"
              >
                {medicines.map((m) => (
                  <option key={m.id} value={m.id}>{m.medicine_code} — {m.name}</option>
                ))}
              </select>
            </div>
          </div>

          {modalMode === 'add' && (
            <>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div>
                  <label className="block text-xs font-semibold mb-1">Batch Number</label>
                  <input
                    required
                    value={form.batch_number || ''}
                    onChange={(e) => setForm({ ...form, batch_number: e.target.value })}
                    className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">Quantity</label>
                  <input
                    type="number"
                    min="1"
                    required
                    value={form.quantity || 1}
                    onChange={(e) => setForm({ ...form, quantity: e.target.value })}
                    className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">Expiry Date</label>
                  <input
                    type="date"
                    required
                    value={form.expiry_date || ''}
                    onChange={(e) => setForm({ ...form, expiry_date: e.target.value })}
                    className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Reason / Source Reference</label>
                <input
                  required
                  value={form.reason || ''}
                  onChange={(e) => setForm({ ...form, reason: e.target.value })}
                  className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg"
                />
              </div>
            </>
          )}

          {modalMode === 'consume' && (
            <>
              <div>
                <label className="block text-xs font-semibold mb-1">Quantity Consumed</label>
                <input
                  type="number"
                  min="1"
                  required
                  value={form.quantity || 1}
                  onChange={(e) => setForm({ ...form, quantity: e.target.value })}
                  className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Clinical Notes</label>
                <input
                  required
                  value={form.notes || ''}
                  onChange={(e) => setForm({ ...form, notes: e.target.value })}
                  className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg"
                />
              </div>
            </>
          )}

          {modalMode === 'adjust' && (
            <>
              <div>
                <label className="block text-xs font-semibold mb-1">Quantity Delta (+ to add, - to deduct)</label>
                <input
                  type="number"
                  required
                  value={form.quantity_delta ?? 0}
                  onChange={(e) => setForm({ ...form, quantity_delta: e.target.value })}
                  className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Mandatory Adjustment Reason</label>
                <input
                  required
                  minLength={3}
                  placeholder="e.g., Audit reconciliation, damaged vial write-off"
                  value={form.reason || ''}
                  onChange={(e) => setForm({ ...form, reason: e.target.value })}
                  className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg"
                />
              </div>
            </>
          )}

          {modalMode === 'update' && (
            <>
              <div>
                <label className="block text-xs font-semibold mb-1">New Physical Stock Count</label>
                <input
                  type="number"
                  min="0"
                  required
                  value={form.new_physical_quantity ?? 0}
                  onChange={(e) => setForm({ ...form, new_physical_quantity: e.target.value })}
                  className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Mandatory Reason</label>
                <input
                  required
                  minLength={3}
                  value={form.reason || ''}
                  onChange={(e) => setForm({ ...form, reason: e.target.value })}
                  className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg"
                />
              </div>
            </>
          )}

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setModalMode(null)}
              className="px-4 py-2 text-xs font-semibold rounded-lg border border-[#E5EBE6]"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="px-4 py-2 text-xs font-semibold rounded-lg bg-[#174D3A] text-white disabled:opacity-60"
            >
              {submitting ? 'Saving...' : 'Save Transaction'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Batch Breakdown Modal */}
      <Modal
        open={modalMode === 'batches' && Boolean(activeRow)}
        onClose={() => setModalMode(null)}
        title={`Batch Breakdown — ${activeRow?.medicine_name}`}
        subtitle={`${activeRow?.facility_name} · FEFO Order (Earliest Expiry First)`}
      >
        <div className="space-y-3">
          {activeRow?.batches?.length ? (
            activeRow.batches.map((b) => (
              <div key={b.id} className="p-3 rounded-lg border border-[#E5EBE6] bg-[#F5F8F5] flex items-center justify-between">
                <div>
                  <p className="text-sm font-semibold text-[#25312B]">{b.batch_number}</p>
                  <p className="text-xs text-[#77827B]">Expires: {b.expiry_date} · Received: {b.received_date}</p>
                </div>
                <div className="text-right">
                  <p className="text-sm font-bold text-[#174D3A]">{b.quantity} units</p>
                  <p className="text-[11px] text-[#77827B]">Reserved: {b.reserved_quantity}</p>
                </div>
              </div>
            ))
          ) : (
            <p className="text-sm text-[#77827B]">No active batches with remaining stock.</p>
          )}
        </div>
      </Modal>
    </div>
  );
}

