from fastapi import Depends, FastAPI, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field


app = FastAPI(title="Organizzatore di ricette")


@app.get("/")
def prova():
    return "prova riuscita"