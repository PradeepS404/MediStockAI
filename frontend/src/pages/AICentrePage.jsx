import React, { useEffect, useState } from 'react';
import { useSearchParams, useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowRight,
  Calculator,
  CheckCircle2,
  FlaskConical,
  Send,
  Sparkles,
  XCircle,
} from 'lucide-react';
import { aiApi, facilitiesApi, medicinesApi } from '../services/api';
import { ErrorBanner, LoadingState, StatusBadge } from '../components/common/UI';

export default function AICentrePage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const [facilities, setFacilities] = useState([]);
  const [medicines, setMedicines] = useState([]);
  const [facilityId, setFacilityId] = useState(searchParams.get('facility') || 'fac-a');
  const [medicineId, setMedicineId] = useState(searchParams.get('medicine') || 'med-01');
  const [question, setQuestion] = useState('');

  const [explanation, setExplanation] = useState(null);
  const [simulation, setSimulation] = useState(null);
  const [simInputs, setSimInputs] = useState({
    source_facility_id: 'fac-b',
    transfer_quantity: '',
    procurement_quantity: '',
    supplier_lead_time_days: '',
  });
  const [loading, setLoading] = useState(true);
  const [simLoading, setSimLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    Promise.all([facilitiesApi.list(), medicinesApi.list()])
      .then(([f, m]) => {
        setFacilities(f.facilities || []);
        setMedicines(m.medicines || []);
      })
      .catch(() => {});
  }, []);

  const runIntelligence = async (customQ = '') => {
    setLoading(true);
    setError('');
    try {
      const [exp, sim] = await Promise.all([
        aiApi.explain({ facility_id: facilityId, medicine_id: medicineId, question: customQ || undefined }),
        aiApi.whatIf({
          facility_id: facilityId,
          medicine_id: medicineId,
          source_facility_id: simInputs.source_facility_id || undefined,
          transfer_quantity: simInputs.transfer_quantity !== '' ? Number(simInputs.transfer_quantity) : undefined,
          procurement_quantity: simInputs.procurement_quantity !== '' ? Number(simInputs.procurement_quantity) : undefined,
          supplier_lead_time_days: simInputs.supplier_lead_time_days !== '' ? Number(simInputs.supplier_lead_time_days) : undefined,
        }),
      ]);
      setExplanation(exp);
      setSimulation(sim);
      if (sim?.source_facility?.id && !simInputs.source_facility_id) {
        setSimInputs((prev) => ({ ...prev, source_facility_id: sim.source_facility.id }));
      }
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to run AI decision analysis.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    runIntelligence();
  }, [facilityId, medicineId]);

  const handleRunSimulationOnly = async (e) => {
    e.preventDefault();
    setSimLoading(true);
    setError('');
    try {
      const sim = await aiApi.whatIf({
        facility_id: facilityId,
        medicine_id: medicineId,
        source_facility_id: simInputs.source_facility_id || undefined,
        transfer_quantity: simInputs.transfer_quantity !== '' ? Number(simInputs.transfer_quantity) : undefined,
        procurement_quantity: simInputs.procurement_quantity !== '' ? Number(simInputs.procurement_quantity) : undefined,
        supplier_lead_time_days: simInputs.supplier_lead_time_days !== '' ? Number(simInputs.supplier_lead_time_days) : undefined,
      });
      setSimulation(sim);
    } catch (err) {
      setError(err.response?.data?.detail || 'Simulation failed.');
    } finally {
      setSimLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-[#25312B] flex items-center gap-2">
            <Sparkles className="w-6 h-6 text-[#299D78]" />
            AI Decision Intelligence & What-If Simulator
          </h1>
          <p className="text-xs text-[#77827B] mt-0.5">
            Every explanation is strictly grounded in verified Python supply-chain calculations. Simulations never mutate live stock.
          </p>
        </div>
      </div>

      {/* Target Selector */}
      <div className="bg-white border border-[#E5EBE6] rounded-xl p-4 shadow-card grid grid-cols-1 md:grid-cols-4 gap-3 items-end">
        <div>
          <label className="block text-xs font-semibold text-[#68756E] mb-1">Target Facility</label>
          <select
            value={facilityId}
            onChange={(e) => setFacilityId(e.target.value)}
            className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg"
          >
            {facilities.map((f) => (
              <option key={f.id} value={f.id}>{f.code} — {f.name}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-xs font-semibold text-[#68756E] mb-1">Medicine</label>
          <select
            value={medicineId}
            onChange={(e) => setMedicineId(e.target.value)}
            className="w-full px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg"
          >
            {medicines.map((m) => (
              <option key={m.id} value={m.id}>{m.medicine_code} — {m.name}</option>
            ))}
          </select>
        </div>
        <div className="md:col-span-2 flex gap-2">
          <input
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask a supply question (e.g., Why can't Facility B send all 100 units?)"
            className="flex-1 px-3 py-2 text-sm border border-[#E5EBE6] rounded-lg"
          />
          <button
            type="button"
            onClick={() => runIntelligence(question)}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#174D3A] text-white text-xs font-semibold hover:bg-[#123d2e] shrink-0"
          >
            <Send className="w-3.5 h-3.5" /> Analyze
          </button>
        </div>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError('')} />

      {loading ? (
        <LoadingState label="Synthesizing clinical explanation and scenario models..." />
      ) : (
        <div className="space-y-6">
          {/* AI Natural Language Explanation */}
          {explanation && (
            <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
              <div className="xl:col-span-2 bg-white border border-[#E5EBE6] rounded-xl p-6 shadow-card space-y-4">
                <div className="flex items-center justify-between gap-2 flex-wrap">
                  <div className="flex items-center gap-2">
                    <StatusBadge status={explanation.severity} />
                    <span className="text-xs font-medium text-[#68756E]">
                      Engine: {explanation.engine_mode}
                    </span>
                  </div>
                  <button
                    type="button"
                    onClick={() => navigate('/redistribution')}
                    className="inline-flex items-center gap-1 text-xs font-semibold text-[#174D3A] hover:underline"
                  >
                    Go to Redistribution Centre <ArrowRight className="w-3.5 h-3.5" />
                  </button>
                </div>

                <div className="p-4 rounded-xl bg-[#DCECE3]/60 border border-[#c4dfd0]">
                  <p className="text-xs font-bold uppercase tracking-wider text-[#174D3A] mb-1">
                    Executive Intelligence Summary
                  </p>
                  <p className="text-sm text-[#25312B] leading-relaxed font-medium">
                    {explanation.narrative}
                  </p>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                  <div className="p-3.5 rounded-lg border border-[#E5EBE6] bg-[#F5F8F5]">
                    <p className="font-bold text-[#174D3A] mb-1">Why Shortage is Predicted</p>
                    <p className="text-[#25312B] leading-relaxed">{explanation.sections.why_predicted}</p>
                  </div>
                  <div className="p-3.5 rounded-lg border border-[#E5EBE6] bg-[#F5F8F5]">
                    <p className="font-bold text-[#174D3A] mb-1">Root Cause & Risk Drivers</p>
                    <p className="text-[#25312B] leading-relaxed">{explanation.sections.root_cause}</p>
                  </div>
                  <div className="p-3.5 rounded-lg border border-[#E5EBE6] bg-[#F5F8F5]">
                    <p className="font-bold text-[#174D3A] mb-1">Redistribution Feasibility</p>
                    <p className="text-[#25312B] leading-relaxed">{explanation.sections.redistribution_feasibility}</p>
                  </div>
                  <div className="p-3.5 rounded-lg border border-[#E5EBE6] bg-[#F5F8F5]">
                    <p className="font-bold text-[#174D3A] mb-1">Procurement Necessity</p>
                    <p className="text-[#25312B] leading-relaxed">{explanation.sections.procurement_necessity}</p>
                  </div>
                  <div className="p-3.5 rounded-lg border border-[#E5EBE6] bg-white sm:col-span-2">
                    <p className="font-bold text-[#299D78] mb-1">Recommended Action</p>
                    <p className="text-[#25312B] font-medium leading-relaxed">{explanation.sections.recommended_action}</p>
                  </div>
                  <div className="p-3.5 rounded-lg border border-[#f5d8ad] bg-[#FDF4E7] sm:col-span-2">
                    <p className="font-bold text-[#B8741B] mb-1">Constraints, Alternatives & Limitations</p>
                    <p className="text-[#25312B] leading-relaxed">
                      {explanation.sections.alternative_facilities} {explanation.sections.limitations_and_risks}
                    </p>
                  </div>
                </div>
              </div>

              {/* Calculation Breakdown Card */}
              <div className="bg-white border border-[#E5EBE6] rounded-xl p-6 shadow-card space-y-4">
                <h3 className="text-sm font-bold text-[#25312B] flex items-center gap-2">
                  <Calculator className="w-4 h-4 text-[#299D78]" />
                  Verified Calculation Breakdown
                </h3>
                <p className="text-xs text-[#77827B]">
                  All figures below are computed deterministically by the Python analytics engine.
                </p>
                <div className="space-y-3">
                  {explanation.calculation_breakdown.map((item, idx) => (
                    <div key={idx} className="p-3 rounded-lg bg-[#F5F8F5] border border-[#E5EBE6]">
                      <p className="text-[11px] font-semibold text-[#68756E]">{item.label}</p>
                      <p className="text-xs text-[#77827B] mt-0.5 font-mono">{item.formula}</p>
                      <p className="text-sm font-bold text-[#174D3A] mt-1">{item.value}</p>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* What-If Simulation Section */}
          {simulation && (
            <div className="bg-white border border-[#E5EBE6] rounded-xl p-6 shadow-card space-y-5">
              <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 pb-4 border-b border-[#E5EBE6]">
                <div>
                  <h2 className="text-lg font-bold text-[#25312B] flex items-center gap-2">
                    <FlaskConical className="w-5 h-5 text-[#299D78]" />
                    Interactive What-If Supply Simulation
                  </h2>
                  <p className="text-xs text-[#77827B] mt-0.5">{simulation.notice}</p>
                </div>
                <span className="px-3 py-1 rounded-full text-xs font-semibold bg-[#FDF4E7] text-[#B8741B] border border-[#f5d8ad]">
                  Simulated Results Only
                </span>
              </div>

              {/* Simulation Parameter Controls */}
              <form onSubmit={handleRunSimulationOnly} className="grid grid-cols-1 sm:grid-cols-5 gap-3 items-end bg-[#F5F8F5] p-4 rounded-xl border border-[#E5EBE6]">
                <div>
                  <label className="block text-[11px] font-semibold text-[#68756E] mb-1">Source Facility</label>
                  <select
                    value={simInputs.source_facility_id}
                    onChange={(e) => setSimInputs({ ...simInputs, source_facility_id: e.target.value })}
                    className="w-full px-3 py-2 text-xs bg-white border border-[#E5EBE6] rounded-lg"
                  >
                    {facilities
                      .filter((f) => f.id !== facilityId)
                      .map((f) => (
                        <option key={f.id} value={f.id}>{f.code} — {f.name}</option>
                      ))}
                  </select>
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-[#68756E] mb-1">Test Transfer Qty (Optional)</label>
                  <input
                    type="number"
                    min="0"
                    placeholder="Auto (optimal)"
                    value={simInputs.transfer_quantity}
                    onChange={(e) => setSimInputs({ ...simInputs, transfer_quantity: e.target.value })}
                    className="w-full px-3 py-2 text-xs bg-white border border-[#E5EBE6] rounded-lg"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-[#68756E] mb-1">Test PO Qty (Optional)</label>
                  <input
                    type="number"
                    min="0"
                    placeholder="Auto (recommended)"
                    value={simInputs.procurement_quantity}
                    onChange={(e) => setSimInputs({ ...simInputs, procurement_quantity: e.target.value })}
                    className="w-full px-3 py-2 text-xs bg-white border border-[#E5EBE6] rounded-lg"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-[#68756E] mb-1">Lead Time Override (d)</label>
                  <input
                    type="number"
                    min="1"
                    placeholder="Default"
                    value={simInputs.supplier_lead_time_days}
                    onChange={(e) => setSimInputs({ ...simInputs, supplier_lead_time_days: e.target.value })}
                    className="w-full px-3 py-2 text-xs bg-white border border-[#E5EBE6] rounded-lg"
                  />
                </div>
                <button
                  type="submit"
                  disabled={simLoading}
                  className="py-2 px-4 rounded-lg bg-[#174D3A] hover:bg-[#123d2e] text-white text-xs font-semibold"
                >
                  {simLoading ? 'Simulating...' : 'Run Simulation'}
                </button>
              </form>

              {/* 4 Scenario Cards */}
              <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4">
                {simulation.scenarios.map((sc) => (
                  <div
                    key={sc.scenario_code}
                    className={`p-4 rounded-xl border flex flex-col justify-between gap-3 ${
                      sc.shortage_prevented && sc.source_above_safety_stock && sc.batch_expiry_satisfied
                        ? 'border-[#299D78] bg-[#F5F8F5]'
                        : 'border-[#E5EBE6] bg-white'
                    }`}
                  >
                    <div className="space-y-2">
                      <h3 className="text-xs font-bold text-[#174D3A] uppercase tracking-wide">{sc.scenario_name}</h3>
                      <p className="text-[11px] text-[#68756E]">{sc.notes}</p>

                      <div className="space-y-1.5 pt-2 border-t border-[#E5EBE6] text-xs">
                        <div className="flex justify-between">
                          <span className="text-[#77827B]">{simulation.destination_facility.code} Stock:</span>
                          <strong className="tabular-nums">{sc.destination_stock_before} → {sc.destination_stock_after}</strong>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-[#77827B]">{simulation.destination_facility.code} Days:</span>
                          <strong className="tabular-nums">
                            {sc.destination_days_before ?? 'N/A'}d → {sc.destination_days_after ?? 'N/A'}d
                          </strong>
                        </div>
                        {simulation.source_facility && (
                          <div className="flex justify-between">
                            <span className="text-[#77827B]">{simulation.source_facility.code} Stock:</span>
                            <strong className="tabular-nums">{sc.source_stock_before} → {sc.source_stock_after}</strong>
                          </div>
                        )}
                        <div className="flex justify-between">
                          <span className="text-[#77827B]">Est. Cost:</span>
                          <strong className="tabular-nums">${sc.estimated_total_cost.toFixed(2)}</strong>
                        </div>
                      </div>
                    </div>

                    <div className="space-y-1 pt-2 border-t border-[#E5EBE6] text-[11px]">
                      <div className="flex items-center gap-1.5">
                        {sc.shortage_prevented ? (
                          <CheckCircle2 className="w-3.5 h-3.5 text-[#299D78]" />
                        ) : (
                          <XCircle className="w-3.5 h-3.5 text-[#D9534F]" />
                        )}
                        <span>Shortage Prevented: <strong>{sc.shortage_prevented ? 'Yes' : 'No'}</strong></span>
                      </div>
                      <div className="flex items-center gap-1.5">
                        {sc.source_above_safety_stock ? (
                          <CheckCircle2 className="w-3.5 h-3.5 text-[#299D78]" />
                        ) : (
                          <AlertTriangle className="w-3.5 h-3.5 text-[#D9534F]" />
                        )}
                        <span>Source Above Safety: <strong>{sc.source_above_safety_stock ? 'Yes' : 'Breached'}</strong></span>
                      </div>
                      <div className="flex items-center gap-1.5">
                        {sc.batch_expiry_satisfied ? (
                          <CheckCircle2 className="w-3.5 h-3.5 text-[#299D78]" />
                        ) : (
                          <AlertTriangle className="w-3.5 h-3.5 text-[#D9534F]" />
                        )}
                        <span>Expiry Valid: <strong>{sc.batch_expiry_satisfied ? 'Yes' : 'Insufficient'}</strong></span>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

