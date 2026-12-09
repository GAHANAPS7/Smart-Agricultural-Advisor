import datetime
from typing import Any

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator


# -----------------------------
# User & Auth Schemas
# -----------------------------
class UserBase(BaseModel):
    username: str
    email: str | None = None
    full_name: str | None = None
    role: str = "farmer"
    language: str = "en"
    phone: str | None = None
    active: bool = True
    available: bool = True
    max_open_cases: int = 5


class UserCreate(UserBase):
    firebase_uid: str


class UserRead(UserBase):
    id: int
    firebase_uid: str
    created_at: datetime.datetime
    created_by: int | None = None

    class Config:
        from_attributes = True


class UserRegister(BaseModel):
    full_name: str
    username: str
    password: str
    email: EmailStr | None = None
    phone: str | None = None
    language: str | None = "en"
    role: str | None = None  # Ignored if sent by client


class UserRegisterResponse(BaseModel):
    username: str
    login_email: str


class UserMe(BaseModel):
    id: int
    username: str
    full_name: str | None = None
    role: str
    language: str = "en"
    email: str | None = None
    phone: str | None = None
    channel_prefs: dict[str, Any] | None = None
    available: bool = True
    max_open_cases: int = 5

    class Config:
        from_attributes = True


class AdminUserRead(BaseModel):
    id: int
    username: str
    full_name: str | None = None
    role: str
    language: str = "en"
    email: str | None = None
    phone: str | None = None
    channel_prefs: dict[str, Any] | None = None
    active: bool = True
    available: bool = True
    max_open_cases: int = 5
    created_at: datetime.datetime
    created_by: int | None = None

    class Config:
        from_attributes = True


class AdminCreateAgronomist(BaseModel):
    full_name: str
    username: str
    password: str
    email: EmailStr | None = None
    phone: str | None = None


class AdminResetPassword(BaseModel):
    new_password: str


class AvailabilityUpdate(BaseModel):
    available: bool


class LanguageUpdate(BaseModel):
    language: str


# -----------------------------
# Farm & Field Schemas
# -----------------------------
class FieldBase(BaseModel):
    name: str
    acreage: float
    soil_type: str | None = "Silty clay loam"
    current_crop: str | None = "Dent Corn"
    crop_variety: str | None = None
    last_fertilizer: str | None = None
    lat: float | None = None
    lng: float | None = None
    accuracy_m: float | None = None
    location_source: str | None = None
    location_updated_at: datetime.datetime | None = None
    timezone: str | None = None


class FieldLocationUpdate(BaseModel):
    lat: float
    lng: float
    accuracy_m: float | None = None
    source: str | None = "gps"


class SensorLatestUpdate(BaseModel):
    soil_moisture_pct: float | None = None
    n_mgkg: float | None = None
    p_mgkg: float | None = None
    k_mgkg: float | None = None
    temp_c: float | None = None
    humidity_pct: float | None = None
    ph: float | None = None
    leaf_wetness_pct: float | None = None


class GeocodePlaceRead(BaseModel):
    name: str
    admin1: str | None = None
    country: str | None = None
    latitude: float
    longitude: float
    timezone: str | None = None


class SensorStatusItem(BaseModel):
    key: str
    label_key: str
    status: str
    value: float | None = None


class FarmerSensorRead(BaseModel):
    simulated: bool = True
    items: list[SensorStatusItem]


class AgronomistSensorRead(BaseModel):
    simulated: bool = True
    device_label: str | None = None
    latest_values: dict[str, Any] = {}
    last_24h: dict[str, Any] = {}
    trends: dict[str, str] = {}
    hours_leaf_wetness_ge_70: float = 0.0
    data_age_hours: float = 0.0
    stale: bool = False
    interpretation: list[dict[str, Any]] = []
    readings: list[dict[str, Any]] = []
    flags: list[dict[str, Any]] = []
    report_file_url: str | None = None
    field_location: dict[str, Any] | None = None
    weather_snapshot: dict[str, Any] | None = None


class FieldCreate(FieldBase):
    pass


class FieldRead(FieldBase):
    id: int
    farm_id: int
    created_at: datetime.datetime
    updated_at: datetime.datetime

    class Config:
        from_attributes = True


class FarmBase(BaseModel):
    name: str
    operator_name: str
    location: str
    total_acreage: float = 0.0
    latitude: float | None = 42.0308
    longitude: float | None = -93.6319
    primary_crops: list[str] | None = ["Corn", "Soybean"]
    irrigation_system: str | None = "Center pivot"
    is_organic: bool | None = False


