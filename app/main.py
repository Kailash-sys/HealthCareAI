from fastapi import FastAPI
from app.routers import auth, medicine, patient

app = FastAPI(
    title="Healthcare AI Platform",
    version="1.0.0"
)

app.include_router(auth.router)
app.include_router(patient.router)
app.include_router(medicine.router)


@app.get("/")
def home():
    return {
        "message": "Healthcare API is running"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy"
    }