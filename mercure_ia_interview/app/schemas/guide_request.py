"""
Schémas Pydantic V2 pour la requête de génération du guide d'entretien.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class InterviewGuideRequest(BaseModel):
    """Requête envoyée pour générer un guide d'entretien.
    
    Example:
        >>> request = InterviewGuideRequest(
        ...     candidate_id="eca9f0d9-7086-4c4e-b3f9-1568c177fc3d",
        ...     duration=45
        ... )
    """
    
    model_config = ConfigDict(frozen=True)

    candidate_id: Annotated[
        str,
        Field(
            min_length=1,
            description="Identifiant (UUID) du candidat dans PostgreSQL.",
            examples=["eca9f0d9-7086-4c4e-b3f9-1568c177fc3d"]
        )
    ]
    
    duration: Annotated[
        Literal[30, 45, 60],
        Field(
            description="Durée de l'entretien en minutes (30, 45 ou 60).",
            examples=[45]
        )
    ]
