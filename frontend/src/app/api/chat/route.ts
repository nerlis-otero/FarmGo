import { NextResponse } from "next/server";

export async function POST(req: Request) {
  try {
    const body = await req.json();
    const backendUrl = (
      process.env.FARMGO_API_URL ??
      process.env.FARMFUTURE_API_URL ??
      process.env.NEXT_PUBLIC_API_URL ??
      "https://farmgo-v9s1.onrender.com"
    ).replace(/\/+$/, "");

    const res = await fetch(`${backendUrl}/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      cache: "no-store",
    });

    if (!res.ok) {
      return NextResponse.json(
        {
          reply:
            "Tengo problemas temporales para conectar con el servicio de asesoría. Inténtalo de nuevo en un momento.",
          in_scope: true,
        },
        { status: res.status },
      );
    }

    const datos = await res.json();
    return NextResponse.json(datos);
  } catch {
    return NextResponse.json(
      {
        reply:
          "Blueby está descansando sus raíces. Vuelve en unos segundos o revisa las recomendaciones de planes de cultivos en esta página.",
        in_scope: true,
      },
      { status: 200 },
    );
  }
}
