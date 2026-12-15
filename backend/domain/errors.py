"""Typed domain and application exceptions (framework-agnostic)."""

from __future__ import annotations


class AppError(RuntimeError):
    """Base error for all domain/application failures."""


class ConfigurationError(AppError):
    """Raised when required configuration (.env, paths, API key) is missing or invalid."""


class UpstreamServiceError(AppError):
    """Raised when an external service (e.g. Gemini API) fails."""


class AudioProcessingError(AppError):
    """Raised when audio capture, decoding, or Whisper transcription fails."""


class ResourceNotFoundError(AppError):
    """Raised when a requested entity (cluster, audio, history item) does not exist."""


class ResourceConflictError(AppError):
    """Raised when creating/updating a resource conflicts with an existing one."""


class DomainValidationError(AppError):
    """Raised when domain invariants are violated."""


class ExportError(AppError):
    """Raised when exporting notes or audio files fails."""
