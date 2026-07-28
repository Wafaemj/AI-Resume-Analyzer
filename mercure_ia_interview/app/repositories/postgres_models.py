"""
Modèles SQLAlchemy locaux pour lire la base de données principale.
Encapsulés dans la couche Repository pour respecter la Clean Architecture.
"""
import uuid
from sqlalchemy import String, Text, Float, JSON
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class CandidateRecord(Base):
    __tablename__ = "candidate_records"

    candidate_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    job_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    bucket: Mapped[str | None] = mapped_column(String(255), nullable=True)
    storage_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    
    sender_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    
    ats_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    ai_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    
    domaine: Mapped[str | None] = mapped_column(String(100), nullable=True)
    niveau_detecte: Mapped[str | None] = mapped_column(String(50), nullable=True)
    
    parsed_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class JobNeedRecord(Base):
    __tablename__ = "job_need_records"

    job_id: Mapped[str] = mapped_column(String(255), primary_key=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    experience_level: Mapped[str | None] = mapped_column(String(255), nullable=True)
