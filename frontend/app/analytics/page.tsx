"use client";

import { UpcomingPhasePage } from "@/views/UpcomingPhasePage";

export default function AnalyticsPage() {
  return (
    <UpcomingPhasePage
      title="Analytics & Earnings"
      phase="Phase 5"
      description="Track published URLs, campaign associations, eligible views, CPM, payout caps, remaining budgets, production costs, and net profit — strictly from authorized APIs or manual entry."
      readinessNote="Zero fake analytics are ever generated. Dashboard currently reports 0 views and $0.00 earnings until real entries are recorded in Phase 5."
      plannedCapabilities={[
        "Distinguish Estimated vs Approved vs Received payouts",
        "Configurable CPM rates, payout cap scopes, and remaining campaign budget tracking",
        "Production cost and platform fee accounting for real profit calculation",
        "Exportable CSV/JSON/PDF campaign performance reports",
      ]}
    />
  );
}