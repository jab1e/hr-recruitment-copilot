export type Role = "hr_admin" | "hiring_manager";

export interface User {
  id: number;
  email: string;
  name: string;
  role: Role;
  is_active: boolean;
  created_at: string;
}

export interface JobWithStats {
  id: number;
  title: string;
  department: string | null;
  level: string | null;
  jd_markdown: string | null;
  status: string;
  blind_screening_default: boolean;
  created_by: number | null;
  assigned_hm_id: number | null;
  created_at: string;
  candidate_count: number;
  strong_match_count: number;
  shortlisted_count: number;
  rubric_status: string | null;
}

export interface RubricCriterion {
  id: string;
  label: string;
  description: string;
  weight: number;
}

export interface InterviewQuestion {
  question: string;
  competency: string;
  star_hint: string;
}

export interface Rubric {
  id: number;
  job_id: number;
  version: number;
  must_haves_json: RubricCriterion[];
  nice_to_haves_json: RubricCriterion[];
  interview_questions_json: InterviewQuestion[];
  status: "draft" | "approved_by_hm" | "locked";
  created_at: string;
}

export interface CandidatePII {
  name: string | null;
  email: string | null;
  phone: string | null;
  address: string | null;
  age_or_dob: string | null;
  gender: string | null;
}

export interface CriterionScore {
  criterion_id: string;
  label: string;
  category: "must_have" | "nice_to_have";
  weight: number;
  status: string | null;
  score: number | null;
  evidence_quote: string;
  reasoning_id: string;
}

export interface Screening {
  id: number;
  candidate_id: number;
  rubric_id: number;
  provider_used: string | null;
  criteria_scores_json: CriterionScore[] | null;
  weighted_score: number | null;
  match_tier: "strong_match" | "potential" | "needs_review" | null;
  gap_summary_id: string | null;
  suggested_questions_json: string[] | null;
  parse_status: string;
  error_message: string | null;
  created_at: string;
}

export interface HMReview {
  id: number;
  candidate_id: number;
  reviewer_id: number;
  reviewer_name: string | null;
  vote: "yes" | "maybe" | "no";
  comment: string | null;
  updated_at: string;
}

export interface Candidate {
  id: number;
  job_id: number;
  anon_code: string;
  stage: string;
  pii_revealed_to_hm: boolean;
  blind_active: boolean;
  pii: CandidatePII | null;
  weighted_score: number | null;
  match_tier: "strong_match" | "potential" | "needs_review" | null;
  parse_status: string | null;
  gap_summary_id: string | null;
  hm_vote_summary: Record<string, number>;
  created_at: string;
}

export interface CandidateDetail extends Candidate {
  parsed_profile_json: Record<string, unknown> | null;
  screening: Screening | null;
  reviews: HMReview[];
}

export interface BatchJob {
  id: number;
  job_id: number;
  status: string;
  total_files: number;
  processed_files: number;
  failed_files: number;
  skipped_duplicates: number;
}

export interface AISettings {
  provider: "mock" | "gemini" | "openai_compatible";
  base_url: string;
  model: string;
  api_key_configured: boolean;
}

export interface NotificationSettingsOut {
  smtp_host: string;
  smtp_port: number;
  smtp_user: string;
  smtp_from: string;
  smtp_password_configured: boolean;
  public_booking_base_url: string;
  webhook_url: string;
  webhook_enabled: boolean;
  webhook_events: string[];
}

export interface NotificationSettingsUpdate {
  smtp_host?: string;
  smtp_port?: number;
  smtp_user?: string;
  smtp_from?: string;
  smtp_password?: string;
  public_booking_base_url?: string;
}

export interface AuditLog {
  id: number;
  actor_id: number | null;
  action: string;
  target_type: string | null;
  target_id: number | null;
  details_json: Record<string, unknown> | null;
  timestamp: string;
}

export type ScorecardCategory = "must_have" | "nice_to_have";
export type ScorecardRecommendation =
  | "strong_hire"
  | "hire"
  | "consider"
  | "do_not_proceed";
export type ScorecardStatus = "draft" | "finalized";

export interface ScorecardCriterion {
  criterion_id: string;
  label: string;
  category: ScorecardCategory;
  score: number;
  evidence_quote: string;
  notes_id: string;
  weight?: number;
}

export interface Scorecard {
  id: number;
  interview_id: number;
  criteria_scores_json: ScorecardCriterion[];
  scores_json?: ScorecardCriterion[];
  overall_score: number | null;
  recommendation: ScorecardRecommendation | null;
  strengths_json: string[] | null;
  red_flags_json: string[] | null;
  overall_notes: string | null;
  feedback_email_draft: string | null;
  status: ScorecardStatus;
  provider_used: string | null;
  finalized_by: number | null;
  finalized_at: string | null;
  created_at?: string;
  updated_at?: string;
}

export interface InterviewSession {
  id: number;
  job_id: number;
  candidate_id: number;
  interviewer_id: number | null;
  recording_consent: boolean;
  transcript_text: string | null;
  raw_notes: string | null;
  audio_filename: string | null;
  audio_storage_path?: string | null;
  audio_expires_at: string | null;
  audio_purged_at: string | null;
  candidate_label?: string | null;
  scorecard?: Scorecard | null;
  created_at: string;
  updated_at?: string;
}

