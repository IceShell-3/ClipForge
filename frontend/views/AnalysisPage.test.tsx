import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AnalysisPage } from "@/views/AnalysisPage";
import { api } from "@/lib/api";
import type { AnalysisJob, MediaAsset } from "@/lib/types";

vi.mock("@/lib/api", () => ({
  api: {
    latestAnalysis: vi.fn(),
    startAnalysis: vi.fn(),
    getAnalysis: vi.fn(),
    cancelAnalysis: vi.fn(),
    nudgeSuggestion: vi.fn(),
    acceptSuggestion: vi.fn(),
  },
  resolveApiUrl: (path: string) => path,
}));

const asset: MediaAsset = {
  id: "asset-1",
  filename: "interview.mp4",
  media_type: "video",
  source_path: "C:/clips/interview.mp4",
  sha256: "abc",
  file_size_bytes: 1000,
  mime_type: "video/mp4",
  duration_seconds: 30,
  width: 1280,
  height: 720,
  fps: 30,
  video_codec: "h264",
  audio_codec: "aac",
  has_audio: true,
  has_thumbnail: false,
  thumbnail_url: null,
  stream_url: "/api/media/asset-1/stream",
  metadata: {},
  tags: [],
  created_at: "2026-12-04T00:00:00Z",
};

function job(overrides: Partial<AnalysisJob>): AnalysisJob {
  return {
    id: "job-1",
    asset_id: "asset-1",
    editing_profile: "podcasts",
    status: "running",
    stage: "transcribe",
    progress_pct: 40,
    error_message: null,
    whisper_model: "small",
    device: "cpu",
    source_has_captions: false,
    duration_seconds: 30,
    created_at: "2026-12-04T00:00:00Z",
    started_at: "2026-12-04T00:00:01Z",
    finished_at: null,
    hook_source: "signals",
    ollama_model: null,
    prompt: null,
    match_source: "none",
    gemini_allowed: false,
    suggestions: [],
    ...overrides,
  };
}