class FarmCreate(FarmBase):
    pass


class FarmUpdate(BaseModel):
    name: str | None = None
    operator_name: str | None = None
    location: str | None = None
    total_acreage: float | None = None
    primary_crops: list[str] | None = None
    irrigation_system: str | None = None
    is_organic: bool | None = None


class FieldUpdate(BaseModel):
    name: str | None = None
    acreage: float | None = None
    soil_type: str | None = None
    current_crop: str | None = None
    crop_variety: str | None = None
    last_fertilizer: str | None = None



class FarmRead(FarmBase):
    id: int
    created_at: datetime.datetime
    updated_at: datetime.datetime
    fields: list[FieldRead] = []

    class Config:
        from_attributes = True


# -----------------------------
# Case Schemas
# -----------------------------
class CaseCreate(BaseModel):
    farm_id: int
    field_id: int
    crop: str
    growth_stage: str
    notes: str | None = None
    description: str | None = None
    description_lang: str | None = "en"


class CaseSubmit(BaseModel):
    description: str = Field(min_length=10)
    description_lang: str | None = "en"


class CaseFileRead(BaseModel):
    id: int
    file_type: str
    file_path: str
    mime_type: str
    size_bytes: int
    original_name: str | None = None
    created_at: datetime.datetime

    class Config:
        from_attributes = True


class SoilResultBase(BaseModel):
    nitrogen_ppm: float | None = None
    phosphorus_ppm: float | None = None
    potassium_ppm: float | None = None
    ph: float | None = None
    n_ppm: float | None = None
    p_ppm: float | None = None
    k_ppm: float | None = None
    sample_date: str | None = None
    needs_confirmation: bool = False
    organic_matter_pct: float | None = None
    cation_exchange_capacity: float | None = None
    micronutrients: dict[str, Any] | None = None


class SoilResultCreate(SoilResultBase):
    pass


class SoilPatch(BaseModel):
    n_ppm: float | None = None
    p_ppm: float | None = None
    k_ppm: float | None = None
    ph: float | None = Field(None, ge=3.0, le=10.0)
    sample_date: str | None = None
    needs_confirmation: bool | None = None


class SoilResultRead(SoilResultBase):
    id: int
    case_id: int
    n_value: str | None = None
    n_status: str | None = None
    ph_value: str | None = None
    ph_status: str | None = None
    pk_value: str | None = None
    pk_status: str | None = None
    created_at: datetime.datetime

    class Config:
        from_attributes = True


class WeatherSnapshotRead(BaseModel):
    id: int
    case_id: int
    temp_max_c: float | None = None
    temp_min_c: float | None = None
    rainfall_7d_mm: float | None = None
    humidity: float | None = None
    wind_kmh: float | None = None
    uv_index: float | None = None
    rainfall_status: str | None = None
    temp_status: str | None = None
    lat: float | None = None
    lng: float | None = None
    fetched_at: datetime.datetime | None = None
    source: str | None = None
    raw_data: dict[str, Any] | None = None
    created_at: datetime.datetime

    class Config:
        from_attributes = True


class ObservationRead(BaseModel):
    id: int
    case_id: int
    description: str | None = None
    label: str | None = "Visual symptom"
    category: str | None = "Foliar"
    confidence: float
    uncertainty: str | None = "Medium"
    box_coordinates: list[float] | None = None
    severity: str | None = None
    note: str | None = None
    notes: str | None = None
    created_at: datetime.datetime

    class Config:
        from_attributes = True


class RecommendationRead(BaseModel):
    id: int
    case_id: int
    rank: int
    title: str | None = None
    action: str | None = None
    timing: str | None = None
    confidence: float
    uncertainty: str
    rag_sources: list[str] | None = None
    trade_off: str | None = None
    rationale: str | None = None
    is_visible_to_farmer: bool = True
    chemical_name: str | None = None
    chemical_dose: float | None = None
    chemical_unit: str | None = None
    category: str | None = None
    why: str | None = None
    why_line: str | None = None
    evidence: str | None = None
    assumptions: str | None = None
    citation: str | None = None
    chunk_ids: list[str | int] | None = None
    created_at: datetime.datetime

    def model_post_init(self, __context: Any) -> None:
        if not self.action and self.title:
            self.action = self.title
        elif not self.title and self.action:
            self.title = self.action

    class Config:
        from_attributes = True


