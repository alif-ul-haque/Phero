import { lazy, Suspense } from "react";
import { QueryClientProvider } from "@tanstack/react-query";
import { I18nextProvider } from "react-i18next";
import { Navigate, Route, Routes } from "react-router";
import { AdminArea, BrandArea, ShopArea } from "@/components/layout/Areas";
import { PublicShell } from "@/components/layout/PublicShell";
import Welcome from "@/pages/Welcome";
import Login from "@/pages/auth/Login";
import Signup from "@/pages/auth/Signup";
import { RequireApprovedShop } from "@/pages/shop/common";
import ShopHome from "@/pages/shop/ShopHome";
import NewDropoff from "@/pages/shop/NewDropoff";
import Processing from "@/pages/shop/Processing";
import DropoffView from "@/pages/shop/DropoffView";
import Collectors from "@/pages/shop/Collectors";
import RegisterCollector from "@/pages/shop/RegisterCollector";
import Earnings from "@/pages/shop/Earnings";
import { AuthProvider, RequireRole } from "@/state/auth";
import { DropoffProvider } from "@/state/dropoff";
import { queryClient } from "@/api/hooks";
import { english } from "@/i18n";

// Chart- and map-heavy screens load on demand so the shop app stays light on cheap phones
const Passport = lazy(() => import("@/pages/shop/Passport"));
const BrandDashboard = lazy(() => import("@/pages/brand/Dashboard"));
const EprReport = lazy(() => import("@/pages/brand/EprReport"));
const AuditLinks = lazy(() => import("@/pages/brand/AuditLinks"));
const AdminOverview = lazy(() => import("@/pages/admin/Overview"));
const AdminShops = lazy(() => import("@/pages/admin/Shops"));
const AdminReview = lazy(() => import("@/pages/admin/Review"));
const AdminPickups = lazy(() => import("@/pages/admin/Pickups"));
const AdminBrands = lazy(() => import("@/pages/admin/Brands"));
const AdminLedger = lazy(() => import("@/pages/admin/Ledger"));
const SharedAudit = lazy(() => import("@/pages/SharedAudit"));

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <DropoffProvider>
          <Routes>
            <Route element={<PublicShell />}>
              <Route index element={<Welcome />} />
              <Route path="login" element={<Login />} />
              <Route path="signup" element={<Signup />} />
            </Route>

            <Route element={<RequireRole role="shopkeeper" />}>
              <Route path="shop" element={<ShopArea />}>
                <Route index element={<ShopHome />} />
                <Route element={<RequireApprovedShop />}>
                  <Route path="new" element={<NewDropoff />} />
                  <Route path="processing/:id" element={<Processing />} />
                  <Route path="dropoffs/:id" element={<DropoffView />} />
                  <Route path="collectors" element={<Collectors />} />
                  <Route path="collectors/new" element={<RegisterCollector />} />
                  <Route path="collectors/:id" element={<Passport />} />
                  <Route path="earnings" element={<Earnings />} />
                </Route>
              </Route>
            </Route>

            <Route element={<RequireRole role="brand" />}>
              <Route path="brand" element={<BrandArea />}>
                <Route index element={<BrandDashboard />} />
                <Route path="report" element={<EprReport />} />
                <Route path="share" element={<AuditLinks />} />
              </Route>
            </Route>

            <Route element={<RequireRole role="admin" />}>
              <Route path="admin" element={<AdminArea />}>
                <Route index element={<AdminOverview />} />
                <Route path="shops" element={<AdminShops />} />
                <Route path="review" element={<AdminReview />} />
                <Route path="pickups" element={<AdminPickups />} />
                <Route path="brands" element={<AdminBrands />} />
                <Route path="ledger" element={<AdminLedger />} />
              </Route>
            </Route>

            <Route
              path="verify/:token"
              element={
                <I18nextProvider i18n={english}>
                  <Suspense fallback={null}>
                    <SharedAudit />
                  </Suspense>
                </I18nextProvider>
              }
            />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </DropoffProvider>
      </AuthProvider>
    </QueryClientProvider>
  );
}