export interface InterviewCreatePayload {
  candidate_id: number;
}

export interface InterviewUpdatePayload {
  transcript_text?: string | null;
  raw_notes?: string | null;
  recording_consent?: boolean;
}

export interface ScorecardUpdatePayload {
  criteria_scores_json: ScorecardCriterion[];
  scores_json?: ScorecardCriterion[];
  strengths_json: string[];
  red_flags_json: string[];
  overall_notes: string;
  feedback_email_draft: string;
}

export interface ScorecardGenerateResponse {
  scorecard: Scorecard;
}

// ---- Scheduling & Follow-up (Phase 3) ----

export type InviteChannel = "email" | "whatsapp" | "both";
export type InviteStatus =
  | "sent"
  | "booked"
  | "rescheduled"
  | "escalated_to_hr"
  | "expired";

export interface AvailabilitySlotCreate {
  interviewer_id: number | null;
  start_time: string;
  end_time: string;
  location_or_link: string;
}

export interface AvailabilitySlotOut {
  id: number;
  job_id: number;
  interviewer_id: number;
  interviewer_name?: string | null;
  start_time: string;
  end_time: string;
  location_or_link: string;
  is_booked: boolean;
  booked_interview_id: number | null;
  created_at: string;
}

export interface ScheduleInviteCreate {
  channel: InviteChannel;
}

export interface FollowupMessageLogOut {
  id: number;
  invite_id: number;
  direction: string;
  channel: string;
  message_type: string;
  content_text: string;
  delivery_status: string;
  created_at: string;
}

