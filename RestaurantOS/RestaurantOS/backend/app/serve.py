"""Production entry point: API under /api, built web app everywhere else."""
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse
from .main import app as api

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/api", api)
web = (Path(__file__).parents[2] / "frontend" / "dist").resolve()

@app.get("/{path:path}")
def page(path: str):
    f = (web / path).resolve()
    return FileResponse(f if f.is_file() and f.is_relative_to(web) else web / "index.html")
