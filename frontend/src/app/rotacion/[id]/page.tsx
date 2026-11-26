"use client";

import { Suspense } from "react";
import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import BluebyStage from "@/components/BluebyStage";
import Indicators from "@/components/Indicators";
import {
  PALABRAS_GENERALES,
  PUNTO_CALIFICACION,
  parsearPrioridad,
  etiquetaPrioridad,
  calificacion,
  nombreRotacion,
} from "@/data/labels";
import { useRecomendacion } from "@/hooks/useRecommendation";
import { IDS_CULTIVOS, type IdCultivo } from "@/types/contracts";

function Detalle() {
  const { id } = useParams<{ id: string }>();
  const params = useSearchParams();
  const finca = params.get("finca") ?? "finca_1";
  const prioridad = parsearPrioridad(params.get("prioridad"));
  const tieneCultivos = params.get("tieneCultivos") === "si";
  const latParam = params.get("lat");
  const lonParam = params.get("lon");
  const lat = latParam === null ? null : Number(latParam);
  const lon = lonParam === null ? null : Number(lonParam);
  const actualCultivos = (params.get("actualCultivos") ?? "")
    .split(",")
    .filter((cultivo): cultivo is IdCultivo => IDS_CULTIVOS.includes(cultivo as IdCultivo));
  const { recomendacion, fuente, loading, error, retry } = useRecomendacion(
    finca,
    prioridad,
    lat,
    lon,
    actualCultivos,
  );
  const queryParams = new URLSearchParams({
    finca,
    prioridad,
    tieneCultivos: tieneCultivos ? "si" : "no",
  });
  const actualCultivosParam = params.get("actualCultivos");
  if (actualCultivosParam) queryParams.set("actualCultivos", actualCultivosParam);
  if (latParam !== null) queryParams.set("lat", latParam);
  if (lonParam !== null) queryParams.set("lon", lonParam);
  const query = queryParams.toString();
  const backHref = `/comparar?${query}`;

  if (loading) {
    return (
      <p role="status" className="rounded-xl bg-white/90 p-5">
        Cargando detalles del plan…
      </p>
    );
  }
  if (error || !recomendacion) {
    return (
      <section role="alert" className="rounded-2xl bg-white/95 p-6 shadow-soft">
        <h1 className="text-2xl font-bold">We couldn’t load this plan</h1>
        <p className="mt-2">{error}</p>
        <button
          type="button"
          onClick={retry}
          className="mt-4 rounded-lg bg-indigo px-5 py-3 font-bold text-white"
        >
          Intentar de nuevo
        </button>
      </section>
    );
  }
  const rotacion = recomendacion.rotaciones.find((result) => result.id === id);

  if (!rotacion) {
    return (
      <section className="rounded-2xl bg-white/95 p-6 shadow-soft">
        <h1 className="text-2xl font-bold">We couldn’t find that plan.</h1>
        <Link href={backHref} className="mt-4 inline-block font-bold text-indigo underline">
          Volver a los planes de cultivos
        </Link>
      </section>
    );
  }

  const overall = calificacion(rotacion.puntajes.total);
  const primarySections = [
    { title: "Beneficios potenciales", items: rotacion.beneficios },
    { title: "Cosas que revisar", items: rotacion.faltantes },
  ].filter((section) => section.items.length > 0);
  const moreSections = [
    { title: "Ejemplos de evidencia", items: rotacion.evidencia },
    { title: "Posibles desventajas", items: rotacion.riesgos },
  ].filter((section) => section.items.length > 0);
  const etiquetaDatos =
    fuente === "demostracion-guardado"
      ? "Respaldo de demostración"
      : finca === "personalizado"
        ? "Clima en vivo para tu marcador"
        : "Datos de finca de ejemplo";

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Link href={backHref} className="w-fit font-bold text-indigo underline underline-offset-4">
          ← Volver a los planes
        </Link>
        <span className="rounded-full bg-mist px-3 py-1 text-sm font-semibold text-navy/75">
          {etiquetaDatos}
        </span>
      </div>

      <BluebyStage
        text={
          rotacion.porque.length > 90
            ? `${PALABRAS_GENERALES[overall]} para tu objetivo de ${etiquetaPrioridad(prioridad).toLowerCase()}.`
            : rotacion.porque
        }
        compact
      />

      <section className="flex flex-col gap-2">
        <div className="flex flex-wrap gap-2">
          {rotacion.id === recomendacion.id_mejor_rotacion && (
            <span className="rounded-full bg-fern px-2.5 py-0.5 text-xs font-bold text-white">
              Mejor para tu objetivo
            </span>
          )}
          {rotacion.es_actual && (
            <span className="rounded-full bg-mist px-2.5 py-0.5 text-xs font-bold text-navy/80">
              Tus cultivos
            </span>
          )}
        </div>
        <h1 className="text-3xl font-bold sm:text-4xl">
          {rotacion.secuencia.length > 0 ? nombreRotacion(rotacion.secuencia) : rotacion.etiqueta}
        </h1>
        <p className="flex flex-wrap items-center gap-2 font-bold">
          <span className={`h-3 w-3 rounded-full ${PUNTO_CALIFICACION[overall]}`} aria-hidden="true" />
          {PALABRAS_GENERALES[overall]}
          <span className="font-semibold text-navy/55">· {rotacion.puntajes.total}/100</span>
          <span className="font-medium text-navy/55">· {etiquetaPrioridad(prioridad)}</span>
        </p>
        <p className="text-navy/75">{rotacion.porque}</p>
      </section>

      <section className="max-w-xl rounded-2xl border border-navy/10 bg-white/95 p-4 shadow-soft sm:p-5">
        <h2 className="mb-3 text-lg font-bold">Puntajes</h2>
        <Indicators puntajes={rotacion.puntajes} />
      </section>

      {primarySections.length > 0 && (
        <div className="grid gap-3 sm:grid-cols-2">
          {primarySections.map((section) => (
            <section
              key={section.title}
              className="rounded-2xl border border-navy/10 bg-white/95 p-4 shadow-sm sm:p-5"
            >
              <h2 className="text-lg font-bold">{section.title}</h2>
              <ul className="mt-2 list-disc space-y-1.5 pl-5 text-navy/80">
                {section.items.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </section>
          ))}
        </div>
      )}

      {moreSections.length > 0 && (
        <details className="panel rounded-2xl border border-navy/10 bg-white/95 shadow-sm">
          <summary className="flex items-center justify-between gap-3 px-4 py-3 font-bold sm:px-5">
            <span>Más detalle</span>
            <span className="text-sm font-semibold text-navy/55">Mostrar</span>
          </summary>
          <div className="grid gap-3 border-t border-navy/10 p-4 sm:grid-cols-2 sm:p-5">
            {moreSections.map((section) => (
              <section key={section.title}>
                <h2 className="font-bold">{section.title}</h2>
                <ul className="mt-2 list-disc space-y-1.5 pl-5 text-navy/80">
                  {section.items.map((item) => (
                    <li key={item}>{item}</li>
                  ))}
                </ul>
              </section>
            ))}
          </div>
        </details>
      )}

      <details className="panel rounded-2xl border border-navy/10 bg-mist/80">
        <summary className="flex items-center justify-between gap-3 px-4 py-3 font-bold sm:px-5">
          <span>Sobre los datos</span>
          <span className="text-sm font-semibold text-navy/55">Mostrar</span>
        </summary>
        <div className="border-t border-navy/10 px-4 py-4 text-sm text-navy/80 sm:px-5">
          <p>{recomendacion.disclaimer}</p>
          {recomendacion.notas_datos.length > 0 && (
            <ul className="mt-2 list-disc space-y-1 pl-5">
              {recomendacion.notas_datos.map((nota) => (
                <li key={nota}>{nota}</li>
              ))}
            </ul>
          )}
        </div>
      </details>
    </div>
  );
}

export default function RotacionDetallePage() {
  return (
    <Suspense fallback={<p role="status">Cargando plan…</p>}>
      <Detalle />
    </Suspense>
  );
}