class GuardrailResultRead(BaseModel):
    id: int
    case_id: int
    rule_name: str
    rule_category: str
    status: str
    details: str | None = None
    created_at: datetime.datetime

    class Config:
        from_attributes = True


class ReviewCreate(BaseModel):
    status: str  # 'approve' | 'approve_with_edits' | 'reject'
    notes: str | None = None


class ReviewDecisionIn(BaseModel):
    decision: str | None = None  # 'approve' | 'approve_with_edits' | 'reject'
    status: str | None = None    # backwards-compatible alias
    edits: dict[str, Any] | None = None  # { recommendations: [{id: int, action: str}], final_suggestion: str }
    note: str | None = None
    notes: str | None = None     # backwards-compatible alias

    @model_validator(mode="before")
    @classmethod
    def populate_aliases(cls, values: Any) -> Any:
        if isinstance(values, dict):
            if not values.get("decision") and values.get("status"):
                values["decision"] = values.get("status")
            if not values.get("note") and values.get("notes"):
                values["note"] = values.get("notes")
        return values


class ReviewRead(BaseModel):
    id: int
    case_id: int
    reviewer_id: int
    status: str
    notes: str | None = None
    created_at: datetime.datetime

    class Config:
        from_attributes = True


class ReportStepItem(BaseModel):
    title: str
    detail: str


class ReportBodyJson(BaseModel):
    what_is_happening: str
    next_steps: list[ReportStepItem] = []
    warnings: list[str] = []
    reviewed_by: str
    reviewed_at: str


class FarmerReportRead(BaseModel):
    id: int
    case_id: int
    language: str
    body_json: dict[str, Any]
    machine_translated: bool = False
    audio_path: str | None = None
    created_at: datetime.datetime

    class Config:
        from_attributes = True


class ReportRead(BaseModel):
    id: int
    case_id: int | None = None
    language: str | None = "en"
    lang: str | None = "en"
    body_json: dict[str, Any] | None = None
    machine_translated: bool | None = False
    audio_path: str | None = None
    headline: str | None = None
    description: str | None = None
    steps: list[dict[str, Any]] | None = None
    warnings: list[str] | None = None
    confidence_explanation: str | None = None
    audio_url: str | None = None
    created_at: datetime.datetime

    class Config:
        from_attributes = True


class OutcomeFeedbackCreate(BaseModel):
    actual_diagnosis: str | None = None
    treatments_applied: list[str] | None = None
    yield_impact_rating: int = Field(default=5, ge=1, le=5)
    harvest_yield: float | None = None
    notes: str | None = None


class CaseFeedbackIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str | None = None
    language: str | None = "en"


class OutcomeFeedbackRead(BaseModel):
    id: int
    case_id: int
    user_id: int
    agronomist_id: int | None = None
    rating: int = 5
    comment: str | None = None
    comment_lang: str | None = "en"
    audio_path: str | None = None
    actual_diagnosis: str | None = None
    treatments_applied: list[str] | None = None
    yield_impact_rating: int = 5
    harvest_yield: float | None = None
    notes: str | None = None
    created_at: datetime.datetime

    class Config:
        from_attributes = True


class CaseRead(BaseModel):
    id: int
    case_number: str
    farm_id: int
    field_id: int
    user_id: int
    crop: str
    growth_stage: str
    status: str
    confidence: float
    uncertainty: str
    summary: str | None = None
    description: str | None = None
    description_lang: str | None = "en"
    assigned_agronomist_id: int | None = None
    assigned_at: datetime.datetime | None = None
    reassign_count: int = 0
    farmer_summary: str | None = None
    final_suggestion: str | None = None
    decision_note: str | None = None
    issue_label: str | None = None
    issue_category: str | None = None
    ai_degraded: bool = False
    farm: FarmRead | None = None
    field: FieldRead | None = None
    created_at: datetime.datetime
    updated_at: datetime.datetime

    class Config:
        from_attributes = True


class FarmerCaseRead(BaseModel):
    id: int
    case_number: str
    status: str
    created_at: datetime.datetime
    crop: str
    growth_stage: str
    description: str | None = None
    description_lang: str | None = "en"
    assigned_agronomist_name: str | None = None
    farmer_summary: str | None = None
    approved_recommendations: list[str] = []
    final_suggestion: str | None = None
    decision_note: str | None = None

    class Config:
        from_attributes = True