describe("AnalysisPage", () => {
  beforeEach(() => {
    vi.mocked(api.latestAnalysis).mockResolvedValue(null);
    vi.mocked(api.getAnalysis).mockResolvedValue(job({}));
  });

  it("shows a CPU transcription in progress", async () => {
    vi.mocked(api.startAnalysis).mockResolvedValue(job({}));
    render(
      <AnalysisPage
        assets={[asset]}
        profiles={[{ id: "podcasts", name: "Podcasts", description: "", default_aspect_ratio: "9:16", default_reframe_mode: "center_crop", audio_target_lufs: -14, pacing: "measured" }]}
        projects={[]}
        apiBaseUrl=""
        initialAssetId="asset-1"
        onAccepted={() => undefined}
      />
    );
    fireEvent.click(screen.getByRole("button", { name: /find clips/i }));
    expect(await screen.findByText(/Transcribing on CPU/i)).toBeInTheDocument();
    expect(screen.getByText(/transcribe · 40%/i)).toBeInTheDocument();
  });

  it("sends the already-has-captions choice with Find clips", async () => {
    vi.mocked(api.startAnalysis).mockResolvedValue(job({}));
    render(
      <AnalysisPage
        assets={[asset]}
        profiles={[{ id: "podcasts", name: "Podcasts", description: "", default_aspect_ratio: "9:16", default_reframe_mode: "center_crop", audio_target_lufs: -14, pacing: "measured" }]}
        projects={[]}
        apiBaseUrl=""
        initialAssetId="asset-1"
        onAccepted={() => undefined}
      />
    );
    fireEvent.click(screen.getByRole("checkbox", { name: /already has captions/i }));
    fireEvent.click(screen.getByRole("button", { name: /find clips/i }));
    await waitFor(() =>
      expect(api.startAnalysis).toHaveBeenLastCalledWith("asset-1", "podcasts", true, "")
    );
  });

  it("shows the analysis error and leaves the rail empty", async () => {
    vi.mocked(api.startAnalysis).mockResolvedValue(
      job({ status: "failed", stage: "transcribe", error_message: "Could not download the Whisper small model." })
    );
    render(
      <AnalysisPage
        assets={[asset]}
        profiles={[{ id: "podcasts", name: "Podcasts", description: "", default_aspect_ratio: "9:16", default_reframe_mode: "center_crop", audio_target_lufs: -14, pacing: "measured" }]}
        projects={[]}
        apiBaseUrl=""
        initialAssetId="asset-1"
        onAccepted={() => undefined}
      />
    );
    fireEvent.click(screen.getByRole("button", { name: /find clips/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Could not download the Whisper small model.");
    expect(screen.queryByRole("button", { name: /accept/i })).not.toBeInTheDocument();
  });

  it("accepts a suggestion and opens the project", async () => {
    const onAccepted = vi.fn();
    vi.mocked(api.startAnalysis).mockResolvedValue(
      job({
        status: "completed",
        stage: "score",
        progress_pct: 100,
        device: "cuda",
        suggestions: [
          {
            id: "sug-1",
            rank: 1,
            start_time: 1,
            end_time: 12,
            score: 86,
            reason: "Hook in the opening, speech through the clip.",
            excerpt: "The thing nobody tells",
            components: {},
            accepted_clip_id: null,
            caption_lines: [
              { start: 1, end: 2, words: [{ text: "The", start: 1, end: 1.4 }, { text: "thing", start: 1.4, end: 2 }] },
            ],
          },
        ],
      })
    );
    vi.mocked(api.acceptSuggestion).mockResolvedValue({
      project_id: "project-9",
      clip_id: "clip-9",
      clip: {} as never,
    });
    render(
      <AnalysisPage
        assets={[asset]}
        profiles={[{ id: "podcasts", name: "Podcasts", description: "", default_aspect_ratio: "9:16", default_reframe_mode: "center_crop", audio_target_lufs: -14, pacing: "measured" }]}
        projects={[]}
        apiBaseUrl=""
        initialAssetId="asset-1"
        onAccepted={onAccepted}
      />
    );
    fireEvent.click(screen.getByRole("button", { name: /find clips/i }));
    fireEvent.click(await screen.findByRole("button", { name: "Accept" }));
    await waitFor(() => expect(onAccepted).toHaveBeenCalledWith("project-9"));
    expect(api.acceptSuggestion).toHaveBeenCalledWith("sug-1");
  });

  it("shows Ollama opening-pull progress", async () => {
    vi.mocked(api.startAnalysis).mockResolvedValue(
      job({ status: "running", stage: "opening_pull", progress_pct: 90, device: "cpu" })
    );
    render(
      <AnalysisPage
        assets={[asset]}
        profiles={[{ id: "podcasts", name: "Podcasts", description: "", default_aspect_ratio: "9:16", default_reframe_mode: "center_crop", audio_target_lufs: -14, pacing: "measured" }]}
        projects={[]}
        apiBaseUrl=""
        initialAssetId="asset-1"
        onAccepted={() => undefined}
      />
    );
    fireEvent.click(screen.getByRole("button", { name: /find clips/i }));
    expect(await screen.findByText(/Scoring opening pull with Ollama/i)).toBeInTheDocument();
  });

  it("does not note local signals for a historical latest analysis", async () => {
    vi.mocked(api.latestAnalysis).mockResolvedValue(
      job({
        status: "completed",
        stage: "score",
        progress_pct: 100,
        hook_source: "signals",
        suggestions: [
          {
            id: "s1",
            rank: 1,
            start_time: 0,
            end_time: 15,
            score: 70,
            reason: "Strong opening pull.",
            excerpt: "Wait for it",
            components: {},
            accepted_clip_id: null,
            caption_lines: [],
          },
        ],
      })
    );
    render(
      <AnalysisPage
        assets={[asset]}
        profiles={[{ id: "podcasts", name: "Podcasts", description: "", default_aspect_ratio: "9:16", default_reframe_mode: "center_crop", audio_target_lufs: -14, pacing: "measured" }]}
        projects={[]}
        apiBaseUrl=""
        initialAssetId="asset-1"
        onAccepted={() => undefined}
      />
    );
    await waitFor(() => expect(api.latestAnalysis).toHaveBeenCalled());
    expect(screen.queryByText(/Opening pull from local signals/i)).not.toBeInTheDocument();
  });

  it("notes local signals after completion when hook_source is signals", async () => {
    vi.mocked(api.startAnalysis).mockResolvedValue(
      job({
        status: "completed",
        stage: "score",
        progress_pct: 100,
        hook_source: "signals",
        suggestions: [
          {
            id: "s1",
            rank: 1,
            start_time: 0,
            end_time: 15,
            score: 70,
            reason: "Strong opening pull.",
            excerpt: "Wait for it",
            components: {},
            accepted_clip_id: null,
            caption_lines: [],
          },
        ],
      })
    );
    render(
      <AnalysisPage
        assets={[asset]}
        profiles={[{ id: "podcasts", name: "Podcasts", description: "", default_aspect_ratio: "9:16", default_reframe_mode: "center_crop", audio_target_lufs: -14, pacing: "measured" }]}
        projects={[]}
        apiBaseUrl=""
        initialAssetId="asset-1"
        onAccepted={() => undefined}
      />
    );
    fireEvent.click(screen.getByRole("button", { name: /find clips/i }));
    expect(await screen.findByText(/Opening pull from local signals/i)).toBeInTheDocument();
  });

  it("sends the prompt with Find clips", async () => {
    vi.mocked(api.startAnalysis).mockResolvedValue(job({}));
    render(
      <AnalysisPage
        assets={[asset]}
        profiles={[{ id: "podcasts", name: "Podcasts", description: "", default_aspect_ratio: "9:16", default_reframe_mode: "center_crop", audio_target_lufs: -14, pacing: "measured" }]}
        projects={[]}
        apiBaseUrl=""
        initialAssetId="asset-1"
        onAccepted={() => undefined}
      />
    );
    fireEvent.change(screen.getByRole("textbox", { name: /prompt/i }), { target: { value: "dunks" } });
    fireEvent.click(screen.getByRole("button", { name: /find clips/i }));
    await waitFor(() => expect(api.startAnalysis).toHaveBeenCalledWith("asset-1", "podcasts", false, "dunks"));
  });

  it("shows Matching prompt with Ollama when stage is prompt_match", async () => {
    vi.mocked(api.startAnalysis).mockResolvedValue(
      job({ status: "running", stage: "prompt_match", progress_pct: 75, device: "cpu", prompt: "dunks" })
    );
    render(
      <AnalysisPage
        assets={[asset]}
        profiles={[{ id: "podcasts", name: "Podcasts", description: "", default_aspect_ratio: "9:16", default_reframe_mode: "center_crop", audio_target_lufs: -14, pacing: "measured" }]}
        projects={[]}
        apiBaseUrl=""
        initialAssetId="asset-1"
        onAccepted={() => undefined}
      />
    );
    fireEvent.click(screen.getByRole("button", { name: /find clips/i }));
    expect(await screen.findByText("Matching prompt with Ollama.")).toBeInTheDocument();
  });

  it("shows session keywords note when match_source is keywords after completion", async () => {
    vi.mocked(api.startAnalysis).mockResolvedValue(
      job({
        status: "completed",
        stage: "score",
        progress_pct: 100,
        prompt: "dunks",
        match_source: "keywords",
        suggestions: [
          {
            id: "s1",
            rank: 1,
            start_time: 0,
            end_time: 15,
            score: 70,
            reason: "Matched dunk highlight.",
            excerpt: "huge dunk",
            components: {},
            accepted_clip_id: null,
            caption_lines: [],
          },
        ],
      })
    );
    render(
      <AnalysisPage
        assets={[asset]}
        profiles={[{ id: "podcasts", name: "Podcasts", description: "", default_aspect_ratio: "9:16", default_reframe_mode: "center_crop", audio_target_lufs: -14, pacing: "measured" }]}
        projects={[]}
        apiBaseUrl=""
        initialAssetId="asset-1"
        onAccepted={() => undefined}
      />
    );
    fireEvent.change(screen.getByRole("textbox", { name: /prompt/i }), { target: { value: "dunks" } });
    fireEvent.click(screen.getByRole("button", { name: /find clips/i }));
    expect(await screen.findByText("Prompt matched with keywords.")).toBeInTheDocument();
  });

  it("shows Gemini opening-pull progress when Gemini is allowed", async () => {
    vi.mocked(api.startAnalysis).mockResolvedValue(
      job({ status: "running", stage: "opening_pull", progress_pct: 90, gemini_allowed: true })
    );
    render(
      <AnalysisPage
        assets={[asset]}
        profiles={[{ id: "podcasts", name: "Podcasts", description: "", default_aspect_ratio: "9:16", default_reframe_mode: "center_crop", audio_target_lufs: -14, pacing: "measured" }]}
        projects={[]}
        apiBaseUrl=""
        initialAssetId="asset-1"
        onAccepted={() => undefined}
      />
    );
    fireEvent.click(screen.getByRole("button", { name: /find clips/i }));
    expect(await screen.findByText("Scoring opening pull with Gemini.")).toBeInTheDocument();
  });

  it("shows a completed Gemini opening-pull note", async () => {
    vi.mocked(api.startAnalysis).mockResolvedValue(
      job({ status: "completed", stage: "score", progress_pct: 100, hook_source: "gemini", gemini_allowed: true })
    );
    render(
      <AnalysisPage
        assets={[asset]}
        profiles={[{ id: "podcasts", name: "Podcasts", description: "", default_aspect_ratio: "9:16", default_reframe_mode: "center_crop", audio_target_lufs: -14, pacing: "measured" }]}
        projects={[]}
        apiBaseUrl=""
        initialAssetId="asset-1"
        onAccepted={() => undefined}
      />
    );
    fireEvent.click(screen.getByRole("button", { name: /find clips/i }));
    expect(await screen.findByText("Opening pull from Gemini.")).toBeInTheDocument();
  });

  it("shows Gemini prompt-match progress and completed copy", async () => {
    vi.mocked(api.startAnalysis).mockResolvedValue(
      job({
        status: "completed",
        stage: "score",
        progress_pct: 100,
        prompt: "dunks",
        match_source: "gemini",
        gemini_allowed: true,
        suggestions: [
          {
            id: "s1",
            rank: 1,
            start_time: 0,
            end_time: 15,
            score: 70,
            reason: "Matched dunk highlight.",
            excerpt: "huge dunk",
            components: {},
            accepted_clip_id: null,
            caption_lines: [],
          },
        ],
      })
    );
    render(
      <AnalysisPage
        assets={[asset]}
        profiles={[{ id: "podcasts", name: "Podcasts", description: "", default_aspect_ratio: "9:16", default_reframe_mode: "center_crop", audio_target_lufs: -14, pacing: "measured" }]}
        projects={[]}
        apiBaseUrl=""
        initialAssetId="asset-1"
        onAccepted={() => undefined}
      />
    );
    fireEvent.click(screen.getByRole("button", { name: /find clips/i }));
    expect(await screen.findByText("Prompt matched with Gemini.")).toBeInTheDocument();
  });

  it("shows Matching prompt with Gemini when stage is prompt_match and Gemini is allowed", async () => {
    vi.mocked(api.startAnalysis).mockResolvedValue(
      job({ status: "running", stage: "prompt_match", progress_pct: 75, prompt: "dunks", gemini_allowed: true })
    );
    render(
      <AnalysisPage
        assets={[asset]}
        profiles={[{ id: "podcasts", name: "Podcasts", description: "", default_aspect_ratio: "9:16", default_reframe_mode: "center_crop", audio_target_lufs: -14, pacing: "measured" }]}
        projects={[]}
        apiBaseUrl=""
        initialAssetId="asset-1"
        onAccepted={() => undefined}
      />
    );
    fireEvent.click(screen.getByRole("button", { name: /find clips/i }));
    expect(await screen.findByText("Matching prompt with Gemini.")).toBeInTheDocument();
  });
});
