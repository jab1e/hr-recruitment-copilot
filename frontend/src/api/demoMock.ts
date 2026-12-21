import type {
  AISettings,
  AttendanceReportOut,
  AuditLog,
  Candidate,
  CandidateDetail,
  CompanyProfile,
  DashboardOverview,
  EmployeeOut,
  FeedbackReviewDraftOut,
  HRLetterOut,
  JobWithStats,
  LeaveBalanceOut,
  LeaveRequestOut,
  NotificationSettingsOut,
  OnboardingCaseOut,
  PolicyAskResponse,
  PolicyDocumentOut,
  RetentionPreview,
  Rubric,
  SurveyAnalysisOut,
  User,
} from "../types";

const DEMO_USERS: User[] = [
  {
    id: 1,
    email: "hr@kantor.local",
    name: "Siti Rahma (HR Admin)",
    role: "hr_admin",
    is_active: true,
    created_at: "2026-11-01T08:00:00Z",
  },
  {
    id: 2,
    email: "hm@kantor.local",
    name: "Budi Pratama (Engineering Manager)",
    role: "hiring_manager",
    is_active: true,
    created_at: "2026-11-01T08:05:00Z",
  },
];

const DEMO_JOBS: JobWithStats[] = [
  {
    id: 1,
    title: "Senior Backend Engineer (Python/FastAPI)",
    department: "Engineering",
    level: "Senior",
    jd_markdown: "## Deskripsi\nMembangun API internal yang aman, terukur, dan teruji.\n\n## Kualifikasi\n- Python 3.11+, FastAPI, SQLAlchemy\n- PostgreSQL & desain keamanan API",
    status: "open",
    blind_screening_default: true,
    created_by: 1,
    assigned_hm_id: 2,
    created_at: "2026-12-01T09:00:00Z",
    candidate_count: 3,
    strong_match_count: 2,
    shortlisted_count: 2,
    rubric_status: "approved_by_hm",
  },
  {
    id: 2,
    title: "HR Operations Specialist",
    department: "People & HR",
    level: "Mid",
    jd_markdown: "## Deskripsi\nMengelola onboarding, administrasi PKWT/PKWTT, dan kepatuhan UU PDP.",
    status: "open",
    blind_screening_default: true,
    created_by: 1,
    assigned_hm_id: 1,
    created_at: "2026-12-05T10:00:00Z",
    candidate_count: 2,
    strong_match_count: 1,
    shortlisted_count: 1,
    rubric_status: "approved_by_hm",
  },
];

const DEMO_RUBRIC: Rubric = {
  id: 1,
  job_id: 1,
  version: 1,
  status: "approved_by_hm",
  created_at: "2026-12-02T09:00:00Z",
  must_haves_json: [
    { id: "m1", label: "Python & FastAPI Produksi", description: "Pengalaman membangun REST API FastAPI/SQLAlchemy.", weight: 40 },
    { id: "m2", label: "Desain Database & SQL", description: "Optimasi query PostgreSQL/SQLite dan transaksi atomik.", weight: 30 },
  ],
  nice_to_have_fallback: undefined,
  nice_to_haves_json: [
    { id: "n1", label: "CI/CD & Testing Otomatis", description: "Pytest, Playwright, Docker, GitHub Actions.", weight: 30 },
  ],
  interview_questions_json: [
    {
      question: "Ceritakan cara Anda mencegah race condition pada transaksi database produksi.",
      competency: "Desain Database & SQL",
      star_hint: "Cari detail penggunaan row locking atau conditional UPDATE.",
    },
  ],
} as Rubric;

interface DemoCandidateState {
  id: number;
  job_id: number;
  anon_code: string;
  stage: string;
  pii_revealed_to_hm: boolean;
  pii: {
    name: string;
    email: string;
    phone: string;
    address: string;
    age_or_dob: string;
    gender: string;
  };
  weighted_score: number;
  match_tier: "strong_match" | "potential" | "needs_review";
  gap_summary_id: string;
  quote: string;
}