class CaseDetailRead(CaseRead):
    files: list[CaseFileRead] = []
    observations: list[ObservationRead] = []
    soil_results: list[SoilResultRead] = []
    weather_snapshots: list[WeatherSnapshotRead] = []
    recommendations: list[RecommendationRead] = []
    guardrail_results: list[GuardrailResultRead] = []
    reviews: list[ReviewRead] = []
    reports: list[ReportRead] = []
    outcome_feedback: OutcomeFeedbackRead | None = None
    farmer_description_translated: str | None = None

    class Config:
        from_attributes = True


# -----------------------------
# Messages & Translations
# -----------------------------
class MessageRead(BaseModel):
    id: int
    case_id: int
    sender_id: int
    sender_name: str | None = None
    sender_role: str
    kind: str  # 'text', 'voice', 'decision', 'feedback'
    original_lang: str
    original_text: str | None = None
    text: str | None = None
    translated: bool = False
    audio_url: str | None = None
    transcript_status: str  # 'none', 'pending', 'done', 'failed'
    created_at: datetime.datetime

    class Config:
        from_attributes = True


# -----------------------------
# Admin Schemas
# -----------------------------
class AdminAgronomistRead(BaseModel):
    id: int
    name: str | None = None
    username: str
    available: bool
    open_count: int
    max_open_cases: int
    total_reviewed: int
    avg_feedback_rating: float
    accepted_count: int = 0
    accepted_with_edits_count: int = 0
    rejected_count: int = 0
    positive_reviews_count: int = 0
    negative_reviews_count: int = 0


class AdminCaseRead(BaseModel):
    id: int
    case_number: str
    farmer_id: int
    farmer_name: str | None = None
    status: str
    crop: str
    description: str | None = None
    assigned_agronomist_id: int | None = None
    assigned_agronomist_name: str | None = None
    assigned_at: datetime.datetime | None = None
    decision_note: str | None = None
    final_suggestion: str | None = None
    farmer_feedback_rating: int | None = None
    farmer_feedback_comment: str | None = None
    reassign_count: int = 0
    created_at: datetime.datetime


class AdminAgronomistUpdate(BaseModel):
    max_open_cases: int | None = None
    available: bool | None = None


class AdminAssignIn(BaseModel):
    agronomist_id: int


class AdminCommunicationRead(BaseModel):
    id: int
    case_id: int
    case_number: str
    farmer_id: int
    farmer_name: str
    agronomist_id: int | None = None
    agronomist_name: str | None = None
    sender_role: str
    kind: str
    original_text: str | None = None
    text: str | None = None
    audio_url: str | None = None
    created_at: datetime.datetime


class AdminFeedbackRead(BaseModel):
    id: int
    case_id: int
    case_number: str
    farmer_id: int
    farmer_name: str
    agronomist_id: int | None = None
    agronomist_name: str | None = None
    rating: int
    comment: str | None = None
    comment_translated: str | None = None
    created_at: datetime.datetime


# -----------------------------
# Notification & Prompt Schemas
# -----------------------------
class NotificationRead(BaseModel):
    id: int
    user_id: int
    event: str
    title: str
    message: str
    channel: str = "in_app"
    status: str = "sent"
    error: str | None = None
    attempts: int = 1
    is_read: bool = False
    case_id: int | None = None
    created_at: datetime.datetime

    class Config:
        from_attributes = True


class NotificationPrefsUpdate(BaseModel):
    channel_prefs: dict[str, bool] | None = None
    email: str | None = None
    phone: str | None = None
    full_name: str | None = None


class UserProfileUpdate(BaseModel):
    full_name: str | None = None
    email: str | None = None
    phone: str | None = None
    language: str | None = None
    channel_prefs: dict[str, bool] | None = None


class OutcomeReportIn(BaseModel):
    followed_advice: bool
    outcome: str
    comment: str | None = None

    @field_validator("outcome")
    @classmethod
    def validate_outcome(cls, v: str) -> str:
        if v not in ("improved", "same", "worse"):
            raise ValueError("outcome must be one of: improved, same, worse")
        return v


class AdminNotificationLogItem(BaseModel):
    id: int
    user_id: int
    username: str | None = None
    event: str
    title: str
    message: str
    channel: str
    status: str
    error: str | None = None
    attempts: int = 1
    is_read: bool = False
    case_id: int | None = None
    created_at: datetime.datetime

    class Config:
        from_attributes = True


