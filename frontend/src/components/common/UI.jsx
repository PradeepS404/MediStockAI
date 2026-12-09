import React, { useEffect, useId, useState } from 'react';
import {
  AlertOctagon,
  AlertTriangle,
  ArrowDown,
  ArrowUp,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  Loader2,
  Search,
  X,
} from 'lucide-react';

export function StatusBadge({ status, size = 'sm' }) {
  const norm = String(status || '').toUpperCase();
  let cls = 'bg-[#DCECE3] text-[#174D3A] border-[#c4dfd0]';
  let Icon = null;

  if (
    ['CRITICAL', 'OUT OF STOCK', 'EXPIRED', 'REJECTED', 'CRITICAL STOCK', 'INACTIVE'].includes(norm)
  ) {
    cls = 'bg-[#FDECEC] text-[#B42E2A] border-[#f5c2c0]';
    Icon = AlertOctagon;
  } else if (
    ['HIGH', 'LOW STOCK', 'PENDING APPROVAL', 'EXPIRING WITHIN 7 DAYS', 'EXPIRING WITHIN 30 DAYS', 'MEDIUM', 'DRAFT', 'RECOMMENDED', 'INSUFFICIENT'].includes(norm)
  ) {
    cls = 'bg-[#FDF4E7] text-[#8F5710] border-[#f5d8ad]';
    Icon = norm.includes('EXPIRING') || norm === 'PENDING APPROVAL' ? Clock : AlertTriangle;
  } else if (
    ['APPROVED', 'ORDERED', 'IN TRANSIT', 'EXPIRING WITHIN 90 DAYS'].includes(norm)
  ) {
    cls = 'bg-[#E6F4EE] text-[#174D3A] border-[#bde0cf]';
    Icon = Clock;
  } else if (
    ['HEALTHY STOCK', 'LOW', 'SAFE', 'COMPLETED', 'RECEIVED', 'ACTIVE', 'SUFFICIENT'].includes(norm)
  ) {
    cls = 'bg-[#E4F6EE] text-[#174D3A] border-[#b7e4d1]';
    Icon = CheckCircle2;
  }

  const sizeCls = size === 'xs' ? 'px-2 py-0.5 text-[11px]' : 'px-2.5 py-0.5 text-xs';
  return (
    <span className={`inline-flex items-center gap-1 rounded-full border font-semibold whitespace-nowrap ${sizeCls} ${cls}`}>
      {Icon && <Icon className="w-3 h-3 shrink-0" aria-hidden="true" />}
      <span>{status}</span>
    </span>
  );
}

