"""Vérification, par analyse syntaxique, des squelettes écrits par le test writer."""

from __future__ import annotations

from pathlib import Path


def declared_skeletons(project: Path, feature: str) -> list[str]:
    """Chemins listés dans le bloc factory-skeleton de l'architecture de la fonctionnalité."""
    raise NotImplementedError


def skeleton_violations(project: Path, feature: str, base_ref: str) -> list[str]:
    """Écarts du code source modifié depuis base_ref par rapport aux règles des squelettes."""
    raise NotImplementedError
