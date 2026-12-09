import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AlertCircle, Eye, Sparkles, TrendingDown, TrendingUp } from 'lucide-react';
import { Line, LineChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { useAuth } from '../hooks/useAuth';
import { predictionsApi } from '../services/api';
import {
  DataTable,
  ErrorBanner,
  LoadingState,
  Modal,
  SearchBar,
  StatusBadge,
} from '../components/common/UI';

export default function PredictionsPage() {
  const { selectedFacility } = useAuth();
  const navigate = useNavigate();
  const [predictions, setPredictions] = useState([]);
  const [thresholds, setThresholds] = useState({ critical_days: 3, high_days: 7, medium_days: 14 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [riskFilter, setRiskFilter] = useState('ALL');
  const [selectedPred, setSelectedPred] = useState(null);

  useEffect(() => {
    setLoading(true);
    predictionsApi
      .list(selectedFacility)
      .then((d) => {
        setPredictions(d.predictions || []);
        if (d.thresholds) setThresholds(d.thresholds);
      })
      .catch((err) => setError(err.response?.data?.detail || 'Failed to compute predictions.'))
      .finally(() => setLoading(false));
  }, [selectedFacility]);

  const filtered = useMemo(() => {
    const q = search.toLowerCase();
    return predictions.filter((p) => {
      if (riskFilter !== 'ALL' && p.risk_category !== riskFilter) return false;
      if (!q) return true;
      return (
        p.medicine_name.toLowerCase().includes(q) ||
        p.facility_name.toLowerCase().includes(q) ||
        p.medicine_code.toLowerCase().includes(q)
      );
    });
  }, [predictions, search, riskFilter]);

  const counts = useMemo(() => {
    const c = { CRITICAL: 0, HIGH: 0, MEDIUM: 0, LOW: 0 };
    predictions.forEach((p) => { c[p.risk_category] = (c[p.risk_category] || 0) + 1; });
    return c;
  }, [predictions]);

  const columns = [
    { key: 'risk_category', label: 'Risk', render: (p) => <StatusBadge status={p.risk_category} size="xs" /> },
    { key: 'facility_code', label: 'Facility', render: (p) => <span className="font-semibold text-[#174D3A]">{p.facility_code}</span> },
    {
      key: 'medicine_name',
      label: 'Medicine',
      render: (p) => (
        <div>
          <p className="font-semibold text-[#25312B]">{p.medicine_name}</p>
          <p className="text-[11px] text-[#77827B]">{p.forecast_method}</p>
        </div>
      ),
    },
    { key: 'available_stock', label: 'Available', render: (p) => <span className="font-bold tabular-nums">{p.available_stock} {p.unit_of_measurement}</span> },
    { key: 'average_daily_consumption', label: 'ADC / Day', render: (p) => <span className="tabular-nums">{p.average_daily_consumption.toFixed(2)}</span> },
    {
      key: 'days_remaining',
      label: 'Days Remaining',
      render: (p) => (
        <span className={`font-bold tabular-nums ${p.days_remaining !== null && p.days_remaining <= thresholds.critical_days ? 'text-[#D9534F]' : ''}`}>
          {p.days_remaining !== null ? `${p.days_remaining.toFixed(1)} d` : 'N/A (0 ADC)'}
        </span>
      ),
    },
    { key: 'expected_stockout_date', label: 'Expected Stockout', render: (p) => p.expected_stockout_date || 'Not applicable' },
    { key: 'reorder_point', label: 'Reorder Point', render: (p) => <span className="tabular-nums">{p.reorder_point}</span> },
    {
      key: 'trend_direction',
      label: 'Trend',
      render: (p) => (
        <span className="inline-flex items-center gap-1 text-xs text-[#68756E]">
          {p.trend_direction === 'INCREASING' && <TrendingUp className="w-3.5 h-3.5 text-[#D9534F]" />}
          {p.trend_direction === 'DECREASING' && <TrendingDown className="w-3.5 h-3.5 text-[#299D78]" />}
          {p.trend_direction}
        </span>
      ),
    },
    {
      key: 'actions',
      label: 'Inspect',
      render: (p) => (
        <button
          type="button"
          onClick={() => setSelectedPred(p)}
          className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-[#E5EBE6] text-xs font-medium hover:bg-[#DCECE3] text-[#174D3A]"
        >
          <Eye className="w-3.5 h-3.5" /> View Prediction
        </button>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
        <div>
          <h1 className="text-2xl font-bold text-[#25312B]">Predictive Stockout Intelligence</h1>
          <p className="text-xs text-[#77827B] mt-0.5">
            Forecast thresholds — Critical: &le;{thresholds.critical_days}d · High: &le;{thresholds.high_days}d · Medium: &le;{thresholds.medium_days}d · Low: &gt;{thresholds.medium_days}d.
          </p>
        </div>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError('')} />

      {/* Risk Summary Strip */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        {[
          { key: 'CRITICAL', label: `Critical (<=${thresholds.critical_days}d)`, bg: 'bg-[#FDECEC] border-[#f5c2c0] text-[#D9534F]' },
          { key: 'HIGH', label: `High (<=${thresholds.high_days}d)`, bg: 'bg-[#FDF4E7] border-[#f5d8ad] text-[#B8741B]' },
          { key: 'MEDIUM', label: `Medium (<=${thresholds.medium_days}d)`, bg: 'bg-[#E6F4EE] border-[#bde0cf] text-[#174D3A]' },
          { key: 'LOW', label: `Low (>${thresholds.medium_days}d)`, bg: 'bg-white border-[#E5EBE6] text-[#299D78]' },
        ].map((box) => (
          <button
            key={box.key}
            type="button"
            onClick={() => setRiskFilter((f) => (f === box.key ? 'ALL' : box.key))}
            className={`p-4 rounded-xl border text-left transition-all ${box.bg} ${riskFilter === box.key ? 'ring-2 ring-[#174D3A]' : ''}`}
          >
            <p className="text-xs font-semibold uppercase tracking-wide">{box.label}</p>
            <p className="text-2xl font-bold mt-1 tabular-nums">{counts[box.key] || 0}</p>
          </button>
        ))}
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <SearchBar value={search} onChange={setSearch} placeholder="Search medicine or facility..." />
        <select
          value={riskFilter}
          onChange={(e) => setRiskFilter(e.target.value)}
          className="px-3 py-2 text-sm bg-white border border-[#E5EBE6] rounded-lg"
        >
          <option value="ALL">All Risk Categories</option>
          <option value="CRITICAL">CRITICAL</option>
          <option value="HIGH">HIGH</option>
          <option value="MEDIUM">MEDIUM</option>
          <option value="LOW">LOW</option>
        </select>
      </div>

      {loading ? <LoadingState /> : <DataTable columns={columns} rows={filtered} />}

      {/* Prediction Detail Modal */}
      <Modal
        open={Boolean(selectedPred)}
        onClose={() => setSelectedPred(null)}
        title={`Forecast Detail — ${selectedPred?.medicine_name}`}
        subtitle={`${selectedPred?.facility_name} · Method: ${selectedPred?.forecast_method}`}
        maxWidth="max-w-2xl"
      >
        {selectedPred && (
          <div className="space-y-4">
            <div className="flex items-center justify-between gap-3">
              <StatusBadge status={selectedPred.risk_category} />
              {selectedPred.data_sufficiency !== 'SUFFICIENT' && (
                <span className="inline-flex items-center gap-1.5 text-xs font-medium text-[#B8741B] bg-[#FDF4E7] px-3 py-1 rounded-full border border-[#f5d8ad]">
                  <AlertCircle className="w-3.5 h-3.5" />
                  {selectedPred.data_sufficiency === 'INSUFFICIENT'
                    ? `Limited history (${selectedPred.history_days} days)`
                    : 'Zero recorded consumption'}
                </span>
              )}
            </div>

            <p className="text-xs text-[#25312B] bg-[#F5F8F5] p-3.5 rounded-lg border border-[#E5EBE6] leading-relaxed">
              {selectedPred.reason}
            </p>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
              <div className="p-3 rounded-lg border border-[#E5EBE6]">
                <p className="text-[#77827B]">Available Stock</p>
                <p className="text-base font-bold mt-0.5">{selectedPred.available_stock}</p>
              </div>
              <div className="p-3 rounded-lg border border-[#E5EBE6]">
                <p className="text-[#77827B]">ADC (MA / WMA / SES)</p>
                <p className="text-base font-bold mt-0.5">{selectedPred.average_daily_consumption}/d</p>
                <p className="text-[10px] text-[#77827B]">{selectedPred.adc_moving_avg} / {selectedPred.adc_wma} / {selectedPred.adc_ses}</p>
              </div>
              <div className="p-3 rounded-lg border border-[#E5EBE6]">
                <p className="text-[#77827B]">Reorder Point</p>
                <p className="text-base font-bold mt-0.5">{selectedPred.reorder_point}</p>
              </div>
              <div className="p-3 rounded-lg border border-[#E5EBE6]">
                <p className="text-[#77827B]">Rec. Replenish</p>
                <p className="text-base font-bold text-[#174D3A] mt-0.5">{selectedPred.recommended_replenishment_qty}</p>
              </div>
            </div>

            <div className="h-52 border border-[#E5EBE6] rounded-xl p-3">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={selectedPred.projection_points}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E5EBE6" />
                  <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Line type="monotone" dataKey="projected_remaining_stock" name="Projected Stock" stroke="#174D3A" strokeWidth={2.5} />
                  <Line type="monotone" dataKey="projected_consumption" name="Cumulative Demand" stroke="#E8A34B" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>

            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => {
                  const fid = selectedPred.facility_id;
                  const mid = selectedPred.medicine_id;
                  setSelectedPred(null);
                  navigate(`/ai-centre?facility=${fid}&medicine=${mid}`);
                }}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#174D3A] text-white text-xs font-semibold"
              >
                <Sparkles className="w-3.5 h-3.5" /> Explain in AI Decision Centre
              </button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}

