"""Erreurs structurées uniformes.

Format public :
``{"error": {"code": "...", "message": "...", "details": [...], "request_id": "..."}}``

Aucune stack trace, chemin interne, secret ou contenu brut de document n'est exposé.
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from agrosignal.observability import logger, request_id_ctx


class ApiError(Exception):
    """Erreur métier explicite, traduite en réponse structurée."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        details: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or []


def not_found(resource: str) -> ApiError:
    return ApiError("NOT_FOUND", f"{resource} introuvable.", status.HTTP_404_NOT_FOUND)


def conflict(message: str, details: list[dict[str, Any]] | None = None) -> ApiError:
    return ApiError("CONFLICT", message, status.HTTP_409_CONFLICT, details)


def forbidden(message: str = "Action non autorisée.") -> ApiError:
    return ApiError("FORBIDDEN", message, status.HTTP_403_FORBIDDEN)


def _payload(
    code: str,
    message: str,
    details: list[dict[str, Any]] | None = None,
    request: Request | None = None,
) -> dict[str, Any]:
    rid = getattr(getattr(request, "state", None), "request_id", None) or request_id_ctx.get()
    return {
        "error": {
            "code": code,
            "message": message,
            "details": details or [],
            "request_id": rid,
        }
    }


_HTTP_CODES = {
    400: "BAD_REQUEST",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    409: "CONFLICT",
    413: "PAYLOAD_TOO_LARGE",
    415: "UNSUPPORTED_MEDIA_TYPE",
    422: "VALIDATION_ERROR",
    429: "RATE_LIMITED",
    500: "INTERNAL_ERROR",
    503: "SERVICE_UNAVAILABLE",
}


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api_error(request: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_payload(exc.code, exc.message, exc.details, request),
        )

    @app.exception_handler(HTTPException)
    async def _http_error(request: Request, exc: HTTPException) -> JSONResponse:
        code = _HTTP_CODES.get(exc.status_code, "ERROR")
        message = exc.detail if isinstance(exc.detail, str) else "Erreur."
        headers = exc.headers if exc.status_code == 401 else None
        return JSONResponse(
            status_code=exc.status_code,
            content=_payload(code, message, request=request),
            headers=headers,
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        details = [
            {
                "field": ".".join(str(p) for p in err.get("loc", ())[1:]) or "corps",
                "message": err.get("msg", "valeur invalide"),
                "type": err.get("type", ""),
            }
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content=_payload("VALIDATION_ERROR", "Données invalides.", details, request),
        )

    @app.exception_handler(IntegrityError)
    async def _integrity_error(request: Request, exc: IntegrityError) -> JSONResponse:
        logger.warning("integrity_error", extra={"event": "integrity_error"})
        name = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
        details = [{"constraint": name}] if name else []
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content=_payload(
                "CONFLICT",
                "L'opération viole une contrainte de cohérence des données.",
                details,
                request,
            ),
        )

    @app.exception_handler(SQLAlchemyError)
    async def _db_error(request: Request, _exc: SQLAlchemyError) -> JSONResponse:
        logger.error("database_error", extra={"event": "database_error"})
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=_payload(
                "DATABASE_UNAVAILABLE",
                "Base de données momentanément indisponible.",
                request=request,
            ),
        )

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("unhandled_error", extra={"event": "unhandled_error"})
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_payload("INTERNAL_ERROR", "Une erreur interne est survenue.", request=request),
        )