const demoCandidates: DemoCandidateState[] = [
  {
    id: 101,
    job_id: 1,
    anon_code: "CAND-A101",
    stage: "shortlisted",
    pii_revealed_to_hm: false,
    pii: {
      name: "Andi Wijaya",
      email: "andi.wijaya@example.id",
      phone: "+62 812-3456-7890",
      address: "Jakarta Selatan",
      age_or_dob: "1995-04-12",
      gender: "Laki-laki",
    },
    weighted_score: 91,
    match_tier: "strong_match",
    gap_summary_id: "Pengalaman kuat di FastAPI, PostgreSQL, dan CI/CD pytest; siap lanjut wawancara teknis.",
    quote: "Memimpin migrasi 14 microservice Python/FastAPI dengan coverage pytest 92%.",
  },
  {
    id: 102,
    job_id: 1,
    anon_code: "CAND-B204",
    stage: "interview",
    pii_revealed_to_hm: true,
    pii: {
      name: "Dewi Lestari",
      email: "dewi.lestari@example.id",
      phone: "+62 813-9876-5432",
      address: "Bandung",
      age_or_dob: "1996-08-21",
      gender: "Perempuan",
    },
    weighted_score: 84,
    match_tier: "strong_match",
    gap_summary_id: "Kuat di SQLAlchemy & keamanan API; perlu klarifikasi pengalaman Docker produksi.",
    quote: "Merancang sistem audit log terenkripsi Fernet untuk data sensitif pelanggan.",
  },
  {
    id: 103,
    job_id: 1,
    anon_code: "CAND-C309",
    stage: "screened",
    pii_revealed_to_hm: false,
    pii: {
      name: "Raka Saputra",
      email: "raka.saputra@example.id",
      phone: "+62 857-1122-3344",
      address: "Yogyakarta",
      age_or_dob: "1998-01-05",
      gender: "Laki-laki",
    },
    weighted_score: 68,
    match_tier: "potential",
    gap_summary_id: "Berpengalaman di Django/SQL; belum mencantumkan pengalaman FastAPI async.",
    quote: "Membangun portal HR internal berbasis Django dan PostgreSQL.",
  },
];

const demoEmployees: EmployeeOut[] = [
  {
    id: 1,
    employee_code: "EMP-2026-001",
    onboarding_case_id: 1,
    full_name: "Nadia Putri",
    email: "nadia.putri@kantor.local",
    phone: "+62 811-2233-4455",
    position_title: "Product Designer",
    department: "Product",
    employment_type: "pkwt",
    status: "active",
    start_date: "2026-01-15",
    probation_end_date: null,
    contract_end_date: "2026-12-26",
    annual_leave_quota: 12,
    manager_id: 2,
    days_to_contract_end: 5,
    days_to_probation_end: null,
    alert_level: "h7",
  },
  {
    id: 2,
    employee_code: "EMP-2026-002",
    onboarding_case_id: null,
    full_name: "Fajar Nugroho",
    email: "fajar.nugroho@kantor.local",
    phone: "+62 812-8899-0011",
    position_title: "Backend Engineer",
    department: "Engineering",
    employment_type: "probation",
    status: "active",
    start_date: "2026-10-10",
    probation_end_date: "2027-01-10",
    contract_end_date: null,
    annual_leave_quota: 12,
    manager_id: 2,
    days_to_contract_end: null,
    days_to_probation_end: 20,
    alert_level: "h30",
  },
];

const demoLeaves: LeaveRequestOut[] = [
  {
    id: 1,
    employee_id: 1,
    employee_name: "Nadia Putri",
    leave_type: "annual",
    start_date: "2026-12-28",
    end_date: "2026-12-30",
    days_count: 3,
    reason: "Cuti akhir tahun keluarga",
    status: "pending",
    reviewed_by: null,
    reviewed_at: null,
    review_notes: null,
    created_at: "2026-12-18T09:00:00Z",
  } as unknown as LeaveRequestOut,
];

