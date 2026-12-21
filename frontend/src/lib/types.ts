export interface ModelStatusDetail {
  model_id: string;
  modality: string;
  is_loaded: boolean;
  is_calibrated: boolean;
  status: 'active' | 'unavailable';
  load_error: string;
  device: string;
  warning: string;
}

export interface AiStatusResponse {
  real_ai_active: boolean;
  demo_mode: boolean;
  audio_model: string;
  video_model: string;
  hardware: string;
  audio_model_status: string;
  video_model_status: string;
  models: ModelStatusDetail[];
}

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  role: 'user' | 'admin' | 'owner';
  is_active: boolean;
  is_email_verified: boolean;
  is_suspended: boolean;
  mfa_enabled: boolean;
  daily_quota: number;
  retain_reports: boolean;
  auto_purge_media: boolean;
  created_at: string;
  last_login_at: string | null;
}

export interface TimelineItem {
  timestamp_sec: number;
  timestamp_str: string;
  score: number;
  face_detected: boolean;
  face_track_id?: number | null;
  blur_variance?: number | null;
  mouth_motion?: number | null;
  speech_active?: boolean | null;
  energy_rms?: number | null;
  end_sec?: number | null;
  face_crop_b64?: string | null;
  observation: string;
}

export interface VerificationResult {
  id: string;
  verification_type: 'voice' | 'video' | 'multimodal';
  status: string;
  overall_assessment: 'Likely authentic' | 'Potentially manipulated' | 'Inconclusive';
  overall_score: number | null;
  audio_score: number | null;
  video_score: number | null;
  lip_sync_score: number | null;
  confidence_is_calibrated: boolean;
  face_detected: boolean;
  duration_sec: number;
  frames_analyzed: number;
  segments_analyzed: number;
  processing_time_ms: number;
  modality_status: string;
  audio_model_used: string | null;
  video_model_used: string | null;
  fusion_explanation: string | null;
  file_name: string;
  file_type: string;
  file_size_bytes: number;
  signal_quality?: Record<string, any> | null;
  lip_sync?: {
    available: boolean;
    correlation?: number;
    mismatch_risk?: number;
    samples_compared?: number;
    status: string;
    note: string;
  } | null;
  explainability_reasons: string[];
  timeline: TimelineItem[];
  audio_timeline: TimelineItem[];
  suspicious_segments: TimelineItem[];
  created_at: string;
  is_demo: boolean;
  disclaimer: string;
}

export interface HistoryItem {
  id: string;
  filename: string;
  verification_type: string;
  status: string;
  overall_assessment: string;
  overall_score: number | null;
  modality_status: string;
  duration_sec: number;
  created_at: string;
}

export interface PaginatedHistory {
  items: HistoryItem[];
  total: number;
  page: number;
  page_size: number;
}

export interface DashboardOverview {
  total_verifications: number;
  voice_count: number;
  video_count: number;
  multimodal_count: number;
  livecall_sessions_count: number;
  authentic_count: number;
  suspicious_count: number;
  inconclusive_count: number;
  daily_usage_used: number;
  daily_quota: number;
  recent_activity: HistoryItem[];
  daily_trend: { date: string; voice: number; video: number; multimodal: number }[];
  models_available: { audio: boolean; video: boolean };
}

export interface LiveCallState {
  id: string;
  source_platform: string;
  capture_mode: string;
  status: 'active' | 'paused' | 'stopped';
  current_risk_state: 'GREEN' | 'YELLOW' | 'RED' | 'GREY';
  latest_video_score: number | null;
  latest_audio_score: number | null;
  latest_lipsync_score: number | null;
  frames_evaluated: number;
  audio_windows_evaluated: number;
  alerts_triggered: number;
  started_at: string;
  last_analysis_at: string | null;
  ended_at: string | null;
  supporting_indicators: string[];
  limitations: string[];
}
