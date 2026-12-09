import React from 'react';
import { AlertCircle, ArrowLeft } from 'lucide-react';

export default class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  componentDidCatch(error, info) {
    console.error('MediStock UI ErrorBoundary caught unexpected rendering error:', error, info);
  }

  handleReturnToLogin = () => {
    this.setState({ hasError: false });
    window.location.replace('/login');
  };

  render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-screen bg-[#F5F8F5] flex items-center justify-center p-6">
          <div className="max-w-md w-full bg-white border border-[#E5EBE6] rounded-2xl p-8 shadow-card space-y-5 text-center">
            <div className="w-12 h-12 rounded-xl bg-[#DCECE3] text-[#174D3A] flex items-center justify-center mx-auto">
              <AlertCircle className="w-6 h-6" />
            </div>
            <div className="space-y-1.5">
              <h1 className="text-lg font-bold text-[#25312B]">Something went wrong</h1>
              <p className="text-xs text-[#77827B] leading-relaxed">
                MediStock AI was unable to display this view. Please return to the login page to continue.
              </p>
            </div>
            <button
              type="button"
              onClick={this.handleReturnToLogin}
              className="w-full inline-flex items-center justify-center gap-2 py-2.5 px-4 rounded-lg bg-[#174D3A] text-white text-xs font-semibold hover:bg-[#123d2e] transition-colors"
            >
              <ArrowLeft className="w-4 h-4" />
              Return to Login
            </button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
