"use client";

import { useRouter } from "next/navigation";
import { DashboardPage } from "@/views/DashboardPage";
import { useWorkspace } from "@/components/WorkspaceProvider";

export default function HomePage() {
  const { dashboard, capabilities, loading } = useWorkspace();
  const router = useRouter();
  return (
    <DashboardPage
      summary={dashboard}
      capabilities={capabilities}
      loading={loading}
      onNavigate={(tab) => {
        const path = tab === "media" ? "/media" : tab === "studio" ? "/studio" : "/queue";
        router.push(path);
      }}
    />
  );
}