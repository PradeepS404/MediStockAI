import React, { useCallback, useEffect, useState } from 'react';
import { Download, Printer, RefreshCw } from 'lucide-react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { useAuth } from '../hooks/useAuth';
import { useToast } from '../hooks/useToast';
import { reportsApi } from '../services/api';
import { DataTable, EmptyState, LoadingState, StatusBadge } from '../components/common/UI';

const TABS = [
  { id: 'inventory', label: 'Inventory Summary' },
  { id: 'consumption', label: 'Medicine Consumption' },
  { id: 'predictions', label: 'Stockout Prediction' },
  { id: 'expiry', label: 'Medicine Expiry' },
  { id: 'redistribution', label: 'Redistribution' },
  { id: 'procurement', label: 'Procurement' },
  { id: 'facility_performance', label: 'Facility Performance' },
];

export default function ReportsPage() {
  const { selectedFacility } = useAuth();
  const { showToast } = useToast();
  const [days, setDays] = useState(30);
  const [tab, setTab] = useState('inventory');
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [unavailable, setUnavailable] = useState(false);

  const loadReports = useCallback(() => {
    setLoading(true);
    setUnavailable(false);
    reportsApi
      .get(selectedFacility, days)
      .then((res) => {
        setData(res);
        setUnavailable(false);
      })
      .catch(() => {
        setUnavailable(true);
        setData(null);
        showToast('Unable to load reports right now. Please try again.', 'error');
      })
      .finally(() => setLoading(false));
  }, [selectedFacility, days, showToast]);

  useEffect(() => {
    loadReports();
  }, [loadReports]);

  const handleExportCsv = async () => {
    try {
      await reportsApi.downloadCsv(tab, selectedFacility, days);
    } catch {
      showToast('Unable to export report CSV. Please try again.', 'error');
    }
  };

  const handlePrintPdf = () => {
    window.print();
  };

  if (loading) return <LoadingState label="Generating clinical analytics reports..." />;
  if (unavailable || !data) {
    return (
      <EmptyState
        title="Reports temporarily unavailable"
        description="Unable to load report data right now. Please try again."
        action={
          <button
            type="button"
            onClick={loadReports}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#174D3A] text-white text-xs font-semibold hover:bg-[#123d2e]"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Retry
          </button>
        }
      />
    );
  }

  const im = data.impact_metrics;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-[#25312B]">Reports & Supply Analytics</h1>
          <p className="text-xs text-[#77827B] mt-0.5">{data.simulated_notice}</p>
        </div>
        <div className="no-print flex flex-wrap items-center gap-2">
          <select
            value={days}
            onChange={(e) => setDays(Number(e.target.value))}
            className="px-3 py-2 text-xs font-medium bg-white border border-[#E5EBE6] rounded-lg"
          >
            <option value={7}>Last 7 Days</option>
            <option value={14}>Last 14 Days</option>
            <option value={30}>Last 30 Days</option>
            <option value={90}>Last 90 Days</option>
          </select>
          <button
            type="button"
            onClick={handleExportCsv}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-[#174D3A] text-white text-xs font-semibold hover:bg-[#123d2e]"
          >
            <Download className="w-3.5 h-3.5" /> Export CSV
          </button>
          <button
            type="button"
            onClick={handlePrintPdf}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-[#E5EBE6] bg-white text-[#25312B] text-xs font-semibold hover:bg-[#F5F8F5]"
          >
            <Printer className="w-3.5 h-3.5" /> Print / Save PDF
          </button>
        </div>
      </div>

      {/* Measured vs Simulated Impact Metrics */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white border border-[#E5EBE6] rounded-xl p-4 shadow-card">
          <span className="text-[10px] font-bold uppercase tracking-wider text-[#299D78]">Measured Outcome</span>
          <p className="text-xs text-[#68756E] mt-1">Completed Redistributions</p>
          <p className="text-2xl font-bold text-[#25312B] mt-0.5">{im.measured_completed_transfers}</p>
        </div>
        <div className="bg-white border border-[#E5EBE6] rounded-xl p-4 shadow-card">
          <span className="text-[10px] font-bold uppercase tracking-wider text-[#299D78]">Measured Outcome</span>
          <p className="text-xs text-[#68756E] mt-1">Units Redistributed</p>
          <p className="text-2xl font-bold text-[#174D3A] mt-0.5">{im.measured_units_redistributed}</p>
        </div>
        <div className="bg-white border border-[#E5EBE6] rounded-xl p-4 shadow-card">
          <span className="text-[10px] font-bold uppercase tracking-wider text-[#B8741B]">Simulated Estimate</span>
          <p className="text-xs text-[#68756E] mt-1">Shortages Preventable via AI</p>
          <p className="text-2xl font-bold text-[#25312B] mt-0.5">{im.simulated_preventable_shortages}</p>
        </div>
        <div className="bg-white border border-[#E5EBE6] rounded-xl p-4 shadow-card">
          <span className="text-[10px] font-bold uppercase tracking-wider text-[#D9534F]">Simulated Estimate</span>
          <p className="text-xs text-[#68756E] mt-1">Units at Expiry Risk</p>
          <p className="text-2xl font-bold text-[#D9534F] mt-0.5">{im.simulated_units_at_expiry_risk}</p>
        </div>
      </div>

      {/* Summary Chart */}
      <div className="bg-white border border-[#E5EBE6] rounded-xl p-5 shadow-card">
        <h3 className="text-sm font-semibold text-[#25312B] mb-3">Facility Healthy Stock Percentage</h3>
        <div className="h-52">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data.facility_performance}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E5EBE6" />
              <XAxis dataKey="facility_code" tick={{ fontSize: 11 }} />
              <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
              <Tooltip />
              <Bar dataKey="healthy_stock_pct" name="Healthy Stock %" fill="#299D78" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Report Tabs */}
      <div className="no-print flex flex-wrap gap-1.5 border-b border-[#E5EBE6] pb-2">
        {TABS.map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setTab(t.id)}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
              tab === t.id ? 'bg-[#174D3A] text-white' : 'bg-white border border-[#E5EBE6] text-[#68756E] hover:text-[#25312B]'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === 'inventory' && (
        <DataTable
          rows={data.inventory_summary}
          columns={[
            { key: 'facility_code', label: 'Facility' },
            { key: 'medicine_name', label: 'Medicine' },
            { key: 'physical_stock', label: 'Physical' },
            { key: 'reserved_stock', label: 'Reserved' },
            { key: 'available_stock', label: 'Available' },
            { key: 'safety_stock', label: 'Safety' },
            { key: 'risk_category', label: 'Risk', render: (r) => <StatusBadge status={r.risk_category} size="xs" /> },
          ]}
        />
      )}

      {tab === 'consumption' && (
        <DataTable
          rows={data.consumption_report}
          columns={[
            { key: 'facility_code', label: 'Facility' },
            { key: 'medicine_name', label: 'Medicine' },
            { key: 'category', label: 'Category' },
            { key: 'total_consumed', label: `Consumed (${days}d)` },
            { key: 'avg_daily', label: 'Avg Daily' },
            { key: 'unit', label: 'Unit' },
          ]}
        />
      )}

      {tab === 'predictions' && (
        <DataTable
          rows={data.stockout_predictions}
          columns={[
            { key: 'risk_category', label: 'Risk', render: (r) => <StatusBadge status={r.risk_category} size="xs" /> },
            { key: 'facility_code', label: 'Facility' },
            { key: 'medicine_name', label: 'Medicine' },
            { key: 'available_stock', label: 'Available' },
            { key: 'average_daily_consumption', label: 'ADC' },
            { key: 'days_remaining', label: 'Days Left', render: (r) => r.days_remaining ?? 'N/A' },
            { key: 'expected_stockout_date', label: 'Stockout Date', render: (r) => r.expected_stockout_date || 'N/A' },
          ]}
        />
      )}

      {tab === 'expiry' && (
        <DataTable
          rows={data.expiry_report}
          columns={[
            { key: 'expiry_category', label: 'Window', render: (r) => <StatusBadge status={r.expiry_category} size="xs" /> },
            { key: 'facility_code', label: 'Facility' },
            { key: 'medicine_name', label: 'Medicine' },
            { key: 'batch_number', label: 'Batch' },
            { key: 'available_quantity', label: 'Qty' },
            { key: 'expiry_date', label: 'Expiry' },
            { key: 'at_risk_quantity', label: 'At-Risk' },
          ]}
        />
      )}

      {tab === 'redistribution' && (
        <DataTable
          rows={data.redistribution_report}
          columns={[
            { key: 'transfer_code', label: 'Code' },
            { key: 'source_facility_id', label: 'Source' },
            { key: 'destination_facility_id', label: 'Destination' },
            { key: 'batch_number', label: 'Batch' },
            { key: 'quantity', label: 'Qty' },
            { key: 'status', label: 'Status', render: (r) => <StatusBadge status={r.status} size="xs" /> },
          ]}
        />
      )}

      {tab === 'procurement' && (
        <DataTable
          rows={data.procurement_report.orders}
          columns={[
            { key: 'po_number', label: 'PO #' },
            { key: 'facility_id', label: 'Facility' },
            { key: 'ordered_quantity', label: 'Ordered' },
            { key: 'received_quantity', label: 'Received' },
            { key: 'total_estimated_cost', label: 'Est. Cost', render: (r) => `$${Number(r.total_estimated_cost).toFixed(2)}` },
            { key: 'status', label: 'Status', render: (r) => <StatusBadge status={r.status} size="xs" /> },
          ]}
        />
      )}

      {tab === 'facility_performance' && (
        <DataTable
          rows={data.facility_performance}
          columns={[
            { key: 'facility_code', label: 'Code' },
            { key: 'facility_name', label: 'Facility' },
            { key: 'facility_type', label: 'Type' },
            { key: 'healthy_stock_pct', label: 'Healthy %', render: (r) => `${r.healthy_stock_pct}%` },
            { key: 'critical_risk_count', label: 'Critical Risks' },
            { key: 'expiring_30d_units', label: 'Expiring <=30d' },
            { key: 'completed_transfers', label: 'Completed Transfers' },
          ]}
        />
      )}
    </div>
  );
}

