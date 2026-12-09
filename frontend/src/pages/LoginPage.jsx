import React, { useState } from 'react';
import { Navigate, useNavigate } from 'react-router-dom';
import { Eye, EyeOff, Lock, Mail, ShieldCheck } from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { useToast } from '../hooks/useToast';
import { getFriendlyErrorMessage } from '../services/api';

export default function LoginPage() {
  const { login, user, authStatus, authError } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPass, setShowPass] = useState(false);
  const [rememberMe, setRememberMe] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  if (authStatus === 'authenticated' && user) {
    return <Navigate to="/dashboard" replace />;
  }

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      await login(email, password, rememberMe);
      navigate('/dashboard');
    } catch (err) {
      const msg =
        err.response?.status === 401 || err.response?.status === 403
          ? getFriendlyErrorMessage(err, 'Invalid email or password.')
          : 'Unable to sign in right now. Please try again.';
      setError(msg);
      showToast(msg, 'error');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F5F8F5] flex items-center justify-center p-4">
      <div className="w-full max-w-4xl grid grid-cols-1 lg:grid-cols-5 bg-white border border-[#E5EBE6] rounded-2xl shadow-card overflow-hidden">
        {/* Left Clinical Context Panel */}
        <div className="lg:col-span-2 bg-[#174D3A] text-white p-8 flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-3 mb-6">
              <div className="w-10 h-10 rounded-xl bg-[#299D78] text-white flex items-center justify-center font-bold text-base">
                M+
              </div>
              <div>
                <h1 className="text-lg font-bold tracking-tight">MediStock AI</h1>
                <p className="text-xs text-[#DCECE3]">Clinical Supply Intelligence</p>
              </div>
            </div>
            <h2 className="text-xl font-semibold leading-snug mb-3">
              Preventing Essential Medicine Stockouts Before They Happen.
            </h2>
            <p className="text-xs text-[#DCECE3] leading-relaxed">
              Enterprise last-mile supply intelligence uniting stockout forecasting, batch FEFO expiry monitoring, inter-facility redistribution, and procurement planning.
            </p>
          </div>

          <div className="mt-8 pt-6 border-t border-white/15 flex items-center gap-2 text-xs text-[#DCECE3]">
            <ShieldCheck className="w-4 h-4 text-[#299D78] shrink-0" />
            <span>Role-Based Healthcare Network Access</span>
          </div>
        </div>

        {/* Right Login Form */}
        <main className="lg:col-span-3 p-8 sm:p-10 flex flex-col justify-center">
          <div className="mb-6">
            <h2 className="text-xl font-bold text-[#25312B]">Sign in to MediStock AI</h2>
            <p className="text-xs text-[#5B6760] mt-1">
              Enter your authorized healthcare facility credentials to continue.
            </p>
          </div>

          {(error || (authStatus === 'error' && authError)) && (
            <div role="alert" className="mb-4 px-3.5 py-2.5 rounded-lg bg-[#FDECEC] border border-[#f5c2c0] text-[#B42E2A] text-xs font-medium">
              {error || authError}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label htmlFor="login-email" className="block text-xs font-semibold text-[#25312B] mb-1.5">Email Address</label>
              <div className="relative">
                <Mail className="w-4 h-4 text-[#5B6760] absolute left-3 top-1/2 -translate-y-1/2" aria-hidden="true" />
                <input
                  id="login-email"
                  type="email"
                  required
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full pl-9 pr-3 py-2.5 text-sm border border-[#E5EBE6] rounded-lg focus:border-[#299D78]"
                  placeholder="Enter your email address"
                />
              </div>
            </div>

            <div>
              <label htmlFor="login-password" className="block text-xs font-semibold text-[#25312B] mb-1.5">Password</label>
              <div className="relative">
                <Lock className="w-4 h-4 text-[#5B6760] absolute left-3 top-1/2 -translate-y-1/2" aria-hidden="true" />
                <input
                  id="login-password"
                  type={showPass ? 'text' : 'password'}
                  required
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full pl-9 pr-10 py-2.5 text-sm border border-[#E5EBE6] rounded-lg focus:border-[#299D78]"
                  placeholder="Enter your password"
                />
                <button
                  type="button"
                  onClick={() => setShowPass((s) => !s)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-[#5B6760] hover:text-[#25312B]"
                  aria-label={showPass ? 'Hide password' : 'Show password'}
                >
                  {showPass ? <EyeOff className="w-4 h-4" aria-hidden="true" /> : <Eye className="w-4 h-4" aria-hidden="true" />}
                </button>
              </div>
            </div>

            <div className="flex items-center justify-between pt-1">
              <label htmlFor="login-remember" className="inline-flex items-center gap-2 text-xs text-[#5B6760] cursor-pointer">
                <input
                  id="login-remember"
                  type="checkbox"
                  checked={rememberMe}
                  onChange={(e) => setRememberMe(e.target.checked)}
                  className="rounded border-[#E5EBE6] text-[#174D3A] focus:ring-[#299D78]"
                />
                <span>Remember me on this device</span>
              </label>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 px-4 rounded-lg bg-[#174D3A] hover:bg-[#123d2e] text-white text-sm font-semibold transition-colors disabled:opacity-60"
            >
              {loading ? 'Signing in...' : 'Sign In'}
            </button>
          </form>
        </main>
      </div>
    </div>
  );
}
