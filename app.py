"""Kuchiguse — Local Japanese Output Cockpit (ASGI entrypoint for uvicorn)."""

from __future__ import annotations

from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from backend.api.container import AppContainer
from backend.api.routes import router as api_router
from backend.config import PROJECT_ROOT, AppSettings

load_dotenv(PROJECT_ROOT / ".env")


def create_app(container: AppContainer | None = None) -> FastAPI:
    """Application factory enabling clean dependency injection for prod, demo, and tests."""
    resolved_container = container or AppContainer(settings=AppSettings())

    application = FastAPI(
        title="Kuchiguse — Japanese Output Cockpit",
        description=(
            "Local Japanese oral & written output training cockpit "
            "(Hexagonal FastAPI + Lazy Whisper + Gemini + Obsidian + Vue 3)."
        ),
        version="2.0.0",
    )
    application.state.container = resolved_container
    application.include_router(api_router)

    dist_dir: Path = resolved_container.settings.frontend_dist_dir
    assets_dir = dist_dir / "assets"
    if assets_dir.exists():
        application.mount("/assets", StaticFiles(directory=assets_dir), name="frontend-assets")

    @application.get("/", include_in_schema=False, response_model=None)
    def serve_frontend() -> FileResponse | HTMLResponse:
        index_html = dist_dir / "index.html"
        if index_html.exists():
            return FileResponse(index_html)
        return HTMLResponse(
            content=(
                "<!doctype html><html lang='en'><body style='font-family:system-ui;padding:2rem;"
                "background:#0b0f17;color:#e8eef9;'>"
                "<h1>Kuchiguse Frontend Not Built Yet</h1>"
                "<p>Run <code>cd frontend && npm install && npm run build</code>, or start the Vite dev server "
                "(<code>cd frontend && npm run dev</code>).</p>"
                "</body></html>"
            ),
            status_code=200,
        )

    return application


app = create_app()

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=True)
