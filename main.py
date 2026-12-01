from fastapi import FastAPI

app = FastAPI(title="Organizzatore di giornate in cucina")


@app.get("/")
def home():
    return {"app": "Organizzatore di giornate in cucina"}
