"use client";

import { Suspense, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import BluebyStage from "@/components/BluebyStage";
import RotacionCard from "@/components/RotationCard";
import { resumenBlueby } from "@/data/blueby";
import { analizarEleccionCultivo } from "@/data/cropAnalysis";
import {
  NOMBRES_CULTIVOS,
  PALABRAS_GENERALES,
  PUNTO_CALIFICACION,
  parsearPrioridad,
  etiquetaPrioridad,
  calificacion,
  nombreRotacion,
} from "@/data/labels";
import { useCatalogoCultivos } from "@/hooks/useCropCatalog";
import { useRecomendacion } from "@/hooks/useRecommendation";
import { IDS_CULTIVOS, type IdCultivo } from "@/types/contracts";

function Comparison() {
  const params = useSearchParams();
  const finca = params.get("finca") ?? "finca_1";
  const prioridad = parsearPrioridad(params.get("prioridad"));
  const tieneCultivos = params.get("tieneCultivos") === "si";
  const actualCultivos = (params.get("actualCultivos") ?? "")
    .split(",")
    .filter((cultivo): cultivo is IdCultivo => IDS_CULTIVOS.includes(cultivo as IdCultivo));
  const latParam = params.get("lat");
  const lonParam = params.get("lon");
  const lat = latParam === null ? null : Number(latParam);
  const lon = lonParam === null ? null : Number(lonParam);
  const { recomendacion, fuente, loading, error, retry } = useRecomendacion(
    finca,
    prioridad,
    lat,
    lon,
    actualCultivos,
  );
  const {
    cultivos: catalogoCultivos,
    loading: cargandoCultivos,
    error: errorCatalogoCultivos,
  } = useCatalogoCultivos();
  const [equipoTab, setEquipoTab] = useState<"veredicto" | "especialistas" | "debate">("veredicto");

  const queryParams = new URLSearchParams({
    finca,
    prioridad,
    tieneCultivos: tieneCultivos ? "si" : "no",
  });
  if (actualCultivos.length > 0) queryParams.set("actualCultivos", actualCultivos.join(","));
  if (latParam !== null) queryParams.set("lat", latParam);
  if (lonParam !== null) queryParams.set("lon", lonParam);
  const query = queryParams.toString();

  if (loading) {
    return (
      <p role="status" className="rounded-xl bg-white/90 p-5">
        Preparando tus planes de cultivos…
      </p>
    );
  }
  if (error || !recomendacion) {
    return (
      <section role="alert" className="rounded-2xl bg-white/95 p-6 shadow-soft">
        <h1 className="text-2xl font-bold">No pudimos cargar los planes de cultivos</h1>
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

  const mejor = recomendacion.rotaciones.find(
    (rotacion) => rotacion.id === recomendacion.id_mejor_rotacion,
  );
  const actualRotacion = recomendacion.rotaciones.find((rotacion) => rotacion.es_actual);
  const rotacionesSugeridas = recomendacion.rotaciones.filter((rotacion) => !rotacion.es_actual);
  const sugerenciaCultivo =
    cargandoCultivos || errorCatalogoCultivos || (tieneCultivos && actualCultivos.length === 0)
      ? null
      : analizarEleccionCultivo(recomendacion, catalogoCultivos, tieneCultivos, actualCultivos);
  const mejorGeneral = mejor ? calificacion(mejor.puntajes.total) : null;
  const mejorTitulo = mejor
    ? mejor.secuencia.length > 0
      ? nombreRotacion(mejor.secuencia)
      : mejor.etiqueta
    : null;
  const etiquetaDatos =
    fuente === "demostracion-guardado"
      ? "Respaldo de demostración"
      : finca === "personalizado"
        ? "Clima en vivo para tu marcador"
        : "Datos de finca de ejemplo";

  const formatearTextoCultivo = (val: string | null | undefined) => {
    if (!val) return "";
    const clean = val.trim();
    const lower = clean.toLowerCase();
    if (NOMBRES_CULTIVOS[lower]) return NOMBRES_CULTIVOS[lower];
    return clean.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
  };

  const valorRotacionSugerida =
    mejorTitulo &&
    (!recomendacion?.informe_agente?.veredicto?.rotacion_recomendada ||
      recomendacion.informe_agente.veredicto.rotacion_recomendada.toLowerCase().startsWith("rotación sugerida"))
      ? mejorTitulo
      : recomendacion?.informe_agente?.veredicto?.rotacion_recomendada || mejorTitulo;

  const displayRazonamiento = recomendacion?.informe_agente?.veredicto?.razonamiento
    ? recomendacion.informe_agente.veredicto.razonamiento.replace(
        /Rotacion sugerida \d+/gi,
        mejorTitulo || "rotación recomendada",
      )
    : "";

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Link href="/" className="w-fit font-bold text-indigo underline underline-offset-4">
          ← Cambiar finca u objetivo
        </Link>
        <span className="rounded-full bg-mist px-3 py-1 text-sm font-semibold text-navy/75">
          {etiquetaDatos}
        </span>
      </div>

      <BluebyStage text={resumenBlueby(recomendacion)} compact />

      {mejor && mejorTitulo && mejorGeneral && (
        <section className="rounded-2xl border-2 border-fern/50 bg-foam p-4 shadow-soft sm:p-5">
          <p className="text-sm font-bold uppercase tracking-[0.12em] text-fern">
            Mejor plan · {etiquetaPrioridad(prioridad)}
          </p>
          <h1 className="mt-1 text-2xl font-bold sm:text-3xl">{mejorTitulo}</h1>
          <p className="mt-2 flex flex-wrap items-center gap-2 font-bold">
            <span className={`h-3 w-3 rounded-full ${PUNTO_CALIFICACION[mejorGeneral]}`} aria-hidden="true" />
            {PALABRAS_GENERALES[mejorGeneral]}
            <span className="font-semibold text-navy/55">· {mejor.puntajes.total}/100</span>
          </p>
          {sugerenciaCultivo?.cultivo && (
            <p className="mt-3 rounded-xl bg-white/85 px-3 py-2 font-semibold">
              {tieneCultivos ? "Cultivo para añadir: " : "Empezar con: "}
              <span className="text-fern">{NOMBRES_CULTIVOS[sugerenciaCultivo.cultivo.id_cultivo]}</span>
            </p>
          )}
          <Link
            href={`/rotacion/${mejor.id}?${query}`}
            className="mt-4 inline-flex min-h-11 items-center rounded-lg bg-indigo px-5 py-2.5 font-bold text-white hover:bg-navy"
          >
            Ver mejor plan
          </Link>
        </section>
      )}

      {sugerenciaCultivo?.cultivo && (
        <ul className="flex flex-wrap gap-2 text-sm">
          <li className="rounded-full bg-white/90 px-3 py-1 font-medium shadow-sm">
            {sugerenciaCultivo.cultivo.drought_tolerance[0].toUpperCase() +
              sugerenciaCultivo.cultivo.drought_tolerance.slice(1)}{" "}
            tolerancia a la sequia
          </li>
          <li className="rounded-full bg-white/90 px-3 py-1 font-medium shadow-sm">
            {sugerenciaCultivo.cultivo.agua_mm_temporada_min}–{sugerenciaCultivo.cultivo.agua_mm_temporada_max} mm
            agua
          </li>
          {sugerenciaCultivo.cultivo.fixes_nitrogen && (
            <li className="rounded-full bg-white/90 px-3 py-1 font-medium shadow-sm">
              Fija nitrogeno
            </li>
          )}
          {sugerenciaCultivo.cultivo.is_cover_cultivo && (
            <li className="rounded-full bg-white/90 px-3 py-1 font-medium shadow-sm">
              Cultivo de cobertura
            </li>
          )}
        </ul>
      )}

      {!cargandoCultivos && !sugerenciaCultivo?.cultivo && (errorCatalogoCultivos || sugerenciaCultivo) && (
        <p className="rounded-xl bg-white/90 px-4 py-3 text-sm text-navy/80">
          {errorCatalogoCultivos
            ? `Consejo sobre cultivos no disponible: ${errorCatalogoCultivos}`
            : sugerenciaCultivo?.razon === "no-different-family-option"
              ? "No se encontró otra familia de cultivos en los planes de ejemplo."
              : "Ya siembras todos los cultivos de estos ejemplos."}
        </p>
      )}

      {actualRotacion && (
        <section className="rounded-xl border border-navy/10 bg-white/90 px-4 py-3">
          <p className="text-sm font-bold uppercase tracking-[0.12em] text-navy/55">Tus cultivos</p>
          <p className="mt-1 font-bold">
            {actualRotacion.secuencia.length > 0
              ? nombreRotacion(actualRotacion.secuencia)
              : actualRotacion.etiqueta}
          </p>
          <p className="mt-1 text-sm text-navy/65">
            Linea base para comparar — no es un plan sugerido.
          </p>
        </section>
      )}

      <section>
        <h2 className="text-xl font-bold sm:text-2xl">Planes sugeridos</h2>
        <div className="mt-3 grid grid-cols-1 gap-3 md:grid-cols-2">
          {rotacionesSugeridas.map((rotacion) => (
            <RotacionCard
              key={rotacion.id}
              rotacion={rotacion}
              esMejor={rotacion.id === recomendacion.id_mejor_rotacion}
              href={`/rotacion/${rotacion.id}?${query}`}
            />
          ))}
        </div>
      </section>

      {recomendacion.informe_agente && (
        <section
          aria-labelledby="agente-verdict-heading"
          className="rounded-2xl border-2 border-fern/40 bg-foam p-5 shadow-soft sm:p-6"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-sm font-bold uppercase tracking-[0.14em] text-fern">
              Veredicto del equipo agricola · {recomendacion.informe_agente.veredicto.confianza} confianza
            </p>
            <span className="rounded-full bg-white/90 px-3 py-0.5 text-xs font-bold text-fern shadow-xs">
              IA multiagente
            </span>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 id="agente-verdict-heading" className="mt-1 text-2xl font-bold">
              Lo que recomiendan los especialistas
            </h2>
            <div className="flex flex-wrap gap-1.5">
              {[
                { id: "veredicto", etiqueta: "Veredicto del equipo" },
                { id: "especialistas", etiqueta: "Evidencia de especialistas (NASA y USDA)" },
                { id: "debate", etiqueta: "Debate multiagente" },
              ].map((tab) => (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setEquipoTab(tab.id as typeof equipoTab)}
                  className={`rounded-xl px-3.5 py-1.5 text-xs font-bold transition ${
                    equipoTab === tab.id
                      ? "bg-indigo text-white shadow-xs"
                      : "bg-white/80 text-navy/70 hover:bg-white hover:text-navy"
                  }`}
                >
                  {tab.etiqueta}
                </button>
              ))}
            </div>
          </div>

          {equipoTab === "veredicto" && (
            <div className="mt-3 space-y-4">
              <p className="text-navy/85">{displayRazonamiento}</p>

              <dl className="grid gap-2.5 sm:grid-cols-2">
                {[
                  ["Mejor para sembrar", formatearTextoCultivo(recomendacion.informe_agente.veredicto.mejor_cultivo_para_sembrar)],
                  ["Mejor para vender", formatearTextoCultivo(recomendacion.informe_agente.veredicto.mejor_cultivo_para_vender)],
                  ["Rotación sugerida", valorRotacionSugerida],
                  ["Mejor en general", formatearTextoCultivo(recomendacion.informe_agente.veredicto.mejor_cultivo_general)],
                ].map(
                  ([etiqueta, value]) =>
                    value && (
                      <div key={etiqueta} className="rounded-xl bg-white/90 p-3 shadow-xs">
                        <dt className="text-xs font-bold uppercase tracking-wider text-navy/60">{etiqueta}</dt>
                        <dd className="mt-0.5 font-bold text-navy">{value}</dd>
                      </div>
                    ),
                )}
              </dl>

              {recomendacion.informe_agente.veredicto.cosas_a_considerar.length > 0 && (
                <div className="rounded-xl border border-straw/80 bg-white/80 p-3.5">
                  <h3 className="font-bold text-sm text-navy">Cosas que revisar antes de sembrar</h3>
                  <ul className="mt-1.5 list-disc space-y-1 pl-5 text-sm text-navy/80">
                    {recomendacion.informe_agente.veredicto.cosas_a_considerar.map((item) => (
                      <li key={item}>{item}</li>
                    ))}
                  </ul>
                </div>
              )}

              {recomendacion.informe_agente.veredicto.faltantes.length > 0 && (
                <div className="mt-2">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-navy/60">Informacion faltante</h3>
                  <ul className="mt-1 list-disc space-y-0.5 pl-5 text-xs text-navy/70">
                    {recomendacion.informe_agente.veredicto.faltantes.map((item) => (
                      <li key={item}>{item}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}

          {equipoTab === "especialistas" && (
            <div className="mt-4 grid gap-3 md:grid-cols-3">
              {(
                [
                  ["Especialista en clima", recomendacion.informe_agente.clima],
                  ["Especialista en suelo y rotación", recomendacion.informe_agente.suelo],
                  ["Especialista en mercado", recomendacion.informe_agente.mercado],
                ] as const
              ).map(([name, agente]) => (
                <article key={name} className="flex flex-col rounded-xl border border-navy/10 bg-white/90 p-4 shadow-xs">
                  <h3 className="font-bold text-navy">{name}</h3>
                  {agente.status === "no_disponible" ? (
                    <p className="mt-2 text-sm text-low">{agente.error}</p>
                  ) : (
                    <>
                      {agente.puntaje !== null && (
                        <p className="mt-1 text-sm font-semibold text-fern">Puntaje: {agente.puntaje} / 100</p>
                      )}
                      {agente.recomendacion && (
                        <p className="mt-2 text-sm font-medium text-navy">{agente.recomendacion}</p>
                      )}
                      {agente.razones.length > 0 && (
                        <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-navy/75">
                          {agente.razones.map((razon) => (
                            <li key={razon}>{razon}</li>
                          ))}
                        </ul>
                      )}
                    </>
                  )}
                </article>
              ))}
            </div>
          )}

          {equipoTab === "debate" && (
            <div className="mt-4 rounded-xl border border-navy/10 bg-white/80 p-4">
              <h3 className="font-bold text-navy text-sm uppercase tracking-wide">Discusion multiagente</h3>
              <ul className="mt-2 space-y-2 text-sm">
                {Object.entries(recomendacion.informe_agente.discusion).map(([name, agente]) => (
                  <li key={name}>
                    <strong className="capitalize text-navy">{name}:</strong>{" "}
                    <span className="text-navy/85">
                      {agente.error ?? agente.position ?? "No hay un resumen de la discusión disponible."}
                    </span>
                    {agente.agreements.length > 0 && (
                      <span className="block text-xs text-navy/70 mt-0.5">
                        • Puntos compartidos: {agente.agreements.join("; ")}
                      </span>
                    )}
                    {agente.disagreements.length > 0 && (
                      <span className="block text-xs text-navy/70 mt-0.5">
                        • Puntos de discrepancia: {agente.disagreements.join("; ")}
                      </span>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </section>
      )}

      {fuente === "demostracion-guardado" && (
        <div className="rounded-xl border border-straw/80 bg-straw/40 px-4 py-3 text-sm">
          <p className="font-bold">El servicio de recomendaciones en vivo estaba desconectado</p>
          <p className="mt-1 text-navy/80">
            Se muestran ejemplos guardados de Lubbock. Inicia el backend en el puerto 8000 y vuelve a cargar para obtener
            planes segun la ubicacion.
          </p>
          <button
            type="button"
            onClick={retry}
            className="mt-2 font-bold text-indigo underline underline-offset-2"
          >
            Reintentar resultados en vivo
          </button>
        </div>
      )}

      <details className="panel rounded-2xl border border-navy/10 bg-mist/80">
        <summary className="flex items-center justify-between gap-3 px-4 py-3 font-bold sm:px-5">
          <span>Sobre los datos</span>
          <span className="text-sm font-semibold text-navy/55">Ver detalles</span>
        </summary>
        <div className="border-t border-navy/10 px-4 py-4 text-sm text-navy/80 sm:px-5">
          <p>
            {fuente === "demostracion-guardado"
              ? "Estos son puntajes de demostración guardados, no resultados de tu parcela marcada."
              : finca === "personalizado"
                ? "El clima usa NASA POWER para tu marcador. Las puntuaciones de suelo y mercado son estimaciones regionales, no mediciones de campo."
                : "Las puntuaciones usan datos de finca de ejemplo para este caso."}
          </p>
          {recomendacion.notas_datos.length > 0 && (
            <ul className="mt-2 list-disc space-y-1 pl-5">
              {recomendacion.notas_datos
                .filter(
                  (nota) =>
                    !nota.includes("la API de recomendación no está disponible") &&
                    !nota.includes("Estos ejemplos guardados son de Lubbock"),
                )
                .map((nota) => (
                  <li key={nota}>{nota}</li>
                ))}
            </ul>
          )}
          <p className="mt-2">{recomendacion.disclaimer}</p>
        </div>
      </details>
    </div>
  );
}

export default function ComparePage() {
  return (
    <Suspense fallback={<p role="status">Cargando tus planes…</p>}>
      <Comparison />
    </Suspense>
  );
}
