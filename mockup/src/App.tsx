import { Navigate, Route, Routes } from "react-router";
import { AppShell } from "@/components/layout/AppShell";
import Home from "@/pages/Home";
import { DropoffProvider } from "@/state/dropoff";
import NewDropoff from "@/pages/shop/NewDropoff";
import Processing from "@/pages/shop/Processing";
import Result from "@/pages/shop/Result";
import Blocked from "@/pages/shop/Blocked";
import Held from "@/pages/shop/Held";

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
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </DropoffProvider>
  );
}
