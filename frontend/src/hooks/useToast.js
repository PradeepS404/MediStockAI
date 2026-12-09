import { useContext } from 'react';
import ToastContext from '../context/toastContextInstance';

export function useToast() {
  return useContext(ToastContext) || { showToast: () => {} };
}

