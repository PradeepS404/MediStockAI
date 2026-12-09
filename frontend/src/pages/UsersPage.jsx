import React, { useEffect, useState } from 'react';
import { Plus, Power, Shield } from 'lucide-react';
import { facilitiesApi, getFriendlyErrorMessage, usersApi } from '../services/api';
import { useToast } from '../hooks/useToast';
import {
  ConfirmDialog,
  DataTable,
  ErrorBanner,
  LoadingState,
  Modal,
  StatusBadge,
} from '../components/common/UI';

export default function UsersPage() {
  const { showToast } = useToast();
  const [users, setUsers] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [facilities, setFacilities] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [createOpen, setCreateOpen] = useState(false);
  const [form, setForm] = useState({
    full_name: '',
    email: '',
    role: 'FACILITY_MANAGER',
    assigned_facility_id: 'fac-a',
    password: 'Medistock@2026',
  });
  const [toggleUser, setToggleUser] = useState(null);
  const [saving, setSaving] = useState(false);

  const loadData = async () => {
    setLoading(true);
    try {
      const [u, f] = await Promise.all([usersApi.list(), facilitiesApi.list()]);
      setUsers(u.users || []);
      setAuditLogs(u.audit_logs || []);
      setFacilities(f.facilities || []);
    } catch (err) {
      const msg = getFriendlyErrorMessage(err, 'Unable to load users. Please try again.');
      setError(msg);
      showToast(msg, 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleCreate = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError('');
    try {
      await usersApi.create(form);
      setCreateOpen(false);
      setForm({ full_name: '', email: '', role: 'FACILITY_MANAGER', assigned_facility_id: 'fac-a', password: 'Medistock@2026' });
      showToast('User created successfully.', 'success');
      await loadData();
    } catch (err) {
      const msg = getFriendlyErrorMessage(err, 'Unable to create user. Please try again.');
      setError(msg);
      showToast(msg, 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleToggle = async () => {
    if (!toggleUser) return;
    setSaving(true);
    try {
      await usersApi.update(toggleUser.id, {
        status: toggleUser.status === 'active' ? 'inactive' : 'active',
      });
      setToggleUser(null);
      showToast('User status updated.', 'success');
      await loadData();
    } catch (err) {
      const msg = getFriendlyErrorMessage(err, 'Unable to update user status. Please try again.');
      setError(msg);
      showToast(msg, 'error');
    } finally {
      setSaving(false);
    }
  };

  const facName = (fid) => facilities.find((f) => f.id === fid)?.name || 'All Facilities';

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-[#25312B]">User Management & Audit Logs</h1>
          <p className="text-xs text-[#77827B] mt-0.5">
            Admin-only access control management and immutable security audit trail.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setCreateOpen(true)}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#174D3A] text-white text-xs font-semibold hover:bg-[#123d2e]"
        >
          <Plus className="w-4 h-4" /> Add User
        </button>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError('')} />

      {loading ? (
        <LoadingState />
      ) : (
        <>
          <DataTable
            rows={users}
            columns={[
              { key: 'full_name', label: 'Full Name', render: (u) => <span className="font-semibold text-[#25312B]">{u.full_name}</span> },
              { key: 'email', label: 'Email' },
              { key: 'role', label: 'Role', render: (u) => <StatusBadge status={u.role} size="xs" /> },
              { key: 'assigned_facility_id', label: 'Assigned Facility', render: (u) => <span className="text-xs">{u.role === 'FACILITY_MANAGER' ? facName(u.assigned_facility_id) : 'Network Scope'}</span> },
              { key: 'status', label: 'Status', render: (u) => <StatusBadge status={u.status} size="xs" /> },
              {
                key: 'actions',
                label: 'Actions',
                render: (u) => (
                  <button
                    type="button"
                    onClick={() => setToggleUser(u)}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-[#E5EBE6] text-xs hover:bg-[#F5F8F5]"
                  >
                    <Power className="w-3.5 h-3.5" /> {u.status === 'active' ? 'Deactivate' : 'Activate'}
                  </button>
                ),
              },
            ]}
          />

          <div className="space-y-3 pt-2">
            <h2 className="text-sm font-bold uppercase tracking-wider text-[#68756E] flex items-center gap-1.5">
              <Shield className="w-4 h-4 text-[#299D78]" /> Security & Operations Audit Log
            </h2>
            <DataTable
              rows={auditLogs}
              columns={[
                { key: 'created_at', label: 'Time', render: (a) => <span className="text-xs text-[#68756E]">{new Date(a.created_at).toLocaleString()}</span> },
                { key: 'actor_email', label: 'Actor' },
                { key: 'actor_role', label: 'Role', render: (a) => <StatusBadge status={a.actor_role} size="xs" /> },
                { key: 'action', label: 'Action', render: (a) => <span className="font-semibold text-[#174D3A] text-xs">{a.action}</span> },
                { key: 'entity_type', label: 'Entity' },
                { key: 'details', label: 'Details', render: (a) => <span className="text-xs text-[#77827B] font-mono">{JSON.stringify(a.details)}</span> },
              ]}
            />
          </div>
        </>
      )}

      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Add Network User">
        <form onSubmit={handleCreate} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold mb-1">Full Name</label>
            <input required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg" />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Email</label>
            <input type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg" />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold mb-1">Role</label>
              <select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })} className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg">
                <option value="ADMIN">ADMIN</option>
                <option value="FACILITY_MANAGER">FACILITY_MANAGER</option>
                <option value="PROCUREMENT_OFFICER">PROCUREMENT_OFFICER</option>
              </select>
            </div>
            {form.role === 'FACILITY_MANAGER' && (
              <div>
                <label className="block text-xs font-semibold mb-1">Assigned Facility</label>
                <select value={form.assigned_facility_id} onChange={(e) => setForm({ ...form, assigned_facility_id: e.target.value })} className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg">
                  {facilities.map((f) => <option key={f.id} value={f.id}>{f.code} — {f.name}</option>)}
                </select>
              </div>
            )}
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Initial Demo Password</label>
            <input required minLength={6} value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg" />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setCreateOpen(false)} className="px-4 py-2 text-xs font-semibold border border-[#E5EBE6] rounded-lg">Cancel</button>
            <button type="submit" disabled={saving} className="px-4 py-2 text-xs font-semibold bg-[#174D3A] text-white rounded-lg">Create User</button>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        open={Boolean(toggleUser)}
        onClose={() => setToggleUser(null)}
        onConfirm={handleToggle}
        title={toggleUser?.status === 'active' ? 'Deactivate User' : 'Activate User'}
        message={`Confirm ${toggleUser?.status === 'active' ? 'deactivation' : 'activation'} for ${toggleUser?.full_name} (${toggleUser?.email})?`}
        confirmLabel="Confirm"
        danger={toggleUser?.status === 'active'}
        loading={saving}
      />
    </div>
  );
}

