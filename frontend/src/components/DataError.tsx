import { Component, type ReactNode } from "react";
import { useQueryErrorResetBoundary } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { errorText } from "@/api/messages";
import { Button } from "@/components/ui/button";

class Boundary extends Component<{ onReset: () => void; fallback: (error: unknown, retry: () => void) => ReactNode; children: ReactNode }, { error: unknown }> {
  state = { error: null as unknown };
  static getDerivedStateFromError(error: unknown) {
    return { error };
  }
  retry = () => {
    this.props.onReset();
    this.setState({ error: null });
  };
  render() {
    return this.state.error ? this.props.fallback(this.state.error, this.retry) : this.props.children;
  }
}

/** When loading a screen's data fails (no connection, server error), say why in plain words and
    offer a retry instead of a blank page. */
export function DataErrorBoundary({ children }: { children: ReactNode }) {
  const { reset } = useQueryErrorResetBoundary();
  const { t } = useTranslation();
  return (
    <Boundary
      onReset={reset}
      fallback={(error, retry) => (
        <div role="alert" className="mx-auto my-10 max-w-md rounded-2xl border bg-card p-5 text-center shadow-card">
          <p className="font-semibold">{errorText(t, error)}</p>
          <Button className="mt-4" onClick={retry}>
            {t("err.retry")}
          </Button>
        </div>
      )}
    >
      {children}
    </Boundary>
  );
}
