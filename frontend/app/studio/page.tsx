"use client";

import { useRouter } from "next/navigation";
import { StudioPage } from "@/views/StudioPage";
import { useWorkspace } from "@/components/WorkspaceProvider";

export default function StudioRoutePage() {
  const router = useRouter();
  const {
    projects,
    media,
    profiles,
    capabilities,
    apiBaseUrl,
    selectedProjectId,
    setSelectedProjectId,
    refreshAll,
    goQueue,
  } = useWorkspace();

  return (
    <StudioPage
      projects={projects}
      assets={media}
      profiles={profiles}
      capabilities={capabilities}
      apiBaseUrl={apiBaseUrl}
      selectedProjectId={selectedProjectId}
      onSelectProject={(id) => {
        setSelectedProjectId(id);
        if (id) {
          router.push(`/studio?project=${encodeURIComponent(id)}`);
        } else {
          router.push("/studio");
        }
      }}
      onRefreshAll={refreshAll}
      onNavigateQueue={goQueue}
    />
  );
}