from pydantic import BaseModel


class SalidaClima(BaseModel):
    cultivosCandidatos: list[str]
    climaPuntaje: int
    razones: list[str]