const demoAuditLogs: AuditLog[] = [
  {
    id: 1,
    actor_id: 1,
    action: "pii_revealed",
    target_type: "candidate",
    target_id: 102,
    details_json: { anon_code: "CAND-B204", reason: "Jadwal wawancara user" },
    timestamp: "2026-12-19T09:15:00Z",
  },
  {
    id: 2,
    actor_id: 1,
    action: "scorecard_finalized",
    target_type: "scorecard",
    target_id: 1,
    details_json: { recommendation: "strong_hire", overall_score: 4.6 },
    timestamp: "2026-12-19T14:20:00Z",
  },
  {
    id: 3,
    actor_id: 1,
    action: "retention_checked",
    target_type: "system",
    target_id: null,
    details_json: { retention_days: 90, expired_count: 1 },
    timestamp: "2026-12-20T02:00:00Z",
  },
];

const demoRetentionPreview: RetentionPreview = {
  retention_days: 90,
  expired_count: 1,
  expiring_soon_count: 2,
  active_tracked_count: 5,
  items: [
    {
      category: "cv_file",
      label: "CV_Kandidat_Lama_2026.pdf",
      record_id: 11,
      expires_at: "2026-12-15T00:00:00Z",
      days_remaining: -6,
      is_expired: true,
    },
    {
      category: "onboarding_document",
      label: "KTP_Nadia_Putri.pdf",
      record_id: 22,
      expires_at: "2026-12-29T00:00:00Z",
      days_remaining: 8,
      is_expired: false,
    },
  ],
};

const demoCompanyProfile: CompanyProfile = {
  company_name: "PT Inovasi Nusantara Digital",
  company_address: "Jl. Jend. Sudirman Kav. 52, Jakarta Selatan",
  company_phone: "(021) 555-0192",
  company_email: "hr@inovasinusantara.co.id",
  company_website: "https://inovasinusantara.co.id",
  hr_signer_name: "Siti Rahma",
  hr_signer_title: "Head of People & HR",
  logo_filename: null,
  has_logo: false,
};

const demoLetters: HRLetterOut[] = [
  {
    id: 1,
    letter_type: "offering",
    letter_number: "001/HRD/OFF/XII/2026",
    recipient_name: "Dewi Lestari",
    position_title: "Senior Backend Engineer",
    rendered_markdown: "# Surat Penawaran Kerja\nDengan hormat, kami menawarkan posisi Senior Backend Engineer.",
    status: "issued",
    created_at: "2026-12-18T10:00:00Z",
  } as unknown as HRLetterOut,
];

const demoOnboarding: OnboardingCaseOut[] = [
  {
    id: 1,
    candidate_id: 102,
    employee_name: "Dewi Lestari",
    position_title: "Senior Backend Engineer",
    department: "Engineering",
    start_date: "2027-01-05",
    status: "in_review",
    portal_token: "demo-onb-token-01",
    documents: [
      { id: 1, doc_type: "ktp", status: "verified", original_filename: "ktp_dewi.pdf" },
      { id: 2, doc_type: "npwp", status: "uploaded", original_filename: "npwp_dewi.pdf" },
    ],
    milestones_json: { laptop_ready: true, email_created: true, bpjs_registered: false },
    created_at: "2026-12-18T11:00:00Z",
  } as unknown as OnboardingCaseOut,
];

const demoPolicies: PolicyDocumentOut[] = [
  {
    id: 1,
    title: "Peraturan Perusahaan 2026 (Cuti, Lembur & WFH)",
    category: "kebijakan_umum",
    original_filename: "PP_2026.pdf",
    chunk_count: 14,
    uploaded_at: "2026-11-10T08:00:00Z",
  } as unknown as PolicyDocumentOut,
];

const demoSurveys: SurveyAnalysisOut[] = [
  {
    id: 1,
    title: "Survei Engagement Karyawan Q4 2026",
    survey_type: "engagement",
    original_filename: "engagement_q4_2026.xlsx",
    total_responses: 42,
    sentiment_breakdown_json: { positive: 29, neutral: 9, negative: 4 },
    themes_json: [
      { theme: "Fleksibilitas Kerja Hybrid", count: 18, sentiment: "positive", sample_quotes: ["Jadwal hybrid sangat membantu fokus."] },
      { theme: "Beban Lembur Akhir Kuartal", count: 7, sentiment: "negative", sample_quotes: ["Perlu pemerataan sprint release."] },
    ],
    division_breakdown_json: [
      { division: "Engineering", count: 18, avg_score: 4.3, negative_count: 2 },
      { division: "Product", count: 12, avg_score: 4.5, negative_count: 1 },
    ],
    actionable_insights_json: ["Pertahankan kebijakan hybrid 3-2.", "Evaluasi kapasitas sprint tim Engineering sebelum rilis kuartalan."],
    summary_id: "Kepuasan karyawan Q4 2026 tinggi (69% positif) dengan catatan perbaikan beban lembur menjelang rilis.",
    provider_used: "mock",
    created_by: 1,
    created_at: "2026-12-15T10:00:00Z",
  },
];

