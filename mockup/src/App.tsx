import { lazy } from "react";
import { Navigate, Route, Routes } from "react-router";
import { AdminArea, BrandArea, ShopArea } from "@/components/layout/Areas";
import { PublicShell } from "@/components/layout/PublicShell";
import Welcome from "@/pages/Welcome";
import Login from "@/pages/auth/Login";
import Signup from "@/pages/auth/Signup";
import NewDropoff from "@/pages/shop/NewDropoff";
import Processing from "@/pages/shop/Processing";
import Result from "@/pages/shop/Result";
import Blocked from "@/pages/shop/Blocked";
import Held from "@/pages/shop/Held";
import { AuthProvider, RequireRole } from "@/state/auth";
import { DropoffProvider } from "@/state/dropoff";
import { StoreProvider } from "@/state/store";

// Chart- and map-heavy screens load on demand so the shop app stays light on cheap phones
const Passport = lazy(() => import("@/pages/Passport"));
const BrandDashboard = lazy(() => import("@/pages/BrandDashboard"));
const EprReport = lazy(() => import("@/pages/EprReport"));
const Auditor = lazy(() => import("@/pages/Auditor"));

export default function App() {
  return (
    <AuthProvider>
      <StoreProvider>
        <DropoffProvider>
          <Routes>
            <Route element={<PublicShell />}>
              <Route index element={<Welcome />} />
              <Route path="login" element={<Login />} />
              <Route path="signup" element={<Signup />} />
            </Route>

            <Route element={<RequireRole role="shopkeeper" />}>
              <Route path="shop" element={<ShopArea />}>
                <Route index element={<NewDropoff />} />
                <Route path="processing" element={<Processing />} />
                <Route path="result" element={<Result />} />
                <Route path="blocked" element={<Blocked />} />
                <Route path="held" element={<Held />} />
                <Route path="passport" element={<Passport />} />
              </Route>
            </Route>

            <Route element={<RequireRole role="brand" />}>
              <Route path="brand" element={<BrandArea />}>
                <Route index element={<BrandDashboard />} />
                <Route path="report" element={<EprReport />} />
              </Route>
            </Route>

            <Route element={<RequireRole role="admin" />}>
              <Route path="admin" element={<AdminArea />}>
                <Route index element={<Auditor />} />
              </Route>
            </Route>

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </DropoffProvider>
      </StoreProvider>
    </AuthProvider>
  );
}
