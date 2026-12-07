from fastapi import FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.auth.profiles import router as profile_router
from app.db import DatabaseConfigurationError, check_connection
from app.requests.routes import router as request_router

app = FastAPI()
app.include_router(profile_router)
app.include_router(request_router)


def database_error_detail(exc):
    if isinstance(exc, DatabaseConfigurationError):
        return str(exc)
    # Database exceptions can contain passwords, SQL and tenant data.
    return "Database request failed. Check the backend connection settings, network access, and database schema."


@app.exception_handler(DatabaseConfigurationError)
@app.exception_handler(SQLAlchemyError)
async def database_error_handler(request, exc):
    return JSONResponse(status_code=503, content={"detail": database_error_detail(exc)})


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/health/db")
def health_db():
    try:
        check_connection()
    except (DatabaseConfigurationError, SQLAlchemyError) as exc:
        return JSONResponse(
            status_code=503,
            content={"status": "error", "detail": database_error_detail(exc)},
        )
    return {"status": "ok"}
