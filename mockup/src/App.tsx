import { lazy } from "react";
import { Navigate, Route, Routes } from "react-router";
import { AppShell } from "@/components/layout/AppShell";
import Home from "@/pages/Home";
import { DropoffProvider } from "@/state/dropoff";
import NewDropoff from "@/pages/shop/NewDropoff";
import Processing from "@/pages/shop/Processing";
import Result from "@/pages/shop/Result";
import Blocked from "@/pages/shop/Blocked";
import Held from "@/pages/shop/Held";
// Chart- and map-heavy screens load on demand so the shop app stays light on cheap phones
const Passport = lazy(() => import("@/pages/Passport"));
const BrandDashboard = lazy(() => import("@/pages/BrandDashboard"));
const EprReport = lazy(() => import("@/pages/EprReport"));
const Auditor = lazy(() => import("@/pages/Auditor"));

export default function App() {
  return (
    <DropoffProvider>
      <Routes>
        <Route element={<AppShell />}>
          <Route index element={<Home />} />
          <Route path="shop">
            <Route index element={<NewDropoff />} />
            <Route path="processing" element={<Processing />} />
            <Route path="result" element={<Result />} />
            <Route path="blocked" element={<Blocked />} />
            <Route path="held" element={<Held />} />
          </Route>
          <Route path="passport" element={<Passport />} />
          <Route path="brand" element={<BrandDashboard />} />
          <Route path="report" element={<EprReport />} />
          <Route path="audit" element={<Auditor />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </DropoffProvider>
  );
}
