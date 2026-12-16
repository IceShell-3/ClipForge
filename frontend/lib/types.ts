export interface SystemCapabilities {
  platform: {
    os: string;
    release: string;
    architecture: string;
    python_version: string;
  };
  cpu: {
    processor: string;
    physical_cores: number;
    logical_cores: number;
  };
  memory: {
    total_gb: number;
    available_gb: number;
  };
  storage: {
    data_dir: string;
    total_gb: number;
    free_gb: number;
    used_gb: number;
  };
  gpus: Array<{
    name: string;
    vendor: string;
    vram_mb: number | null;
    driver_version: string | null;
  }>;
  ffmpeg: {
    available: boolean;
    path: string | null;
    version: string | null;
  };
  ffprobe: {
    available: boolean;
    path: string | null;
    version: string | null;
  };
  encoders: {
    compiled: string[];
    usable: string[];
    recommended: string;
    nvidia_nvenc: boolean;
    amd_amf: boolean;
    intel_qsv: boolean;
    cpu_fallback: boolean;
  };
  limits: {
    max_concurrent_renders: number;
    external_ai_consent: boolean;
  };
}

export interface EditingProfile {
  id: string;
  name: string;
  description: string;
  default_aspect_ratio: string;
  default_reframe_mode: string;
  audio_target_lufs: number;
  pacing: string;
}

export interface MediaAsset {
  id: string;
  filename: string;
  media_type: string;
  source_path: string;
  sha256: string;
  file_size_bytes: number;
  mime_type: string | null;
  duration_seconds: number | null;
  width: number | null;
  height: number | null;
  fps: number | null;
  video_codec: string | null;
  audio_codec: string | null;
  has_audio: boolean;
  has_thumbnail: boolean;
  thumbnail_url: string | null;
  stream_url: string;
  metadata: Record<string, unknown>;
  tags: string[];
  created_at: string;
}

export interface Project {
  id: string;
  name: string;
  description: string;
  editing_profile: string;
  target_platform: string;
  source_asset_id: string | null;
  clip_count: number;
  created_at: string;
  updated_at: string;
}

export interface CaptionWord {
  text: string;
  start: number;
  end: number;
}

export interface CaptionLine {
  start: number;
  end: number;
  words: CaptionWord[];
}

export interface CaptionCues {
  generated: boolean;
  lines: CaptionLine[];
}

export interface AnalysisSuggestion {
  id: string;
  rank: number;
  start_time: number;
  end_time: number;
  score: number;
  reason: string;
  excerpt: string;
  components: Record<string, number>;
  accepted_clip_id: string | null;
  caption_lines: CaptionLine[];
}

export interface AnalysisJob {
  id: string;
  asset_id: string;
  editing_profile: string;
  status: "queued" | "running" | "completed" | "failed" | "cancelled";
  stage: string;
  progress_pct: number;
  error_message: string | null;
  whisper_model: string;
  device: string | null;
  source_has_captions: boolean;
  duration_seconds: number | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  hook_source: "signals" | "ollama" | "gemini";
  ollama_model: string | null;
  prompt: string | null;
  match_source: "none" | "keywords" | "ollama" | "gemini";
  gemini_allowed: boolean;
  suggestions: AnalysisSuggestion[];
}

export interface Clip {
  id: string;
  project_id: string;
  source_asset_id: string;
  title: string;
  start_time: number;
  end_time: number;
  duration_seconds: number;
  aspect_ratio: string;
  reframe_mode: string;
  reframe_track_status?: string;
  reframe_track_path?: string | null;
  status: string;
  ai_score: number | null;
  selection_rationale: string | null;
  edl_version: number;
  edl: Record<string, unknown>;
  output_path: string | null;
  has_export: boolean;
  export_url: string | null;
  caption_cues: CaptionCues | null;
  caption_ass_path: string | null;
  created_at: string;
  updated_at: string;
}

export interface RenderJob {
  id: string;
  project_id: string;
  clip_id: string;
  clip_title: string | null;
  status: "queued" | "running" | "completed" | "failed" | "cancelled";
  progress_pct: number;
  eta_seconds: number | null;
  encoder_requested: string;
  encoder_used: string | null;
  edl_version: number;
  output_path: string | null;
  has_output: boolean;
  download_url: string | null;
  error_message: string | null;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
}

export interface DashboardSummary {
  metrics: {
    total_projects: number;
    total_media_assets: number;
    generated_clips: number;
    approved_clips: number;
    rejected_clips: number;
    processing_jobs: number;
    completed_renders: number;
    active_campaigns: number;
    total_views: number;
    estimated_earnings_usd: number;
    confirmed_earnings_usd: number;
  };
  storage: {
    data_dir: string;
    app_data_bytes: number;
    exports_bytes: number;
    thumbnails_bytes: number;
    disk_free_gb: number;
    disk_total_gb: number;
  };
  recent_activity: Array<{
    id: string;
    event_type: string;
    entity_type: string;
    entity_id: string | null;
    message: string;
    created_at: string;
  }>;
}

export interface ClipForgeElectronBridge {
  selectMediaFiles: () => Promise<string[]>;
  revealInExplorer: (filePath: string) => Promise<boolean>;
  getBackendUrl: () => Promise<string>;
  getAppVersion: () => Promise<string>;
}

declare global {
  interface Window {
    clipforge?: ClipForgeElectronBridge;
  }
}