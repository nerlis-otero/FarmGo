from pydantic import BaseModel


class SalidaSuelo(BaseModel):
    rotacionRecomendada: str
    sueloPuntaje: int
    razones: list[str]