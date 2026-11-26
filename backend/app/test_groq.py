from groq import Groq
from dotenv import load_dotenv
import os

load_dotenv()

client = Groq(
    api_key=os.getenv("GROQ_API_KEY")
)

prompt = f"""
Eres asesor agrícola.

Puntaje de clima: 88
Puntaje de suelo: 81
Puntaje de mercado: 77

Cultivo recomendado: Maíz

Explica SOLAMENTE por qué se recomendó este cultivo.

Usa máximo 5 viñetas.

No inventes recomendaciones agronómicas.
No inventes variedades.
No inventes cifras.
Usa solo la información proporcionada.

"""

response = client.chat.completions.create(
    model="openai/gpt-oss-20b",
    messages=[
        {
            "role": "user",
            "content": prompt
        }
    ]
)

print(response.choices[0].message.content)