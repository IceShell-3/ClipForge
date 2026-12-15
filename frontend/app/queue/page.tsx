"use client";

import { RenderQueuePage } from "@/views/RenderQueuePage";
import { useWorkspace } from "@/components/WorkspaceProvider";

export default function QueuePage() {
  const { renders, apiBaseUrl, refreshAll } = useWorkspace();
  return (
    <RenderQueuePage jobs={renders} apiBaseUrl={apiBaseUrl} onRefresh={refreshAll} />
  );
}