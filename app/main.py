import logging, uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.config import settings
from app.db import init_db
from app.api import routes

logging.basicConfig(level="INFO",format="%(asctime)s | %(levelname)-8s | %(message)s")
app = FastAPI(title="NexusPI",description="AI-Powered Product Intelligence Platform",version="2.6.0",docs_url="/docs")
app.add_middleware(CORSMiddleware,allow_origins=["*"],allow_methods=["*"],allow_headers=["*"])
app.include_router(routes.router)

@app.on_event("startup")
async def startup():
    init_db()
    logging.info("NexusPI v2.6.0 ready — database initialized")

app.mount("/", StaticFiles(directory="static", html=True), name="static")

if __name__ == "__main__":
    uvicorn.run("app.main:app", host=settings.host, port=settings.port, reload=settings.debug)