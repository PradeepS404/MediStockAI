import { createContext } from 'react';

export const DEFAULT_AUTH_STATE = {
  user: null,
  loading: false,
  authStatus: 'unauthenticated', // 'loading' | 'authenticated' | 'unauthenticated' | 'error'
  authError: null,
  login: async () => {
    throw new Error('Authentication service is initializing.');
  },
  logout: () => {},
  facilities: [],
  setFacilities: () => {},
  selectedFacility: 'all',
  setSelectedFacility: () => {},
};

const AuthContext = createContext(DEFAULT_AUTH_STATE);

export default AuthContext;

