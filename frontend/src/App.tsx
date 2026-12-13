/** Routage de l'application. */

import { Navigate, Route, Routes } from "react-router-dom";
import { RequireAuth } from "./auth";
import { Layout } from "./components/Layout";
import { AlertsPage } from "./pages/Alerts";
import { CalendarPage } from "./pages/CalendarPage";
import { DashboardPage } from "./pages/Dashboard";
import { FarmsPage } from "./pages/Farms";
import { LoginPage } from "./pages/Login";
import { MapPage } from "./pages/MapPage";
import { PlotDetailPage } from "./pages/PlotDetail";
import { PlotsPage } from "./pages/Plots";
import { ReportsPage } from "./pages/Reports";

export function App() {
  return (
    <Routes>
      <Route path="/connexion" element={<LoginPage />} />
      <Route
        element={
          <RequireAuth>
            <Layout />
          </RequireAuth>
        }
      >
        <Route index element={<DashboardPage />} />
        <Route path="parcelles" element={<PlotsPage />} />
        <Route path="parcelles/:plotId" element={<PlotDetailPage />} />
        <Route path="carte" element={<MapPage />} />
        <Route path="alertes" element={<AlertsPage />} />
        <Route path="exploitations" element={<FarmsPage />} />
        <Route path="calendrier" element={<CalendarPage />} />
        <Route path="rapports" element={<ReportsPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
