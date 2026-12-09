import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowLeftRight,
  Clock,
  Pill,
  RefreshCw,
  ShoppingCart,
  Sparkles,
  ArrowRight,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { useAuth } from '../hooks/useAuth';
import { useToast } from '../hooks/useToast';
import { dashboardApi } from '../services/api';
import { EmptyState, KpiCard, LoadingState, StatusBadge } from '../components/common/UI';

const HEALTH_COLORS = {
  'Healthy Stock': '#299D78',
  'Low Stock': '#E8A34B',
  'Critical Stock': '#D9534F',
  'Out of Stock': '#8E2F2C',
};

export default function DashboardPage() {
  const { selectedFacility } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [unavailable, setUnavailable] = useState(false);

  const loadDashboard = useCallback(() => {
    setLoading(true);
    setUnavailable(false);
    dashboardApi
      .get(selectedFacility)
      .then((res) => {
        setData(res);
        setUnavailable(false);
      })
      .catch(() => {
        setUnavailable(true);
        setData(null);
        showToast('Unable to load dashboard metrics. Please try again.', 'error');
      })
      .finally(() => setLoading(false));
  }, [selectedFacility, showToast]);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  if (loading) return <LoadingState label="Calculating network supply intelligence..." />;
  if (unavailable || !data) {
    return (
      <EmptyState
        title="Dashboard metrics temporarily unavailable"
        description="We could not retrieve live supply intelligence right now. Please try refreshing."
        action={
          <button
            type="button"
            onClick={loadDashboard}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#174D3A] text-white text-xs font-semibold hover:bg-[#123d2e]"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Retry
          </button>
        }
      />
    );
  }

  const { kpis, charts, ai_recommendations } = data;
  const redOverview = charts.redistribution_overview || {};

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
        <div>
          <h1 className="text-2xl font-bold text-[#25312B]">Supply Intelligence Dashboard</h1>
          <p className="text-xs text-[#77827B] mt-0.5">
            Real-time predictive stockouts, batch expiry exposure, and inter-facility redistribution readiness.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => navigate('/ai-centre')}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-[#174D3A] hover:bg-[#123d2e] text-white text-xs font-semibold"
          >
            <Sparkles className="w-3.5 h-3.5" />
            Open AI Decision Centre
          </button>
        </div>
      </div>

      {/* 5 KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        <KpiCard
          title="Medicines Tracked"
          value={kpis.total_medicines_tracked}
          description="Active formulary catalog"
          trend="View catalog"
          icon={Pill}
          accent="forest"
          onClick={() => navigate('/medicines')}
        />
        <KpiCard
          title="At Risk of Stockout"
          value={kpis.medicines_at_risk_stockout}
          description={`${kpis.critical_stockout_count} critical (<=3d)`}
          trend="Inspect risks"
          icon={AlertTriangle}
          accent="red"
          onClick={() => navigate('/predictions')}
        />
        <KpiCard
          title="Expiring Soon"
          value={kpis.medicines_expiring_soon}
          description={`${kpis.expiring_30_days_units} units <= 30d`}
          trend="Batch FEFO"
          icon={Clock}
          accent="amber"
          onClick={() => navigate('/expiry')}
        />
        <KpiCard
          title="Pending Redistribution"
          value={kpis.pending_redistribution_requests}
          description={`${kpis.recommended_redistribution_opportunities} AI matches`}
          trend="Review transfers"
          icon={ArrowLeftRight}
          accent="emerald"
          onClick={() => navigate('/redistribution')}
        />
        <KpiCard
          title="Pending Procurement"
          value={kpis.pending_procurement_requests}
          description={`${kpis.recommended_procurement_opportunities} reorders advised`}
          trend="Open POs"
          icon={ShoppingCart}
          accent="forest"
          onClick={() => navigate('/procurement')}
        />
      </div>

      {/* Main Analytics + AI Recommendations Split */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        {/* Charts Column (2/3 width on xl) */}
        <div className="xl:col-span-2 space-y-6">
          {/* Row 1: Predictive Stockout Trend & Facility-wise Inventory */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {/* A. Predictive Stockout Trend */}
            <div className="bg-white border border-[#E5EBE6] rounded-xl p-5 shadow-card">
              <div className="mb-4">
                <h3 className="text-sm font-semibold text-[#25312B]">Predictive Stockout Trend</h3>
                <p className="text-xs text-[#77827B]">
                  Focus item: {charts.focus_prediction?.medicine_name || 'N/A'} ({charts.focus_prediction?.facility_code || 'Network'})
                </p>
              </div>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={charts.predictive_stockout_trend}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E5EBE6" />
                    <XAxis dataKey="label" tick={{ fontSize: 11, fill: '#68756E' }} />
                    <YAxis tick={{ fontSize: 11, fill: '#68756E' }} />
                    <Tooltip contentStyle={{ borderRadius: 8, borderColor: '#E5EBE6', fontSize: 12 }} />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Line
                      type="monotone"
                      dataKey="focus_remaining"
                      name="Projected Remaining"
                      stroke="#174D3A"
                      strokeWidth={2.5}
                      dot={{ r: 4 }}
                    />
                    <Line
                      type="monotone"
                      dataKey="focus_consumption"
                      name="Cumulative Consumption"
                      stroke="#E8A34B"
                      strokeWidth={2}
                      dot={{ r: 3 }}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* B. Facility-wise Inventory */}
            <div className="bg-white border border-[#E5EBE6] rounded-xl p-5 shadow-card">
              <div className="mb-4">
                <h3 className="text-sm font-semibold text-[#25312B]">Facility-wise Inventory</h3>
                <p className="text-xs text-[#77827B]">Available vs reserved units across facilities</p>
              </div>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={charts.facility_inventory}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E5EBE6" />
                    <XAxis dataKey="facility_code" tick={{ fontSize: 11, fill: '#68756E' }} />
                    <YAxis tick={{ fontSize: 11, fill: '#68756E' }} />
                    <Tooltip contentStyle={{ borderRadius: 8, borderColor: '#E5EBE6', fontSize: 12 }} />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Bar dataKey="available_stock" name="Available Stock" fill="#299D78" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="reserved_stock" name="Reserved Stock" fill="#E8A34B" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Row 2: Inventory Health Distribution & Medicine Expiry Analysis */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {/* C. Inventory Health Distribution */}
            <div className="bg-white border border-[#E5EBE6] rounded-xl p-5 shadow-card">
              <div className="mb-4">
                <h3 className="text-sm font-semibold text-[#25312B]">Inventory Health Distribution</h3>
                <p className="text-xs text-[#77827B]">Classification across tracked facility-medicine pairs</p>
              </div>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={charts.inventory_health_distribution}
                      dataKey="value"
                      nameKey="name"
                      cx="50%"
                      cy="50%"
                      innerRadius={48}
                      outerRadius={78}
                      paddingAngle={2}
                    >
                      {charts.inventory_health_distribution.map((entry) => (
                        <Cell key={entry.name} fill={HEALTH_COLORS[entry.name] || '#299D78'} />
                      ))}
                    </Pie>
                    <Tooltip contentStyle={{ borderRadius: 8, borderColor: '#E5EBE6', fontSize: 12 }} />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* D. Medicine Expiry Analysis */}
            <div className="bg-white border border-[#E5EBE6] rounded-xl p-5 shadow-card">
              <div className="mb-4">
                <h3 className="text-sm font-semibold text-[#25312B]">Medicine Expiry Analysis</h3>
                <p className="text-xs text-[#77827B]">Batch units approaching expiry thresholds</p>
              </div>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={charts.medicine_expiry_analysis}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E5EBE6" />
                    <XAxis dataKey="window" tick={{ fontSize: 10, fill: '#68756E' }} />
                    <YAxis tick={{ fontSize: 11, fill: '#68756E' }} />
                    <Tooltip contentStyle={{ borderRadius: 8, borderColor: '#E5EBE6', fontSize: 12 }} />
                    <Bar dataKey="units" name="Units Expiring" fill="#174D3A" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Row 3: Consumption Trend & Redistribution Overview */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {/* E. Consumption Trend */}
            <div className="bg-white border border-[#E5EBE6] rounded-xl p-5 shadow-card">
              <div className="mb-4">
                <h3 className="text-sm font-semibold text-[#25312B]">Consumption Trend</h3>
                <p className="text-xs text-[#77827B]">Historical 14-day dispensation & projected run rate</p>
              </div>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={charts.consumption_trend}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E5EBE6" />
                    <XAxis dataKey="date" tick={{ fontSize: 10, fill: '#68756E' }} />
                    <YAxis tick={{ fontSize: 11, fill: '#68756E' }} />
                    <Tooltip contentStyle={{ borderRadius: 8, borderColor: '#E5EBE6', fontSize: 12 }} />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Line type="monotone" dataKey="historical" name="Historical Daily" stroke="#299D78" strokeWidth={2.2} dot={{ r: 2.5 }} />
                    <Line type="monotone" dataKey="projected" name="Projected Rate" stroke="#174D3A" strokeDasharray="5 4" strokeWidth={2} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* F. Redistribution Overview */}
            <div className="bg-white border border-[#E5EBE6] rounded-xl p-5 shadow-card flex flex-col justify-between">
              <div>
                <h3 className="text-sm font-semibold text-[#25312B]">Redistribution Overview</h3>
                <p className="text-xs text-[#77827B]">Inter-facility transfer pipeline status</p>
              </div>
              <div className="grid grid-cols-2 gap-3 my-4">
                <div className="p-3.5 rounded-lg bg-[#FDF4E7] border border-[#f5d8ad]">
                  <p className="text-xs font-medium text-[#B8741B]">Pending Transfers</p>
                  <p className="text-2xl font-bold text-[#25312B] mt-1">{redOverview.pending || 0}</p>
                </div>
                <div className="p-3.5 rounded-lg bg-[#E6F4EE] border border-[#bde0cf]">
                  <p className="text-xs font-medium text-[#174D3A]">Approved / Transit</p>
                  <p className="text-2xl font-bold text-[#25312B] mt-1">{redOverview.approved || 0}</p>
                </div>
                <div className="p-3.5 rounded-lg bg-[#E4F6EE] border border-[#b7e4d1]">
                  <p className="text-xs font-medium text-[#1D7B5C]">Completed Transfers</p>
                  <p className="text-2xl font-bold text-[#25312B] mt-1">{redOverview.completed || 0}</p>
                </div>
                <div className="p-3.5 rounded-lg bg-[#FDECEC] border border-[#f5c2c0]">
                  <p className="text-xs font-medium text-[#D9534F]">Rejected / Cancelled</p>
                  <p className="text-2xl font-bold text-[#25312B] mt-1">{redOverview.rejected || 0}</p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => navigate('/redistribution')}
                className="w-full py-2 rounded-lg border border-[#E5EBE6] text-xs font-semibold text-[#174D3A] hover:bg-[#DCECE3] transition-colors flex items-center justify-center gap-1.5"
              >
                Manage Redistribution Requests <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        </div>

        {/* Right Column: AI Recommendations Panel */}
        <div className="bg-white border border-[#E5EBE6] rounded-xl p-5 shadow-card flex flex-col">
          <div className="flex items-center justify-between gap-2 pb-4 border-b border-[#E5EBE6]">
            <div>
              <h3 className="text-sm font-semibold text-[#25312B] flex items-center gap-1.5">
                <Sparkles className="w-4 h-4 text-[#299D78]" />
                AI Recommendations
              </h3>
              <p className="text-xs text-[#77827B]">Calculated supply-chain interventions</p>
            </div>
          </div>

          <div className="flex-1 space-y-3.5 mt-4 overflow-y-auto max-h-[820px] pr-1">
            {ai_recommendations.length === 0 ? (
              <p className="text-xs text-[#77827B] py-6 text-center">
                All tracked facilities currently maintain healthy stock levels.
              </p>
            ) : (
              ai_recommendations.map((rec) => (
                <div
                  key={rec.id}
                  className="p-4 rounded-xl border border-[#E5EBE6] bg-[#F5F8F5] space-y-2.5"
                >
                  <div className="flex items-center justify-between gap-2">
                    <StatusBadge status={rec.severity} size="xs" />
                    <span className="text-[11px] font-medium text-[#68756E]">{(rec.facility_name || rec.facility_id || '').split(' - ')[0]}</span>
                  </div>
                  <p className="text-xs font-bold text-[#25312B] leading-snug">{rec.headline}</p>
                  <div className="p-2.5 rounded-lg bg-white border border-[#E5EBE6]">
                    <p className="text-[10px] font-semibold uppercase tracking-wider text-[#299D78]">
                      Recommendation
                    </p>
                    <p className="text-xs text-[#25312B] mt-0.5 leading-relaxed">{rec.recommended_action}</p>
                  </div>
                  <p className="text-[11px] text-[#77827B] leading-relaxed">{rec.reason}</p>
                  <div className="flex items-center gap-2 pt-1">
                    <button
                      type="button"
                      onClick={() =>
                        navigate(
                          `/ai-centre?facility=${rec.facility_id}&medicine=${rec.medicine_id}`
                        )
                      }
                      className="flex-1 py-1.5 px-3 rounded-lg bg-[#174D3A] hover:bg-[#123d2e] text-white text-xs font-medium"
                    >
                      View Details
                    </button>
                    {rec.action_type === 'REDISTRIBUTION' && (
                      <button
                        type="button"
                        onClick={() => navigate('/redistribution')}
                        className="py-1.5 px-3 rounded-lg border border-[#299D78] text-[#174D3A] bg-white hover:bg-[#DCECE3] text-xs font-medium"
                      >
                        Redistribute
                      </button>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