const demoFeedbacks: FeedbackReviewDraftOut[] = [
  {
    id: 1,
    employee_name: "Fajar Nugroho",
    department: "Engineering",
    review_period: "Q4 2026",
    mode: "feedback_polish",
    raw_notes: "Kerjanya cepat tapi kadang kurang teliti saat dokumentasi PR.",
    polished_feedback_id: "Fajar menunjukkan kecepatan eksekusi yang sangat baik pada pengiriman fitur backend. Untuk kuartal berikutnya, disarankan menambahkan checklist dokumentasi API pada setiap Pull Request agar review tim lebih efisien.",
    bias_flags_json: ["Hindari label sifat umum ('kurang teliti'); fokus pada perilaku terukur."],
    suggested_okrs_json: [{ objective: "Meningkatkan kualitas dokumentasi teknis", key_results: ["100% PR menyertakan ringkasan perubahan dan langkah uji."] }],
    provider_used: "mock",
    created_by: 2,
    created_at: "2026-12-16T11:00:00Z",
  },
];

const demoAttendance: AttendanceReportOut[] = [
  {
    id: 1,
    title: "Rekap Absensi & Lembur Desember 2026",
    period_label: "Desember 2026",
    original_filename: "absensi_des_2026.xlsx",
    total_employees: 38,
    total_records: 760,
    anomalies_count: 2,
    high_risk_count: 1,
    anomalies_json: [
      {
        employee_name: "Fajar Nugroho",
        division: "Engineering",
        late_count: 1,
        total_overtime_hours: 44,
        absence_days: 0,
        risk_level: "high",
        flags: ["Lembur melebihi ambang 40 jam/bulan (risiko burnout)"],
      },
    ],
    summary_id: "Terdeteksi 1 karyawan dengan risiko burnout tinggi akibat akumulasi lembur 44 jam.",
    created_by: 1,
    created_at: "2026-12-18T15:00:00Z",
  },
];

function currentDemoUser(token: string | null): User {
  if (token === "demo-hm-token") {
    return DEMO_USERS[1];
  }
  return DEMO_USERS[0];
}

function serializeDemoCandidate(c: DemoCandidateState, blind: boolean, role: User["role"]): Candidate {
  const blindActive = blind && (role !== "hr_admin" ? !c.pii_revealed_to_hm : true);
  return {
    id: c.id,
    job_id: c.job_id,
    anon_code: c.anon_code,
    stage: c.stage,
    pii_revealed_to_hm: c.pii_revealed_to_hm,
    blind_active: blindActive,
    pii: blindActive ? null : { ...c.pii },
    weighted_score: c.weighted_score,
    match_tier: c.match_tier,
    parse_status: "parsed",
    gap_summary_id: c.gap_summary_id,
    hm_vote_summary: { yes: c.id === 101 ? 1 : 0 },
    created_at: "2026-12-10T09:00:00Z",
  };
}

function serializeDemoCandidateDetail(c: DemoCandidateState, blind: boolean, role: User["role"]): CandidateDetail {
  const base = serializeDemoCandidate(c, blind, role);
  return {
    ...base,
    parsed_profile_json: { summary: c.gap_summary_id, skills: ["Python", "FastAPI", "SQLAlchemy", "PostgreSQL"] },
    screening: {
      id: c.id,
      candidate_id: c.id,
      rubric_id: 1,
      provider_used: "mock",
      weighted_score: c.weighted_score,
      match_tier: c.match_tier,
      gap_summary_id: c.gap_summary_id,
      suggested_questions_json: ["Bagaimana strategi Anda menangani enkripsi PII dan audit log?"],
      parse_status: "parsed",
      error_message: null,
      created_at: "2026-12-10T09:10:00Z",
      criteria_scores_json: [
        {
          criterion_id: "m1",
          label: "Python & FastAPI Produksi",
          category: "must_have",
          weight: 40,
          status: "met",
          score: 92,
          evidence_quote: c.quote,
          reasoning_id: "Bukti pengalaman langsung membangun layanan FastAPI produksi.",
        },
      ],
    },
    reviews: [],
  };
}

