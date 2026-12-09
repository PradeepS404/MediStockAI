import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Building2, Edit3, MapPin, Phone, Plus, Power } from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { facilitiesApi, inventoryApi } from '../services/api';
import {
  ConfirmDialog,
  ErrorBanner,
  LoadingState,
  Modal,
  SearchBar,
  StatusBadge,
} from '../components/common/UI';

const EMPTY_FAC = {
  code: '',
  name: '',
  facility_type: 'Primary Healthcare Centre',
  address: '',
  city: '',
  state: '',
  latitude: 12.9716,
  longitude: 77.5946,
  contact_phone: '',
  contact_email: '',
  manager_name: '',
  status: 'active',
};

export default function FacilitiesPage() {
  const { user, setFacilities: setGlobalFacilities } = useAuth();
  const navigate = useNavigate();
  const [facilities, setFacilities] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [typeFilter, setTypeFilter] = useState('ALL');
  const [sortBy, setSortBy] = useState('code');

  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState(EMPTY_FAC);
  const [saving, setSaving] = useState(false);

  const [profileFac, setProfileFac] = useState(null);
  const [profileInv, setProfileInv] = useState([]);
  const [toggleTarget, setToggleTarget] = useState(null);

  const isAdmin = user?.role === 'ADMIN';

  const loadFacilities = async () => {
    setLoading(true);
    setError('');
    try {
      const d = await facilitiesApi.list();
      setFacilities(d.facilities || []);
      setGlobalFacilities(d.facilities || []);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to load facilities.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadFacilities();
  }, []);

  const filtered = useMemo(() => {
    const q = search.toLowerCase();
    return facilities
      .filter((f) => {
        if (typeFilter !== 'ALL' && f.facility_type !== typeFilter) return false;
        if (!q) return true;
        return (
          f.name.toLowerCase().includes(q) ||
          f.code.toLowerCase().includes(q) ||
          f.city.toLowerCase().includes(q) ||
          (f.manager_name || '').toLowerCase().includes(q)
        );
      })
      .sort((a, b) => String(a[sortBy] || '').localeCompare(String(b[sortBy] || '')));
  }, [facilities, search, typeFilter, sortBy]);

  const openCreate = () => {
    setEditing(null);
    setForm(EMPTY_FAC);
    setFormOpen(true);
  };

  const openEdit = (fac) => {
    setEditing(fac);
    setForm({ ...fac });
    setFormOpen(true);
  };

  const openProfile = async (fac) => {
    setProfileFac(fac);
    try {
      const inv = await inventoryApi.list(fac.id);
      setProfileInv(inv.inventory || []);
    } catch {
      setProfileInv([]);
    }
  };

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError('');
    try {
      const payload = {
        ...form,
        latitude: Number(form.latitude),
        longitude: Number(form.longitude),
      };
      if (editing) {
        await facilitiesApi.update(editing.id, payload);
      } else {
        await facilitiesApi.create(payload);
      }
      setFormOpen(false);
      await loadFacilities();
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to save facility.');
    } finally {
      setSaving(false);
    }
  };

  const handleToggleStatus = async () => {
    if (!toggleTarget) return;
    setSaving(true);
    try {
      const nextStatus = toggleTarget.status === 'active' ? 'inactive' : 'active';
      await facilitiesApi.update(toggleTarget.id, { status: nextStatus });
      setToggleTarget(null);
      await loadFacilities();
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to update status.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-[#25312B]">Facility Management</h1>
          <p className="text-xs text-[#77827B] mt-0.5">
            Healthcare facility profiles, geolocation coordinates for transit calculation, and inventory summaries.
          </p>
        </div>
        {isAdmin && (
          <button
            type="button"
            onClick={openCreate}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#174D3A] hover:bg-[#123d2e] text-white text-xs font-semibold"
          >
            <Plus className="w-4 h-4" /> Add Facility
          </button>
        )}
      </div>

      <ErrorBanner message={error} onDismiss={() => setError('')} />

      <div className="flex flex-wrap items-center gap-3">
        <SearchBar value={search} onChange={setSearch} placeholder="Search facility name, code, city, or manager..." />
        <select
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value)}
          className="px-3 py-2 text-sm bg-white border border-[#E5EBE6] rounded-lg"
        >
          <option value="ALL">All Facility Types</option>
          <option value="Government Hospital">Government Hospital</option>
          <option value="District Medical Centre">District Medical Centre</option>
          <option value="Primary Healthcare Centre">Primary Healthcare Centre</option>
        </select>
        <select
          value={sortBy}
          onChange={(e) => setSortBy(e.target.value)}
          className="px-3 py-2 text-sm bg-white border border-[#E5EBE6] rounded-lg"
        >
          <option value="code">Sort by Code</option>
          <option value="name">Sort by Name</option>
          <option value="city">Sort by City</option>
        </select>
      </div>

      {loading ? (
        <LoadingState />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
          {filtered.map((f) => (
            <div key={f.id} className="bg-white border border-[#E5EBE6] rounded-xl p-5 shadow-card flex flex-col justify-between gap-4">
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2.5">
                    <div className="w-10 h-10 rounded-lg bg-[#DCECE3] text-[#174D3A] flex items-center justify-center shrink-0">
                      <Building2 className="w-5 h-5" />
                    </div>
                    <div>
                      <span className="text-[11px] font-bold text-[#299D78] uppercase tracking-wider">{f.code}</span>
                      <h3 className="text-sm font-bold text-[#25312B] leading-snug">{f.name}</h3>
                    </div>
                  </div>
                  <StatusBadge status={f.status} size="xs" />
                </div>

                <div className="mt-3 space-y-1.5 text-xs text-[#68756E]">
                  <p className="font-medium text-[#25312B]">{f.facility_type}</p>
                  <p className="flex items-center gap-1.5"><MapPin className="w-3.5 h-3.5 text-[#299D78]" /> {f.address}, {f.city}, {f.state}</p>
                  <p className="flex items-center gap-1.5"><Phone className="w-3.5 h-3.5 text-[#299D78]" /> {f.contact_phone || 'N/A'} · Mgr: {f.manager_name || 'Unassigned'}</p>
                  <p className="text-[11px] text-[#77827B]">Coords: {f.latitude}, {f.longitude}</p>
                </div>

                <div className="grid grid-cols-3 gap-2 mt-4 pt-4 border-t border-[#E5EBE6] text-center">
                  <div className="p-2 rounded-lg bg-[#F5F8F5]">
                    <p className="text-[10px] text-[#77827B]">Available</p>
                    <p className="text-sm font-bold text-[#174D3A] tabular-nums">{f.total_available_units}</p>
                  </div>
                  <div className="p-2 rounded-lg bg-[#F5F8F5]">
                    <p className="text-[10px] text-[#77827B]">Reserved</p>
                    <p className="text-sm font-bold text-[#B8741B] tabular-nums">{f.total_reserved_units}</p>
                  </div>
                  <div className="p-2 rounded-lg bg-[#FDECEC]">
                    <p className="text-[10px] text-[#D9534F]">Critical</p>
                    <p className="text-sm font-bold text-[#D9534F] tabular-nums">{f.critical_count}</p>
                  </div>
                </div>
              </div>

              <div className="flex items-center gap-2 pt-2 border-t border-[#E5EBE6]">
                <button
                  type="button"
                  onClick={() => openProfile(f)}
                  className="flex-1 py-1.5 px-3 rounded-lg bg-[#174D3A] text-white text-xs font-medium hover:bg-[#123d2e]"
                >
                  View Profile & Stock
                </button>
                {isAdmin && (
                  <>
                    <button
                      type="button"
                      onClick={() => openEdit(f)}
                      className="p-1.5 rounded-lg border border-[#E5EBE6] text-[#68756E] hover:text-[#174D3A]"
                      title="Edit Facility"
                    >
                      <Edit3 className="w-4 h-4" />
                    </button>
                    <button
                      type="button"
                      onClick={() => setToggleTarget(f)}
                      className="p-1.5 rounded-lg border border-[#E5EBE6] text-[#68756E] hover:text-[#D9534F]"
                      title={f.status === 'active' ? 'Deactivate' : 'Activate'}
                    >
                      <Power className="w-4 h-4" />
                    </button>
                  </>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Add / Edit Modal */}
      <Modal
        open={formOpen}
        onClose={() => setFormOpen(false)}
        title={editing ? `Edit Facility — ${editing.code}` : 'Add Healthcare Facility'}
      >
        <form onSubmit={handleSave} className="space-y-3">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold mb-1">Facility Code</label>
              <input
                required
                disabled={Boolean(editing)}
                value={form.code}
                onChange={(e) => setForm({ ...form, code: e.target.value })}
                placeholder="FAC-D"
                className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg disabled:bg-[#F5F8F5]"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Facility Type</label>
              <select
                value={form.facility_type}
                onChange={(e) => setForm({ ...form, facility_type: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg"
              >
                <option value="Government Hospital">Government Hospital</option>
                <option value="District Medical Centre">District Medical Centre</option>
                <option value="Primary Healthcare Centre">Primary Healthcare Centre</option>
              </select>
            </div>
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Facility Name</label>
            <input
              required
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Street Address</label>
            <input
              required
              value={form.address}
              onChange={(e) => setForm({ ...form, address: e.target.value })}
              className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold mb-1">City</label>
              <input
                required
                value={form.city}
                onChange={(e) => setForm({ ...form, city: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">State</label>
              <input
                required
                value={form.state}
                onChange={(e) => setForm({ ...form, state: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg"
              />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold mb-1">Latitude</label>
              <input
                type="number"
                step="0.0001"
                required
                value={form.latitude}
                onChange={(e) => setForm({ ...form, latitude: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Longitude</label>
              <input
                type="number"
                step="0.0001"
                required
                value={form.longitude}
                onChange={(e) => setForm({ ...form, longitude: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg"
              />
            </div>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-semibold mb-1">Manager</label>
              <input
                value={form.manager_name}
                onChange={(e) => setForm({ ...form, manager_name: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Phone</label>
              <input
                value={form.contact_phone}
                onChange={(e) => setForm({ ...form, contact_phone: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Email</label>
              <input
                value={form.contact_email}
                onChange={(e) => setForm({ ...form, contact_email: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg"
              />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-3">
            <button type="button" onClick={() => setFormOpen(false)} className="px-4 py-2 text-xs font-semibold border border-[#E5EBE6] rounded-lg">
              Cancel
            </button>
            <button type="submit" disabled={saving} className="px-4 py-2 text-xs font-semibold bg-[#174D3A] text-white rounded-lg">
              {saving ? 'Saving...' : 'Save Facility'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Facility Profile Modal */}
      <Modal
        open={Boolean(profileFac)}
        onClose={() => setProfileFac(null)}
        title={profileFac?.name}
        subtitle={`${profileFac?.code} · ${profileFac?.facility_type} · Manager: ${profileFac?.manager_name}`}
        maxWidth="max-w-2xl"
      >
        <div className="space-y-4">
          <div className="grid grid-cols-3 gap-3 text-center">
            <div className="p-3 rounded-lg bg-[#F5F8F5] border border-[#E5EBE6]">
              <p className="text-[11px] text-[#77827B]">Medicines Tracked</p>
              <p className="text-lg font-bold text-[#25312B]">{profileInv.length}</p>
            </div>
            <div className="p-3 rounded-lg bg-[#F5F8F5] border border-[#E5EBE6]">
              <p className="text-[11px] text-[#77827B]">Total Available</p>
              <p className="text-lg font-bold text-[#174D3A]">{profileFac?.total_available_units}</p>
            </div>
            <div className="p-3 rounded-lg bg-[#FDECEC] border border-[#f5c2c0]">
              <p className="text-[11px] text-[#D9534F]">Critical Risks</p>
              <p className="text-lg font-bold text-[#D9534F]">{profileFac?.critical_count}</p>
            </div>
          </div>
          <div className="max-h-72 overflow-y-auto border border-[#E5EBE6] rounded-lg divide-y divide-[#E5EBE6]">
            {profileInv.map((row) => (
              <div key={row.id} className="px-4 py-2.5 flex items-center justify-between text-xs">
                <div>
                  <span className="font-semibold text-[#25312B]">{row.medicine_name}</span>
                  <span className="text-[#77827B] ml-2">({row.medicine_code})</span>
                </div>
                <div className="flex items-center gap-3">
                  <span className="font-semibold tabular-nums">{row.available_quantity} {row.unit_of_measurement}</span>
                  <StatusBadge status={row.stock_status} size="xs" />
                </div>
              </div>
            ))}
          </div>
          <div className="flex justify-end">
            <button
              type="button"
              onClick={() => {
                setProfileFac(null);
                navigate('/inventory');
              }}
              className="px-4 py-2 text-xs font-semibold rounded-lg bg-[#174D3A] text-white"
            >
              Open Full Inventory Module
            </button>
          </div>
        </div>
      </Modal>

      <ConfirmDialog
        open={Boolean(toggleTarget)}
        onClose={() => setToggleTarget(null)}
        onConfirm={handleToggleStatus}
        title={toggleTarget?.status === 'active' ? 'Deactivate Facility' : 'Activate Facility'}
        message={`Are you sure you want to ${toggleTarget?.status === 'active' ? 'deactivate' : 'activate'} ${toggleTarget?.name}?`}
        confirmLabel={toggleTarget?.status === 'active' ? 'Deactivate' : 'Activate'}
        danger={toggleTarget?.status === 'active'}
        loading={saving}
      />
    </div>
  );
}