export interface ScheduleInviteOut {
  id: number;
  job_id: number;
  candidate_id: number;
  candidate_anon_code: string | null;
  token: string;
  channel: string;
  status: InviteStatus;
  followup_count: number;
  escalation_reason: string | null;
  booked_slot_id: number | null;
  interview_id: number | null;
  booked_slot: AvailabilitySlotOut | null;
  messages: FollowupMessageLogOut[];
  reminder_h1_sent_at: string | null;
  reminder_h2h_sent_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface InviteReplyOut extends ScheduleInviteOut {
  detected_topic: string | null;
  escalation_notice: string | null;
}

export interface PublicBookingOut {
  token: string;
  job_title: string;
  status: InviteStatus;
  candidate_anon_code: string | null;
  available_slots: AvailabilitySlotOut[];
  booked_slot: AvailabilitySlotOut | null;
  escalation_reason: string | null;
}

export interface BookSlotIn {
  slot_id: number;
}

export interface CandidateMessageIn {
  message: string;
}

export interface ReminderRunOut {
  h1: number;
  h2h: number;
  h1_sent: number;
  h2h_sent: number;
  reminder_h1: number;
  reminder_h2h: number;
  scanned: number;
  total: number;
}

export type HRLetterType = "offering_letter" | "pkwt" | "pkwtt" | "paklaring";

export interface HRLetterOut {
  id: number;
  letter_type: HRLetterType;
  letter_number: string;
  candidate_id: number | null;
  job_id: number | null;
  recipient_name: string;
  position_title: string;
  department: string | null;
  start_date: string | null;
  end_date: string | null;
  salary_idr: number | null;
  payload_json: Record<string, unknown>;
  rendered_markdown: string;
  created_by: number;
  created_at: string;
}

export interface HRLetterCreate {
  letter_type: HRLetterType;
  candidate_id?: number | null;
  job_id?: number | null;
  recipient_name?: string | null;
  position_title?: string | null;
  department?: string | null;
  start_date?: string | null;
  end_date?: string | null;
  salary_idr?: number | null;
  payload_json?: Record<string, unknown>;
}

export interface PolicyDocumentOut {
  id: number;
  title: string;
  category: string;
  original_filename: string;
  chunk_count: number;
  uploaded_by: number | null;
  created_at: string;
}

export interface PolicyCitationOut {
  document_id: number;
  document_title: string;
  section_label: string;
  excerpt: string;
  score: number;
}

export interface PolicyAskResponse {
  answer: string;
  citations: PolicyCitationOut[];
  provider_used: string;
}

export interface OnboardingMilestone {
  key?: string;
  label: string;
  completed: boolean;
}

export interface OnboardingDocumentOut {
  id: number;
  case_id: number;
  doc_type: "ktp" | "npwp" | "ijazah" | "rekening" | "bpjs";
  label: string;
  is_required: boolean;
  status: "missing" | "uploaded" | "verified" | "needs_reupload";
  original_filename: string | null;
  auto_check_notes: string | null;
  uploaded_at: string | null;
}

export interface OnboardingCaseOut {
  id: number;
  candidate_id: number | null;
  job_id: number | null;
  employee_name: string;
  position_title: string;
  start_date: string | null;
  portal_token: string;
  status: "pending_docs" | "in_review" | "completed";
  milestones_json: OnboardingMilestone[];
  documents: OnboardingDocumentOut[];
  created_at: string;
}

export interface OnboardingCaseCreate {
  candidate_id?: number | null;
  job_id?: number | null;
  employee_name?: string | null;
  position_title?: string | null;
  start_date?: string | null;
}

export interface PublicOnboardingOut {
  employee_name: string;
  position_title: string;
  start_date: string | null;
  status: "pending_docs" | "in_review" | "completed";
  documents: OnboardingDocumentOut[];
}

// ---- Module 4: Performance, Engagement & People Analytics ----

export type SurveyType = "engagement" | "exit_interview" | "pulse";

export interface SurveySentimentBreakdown {
  positive: number;
  neutral: number;
  negative: number;
}

export interface SurveyThemeItem {
  theme: string;
  count: number;
  sentiment: string;
  sample_quotes: string[];
}

export interface SurveyDivisionBreakdownItem {
  division: string;
  count: number;
  avg_score: number | null;
  negative_count: number;
}

export interface SurveyAnalysisOut {
  id: number;
  title: string;
  survey_type: SurveyType;
  original_filename: string;
  total_responses: number;
  sentiment_breakdown_json: SurveySentimentBreakdown;
  themes_json: SurveyThemeItem[];
  division_breakdown_json: SurveyDivisionBreakdownItem[];
  actionable_insights_json: string[];
  summary_id: string;
  provider_used: string;
  created_by: number;
  created_at: string;
}

export type FeedbackAssistMode = "feedback_polish" | "okr_builder";

export interface SuggestedOKR {
  objective: string;
  key_results: string[];
}

export interface FeedbackReviewDraftOut {
  id: number;
  employee_name: string;
  department: string | null;
  review_period: string;
  mode: FeedbackAssistMode;
  raw_notes: string;
  polished_feedback_id: string;
  bias_flags_json: string[];
  suggested_okrs_json: SuggestedOKR[];
  provider_used: string;
  created_by: number;
  created_at: string;
}

export interface FeedbackAssistCreate {
  employee_name: string;
  department?: string | null;
  review_period: string;
  mode: FeedbackAssistMode;
  raw_notes: string;
}

export interface AttendanceAnomalyItem {
  employee_name: string;
  division: string;
  late_count: number;
  total_overtime_hours: number;
  absence_days: number;
  risk_level: "high" | "medium";
  flags: string[];
}

export interface AttendanceReportOut {
  id: number;
  title: string;
  period_label: string;
  original_filename: string;
  total_employees: number;
  total_records: number;
  anomalies_count: number;
  high_risk_count: number;
  anomalies_json: AttendanceAnomalyItem[];
  summary_id: string;
  created_by: number;
  created_at: string;
}

export interface DashboardOverview {
  total_jobs: number;
  open_jobs: number;
  total_candidates: number;
  pipeline_funnel: Record<string, number>;
  match_tiers: Record<string, number>;
  total_interviews: number;
  finalized_scorecards: number;
  active_invites: number;
  escalated_invites: number;
  total_letters: number;
  total_policy_docs: number;
  onboarding_active: number;
  onboarding_completed: number;
  high_risk_attendance_anomalies: number;
  departments?: string[];
  applied_filters?: Record<string, string | null>;
}

export type RetentionCategory = "cv_file" | "interview_audio" | "onboarding_document";

export interface RetentionPreviewItem {
  category: RetentionCategory;
  label: string;
  record_id: number;
  expires_at: string;
  days_remaining: number;
  is_expired: boolean;
}

export interface RetentionPreview {
  retention_days: number;
  expired_count: number;
  expiring_soon_count: number;
  active_tracked_count: number;
  items: RetentionPreviewItem[];
}

export interface CompanyProfile {
  company_name: string;
  company_address: string;
  company_phone: string;
  company_email: string;
  company_website: string;
  hr_signer_name: string;
  hr_signer_title: string;
  logo_filename: string | null;
  has_logo: boolean;
}

export interface EmployeeOut {
  id: number;
  employee_code: string;
  onboarding_case_id: number | null;
  full_name: string;
  email: string | null;
  phone: string | null;
  position_title: string;
  department: string | null;
  employment_type: "pkwt" | "pkwtt" | "probation" | "intern";
  status: "active" | "resigned" | "terminated";
  start_date: string;
  probation_end_date: string | null;
  contract_end_date: string | null;
  annual_leave_quota: number;
  manager_id: number | null;
  days_to_contract_end: number | null;
  days_to_probation_end: number | null;
  alert_level: "h7" | "h30" | null;
}

export interface LeaveRequestOut {
  id: number;
  employee_id: number;
  employee_name: string;
  leave_type: "annual" | "sick" | "unpaid" | "special";
  start_date: string;
  end_date: string;
  days_count: number;
  reason: string;
  status: "pending" | "approved" | "rejected";
  review_notes: string | null;
}

export interface LeaveBalanceOut {
  employee_id: number;
  employee_code: string;
  employee_name: string;
  year: number;
  quota_days: number;
  used_days: number;
  pending_days: number;
  remaining_days: number;
}
