"use client";

import { AnalysisPage } from "@/views/AnalysisPage";
import { useWorkspace } from "@/components/WorkspaceProvider";

export default function AnalysisRoutePage() {
  const { media, profiles, projects, apiBaseUrl, analysisAssetId, goStudio, refreshAll } =
    useWorkspace();

  return (
    <AnalysisPage
      assets={media}
      profiles={profiles}
      projects={projects}
      apiBaseUrl={apiBaseUrl}
      initialAssetId={analysisAssetId}
      onAccepted={(projectId) => {
        goStudio(projectId);
        void refreshAll();
      }}
    />
  );
}