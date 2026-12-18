import { Component } from "react";
import { QueryErrorResetBoundary } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { CloudOff } from "lucide-react";
import { useErrorText } from "@/api/hooks";
import { Button } from "@/components/ui/button";

function Message({ error, retry }: { error: unknown; retry: () => void }) {
  const { t } = useTranslation();
  const errorText = useErrorText();
  return (
    <div className="mx-auto max-w-[420px] px-4 pt-16 text-center" role="alert">
      <CloudOff className="mx-auto size-10 text-muted-foreground" />
      <p className="my-4 font-semibold">{errorText(error)}</p>
      <Button onClick={retry}>{t("err.retry")}</Button>
    </div>
  );
}

class Boundary extends Component<{ onReset: () => void; children: React.ReactNode }, { error: unknown }> {
  state = { error: null };
  static getDerivedStateFromError = (error: unknown) => ({ error });
  retry = () => {
    this.props.onReset();
    this.setState({ error: null });
  };
  render() {
    return this.state.error ? <Message error={this.state.error} retry={this.retry} /> : this.props.children;
  }
}

/** Shows what went wrong in place of the page, with a button to try again. */
export function Failure({ children }: { children: React.ReactNode }) {
  return <QueryErrorResetBoundary>{({ reset }) => <Boundary onReset={reset}>{children}</Boundary>}</QueryErrorResetBoundary>;
}
