import { BrowserRouter, Route, Routes } from 'react-router-dom'
import AppShell from './components/layout/AppShell'
import { AnalysisProvider } from './hooks/useAnalysis'
import DashboardPage from './pages/DashboardPage'
import LandingPage from './pages/LandingPage'
import MethodologyPage from './pages/MethodologyPage'
import NeighborhoodPage from './pages/NeighborhoodPage'
import NotFoundPage from './pages/NotFoundPage'
import PlannerPage from './pages/PlannerPage'

export default function App() {
  return (
    <BrowserRouter>
      <AnalysisProvider>
        <Routes>
          <Route element={<AppShell />}>
            <Route index element={<LandingPage />} />
            <Route path="dashboard" element={<DashboardPage />} />
            <Route path="analysis/:zoneId" element={<NeighborhoodPage />} />
            <Route path="planner" element={<PlannerPage />} />
            <Route path="methodology" element={<MethodologyPage />} />
            <Route path="*" element={<NotFoundPage />} />
          </Route>
        </Routes>
      </AnalysisProvider>
    </BrowserRouter>
  )
}
