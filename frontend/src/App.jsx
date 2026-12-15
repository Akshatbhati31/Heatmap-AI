import { lazy } from 'react'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import AppShell from './components/layout/AppShell'
import { AnalysisProvider } from './hooks/useAnalysis'
import LandingPage from './pages/LandingPage'

// The landing page ships in the entry chunk; app routes load on demand.
const DashboardPage = lazy(() => import('./pages/DashboardPage'))
const NeighborhoodPage = lazy(() => import('./pages/NeighborhoodPage'))
const PlannerPage = lazy(() => import('./pages/PlannerPage'))
const MethodologyPage = lazy(() => import('./pages/MethodologyPage'))
const NotFoundPage = lazy(() => import('./pages/NotFoundPage'))
// Dev-only Liquid Glass comparison lab; never registered in production builds.
const GlassLabPage = import.meta.env.DEV ? lazy(() => import('./pages/GlassLabPage')) : null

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
            {GlassLabPage && <Route path="glass-lab" element={<GlassLabPage />} />}
            <Route path="*" element={<NotFoundPage />} />
          </Route>
        </Routes>
      </AnalysisProvider>
    </BrowserRouter>
  )
}