class AdminNotificationLogResponse(BaseModel):
    items: list[AdminNotificationLogItem]
    total: int
    page: int
    page_size: int


class AdminNotificationTestIn(BaseModel):
    channel: str


class PromptTemplateUpdate(BaseModel):
    template: str
    title: str | None = None
    subtitle: str | None = None
    variables: list[str] | None = None


class PromptTemplateRead(BaseModel):
    id: int
    step: str
    version: int = 1
    is_active: bool = True
    title: str
    subtitle: str | None = None
    template: str
    variables: list[str] | None = None
    updated_at: datetime.datetime

    class Config:
        from_attributes = True


class RadarMetric(BaseModel):
    subject: str
    value: float
    benchmark: float = 75.0


class EvalOverviewRead(BaseModel):
    total_cases: int = 0
    resolved_cases: int = 0
    flagged_cases: int = 0
    blocked_cases: int = 0
    avg_confidence: float = 82.0
    safety_score: float = 94.0
    groundedness_score: float = 78.0
    active_agronomists: int = 4
    computed_at: datetime.datetime = Field(default_factory=datetime.datetime.utcnow)
    # Extended benchmark fields
    latest_run: dict[str, Any] | None = None
    delta: dict[str, str] | None = None
    radar_data: list[RadarMetric] = []
    status: str = "completed"
    run_id: int | None = None


class EvalRunRequest(BaseModel):
    prompt_version: int = 1
    max_cases: int = 12
    resume: bool = False
    run_id: int | None = None


class GuardrailSettingsUpdate(BaseModel):
    auto_approve_confidence_threshold: float = Field(ge=0.0, le=100.0, default=80.0)
    hide_confidence_threshold: float = Field(ge=0.0, le=100.0, default=50.0)


# -----------------------------
# Alert & Weather Forecast Schemas
# -----------------------------
class WeatherAlertRead(BaseModel):
    id: int
    farm_id: int
    farm_name: str | None = None
    field_id: int | None = None
    field_name: str | None = None
    source: str  # "weather" | "sensor"
    rule: str
    severity: str  # "info" | "warning" | "high"
    start_date: str
    title: str
    message: str
    action: str
    params: dict[str, Any] | None = None
    created_at: datetime.datetime
    notified_at: datetime.datetime | None = None
    read_at: datetime.datetime | None = None
    is_demo: bool = False

    class Config:
        from_attributes = True


class AlertsListResponse(BaseModel):
    items: list[WeatherAlertRead]
    total: int
    unread_count: int
    page: int
    limit: int


class AlertJobSummary(BaseModel):
    farms_checked: int
    alerts_created: int
    failures: int
    farms_skipped: int
    details: list[dict[str, Any]] = []


class ForecastDayItem(BaseModel):
    date: str
    temp_max_c: float
    temp_min_c: float
    precipitation_mm: float
    precipitation_probability_pct: int
    wind_speed_kmh: float
    uv_index_max: float


class FarmForecastResponse(BaseModel):
    farm_id: int
    farm_name: str
    field_id: int | None = None
    field_name: str | None = None
    latitude: float
    longitude: float
    is_coarsened: bool
    timezone: str
    fetched_at: str
    daily: list[ForecastDayItem]
    active_alerts_count: int = 0


# -----------------------------
# Analytics Schemas
# -----------------------------
class KpiItem(BaseModel):
    value: float | int | None = None
    previous_value: float | int | None = None


class CasePerDayItem(BaseModel):
    date: str
    created: int
    decided: int


class ByCropItem(BaseModel):
    crop: str
    count: int


class ByIssueCategoryItem(BaseModel):
    category: str
    count: int


class FunnelStageItem(BaseModel):
    stage: str
    label_key: str
    count: int
    drop_off_pct: float


class DecisionMix(BaseModel):
    approve: int
    approve_with_edits: int
    reject: int


class AgentStatItem(BaseModel):
    agronomist_id: int
    agronomist: str
    open: int
    reviewed: int
    avg_hours_to_decision: float | None = None
    avg_rating: float | None = None
    timeout_count: int
    available: bool


class RatingDistributionItem(BaseModel):
    rating: int
    count: int


class TopFarmItem(BaseModel):
    farm_id: int
    farm_name: str
    count: int


