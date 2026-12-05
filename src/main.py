from fastapi import FastAPI

app = FastAPI(title="Coursework API")

@app.get("/health")
def healthcheck() -> dict[str, str]:
    return {"status": "ok"}
