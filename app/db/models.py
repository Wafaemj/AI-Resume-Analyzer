import uuid
from datetime import datetime, timezone

from sqlalchemy import String, Text, DateTime, TIMESTAMP
from sqlalchemy.dialects.postgresql import UUID, JSON
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class CandidateRecord(Base):
    """Stores metadata for every CV ingested into the system."""

    __tablename__ = "candidate_records"

    # ── Primary key ───────────────────────────────────────────────────────────
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    # ── Job context ───────────────────────────────────────────────────────────
    job_id: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # ── File metadata ─────────────────────────────────────────────────────────
    filename: Mapped[str] = mapped_column(String(512), nullable=False)
    bucket: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(1024), nullable=False, unique=True)

    # ── Origin & status ───────────────────────────────────────────────────────
    source: Mapped[str | None] = mapped_column(String(100), nullable=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="STORED")

    # ── n8n Gmail ingestion metadata (nullable for backward compatibility) ────
    sender_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    sender_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    email_subject: Mapped[str | None] = mapped_column(Text, nullable=True)
    received_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # ── External / LinkedIn Integration ───────────────────────────────────────
    external_application_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    linkedin_profile_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    job_title: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # ── Future fields (null for MVP) ──────────────────────────────────────────
    parsed_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── Scores réels (Module 4.6) ─────────────────────────────────────────────
    ats_score: Mapped[float | None] = mapped_column(nullable=True)
    ai_score: Mapped[float | None] = mapped_column(nullable=True)
    ai_report: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── Classification LLM automatique ─────────────────────────────────
    domaine: Mapped[str | None] = mapped_column(String(100), nullable=True)          # IT, Finance, RH, Marketing...
    niveau_detecte: Mapped[str | None] = mapped_column(String(50), nullable=True)    # JUNIOR, MID-LEVEL, SENIOR

    # ── Timestamps ────────────────────────────────────────────────────────────
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
        onupdate=_utcnow,
    )

    def __repr__(self) -> str:
        return (
            f"<CandidateRecord candidate_id={self.candidate_id} "
            f"status={self.status} filename={self.filename!r}>"
        )


class JobNeedRecord(Base):
    """Stores recruiter job need entries and AI analysis (incoherences, skills, market tension)."""

    __tablename__ = "job_need_records"

    job_id: Mapped[str] = mapped_column(String(255), primary_key=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    department: Mapped[str | None] = mapped_column(String(255), nullable=True)
    manager: Mapped[str | None] = mapped_column(String(255), nullable=True)
    contract_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    start_date: Mapped[str | None] = mapped_column(String(100), nullable=True)
    num_positions: Mapped[int] = mapped_column(default=1)
    location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    remote_option: Mapped[str | None] = mapped_column(String(100), nullable=True)
    experience_level: Mapped[str | None] = mapped_column(String(255), nullable=True)
    education_level: Mapped[str | None] = mapped_column(String(255), nullable=True)
    must_have_skills: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    nice_to_have_skills: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    languages: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    raw_description: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── AI Analysis output ───────────────────────────────────────────────────
    title_reformulated: Mapped[str | None] = mapped_column(String(255), nullable=True)
    need_reformulated: Mapped[str | None] = mapped_column(Text, nullable=True)
    skills: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    tension_marche: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    analysis_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="DRAFT")

    # ── Timestamps ────────────────────────────────────────────────────────────
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
        onupdate=_utcnow,
    )


class JobOfferRecord(Base):
    """Stores AI-generated job offers across multiple formats and languages."""

    __tablename__ = "job_offer_records"

    offer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    job_id: Mapped[str] = mapped_column(String(255), nullable=False)
    tone: Mapped[str] = mapped_column(String(50), nullable=False, default="attractif")
    language: Mapped[str] = mapped_column(String(50), nullable=False, default="fr")

    # ── Generated content ─────────────────────────────────────────────────────
    fiche_de_poste: Mapped[str | None] = mapped_column(Text, nullable=True)
    offre_longue: Mapped[str | None] = mapped_column(Text, nullable=True)
    offre_courte: Mapped[str | None] = mapped_column(Text, nullable=True)
    post_linkedin: Mapped[str | None] = mapped_column(Text, nullable=True)
    tweet: Mapped[str | None] = mapped_column(Text, nullable=True)
    version_arabe: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── Tracking & Publishing ─────────────────────────────────────────────────
    utm_links: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="GENERATED")

    # ── Timestamps ────────────────────────────────────────────────────────────
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
        onupdate=_utcnow,
    )


class InterviewRecord(Base):
    """Stores scheduled interviews (candidate_id, job_id, format, slot, meeting_link)."""

    __tablename__ = "interview_records"

    interview_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )
    job_id: Mapped[str] = mapped_column(String(255), nullable=False)
    format: Mapped[str] = mapped_column(String(100), nullable=False)  # Visioconférence, Téléphone, Présentiel
    slot: Mapped[str] = mapped_column(String(100), nullable=False)    # Selected slot (ISO string)
    platform: Mapped[str | None] = mapped_column(String(100), nullable=True) # Zoom, Teams, Meet, Twilio
    meeting_link: Mapped[str | None] = mapped_column(Text, nullable=True)
    invite_sent: Mapped[bool] = mapped_column(default=True)

    # ── Enregistrement & Consentement (Module 4.6) ────────────────────────────
    recording_enabled: Mapped[bool] = mapped_column(default=False)
    candidate_consent: Mapped[bool] = mapped_column(default=False)
    transcription: Mapped[str | None] = mapped_column(Text, nullable=True)
    recording_url: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── Statut du cycle de vie (M3.1) ─────────────────────────────────────────
    status: Mapped[str | None] = mapped_column(String(50), nullable=True, default="PLANNED")
    # Valeurs possibles : PLANNED | CONFIRMED | COMPLETED | CANCELLED | DECLINED

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
        onupdate=_utcnow,
    )


