"use client";

import { MediaLibraryPage } from "@/views/MediaLibraryPage";
import { useWorkspace } from "@/components/WorkspaceProvider";

export default function MediaPage() {
  const { media, apiBaseUrl, refreshAll, handleCreateProjectWithAsset, goAnalysis } =
    useWorkspace();
  return (
    <MediaLibraryPage
      assets={media}
      apiBaseUrl={apiBaseUrl}
      onRefresh={refreshAll}
      onCreateProjectWithAsset={handleCreateProjectWithAsset}
      onFindClips={(asset) => goAnalysis(asset.id)}
    />
  );
}