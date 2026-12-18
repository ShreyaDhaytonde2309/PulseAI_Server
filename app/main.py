from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routes import feedback, chatbot, dashboard

app = FastAPI(title="E-commerce Feedback API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(feedback.router)
app.include_router(chatbot.router)
app.include_router(dashboard.router)

@app.get("/")
def root():
    return {"status": "ok"}