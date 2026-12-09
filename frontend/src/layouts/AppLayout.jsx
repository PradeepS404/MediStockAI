import React, { useEffect, useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import { format } from 'date-fns';
import {
  Activity,
  ArrowLeftRight,
  BarChart3,
  Bell,
  Building2,
  ChevronLeft,
  ChevronRight,
  Clock,
  LayoutDashboard,
  LogOut,
  Menu,
  Package,
  Pill,
  Settings,
  ShieldCheck,
  ShoppingCart,
  Sparkles,
  Users,
  X,
} from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { notificationsApi } from '../services/api';
import { StatusBadge } from '../components/common/UI';

export default function AppLayout() {
  const { user, logout, facilities, selectedFacility, setSelectedFacility } = useAuth();
  const navigate = useNavigate();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [notifications, setNotifications] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);

  const loadNotifications = () => {
    notificationsApi
      .list()
      .then((d) => {
        setNotifications(d.notifications || []);
        setUnreadCount(d.unread_count || 0);
      })
      .catch(() => {});
  };

  useEffect(() => {
    loadNotifications();
    const timer = setInterval(() => {
      if (document.visibilityState === 'visible') {
        loadNotifications();
      }
    }, 25000);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    if (!notifOpen) return undefined;
    const onKey = (e) => {
      if (e.key === 'Escape') setNotifOpen(false);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [notifOpen]);

  const navItems = [
    { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
    { to: '/inventory', label: 'Inventory', icon: Package },
    { to: '/facilities', label: 'Facilities', icon: Building2 },
    { to: '/medicines', label: 'Medicines', icon: Pill },
    { to: '/predictions', label: 'Predictions', icon: Activity },
    { to: '/expiry', label: 'Expiry Intelligence', icon: Clock },
    { to: '/redistribution', label: 'Redistribution', icon: ArrowLeftRight },
    { to: '/procurement', label: 'Procurement', icon: ShoppingCart },
    { to: '/ai-centre', label: 'AI Decision Centre', icon: Sparkles },
    { to: '/reports', label: 'Reports', icon: BarChart3 },
    { to: '/notifications', label: 'Notifications', icon: Bell, badge: unreadCount },
    { to: '/settings', label: 'Settings', icon: Settings },
  ];

  if (user?.role === 'ADMIN') {
    navItems.push({ to: '/users', label: 'User Management', icon: Users });
  }

  const handleMarkRead = async (n) => {
    try {
      await notificationsApi.markRead(n.id);
      loadNotifications();
      setNotifOpen(false);
      if (n.related_route) navigate(n.related_route);
    } catch {
      // ignore
    }
  };

  const todayLabel = format(new Date(), 'EEEE, MMM d, yyyy');

  return (
    <div className="min-h-screen bg-[#F5F8F5] text-[#25312B] flex">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-[200] focus:px-4 focus:py-2 focus:rounded-lg focus:bg-[#174D3A] focus:text-white focus:text-xs focus:font-semibold"
      >
        Skip to main content
      </a>
      {/* Mobile overlay */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/30 lg:hidden"
          onClick={() => setMobileOpen(false)}
          aria-hidden="true"
        />
      )}

      {/* Sidebar */}
      <aside
        aria-label="Sidebar"
        className={`no-print fixed lg:sticky top-0 left-0 z-40 h-screen bg-white border-r border-[#E5EBE6] flex flex-col transition-all duration-200 ${
          collapsed ? 'w-[74px]' : 'w-64'
        } ${mobileOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'}`}
      >
        <div className="h-16 px-4 border-b border-[#E5EBE6] flex items-center justify-between">
          <div className="flex items-center gap-2.5 overflow-hidden">
            <div className="w-9 h-9 rounded-lg bg-[#174D3A] text-white flex items-center justify-center shrink-0 font-bold text-sm" aria-hidden="true">
              M+
            </div>
            {!collapsed && (
              <div className="truncate">
                <p className="text-sm font-bold text-[#174D3A] leading-tight">MediStock AI</p>
                <p className="text-[11px] text-[#5B6760] truncate">Supply Intelligence</p>
              </div>
            )}
          </div>
          <button
            type="button"
            onClick={() => setCollapsed((c) => !c)}
            className="hidden lg:inline-flex p-1.5 rounded-lg text-[#5B6760] hover:bg-[#F5F8F5]"
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            {collapsed ? <ChevronRight className="w-4 h-4" aria-hidden="true" /> : <ChevronLeft className="w-4 h-4" aria-hidden="true" />}
          </button>
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            aria-label="Close navigation menu"
            className="lg:hidden p-1.5 rounded-lg text-[#5B6760]"
          >
            <X className="w-4 h-4" aria-hidden="true" />
          </button>
        </div>

        <nav aria-label="Main navigation" className="flex-1 overflow-y-auto p-3 space-y-1">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={() => setMobileOpen(false)}
                className={({ isActive }) =>
                  `flex items-center justify-between gap-2.5 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                    isActive
                      ? 'bg-[#DCECE3] text-[#174D3A]'
                      : 'text-[#5B6760] hover:bg-[#F5F8F5] hover:text-[#25312B]'
                  }`
                }
              >
                <span className="flex items-center gap-3 min-w-0">
                  <Icon className="w-4 h-4 shrink-0" aria-hidden="true" />
                  {!collapsed && <span className="truncate">{item.label}</span>}
                </span>
                {!collapsed && item.badge > 0 && (
                  <span className="px-1.5 py-0.5 text-[10px] font-semibold rounded-full bg-[#B42E2A] text-white">
                    {item.badge}
                  </span>
                )}
              </NavLink>
            );
          })}
        </nav>

        {!collapsed && (
          <div className="p-3 border-t border-[#E5EBE6]">
            <div className="bg-[#F5F8F5] border border-[#E5EBE6] rounded-lg p-3">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-[#174D3A]">
                <ShieldCheck className="w-3.5 h-3.5 text-[#1D7B5C]" aria-hidden="true" />
                <span>Clinical Supply Network</span>
              </div>
              <p className="text-[11px] text-[#5B6760] mt-1 leading-snug">
                Predictive stockout, FEFO expiry & redistribution platform.
              </p>
            </div>
          </div>
        )}
      </aside>

      {/* Main Column */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Header */}
        <header className="no-print sticky top-0 z-20 h-16 bg-white border-b border-[#E5EBE6] px-4 lg:px-8 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-2 rounded-lg border border-[#E5EBE6] text-[#25312B]"
              aria-label="Open menu"
            >
              <Menu className="w-4 h-4" aria-hidden="true" />
            </button>
            <div className="min-w-0">
              <p className="text-sm font-semibold text-[#25312B] truncate">
                Welcome, {user?.full_name}
              </p>
              <p className="text-xs text-[#5B6760] truncate">{todayLabel}</p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {/* Facility Selector */}
            <select
              aria-label="Facility selector"
              value={selectedFacility}
              disabled={user?.role === 'FACILITY_MANAGER' && Boolean(user?.assigned_facility_id)}
              onChange={(e) => setSelectedFacility(e.target.value)}
              className="hidden sm:block text-xs font-medium bg-[#F5F8F5] border border-[#E5EBE6] rounded-lg px-3 py-2 text-[#25312B] focus:border-[#299D78] disabled:opacity-75"
            >
              {user?.role !== 'FACILITY_MANAGER' && (
                <option value="all">All Healthcare Facilities (Network)</option>
              )}
              {facilities.map((f) => (
                <option key={f.id} value={f.id}>
                  {f.code} — {f.name.replace(/^Facility [A-Z] - /, '')}
                </option>
              ))}
            </select>

            {/* Notification Bell + Dropdown */}
            <div className="relative">
              <button
                type="button"
                aria-expanded={notifOpen}
                aria-haspopup="true"
                onClick={() => {
                  setNotifOpen((o) => !o);
                  loadNotifications();
                }}
                className="relative p-2 rounded-lg border border-[#E5EBE6] bg-white text-[#5B6760] hover:text-[#174D3A] hover:border-[#299D78]"
                aria-label={`Notifications (${unreadCount} unread)`}
              >
                <Bell className="w-4 h-4" aria-hidden="true" />
                {unreadCount > 0 && (
                  <span className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-[#B42E2A] text-white text-[10px] font-bold flex items-center justify-center">
                    {unreadCount > 9 ? '9+' : unreadCount}
                  </span>
                )}
              </button>

              {notifOpen && (
                <div
                  role="region"
                  aria-label="Recent notifications"
                  className="absolute right-0 mt-2 w-80 sm:w-96 bg-white border border-[#E5EBE6] rounded-xl shadow-lg z-50 overflow-hidden"
                >
                  <div className="px-4 py-3 border-b border-[#E5EBE6] flex items-center justify-between">
                    <span className="text-xs font-semibold text-[#25312B]">
                      Alerts & Notifications ({unreadCount} unread)
                    </span>
                    <button
                      type="button"
                      onClick={() => {
                        setNotifOpen(false);
                        navigate('/notifications');
                      }}
                      className="text-xs font-semibold text-[#174D3A] hover:underline"
                    >
                      View all
                    </button>
                  </div>
                  <div className="max-h-80 overflow-y-auto divide-y divide-[#E5EBE6]">
                    {notifications.slice(0, 6).map((n) => (
                      <button
                        key={n.id}
                        type="button"
                        onClick={() => handleMarkRead(n)}
                        className={`w-full text-left px-4 py-3 hover:bg-[#F5F8F5] transition-colors ${
                          !n.is_read ? 'bg-[#F5F8F5]/70' : ''
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2 mb-1">
                          <StatusBadge status={n.severity} size="xs" />
                          <span className="text-[10px] text-[#5B6760]">{n.category}</span>
                        </div>
                        <p className="text-xs font-semibold text-[#25312B]">{n.title}</p>
                        <p className="text-[11px] text-[#5B6760] mt-0.5 line-clamp-2">{n.message}</p>
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>

            {/* Profile + Logout */}
            <div className="flex items-center gap-2 pl-2 border-l border-[#E5EBE6]">
              <div className="hidden md:block text-right">
                <p className="text-xs font-semibold text-[#25312B] leading-tight">{user?.full_name}</p>
                <p className="text-[10px] font-semibold text-[#174D3A] uppercase tracking-wider">
                  {user?.role?.replace('_', ' ')}
                </p>
              </div>
              <button
                type="button"
                onClick={() => {
                  logout();
                  navigate('/login');
                }}
                title="Sign out"
                aria-label="Sign out"
                className="p-2 rounded-lg border border-[#E5EBE6] text-[#5B6760] hover:text-[#B42E2A] hover:border-[#f5c2c0]"
              >
                <LogOut className="w-4 h-4" aria-hidden="true" />
              </button>
            </div>
          </div>
        </header>

        {/* Page Content */}
        <main id="main-content" tabIndex={-1} className="flex-1 p-4 lg:p-8 max-w-[1600px] w-full mx-auto focus:outline-none">
          <Outlet />
        </main>
      </div>
    </div>
  );
}

