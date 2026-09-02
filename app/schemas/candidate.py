from pydantic import BaseModel, Field
from typing import List, Optional

class PersonalInfo(BaseModel):
    name: Optional[str] = Field(None, description="Le nom complet du candidat")
    email: Optional[str] = Field(None, description="L'adresse email du candidat")
    phone: Optional[str] = Field(None, description="Le numéro de téléphone du candidat")
    address: Optional[str] = Field(None, description="L'adresse physique ou la ville du candidat")
    linkedin: Optional[str] = Field(None, description="Le lien vers le profil LinkedIn")
    github: Optional[str] = Field(None, description="Le lien vers le profil GitHub ou portfolio")

class Education(BaseModel):
    degree: Optional[str] = Field(None, description="Le nom du diplôme (ex: Master en Informatique)")
    institution: Optional[str] = Field(None, description="Le nom de l'école ou de l'université")
    start_date: Optional[str] = Field(None, description="Date de début (ex: 2018 ou Septembre 2018)")
    end_date: Optional[str] = Field(None, description="Date de fin (ex: 2020, ou 'Présent')")
    description: Optional[str] = Field(None, description="Description de la formation ou spécialité")

class Experience(BaseModel):
    title: Optional[str] = Field(None, description="Le titre du poste occupé")
    company: Optional[str] = Field(None, description="Le nom de l'entreprise")
    start_date: Optional[str] = Field(None, description="Date de début (ex: Janvier 2020)")
    end_date: Optional[str] = Field(None, description="Date de fin (ex: Décembre 2022, ou 'Présent')")
    description: Optional[str] = Field(None, description="Description des missions et réalisations")

class Project(BaseModel):
    name: Optional[str] = Field(None, description="Le nom du projet")
    description: Optional[str] = Field(None, description="Description du projet et des technologies utilisées")
    link: Optional[str] = Field(None, description="Lien vers le projet (si disponible)")

class TechSkills(BaseModel):
    languages: List[str] = Field(default_factory=list, description="Langages de programmation (ex: Python, Java)")
    frameworks: List[str] = Field(default_factory=list, description="Frameworks (ex: React, Django, Spring)")
    databases: List[str] = Field(default_factory=list, description="Bases de données (ex: PostgreSQL, MongoDB)")
    cloud_devops: List[str] = Field(default_factory=list, description="Outils Cloud et DevOps (ex: AWS, Docker, CI/CD)")
    ai_data: List[str] = Field(default_factory=list, description="Outils IA et Data (ex: TensorFlow, Pandas)")
    security: List[str] = Field(default_factory=list, description="Outils ou concepts de sécurité")
    other: List[str] = Field(default_factory=list, description="TOUTES les autres compétences : outils métiers (ERP, CRM), méthodologies (Agile, Scrum), compétences fonctionnelles (Comptabilité, RH, Gestion de projet), etc.")

class CandidateSchema(BaseModel):
    personal_info: PersonalInfo = Field(default_factory=PersonalInfo, description="Informations personnelles")
    professional_summary: Optional[str] = Field(None, description="Résumé professionnel ou phrase d'accroche")
    
    education: List[Education] = Field(default_factory=list, description="Parcours académique")
    experiences: List[Experience] = Field(default_factory=list, description="Expériences professionnelles")
    projects: List[Project] = Field(default_factory=list, description="Projets personnels ou académiques")
    
    tech_skills: TechSkills = Field(default_factory=TechSkills, description="Compétences techniques structurées")
    soft_skills: List[str] = Field(default_factory=list, description="Savoir-être (ex: Esprit d'équipe, Communication)")
    
    languages: List[str] = Field(default_factory=list, description="Langues parlées (ex: Français, Anglais, Espagnol)")
    certifications: List[str] = Field(default_factory=list, description="Certifications obtenues")
    interests: List[str] = Field(default_factory=list, description="Centres d'intérêt ou loisirs")
    
    # Computed / Summarized fields
    current_job: Optional[str] = Field(None, description="Le poste actuel ou le dernier poste occupé")
    current_company: Optional[str] = Field(None, description="L'entreprise du poste actuel ou dernier poste")
    education_level: Optional[str] = Field(None, description="Niveau d'études global (ex: Bac+5, Ingénieur, Master)")
    years_of_experience: int = Field(0, description="Nombre total d'années d'expérience professionnelle (entier)")
    domain: Optional[str] = Field(None, description="Le domaine principal du candidat (ex: IT, Finance, RH, Marketing, Commercial...)")
    job_wanted: Optional[str] = Field(None, description="Le poste recherché par le candidat, déduit de son résumé ou titre du CV")
