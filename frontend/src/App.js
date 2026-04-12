import { useState, useEffect } from "react";
import "@/App.css";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { AuthProvider, useAuth } from "./context/AuthContext";
import Dashboard from "./pages/Dashboard";
import ToolPage from "./pages/ToolPage";
import LoginPage from "./pages/LoginPage";
import AdminPage from "./pages/AdminPage";
import DeepLinkScannerPage from "./pages/DeepLinkScannerPage";
import VulnSimulatorPage from "./pages/VulnSimulatorPage";
import AICopilotPage from "./pages/AICopilotPage";
import ThreatDashboardPage from "./pages/ThreatDashboardPage";
import EncryptionLabPage from "./pages/EncryptionLabPage";
import ControlCenterPage from "./pages/ControlCenterPage";
import FraudDetectorPage from "./pages/FraudDetectorPage";
import ComparePage from "./pages/ComparePage";
import LearningLabsPage from "./pages/LearningLabsPage";
import { Toaster } from "./components/ui/sonner";
import { Loader2 } from "lucide-react";

function ProtectedRoute({ children, adminOnly = false }) {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="min-h-screen bg-void flex items-center justify-center">
        <div className="text-center">
          <Loader2 className="w-8 h-8 text-cyan animate-spin mx-auto mb-4" />
          <p className="text-muted-foreground font-mono text-sm">AUTHENTICATING...</p>
        </div>
      </div>
    );
  }

  if (user === false) {
    return <Navigate to="/login" replace />;
  }

  if (adminOnly && user?.role !== "admin") {
    return <Navigate to="/" replace />;
  }

  return children;
}

function PublicRoute({ children }) {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="min-h-screen bg-void flex items-center justify-center">
        <Loader2 className="w-8 h-8 text-cyan animate-spin" />
      </div>
    );
  }

  if (user) {
    return <Navigate to="/" replace />;
  }

  return children;
}

function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={
        <PublicRoute>
          <LoginPage />
        </PublicRoute>
      } />
      <Route path="/" element={
        <ProtectedRoute>
          <Dashboard />
        </ProtectedRoute>
      } />
      <Route path="/tool/:toolId" element={
        <ProtectedRoute>
          <ToolPage />
        </ProtectedRoute>
      } />
      <Route path="/admin" element={
        <ProtectedRoute adminOnly>
          <AdminPage />
        </ProtectedRoute>
      } />
      <Route path="/tool/deep-link-scanner" element={
        <ProtectedRoute>
          <DeepLinkScannerPage />
        </ProtectedRoute>
      } />
      <Route path="/tool/vuln-simulator" element={
        <ProtectedRoute>
          <VulnSimulatorPage />
        </ProtectedRoute>
      } />
      <Route path="/tool/ai-copilot" element={
        <ProtectedRoute>
          <AICopilotPage />
        </ProtectedRoute>
      } />
      <Route path="/tool/threat-dashboard" element={
        <ProtectedRoute>
          <ThreatDashboardPage />
        </ProtectedRoute>
      } />
      <Route path="/tool/encryption-lab" element={
        <ProtectedRoute>
          <EncryptionLabPage />
        </ProtectedRoute>
      } />
      <Route path="/tool/control-center" element={
        <ProtectedRoute>
          <ControlCenterPage />
        </ProtectedRoute>
      } />
      <Route path="/tool/fraud-detector" element={
        <ProtectedRoute>
          <FraudDetectorPage />
        </ProtectedRoute>
      } />
      <Route path="/compare" element={
        <ProtectedRoute>
          <ComparePage />
        </ProtectedRoute>
      } />
      <Route path="/learning-labs" element={
        <ProtectedRoute>
          <LearningLabsPage />
        </ProtectedRoute>
      } />
    </Routes>
  );
}

function App() {
  return (
    <div className="App scanlines">
      <AuthProvider>
        <BrowserRouter>
          <AppRoutes />
        </BrowserRouter>
      </AuthProvider>
      <Toaster position="bottom-right" theme="dark" />
    </div>
  );
}

export default App;
