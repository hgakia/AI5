"""Domain exception and FastAPI exception handlers (structured, trace-correlated)."""

import logging

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)


class LcaLciDataError(Exception):
    """Domain error while fetching or processing YouTube / LCA-LCI data."""

    def __init__(self, message: str, detail: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.detail = detail


def register_exception_handlers(app: FastAPI) -> None:
    """Registers the global exception handlers on the FastAPI application."""

    @app.exception_handler(LcaLciDataError)
    async def data_error_handler(request: Request, exc: LcaLciDataError) -> JSONResponse:
        logger.warning(
            "lca_lci_data_error",
            extra={"event": "lca_lci_data_error", "path": request.url.path, "error": exc.message},
        )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "error": "LcaLciDataError",
                "message": exc.message,
                "detail": exc.detail,
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.error(
            "unhandled_exception",
            extra={
                "event": "unhandled_exception",
                "path": request.url.path,
                "error_type": type(exc).__name__,
            },
            exc_info=True,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": "InternalServerError",
                "message": "Ocorreu um erro interno ao processar a requisição no MCP YouTube LCA/LCI.",
            },
        )