class SensorFindingItem(BaseModel):
    key: str
    label_key: str
    count: int


class AlertByRuleItem(BaseModel):
    rule: str
    count: int


class AdminAnalyticsResponse(BaseModel):
    from_date: str = Field(..., alias="from")
    to_date: str = Field(..., alias="to")
    previous_from: str
    previous_to: str
    kpis: dict[str, KpiItem]
    cases_per_day: list[CasePerDayItem]
    by_crop: list[ByCropItem]
    by_issue_category: list[ByIssueCategoryItem]
    status_funnel: list[FunnelStageItem]
    decision_mix: DecisionMix
    ai_agreement_rate: float | None = None
    agent_stats: list[AgentStatItem]
    language_mix: dict[str, list[dict[str, Any]]]
    rating_distribution: list[RatingDistributionItem]
    top_farms_by_cases: list[TopFarmItem]
    response_time_buckets: dict[str, int]
    sensor_findings: list[SensorFindingItem]
    alerts_by_rule: list[AlertByRuleItem]

    class Config:
        populate_by_name = True


# -----------------------------
# Outbreak Schemas
# -----------------------------
class OutbreakRead(BaseModel):
    id: int
    issue_category: str
    crop: str
    center_lat: float
    center_lng: float
    radius_km: float
    farm_count: int
    case_count: int
    severity: str  # watch | alert
    status: str  # open | resolved
    first_seen: datetime.datetime
    last_seen: datetime.datetime
    resolved_at: datetime.datetime | None = None

    class Config:
        from_attributes = True


class OutbreakCaseItem(BaseModel):
    id: int
    case_number: str
    crop: str
    issue_category: str | None = None
    status: str
    created_at: datetime.datetime
    farm_id: int | None = None
    farm_name: str | None = None
    lat: float | None = None
    lng: float | None = None

    class Config:
        from_attributes = True


class OutbreakFarmItem(BaseModel):
    farm_id: int
    farm_name: str
    operator_name: str | None = None
    lat: float | None = None
    lng: float | None = None
    case_count: int = 1

    class Config:
        from_attributes = True


class OutbreakDetailRead(OutbreakRead):
    cases: list[OutbreakCaseItem] = []
    farms: list[OutbreakFarmItem] = []

    class Config:
        from_attributes = True


class AdminMapCaseItem(BaseModel):
    id: int
    case_number: str
    crop: str
    issue_category: str
    status: str
    date: datetime.datetime
    farm_id: int | None = None
    farm_name: str | None = None
    lat: float
    lng: float
    outbreak_id: int | None = None

    class Config:
        from_attributes = True


class NearbyOutbreakAlert(BaseModel):
    outbreak_id: int
    issue_category: str
    crop: str
    severity: str
    radius_km: float
    distance_km: float | None = None
    first_seen: datetime.datetime
    last_seen: datetime.datetime
    title: str
    message: str
    action: str

    class Config:
        from_attributes = True


# -----------------------------
# Demo Data Schemas
# -----------------------------
class AdminDemoStatusResponse(BaseModel):
    enabled: bool
    has_demo_data: bool
    counts: dict[str, int]


class AdminDemoLoadRequest(BaseModel):
    cases: int = Field(default=30, ge=1, le=100)
    no_firebase: bool = False


class AdminDemoLoadResponse(BaseModel):
    success: bool
    message: str
    counts: dict[str, int]


class AdminDemoResetResponse(BaseModel):
    success: bool
    message: str
    deleted: dict[str, int]


# -----------------------------
# Agronomist Application Schemas
# -----------------------------
class AgronomistApplicationCreate(BaseModel):
    full_name: str
    email: EmailStr
    qualification: str
    experience: str
    country_code: str = "+91"
    mobile_no: str
    dob: str | None = None


class AgronomistApplicationRead(BaseModel):
    id: int
    full_name: str
    email: str
    qualification: str
    experience: str
    country_code: str
    mobile_no: str
    resume_path: str | None = None
    resume_filename: str | None = None
    dob: str | None = None
    status: str
    reviewed_by: int | None = None
    reviewed_at: datetime.datetime | None = None
    review_notes: str | None = None
    created_at: datetime.datetime
    updated_at: datetime.datetime

    class Config:
        from_attributes = True


class AgronomistApplicationAction(BaseModel):
    action: str = Field(..., description="'accept', 'hold', or 'reject'")
    notes: str | None = None