export async function handleDemoApi<T>(path: string, init: RequestInit = {}, token: string | null = null): Promise<T> {
  const method = (init.method || "GET").toUpperCase();
  const [cleanPath, queryStr = ""] = path.split("?");
  const params = new URLSearchParams(queryStr);
  const user = currentDemoUser(token);

  if (cleanPath === "/auth/login" && method === "POST") {
    const raw = init.body instanceof URLSearchParams ? init.body.get("username") || "" : "";
    const email = raw.toLowerCase().trim();
    if (email === "hm@kantor.local") {
      return { access_token: "demo-hm-token" } as T;
    }
    return { access_token: "demo-hr-token" } as T;
  }

  if (cleanPath === "/auth/me") return user as T;
  if (cleanPath === "/auth/users") return DEMO_USERS as T;

  if (cleanPath === "/analytics/overview") {
    const dept = params.get("department") || "";
    const filteredJobs = dept ? DEMO_JOBS.filter((j) => j.department === dept) : DEMO_JOBS;
    const overview: DashboardOverview = {
      total_jobs: filteredJobs.length,
      open_jobs: filteredJobs.length,
      total_candidates: dept === "People & HR" ? 2 : 5,
      pipeline_funnel: {
        screened: dept === "People & HR" ? 1 : 2,
        shortlisted: dept === "People & HR" ? 1 : 2,
        interview: 1,
        offered: 1,
      },
      match_tiers: {
        strong_match: dept === "People & HR" ? 1 : 3,
        potential: 2,
        needs_review: 0,
      },
      total_interviews: 2,
      finalized_scorecards: 1,
      active_invites: 2,
      escalated_invites: 1,
      total_letters: demoLetters.length,
      total_policy_docs: demoPolicies.length,
      onboarding_active: 1,
      onboarding_completed: 2,
      high_risk_attendance_anomalies: 1,
      departments: ["Engineering", "People & HR", "Product"],
      applied_filters: {
        department: dept || null,
        date_from: params.get("date_from"),
        date_to: params.get("date_to"),
      },
    };
    return overview as T;
  }

  if (cleanPath === "/jobs" && method === "GET") return DEMO_JOBS as T;
  const jobMatch = cleanPath.match(/^\/jobs\/(\d+)$/);
  if (jobMatch && method === "GET") {
    const j = DEMO_JOBS.find((x) => x.id === Number(jobMatch[1])) || DEMO_JOBS[0];
    return j as T;
  }
  if (/^\/jobs\/\d+\/rubric$/.test(cleanPath)) return DEMO_RUBRIC as T;

  const jobCandsMatch = cleanPath.match(/^\/jobs\/(\d+)\/candidates$/);
  if (jobCandsMatch && method === "GET") {
    const blind = params.get("blind") !== "false";
    return demoCandidates.map((c) => serializeDemoCandidate(c, blind, user.role)) as T;
  }

  const candMatch = cleanPath.match(/^\/candidates\/(\d+)$/);
  if (candMatch && method === "GET") {
    const c = demoCandidates.find((x) => x.id === Number(candMatch[1])) || demoCandidates[0];
    const blind = params.get("blind") !== "false";
    return serializeDemoCandidateDetail(c, blind, user.role) as T;
  }

  const revealMatch = cleanPath.match(/^\/candidates\/(\d+)\/reveal-pii$/);
  if (revealMatch && method === "POST") {
    const c = demoCandidates.find((x) => x.id === Number(revealMatch[1])) || demoCandidates[0];
    c.pii_revealed_to_hm = true;
    return serializeDemoCandidateDetail(c, false, user.role) as T;
  }

  const stageMatch = cleanPath.match(/^\/candidates\/(\d+)\/stage$/);
  if (stageMatch && method === "PATCH") {
    const c = demoCandidates.find((x) => x.id === Number(stageMatch[1])) || demoCandidates[0];
    try {
      const body = JSON.parse(String(init.body || "{}"));
      if (body.stage) c.stage = body.stage;
    } catch {
      // ignore
    }
    return serializeDemoCandidate(c, true, user.role) as T;
  }

  if (cleanPath === "/employees" && method === "GET") return demoEmployees as T;
  if (cleanPath === "/employees/reminders/run" && method === "POST") {
    return { scanned: demoEmployees.length, h30_sent: 1, h7_sent: 1 } as T;
  }

  if (cleanPath === "/leaves/balances") {
    const balances: LeaveBalanceOut[] = demoEmployees.map((e) => ({
      employee_id: e.id,
      employee_code: e.employee_code,
      employee_name: e.full_name,
      year: 2026,
      quota_days: e.annual_leave_quota,
      used_days: e.id === 1 ? 3 : 1,
      pending_days: e.id === 1 ? 3 : 0,
      remaining_days: e.id === 1 ? 6 : 11,
    }));
    return balances as T;
  }
  if (cleanPath === "/leaves" && method === "GET") return demoLeaves as T;

  if (cleanPath === "/letters" && method === "GET") return demoLetters as T;
  if (cleanPath === "/onboarding" && method === "GET") return demoOnboarding as T;
  if (cleanPath === "/policies" && method === "GET") return demoPolicies as T;
  if (cleanPath === "/policies/ask" && method === "POST") {
    const res: PolicyAskResponse = {
      answer: "Berdasarkan Peraturan Perusahaan 2026 Pasal 12, karyawan berhak atas 12 hari cuti tahunan setelah 12 bulan masa kerja dan jadwal kerja hybrid 3 hari kantor / 2 hari WFH.",
      citations: [{ document_title: "Peraturan Perusahaan 2026 (Cuti, Lembur & WFH)", excerpt: "Hak cuti tahunan 12 hari kerja per tahun." }],
    } as unknown as PolicyAskResponse;
    return res as T;
  }

  if (cleanPath === "/analytics/surveys") return demoSurveys as T;
  if (cleanPath === "/analytics/feedback") return demoFeedbacks as T;
  if (cleanPath === "/analytics/attendance") return demoAttendance as T;

  if (cleanPath === "/settings/audit-logs") return demoAuditLogs as T;
  if (cleanPath === "/settings/retention/preview") return demoRetentionPreview as T;
  if (cleanPath === "/settings/company-profile") return demoCompanyProfile as T;
  if (cleanPath === "/settings/ai") {
    const ai: AISettings = { provider: "mock", base_url: "", model: "gemini-2.5-flash", api_key_configured: false };
    return ai as T;
  }
  if (cleanPath === "/settings/notifications") {
    const notif: NotificationSettingsOut = {
      smtp_host: "",
      smtp_port: 587,
      smtp_user: "",
      smtp_from: "",
      smtp_password_configured: false,
      public_booking_base_url: "https://dist-mauve-psi-25.vercel.app/booking",
      webhook_url: "",
      webhook_enabled: false,
      webhook_events: ["escalation", "burnout_high_risk", "onboarding_upload", "contract_reminder"],
    };
    return notif as T;
  }
  if (cleanPath === "/settings/retention") return { retention_days: 90 } as T;

  if (method === "GET") return [] as unknown as T;
  return { status: "ok" } as T;
}

export function handleDemoDownload(path: string, filename: string): void {
  const content = [
    "HR Recruitment & Operations Copilot - Demo Export",
    `Endpoint: /api${path}`,
    "Mode: Portfolio Interactive Demo (Client-Side Simulation)",
    "Total Lowongan Aktif: 2 | Total Kandidat: 5 | Strong Match: 3",
  ].join("\n");
  const blob = new Blob([content], { type: "text/plain;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename.endsWith(".csv") ? filename : `${filename}.txt`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
