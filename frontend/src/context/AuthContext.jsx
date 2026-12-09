import React, { useCallback, useEffect, useState } from 'react';
import AuthContext from './authContextInstance';
import { authApi, facilitiesApi } from '../services/api';

function clearStoredSession() {
  try {
    localStorage.removeItem('medistock_token');
    sessionStorage.removeItem('medistock_token');
    localStorage.removeItem('medistock_user');
    sessionStorage.removeItem('medistock_user');
  } catch {
    // ignore storage access errors
  }
}

function readStoredToken() {
  try {
    const token = localStorage.getItem('medistock_token') || sessionStorage.getItem('medistock_token');
    return token && token !== 'undefined' && token !== 'null' ? token : null;
  } catch {
    return null;
  }
}

function readStoredUser() {
  try {
    const raw = localStorage.getItem('medistock_user') || sessionStorage.getItem('medistock_user');
    if (!raw || raw === 'undefined' || raw === 'null') return null;
    const parsed = JSON.parse(raw);
    if (parsed && typeof parsed === 'object' && parsed.id && parsed.role) {
      return parsed;
    }
    clearStoredSession();
    return null;
  } catch {
    clearStoredSession();
    return null;
  }
}

export function AuthProvider({ children }) {
  const initialToken = readStoredToken();
  const initialUser = initialToken ? readStoredUser() : null;

  const [user, setUser] = useState(initialUser);
  const [authStatus, setAuthStatus] = useState(
    initialToken ? 'loading' : 'unauthenticated'
  );
  const [authError, setAuthError] = useState(null);
  const [selectedFacility, setSelectedFacility] = useState(() =>
    initialUser?.role === 'FACILITY_MANAGER' && initialUser?.assigned_facility_id
      ? initialUser.assigned_facility_id
      : 'all'
  );
  const [facilities, setFacilities] = useState([]);

  useEffect(() => {
    const token = readStoredToken();
    if (!token) {
      clearStoredSession();
      setUser(null);
      setAuthStatus('unauthenticated');
      setAuthError(null);
      return;
    }

    let cancelled = false;
    setAuthStatus('loading');
    setAuthError(null);

    authApi
      .me()
      .then((data) => {
        if (cancelled) return;
        if (data?.user && data.user.id && data.user.role) {
          setUser(data.user);
          setAuthStatus('authenticated');
          setAuthError(null);
          if (data.user.role === 'FACILITY_MANAGER' && data.user.assigned_facility_id) {
            setSelectedFacility(data.user.assigned_facility_id);
          }
        } else {
          clearStoredSession();
          setUser(null);
          setAuthStatus('unauthenticated');
        }
      })
      .catch((err) => {
        if (cancelled) return;
        const status = err?.response?.status;
        if (status === 401 || status === 403) {
          // Expired or invalid session: transition cleanly to unauthenticated
          clearStoredSession();
          setUser(null);
          setAuthStatus('unauthenticated');
          setAuthError(null);
        } else {
          // Backend unreachable or initialization error: do not leave stale fake session
          console.error('[MediStock Auth] Session initialization check failed:', err?.message || err);
          clearStoredSession();
          setUser(null);
          setAuthStatus('error');
          setAuthError('Unable to verify session right now.');
        }
      });

    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (authStatus === 'authenticated' && user) {
      facilitiesApi
        .list()
        .then((d) => setFacilities(d.facilities || []))
        .catch(() => setFacilities([]));
    } else {
      setFacilities([]);
    }
  }, [authStatus, user]);

  const login = useCallback(async (email, password, rememberMe = true) => {
    setAuthError(null);
    const data = await authApi.login({ email, password, remember_me: rememberMe });
    const storage = rememberMe ? localStorage : sessionStorage;
    storage.setItem('medistock_token', data.access_token);
    storage.setItem('medistock_user', JSON.stringify(data.user));
    setUser(data.user);
    setAuthStatus('authenticated');
    if (data.user?.role === 'FACILITY_MANAGER' && data.user?.assigned_facility_id) {
      setSelectedFacility(data.user.assigned_facility_id);
    } else {
      setSelectedFacility('all');
    }
    return data.user;
  }, []);

  const logout = useCallback(() => {
    clearStoredSession();
    setUser(null);
    setAuthStatus('unauthenticated');
    setAuthError(null);
    setSelectedFacility('all');
  }, []);

  const loading = authStatus === 'loading';

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        authStatus,
        authError,
        login,
        logout,
        facilities,
        setFacilities,
        selectedFacility,
        setSelectedFacility,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}
