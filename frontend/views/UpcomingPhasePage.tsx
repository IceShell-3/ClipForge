import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

interface UpcomingPhasePageProps {
  title: string;
  phase: string;
  description: string;
  plannedCapabilities: string[];
  readinessNote: string;
}

export function UpcomingPhasePage({
  title,
  phase,
  description,
  plannedCapabilities,
  readinessNote,
}: UpcomingPhasePageProps) {
  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        <Badge variant="warning">{phase}</Badge>
      </div>
      <p className="max-w-2xl text-sm text-muted-foreground">{description}</p>

      <Card>
        <CardHeader>
          <CardTitle>Scheduled Capabilities (No Mocked Data)</CardTitle>
          <CardDescription>{readinessNote}</CardDescription>
        </CardHeader>
        <CardContent>
          <ul className="list-disc space-y-2 pl-5 text-sm text-muted-foreground">
            {plannedCapabilities.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </CardContent>
      </Card>
    </div>
  );
}
