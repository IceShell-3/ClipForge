"use client";

import { UpcomingPhasePage } from "@/views/UpcomingPhasePage";

export default function CampaignsPage() {
  return (
    <UpcomingPhasePage
      title="Campaign Manager & Compliance"
      phase="Phase 4"
      description="Structured, non-hardcoded campaign rule management with AI rule extraction, mandatory human confirmation, compliance verification, and optional ethical/halal content filtering."
      readinessNote="Structured campaign schema (config/campaign_schema.json) and PostgreSQL-ready campaigns table are already migrated."
      plannedCapabilities={[
        "Import campaign briefs, screenshots, PDFs, branding assets, and example videos",
        "AI-assisted rule extraction with ambiguity/contradiction flags and explicit confirmation gate",
        "Compliance Engine classifying every check as Passed, Failed, Manual Review Required, or Not Applicable",
        "Optional configurable Ethical & Halal Content Filter with manual review flags",
      ]}
    />
  );
}