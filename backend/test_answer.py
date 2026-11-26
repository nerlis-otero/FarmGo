import asyncio
import traceback

from chatbot import answer, ChatRequest

CASES = [
    ("¿Cuánta lluvia recibe mi finca por mes?", 31.5, -100.4),
    ("¿Cómo han cambiado los precios del sorgo en Texas?", None, None),
]


async def main():
    for msg, lat, lon in CASES:
        print(f"\n=== {msg}")
        try:
            r = await answer(ChatRequest(message=msg, lat=lat, lon=lon))
            print("OK:", r.reply[:200])
        except Exception:
            traceback.print_exc()


asyncio.run(main())