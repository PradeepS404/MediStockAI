import { useContext } from 'react';
import AuthContext, { DEFAULT_AUTH_STATE } from '../context/authContextInstance';

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    console.error('useAuth() was called outside of AuthProvider; returning unauthenticated fallback state.');
    return DEFAULT_AUTH_STATE;
  }
  return ctx;
}

