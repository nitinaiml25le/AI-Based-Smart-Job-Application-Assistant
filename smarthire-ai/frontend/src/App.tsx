import { ReactNode } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import AppShell from "./components/layout/AppShell";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { ThemeProvider } from "./context/ThemeContext";
import { ToastProvider } from "./context/ToastContext";
import AuthPage from "./pages/AuthPage";
import CareerSimulatorPage from "./pages/CareerSimulatorPage";
import ChatbotPage from "./pages/ChatbotPage";
import DashboardPage from "./pages/DashboardPage";
import InterviewPage from "./pages/InterviewPage";
import JobAnalysisPage from "./pages/JobAnalysisPage";
import JobsPage from "./pages/JobsPage";
import JobTrustPage from "./pages/JobTrustPage";
import LandingPage from "./pages/LandingPage";
import LearningSprintPage from "./pages/LearningSprintPage";
import MarketRadarPage from "./pages/MarketRadarPage";
import OpportunitiesPage from "./pages/OpportunitiesPage";
import OutcomesPage from "./pages/OutcomesPage";
import ProfilePage from "./pages/ProfilePage";
import ResumePage from "./pages/ResumePage";
import SkillEvidencePage from "./pages/SkillEvidencePage";
import SkillGapPage from "./pages/SkillGapPage";
import SkillLabPage from "./pages/SkillLabPage";
import TrackerPage from "./pages/TrackerPage";

function ProtectedRoute({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#F7F4EF] dark:bg-[#070B14] text-sm text-slate-400">
        Loading SmartHire.AI Command Center...
      </div>
    );
  }
  if (!user) return <Navigate to="/auth" replace />;
  return <AppShell>{children}</AppShell>;
}

export default function App() {
  return (
    <ThemeProvider>
      <ToastProvider>
        <AuthProvider>
          <BrowserRouter>
            <Routes>
              <Route path="/" element={<LandingPage />} />
              <Route path="/auth" element={<AuthPage />} />
              <Route path="/dashboard" element={<ProtectedRoute><DashboardPage /></ProtectedRoute>} />
              <Route path="/profile" element={<ProtectedRoute><ProfilePage /></ProtectedRoute>} />
              <Route path="/evidence" element={<ProtectedRoute><SkillEvidencePage /></ProtectedRoute>} />
              <Route path="/skill-lab" element={<ProtectedRoute><SkillLabPage /></ProtectedRoute>} />
              <Route path="/simulator" element={<ProtectedRoute><CareerSimulatorPage /></ProtectedRoute>} />
              <Route path="/jobs" element={<ProtectedRoute><JobsPage /></ProtectedRoute>} />
              <Route path="/trust" element={<ProtectedRoute><JobTrustPage /></ProtectedRoute>} />
              <Route path="/job-analysis" element={<ProtectedRoute><JobAnalysisPage /></ProtectedRoute>} />
              <Route path="/job-analysis/:jobId" element={<ProtectedRoute><JobAnalysisPage /></ProtectedRoute>} />
              <Route path="/skills" element={<ProtectedRoute><SkillGapPage /></ProtectedRoute>} />
              <Route path="/sprints" element={<ProtectedRoute><LearningSprintPage /></ProtectedRoute>} />
              <Route path="/resume" element={<ProtectedRoute><ResumePage /></ProtectedRoute>} />
              <Route path="/interview" element={<ProtectedRoute><InterviewPage /></ProtectedRoute>} />
              <Route path="/market" element={<ProtectedRoute><MarketRadarPage /></ProtectedRoute>} />
              <Route path="/opportunities" element={<ProtectedRoute><OpportunitiesPage /></ProtectedRoute>} />
              <Route path="/tracker" element={<ProtectedRoute><TrackerPage /></ProtectedRoute>} />
              <Route path="/outcomes" element={<ProtectedRoute><OutcomesPage /></ProtectedRoute>} />
              <Route path="/chatbot" element={<ProtectedRoute><ChatbotPage /></ProtectedRoute>} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </BrowserRouter>
        </AuthProvider>
      </ToastProvider>
    </ThemeProvider>
  );
}
