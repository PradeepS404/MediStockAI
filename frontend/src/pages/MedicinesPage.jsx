import React, { useEffect, useMemo, useState } from 'react';
import { Edit3, Eye, Plus } from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { medicinesApi } from '../services/api';
import {
  DataTable,
  ErrorBanner,
  LoadingState,
  Modal,
  SearchBar,
  StatusBadge,
} from '../components/common/UI';

const EMPTY_MED = {
  medicine_code: '',
  name: '',
  generic_name: '',
  category: 'Antibiotics',
  dosage: 'Tablet',
  strength: '500mg',
  unit_of_measurement: 'Packs',
  manufacturer: '',
  minimum_stock_level: 15,
  safety_stock_level: 25,
  unit_cost: 10.0,
  default_lead_time_days: 5,
  description: '',
  status: 'active',
};

export default function MedicinesPage() {
  const { user } = useAuth();
  const [medicines, setMedicines] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [catFilter, setCatFilter] = useState('ALL');
  const [sortKey, setSortKey] = useState('medicine_code');
  const [sortDir, setSortDir] = useState('asc');

  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState(EMPTY_MED);
  const [saving, setSaving] = useState(false);
  const [detailMed, setDetailMed] = useState(null);

  const isAdmin = user?.role === 'ADMIN';

  const loadMedicines = async () => {
    setLoading(true);
    setError('');
    try {
      const d = await medicinesApi.list();
      setMedicines(d.medicines || []);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to load medicines.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadMedicines();
  }, []);

  const categories = useMemo(
    () => Array.from(new Set(medicines.map((m) => m.category))).sort(),
    [medicines]
  );

  const filtered = useMemo(() => {
    const q = search.toLowerCase();
    return medicines
      .filter((m) => {
        if (catFilter !== 'ALL' && m.category !== catFilter) return false;
        if (!q) return true;
        return (
          m.name.toLowerCase().includes(q) ||
          m.generic_name.toLowerCase().includes(q) ||
          m.medicine_code.toLowerCase().includes(q) ||
          m.manufacturer.toLowerCase().includes(q)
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
  }, [medicines, search, catFilter, sortKey, sortDir]);

  const handleSort = (key) => {
    if (sortKey === key) setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'));
    else {
      setSortKey(key);
      setSortDir('asc');
    }
  };

  const openCreate = () => {
    setEditing(null);
    setForm({ ...EMPTY_MED, medicine_code: `MED-${String(medicines.length + 1).padStart(3, '0')}` });
    setFormOpen(true);
  };

  const openEdit = (m) => {
    setEditing(m);
    setForm({ ...m });
    setFormOpen(true);
  };

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError('');
    try {
      const payload = {
        ...form,
        minimum_stock_level: Number(form.minimum_stock_level),
        safety_stock_level: Number(form.safety_stock_level),
        unit_cost: Number(form.unit_cost),
        default_lead_time_days: Number(form.default_lead_time_days),
      };
      if (editing) {
        await medicinesApi.update(editing.id, payload);
      } else {
        await medicinesApi.create(payload);
      }
      setFormOpen(false);
      await loadMedicines();
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to save medicine.');
    } finally {
      setSaving(false);
    }
  };

  const columns = [
    { key: 'medicine_code', label: 'ID', sortable: true, render: (m) => <span className="font-semibold text-[#174D3A]">{m.medicine_code}</span> },
    {
      key: 'name',
      label: 'Medicine / Generic',
      sortable: true,
      render: (m) => (
        <div>
          <p className="font-semibold text-[#25312B]">{m.name}</p>
          <p className="text-[11px] text-[#77827B]">{m.generic_name} · {m.dosage} {m.strength}</p>
        </div>
      ),
    },
    { key: 'category', label: 'Category', sortable: true },
    { key: 'safety_stock_level', label: 'Min / Safety', sortable: true, render: (m) => <span className="tabular-nums text-xs">{m.minimum_stock_level} / {m.safety_stock_level} {m.unit_of_measurement}</span> },
    { key: 'total_network_available', label: 'Network Available', sortable: true, render: (m) => <span className="font-bold tabular-nums">{m.total_network_available} {m.unit_of_measurement}</span> },
    { key: 'status', label: 'Status', sortable: true, render: (m) => <StatusBadge status={m.status} size="xs" /> },
    {
      key: 'actions',
      label: 'Actions',
      render: (m) => (
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => setDetailMed(m)}
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-[#E5EBE6] text-xs hover:bg-[#F5F8F5]"
          >
            <Eye className="w-3.5 h-3.5" /> Availability
          </button>
          {isAdmin && (
            <button
              type="button"
              onClick={() => openEdit(m)}
              className="p-1.5 rounded border border-[#E5EBE6] text-[#68756E] hover:text-[#174D3A]"
              title="Edit Medicine"
            >
              <Edit3 className="w-3.5 h-3.5" />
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
          <h1 className="text-2xl font-bold text-[#25312B]">Medicine Master Catalog</h1>
          <p className="text-xs text-[#77827B] mt-0.5">
            Centralized formulary with unique identifiers, safety thresholds, and multi-facility availability.
          </p>
        </div>
        {isAdmin && (
          <button
            type="button"
            onClick={openCreate}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#174D3A] hover:bg-[#123d2e] text-white text-xs font-semibold"
          >
            <Plus className="w-4 h-4" /> Add Medicine
          </button>
        )}
      </div>

      <ErrorBanner message={error} onDismiss={() => setError('')} />

      <div className="flex flex-wrap items-center gap-3">
        <SearchBar value={search} onChange={setSearch} placeholder="Search medicine name, generic, code, or manufacturer..." />
        <select
          value={catFilter}
          onChange={(e) => setCatFilter(e.target.value)}
          className="px-3 py-2 text-sm bg-white border border-[#E5EBE6] rounded-lg"
        >
          <option value="ALL">All Categories</option>
          {categories.map((c) => (
            <option key={c} value={c}>{c}</option>
          ))}
        </select>
      </div>

      {loading ? (
        <LoadingState />
      ) : (
        <DataTable columns={columns} rows={filtered} sortKey={sortKey} sortDir={sortDir} onSort={handleSort} />
      )}

      {/* Add/Edit Medicine Modal */}
      <Modal
        open={formOpen}
        onClose={() => setFormOpen(false)}
        title={editing ? `Edit Medicine — ${editing.medicine_code}` : 'Add New Medicine'}
      >
        <form onSubmit={handleSave} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold mb-1">Unique Medicine ID</label>
              <input
                required
                disabled={Boolean(editing)}
                value={form.medicine_code}
                onChange={(e) => setForm({ ...form, medicine_code: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg disabled:bg-[#F5F8F5]"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Category</label>
              <input
                required
                value={form.category}
                onChange={(e) => setForm({ ...form, category: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg"
              />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold mb-1">Medicine Name</label>
              <input
                required
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Generic Name</label>
              <input
                required
                value={form.generic_name}
                onChange={(e) => setForm({ ...form, generic_name: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg"
              />
            </div>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-semibold mb-1">Dosage Form</label>
              <input required value={form.dosage} onChange={(e) => setForm({ ...form, dosage: e.target.value })} className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg" />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Strength</label>
              <input required value={form.strength} onChange={(e) => setForm({ ...form, strength: e.target.value })} className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg" />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Unit</label>
              <input required value={form.unit_of_measurement} onChange={(e) => setForm({ ...form, unit_of_measurement: e.target.value })} className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg" />
            </div>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <div>
              <label className="block text-xs font-semibold mb-1">Min Stock</label>
              <input type="number" min="0" required value={form.minimum_stock_level} onChange={(e) => setForm({ ...form, minimum_stock_level: e.target.value })} className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg" />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Safety Stock</label>
              <input type="number" min="0" required value={form.safety_stock_level} onChange={(e) => setForm({ ...form, safety_stock_level: e.target.value })} className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg" />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Unit Cost ($)</label>
              <input type="number" step="0.01" min="0" required value={form.unit_cost} onChange={(e) => setForm({ ...form, unit_cost: e.target.value })} className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg" />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Lead Time (d)</label>
              <input type="number" min="1" required value={form.default_lead_time_days} onChange={(e) => setForm({ ...form, default_lead_time_days: e.target.value })} className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg" />
            </div>
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Manufacturer</label>
            <input required value={form.manufacturer} onChange={(e) => setForm({ ...form, manufacturer: e.target.value })} className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg" />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Clinical Description</label>
            <textarea rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg" />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setFormOpen(false)} className="px-4 py-2 text-xs font-semibold border border-[#E5EBE6] rounded-lg">Cancel</button>
            <button type="submit" disabled={saving} className="px-4 py-2 text-xs font-semibold bg-[#174D3A] text-white rounded-lg">{saving ? 'Saving...' : 'Save Medicine'}</button>
          </div>
        </form>
      </Modal>

      {/* Medicine Details & Network Stock Modal */}
      <Modal
        open={Boolean(detailMed)}
        onClose={() => setDetailMed(null)}
        title={detailMed?.name}
        subtitle={`${detailMed?.medicine_code} · ${detailMed?.generic_name} (${detailMed?.strength} ${detailMed?.dosage})`}
      >
        {detailMed && (
          <div className="space-y-4">
            <p className="text-xs text-[#68756E] leading-relaxed">{detailMed.description}</p>
            <div className="grid grid-cols-2 gap-3 text-xs bg-[#F5F8F5] p-3 rounded-lg border border-[#E5EBE6]">
              <div><span className="text-[#77827B]">Manufacturer:</span> <strong className="text-[#25312B]">{detailMed.manufacturer}</strong></div>
              <div><span className="text-[#77827B]">Unit Cost:</span> <strong className="text-[#25312B]">${detailMed.unit_cost}</strong></div>
              <div><span className="text-[#77827B]">Min / Safety:</span> <strong className="text-[#25312B]">{detailMed.minimum_stock_level} / {detailMed.safety_stock_level} {detailMed.unit_of_measurement}</strong></div>
              <div><span className="text-[#77827B]">Lead Time:</span> <strong className="text-[#25312B]">{detailMed.default_lead_time_days} days</strong></div>
            </div>
            <div>
              <h4 className="text-xs font-semibold uppercase tracking-wider text-[#68756E] mb-2">
                Availability Across Facilities
              </h4>
              <div className="border border-[#E5EBE6] rounded-lg divide-y divide-[#E5EBE6]">
                {detailMed.facility_availability?.map((fa) => (
                  <div key={fa.facility_id} className="px-4 py-2.5 flex items-center justify-between text-xs">
                    <span className="font-medium text-[#25312B]">{fa.facility_name}</span>
                    <div className="text-right tabular-nums">
                      <span className="font-bold text-[#174D3A]">{fa.available_quantity} {detailMed.unit_of_measurement}</span>
                      <span className="text-[#77827B] ml-2">(Phys: {fa.physical_quantity}, Resv: {fa.reserved_quantity})</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}

