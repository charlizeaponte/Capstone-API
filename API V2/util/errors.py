from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class AppError(Exception):
    status_code = 500
    def __init__(self, message: str, status_code: int | None = None):
        self.message = message
        if status_code is not None:
            self.status_code = status_code
        super().__init__(message)

class ValidationError(AppError):  status_code = 400
class AuthError(AppError):        status_code = 401
class ForbiddenError(AppError):   status_code = 403
class NotFoundError(AppError):    status_code = 404
class ConflictError(AppError):    status_code = 409
class RateLimitError(AppError):  status_code = 429


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def handle_request_validation(request: Request, exc: RequestValidationError):
        first = exc.errors()[0]
        msg = first.get("msg", "Invalid input")
        return JSONResponse(status_code=422, content={"error": msg})

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError):
        return JSONResponse(status_code=exc.status_code, content={"error": exc.message})

    @app.exception_handler(Exception)
    async def handle_unhandled(request: Request, exc: Exception):
        return JSONResponse(status_code=500, content={"error": "Internal server error"})