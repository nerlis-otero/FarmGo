from agents.climate.tools import get_nasa_power
import json

datos = get_nasa_power(31.5, -97.1)
print(datos["period"])
print(json.dumps(datos["medias_mensuales"]["T2M"], indent=2))
print("Variables recibidas:", list(datos["medias_mensuales"].keys()))