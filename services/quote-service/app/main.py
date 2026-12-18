from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import Base, engine
from .routers import quotes


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Fine for a demo. In production, use Alembic migrations instead.
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="Quote Service",
              description="Manages Large Order Quotes and their committed delivery dates.",
              version="1.0.0", lifespan=lifespan)

app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:4200"],
                   allow_methods=["*"], allow_headers=["*"])

app.include_router(quotes.router)


@app.get("/health", tags=["ops"])
def health():
    return {"status": "ok"}
