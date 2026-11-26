"""Un moderador resume los acuerdos y desacuerdos entre los agentes especialistas."""
import json

from shared.config import MODEL_JUDGE
from shared.groq_client import get_client

PROMPT_SISTEMA = """Moderas una discusión entre especialistas en clima, suelo y mercado
que asesoran a un agricultor. Usa solo los resultados proporcionados: no inventes cifras ni cultivos y no
cambies ningún puntaje. Resume los puntos de acuerdo, desacuerdo y una conclusión en un máximo de
tres frases cortas. La decisión final corresponde al agricultor."""


def moderate(clima: dict, suelo: dict, mercado: dict, prioridad: str) -> str:
    payload = {"prioridad": prioridad, "clima": clima, "suelo": suelo, "mercado": mercado}
    response = get_client().chat.completions.create(
        model=MODEL_JUDGE,
        messages=[
            {"role": "system", "content": PROMPT_SISTEMA},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
        ],
    )
    return response.choices[0].message.content
