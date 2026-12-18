import type { DropoffStatus } from "@/api";

export const STATUS_VARIANT: Record<DropoffStatus, "default" | "success" | "warning" | "danger"> = {
  received: "default",
  processing: "default",
  approved: "default",
  retake_requested: "warning",
  held: "warning",
  payout_failed: "warning",
  paid: "success",
  blocked: "danger",
  rejected: "danger",
};

/** For the English consoles. The shop app uses the `status.*` strings. */
export const statusText = (s: DropoffStatus) => s.replace(/_/g, " ");