export function KpiCard({ title, value, description, icon: Icon, trend, accent = 'emerald', onClick }) {
  const accentMap = {
    forest: 'bg-[#DCECE3] text-[#174D3A]',
    emerald: 'bg-[#E4F6EE] text-[#1D7B5C]',
    amber: 'bg-[#FDF4E7] text-[#8F5710]',
    red: 'bg-[#FDECEC] text-[#B42E2A]',
  };
  return (
    <button
      type="button"
      onClick={onClick}
      className="w-full text-left bg-white border border-[#E5EBE6] rounded-xl p-5 shadow-card hover:border-[#299D78] transition-colors flex flex-col justify-between gap-3"
    >
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-medium uppercase tracking-wide text-[#5B6760]">{title}</p>
          <p className="text-2xl font-bold text-[#25312B] mt-1 tabular-nums">{value}</p>
        </div>
        {Icon && (
          <div className={`w-10 h-10 rounded-lg flex items-center justify-center shrink-0 ${accentMap[accent] || accentMap.emerald}`}>
            <Icon className="w-5 h-5" aria-hidden="true" />
          </div>
        )}
      </div>
      <div className="flex items-center justify-between gap-2 text-xs">
        <span className="text-[#5B6760] truncate">{description}</span>
        {trend && <span className="font-semibold text-[#174D3A] shrink-0">{trend}</span>}
      </div>
    </button>
  );
}

export function Modal({ open, onClose, title, subtitle, children, maxWidth = 'max-w-xl' }) {
  const titleId = useId();

  useEffect(() => {
    if (!open) return undefined;
    const onKey = (e) => {
      if (e.key === 'Escape') onClose?.();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
      role="presentation"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose?.();
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        className={`bg-white border border-[#E5EBE6] rounded-xl shadow-lg w-full ${maxWidth} max-h-[90vh] flex flex-col`}
      >
        <div className="flex items-start justify-between px-6 py-4 border-b border-[#E5EBE6]">
          <div>
            <h3 id={titleId} className="text-lg font-semibold text-[#25312B]">{title}</h3>
            {subtitle && <p className="text-xs text-[#5B6760] mt-0.5">{subtitle}</p>}
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-2 rounded-lg text-[#5B6760] hover:bg-[#F5F8F5] hover:text-[#25312B]"
            aria-label="Close dialog"
          >
            <X className="w-5 h-5" aria-hidden="true" />
          </button>
        </div>
        <div className="p-6 overflow-y-auto">{children}</div>
      </div>
    </div>
  );
}

export function ConfirmDialog({ open, onClose, onConfirm, title, message, confirmLabel = 'Confirm', danger = false, loading = false }) {
  if (!open) return null;
  return (
    <Modal open={open} onClose={onClose} title={title} maxWidth="max-w-md">
      <div className="space-y-4">
        <div className="flex items-start gap-3">
          <div className={`w-9 h-9 rounded-lg flex items-center justify-center shrink-0 ${danger ? 'bg-[#FDECEC] text-[#B42E2A]' : 'bg-[#DCECE3] text-[#174D3A]'}`}>
            <AlertTriangle className="w-5 h-5" aria-hidden="true" />
          </div>
          <p className="text-sm text-[#25312B] leading-relaxed">{message}</p>
        </div>
        <div className="flex justify-end gap-2 pt-2">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2 text-sm font-medium rounded-lg border border-[#E5EBE6] text-[#25312B] hover:bg-[#F5F8F5]"
          >
            Cancel
          </button>
          <button
            type="button"
            disabled={loading}
            onClick={onConfirm}
            className={`px-4 py-2 text-sm font-medium rounded-lg text-white disabled:opacity-60 ${
              danger ? 'bg-[#B42E2A] hover:bg-[#992522]' : 'bg-[#174D3A] hover:bg-[#123d2e]'
            }`}
          >
            {loading ? 'Processing...' : confirmLabel}
          </button>
        </div>
      </div>
    </Modal>
  );
}

export function LoadingState({ label = 'Loading clinical supply intelligence...' }) {
  return (
    <div className="flex flex-col items-center justify-center py-16 text-[#5B6760]" role="status" aria-live="polite">
      <Loader2 className="w-7 h-7 animate-spin text-[#1D7B5C] mb-2" aria-hidden="true" />
      <p className="text-sm">{label}</p>
    </div>
  );
}

export function EmptyState({ title = 'No records found', description = 'Try adjusting your search or filter criteria.', action }) {
  return (
    <div className="bg-white border border-[#E5EBE6] rounded-xl p-10 text-center">
      <CheckCircle2 className="w-8 h-8 text-[#1D7B5C] mx-auto mb-2 opacity-80" aria-hidden="true" />
      <h4 className="text-sm font-semibold text-[#25312B]">{title}</h4>
      <p className="text-xs text-[#5B6760] mt-1 max-w-md mx-auto">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function ErrorBanner({ message, onDismiss }) {
  if (!message) return null;
  return (
    <div role="alert" className="bg-[#FDECEC] border border-[#f5c2c0] text-[#B42E2A] px-4 py-3 rounded-xl text-sm flex items-center justify-between gap-3">
      <div className="flex items-center gap-2">
        <AlertTriangle className="w-4 h-4 shrink-0" aria-hidden="true" />
        <span>{message}</span>
      </div>
      {onDismiss && (
        <button type="button" onClick={onDismiss} className="text-xs font-semibold underline">
          Dismiss
        </button>
      )}
    </div>
  );
}

export function SearchBar({ value, onChange, placeholder = 'Search...' }) {
  return (
    <div className="relative flex-1 min-w-[200px]">
      <Search className="w-4 h-4 text-[#5B6760] absolute left-3 top-1/2 -translate-y-1/2" aria-hidden="true" />
      <input
        type="search"
        aria-label={placeholder}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        className="w-full pl-9 pr-3 py-2 text-sm bg-white border border-[#E5EBE6] rounded-lg text-[#25312B] placeholder:text-[#5B6760] focus:border-[#299D78]"
      />
    </div>
  );
}

export function DataTable({
  columns,
  rows,
  sortKey,
  sortDir,
  onSort,
  emptyTitle = 'No matching records',
  pageSize = 20,
}) {
  const [page, setPage] = useState(1);

  useEffect(() => {
    setPage(1);
  }, [rows?.length]);

  if (!rows || rows.length === 0) {
    return <EmptyState title={emptyTitle} />;
  }

  const totalPages = Math.max(1, Math.ceil(rows.length / pageSize));
  const safePage = Math.min(page, totalPages);
  const startIdx = (safePage - 1) * pageSize;
  const visibleRows = rows.slice(startIdx, startIdx + pageSize);

  return (
    <div className="bg-white border border-[#E5EBE6] rounded-xl shadow-card overflow-hidden">
      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="bg-[#F5F8F5] border-b border-[#E5EBE6]">
              {columns.map((col) => {
                const isSorted = col.sortable && sortKey === col.key;
                const ariaSort = col.sortable
                  ? isSorted
                    ? sortDir === 'asc'
                      ? 'ascending'
                      : 'descending'
                    : 'none'
                  : undefined;
                return (
                  <th
                    key={col.key}
                    scope="col"
                    aria-sort={ariaSort}
                    className="px-4 py-3 text-xs font-semibold uppercase tracking-wider text-[#5B6760] whitespace-nowrap"
                  >
                    {col.sortable && onSort ? (
                      <button
                        type="button"
                        onClick={() => onSort(col.key)}
                        className="inline-flex items-center gap-1 hover:text-[#174D3A] font-semibold uppercase tracking-wider"
                      >
                        <span>{col.label}</span>
                        {isSorted && (
                          sortDir === 'asc'
                            ? <ArrowUp className="w-3 h-3" aria-hidden="true" />
                            : <ArrowDown className="w-3 h-3" aria-hidden="true" />
                        )}
                      </button>
                    ) : (
                      col.label
                    )}
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody className="divide-y divide-[#E5EBE6] text-sm">
            {visibleRows.map((row, idx) => (
              <tr key={row.id || row.batch_id || startIdx + idx} className="hover:bg-[#F5F8F5]/60 transition-colors">
                {columns.map((col) => (
                  <td key={col.key} className={`px-4 py-3 text-[#25312B] ${col.className || ''}`}>
                    {col.render ? col.render(row) : row[col.key]}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {totalPages > 1 && (
        <div className="px-4 py-3 border-t border-[#E5EBE6] bg-[#F5F8F5] flex items-center justify-between gap-3 text-xs text-[#5B6760]">
          <span>
            Showing {startIdx + 1}–{Math.min(startIdx + pageSize, rows.length)} of {rows.length}
          </span>
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              disabled={safePage <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              aria-label="Previous page"
              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-[#E5EBE6] bg-white text-[#25312B] disabled:opacity-50"
            >
              <ChevronLeft className="w-3.5 h-3.5" aria-hidden="true" /> Prev
            </button>
            <span className="px-2 font-medium text-[#25312B]">
              Page {safePage} / {totalPages}
            </span>
            <button
              type="button"
              disabled={safePage >= totalPages}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              aria-label="Next page"
              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-[#E5EBE6] bg-white text-[#25312B] disabled:opacity-50"
            >
              Next <ChevronRight className="w-3.5 h-3.5" aria-hidden="true" />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
