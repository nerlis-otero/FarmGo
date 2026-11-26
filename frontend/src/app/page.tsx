"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import BluebyStage from "@/components/BluebyStage";
import MapPicker from "@/components/MapPicker";
import { NOMBRES_CULTIVOS, PRIORIDADES } from "@/data/labels";
import { useCatalogoCultivos } from "@/hooks/useCropCatalog";
import { isInsideTexas } from "@/lib/texas";
import type { IdCultivo, Prioridad } from "@/types/contracts";

type Step = "ubicacion" | "cultivos" | "prioridad";
type Selected = { fincaId: string; lat: number; lon: number } | null;

export default function Home() {
  const router = useRouter();
  const { cultivos, error: errorCultivos, loading: cargandoCultivos, retry: retryCultivos } = useCatalogoCultivos();
  const [step, setStep] = useState<Step>("ubicacion");
  const [selected, setSelected] = useState<Selected>(null);
  const [prioridad, setPrioridad] = useState<Prioridad | null>(null);
  const [tieneCultivos, setHasCultivos] = useState<boolean | null>(null);
  const [actualCultivos, setActualCultivos] = useState<IdCultivo[]>([]);
  const [locating, setLocating] = useState(false);
  const [ubicacionError, setUbicacionError] = useState<string | null>(null);

  const outsideTexas = selected ? !isInsideTexas(selected.lat, selected.lon) : false;
  const bluebyText =
    step === "prioridad"
      ? "Que importa mas esta temporada?"
      : step === "cultivos"
        ? tieneCultivos === true
          ? "Selecciona los cultivos que siembras actualmente."
          : tieneCultivos === false
            ? "Entendido: sugeriremos un cultivo para empezar."
            : "¿Ya siembras cultivos?"
      : selected
        ? outsideTexas
          ? "Marcado. Esta vista previa está preparada para Texas."
          : "Finca marcada. Siguiente: tus cultivos."
        : "¡Hola, soy Blueby! Marca tu finca en el mapa para empezar.";

  function useMyUbicacion() {
    if (!navigator.geolocation) {
      setUbicacionError("La ubicación no está disponible aquí. Toca el mapa en su lugar.");
      return;
    }

    setLocating(true);
    setUbicacionError(null);
    navigator.geolocation.getCurrentPosition(
      (position) => {
        setSelected({
          fincaId: "personalizado",
          lat: position.coords.latitude,
          lon: position.coords.longitude,
        });
        setLocating(false);
      },
      () => {
        setUbicacionError("No se pudo obtener la ubicación. Toca el mapa en su lugar.");
        setLocating(false);
      },
      { enableHighAccuracy: true, timeout: 10000 },
    );
  }

  function goToComparison() {
    if (!selected || !prioridad || tieneCultivos === null || (tieneCultivos && actualCultivos.length === 0)) return;
    const query = new URLSearchParams({
      finca: selected.fincaId,
      lat: String(selected.lat),
      lon: String(selected.lon),
      prioridad,
      tieneCultivos: tieneCultivos ? "si" : "no",
    });
    if (tieneCultivos) query.set("actualCultivos", actualCultivos.join(","));
    router.push(`/comparar?${query.toString()}`);
  }

  const canContinueFromCultivos =
    tieneCultivos !== null &&
    (!tieneCultivos || actualCultivos.length > 0) &&
    !cargandoCultivos &&
    !errorCultivos &&
    cultivos.length > 0;

  const steps: { id: Step; etiqueta: string }[] = [
    { id: "ubicacion", etiqueta: "Ubicación" },
    { id: "cultivos", etiqueta: "Cultivos" },
    { id: "prioridad", etiqueta: "Objetivo" },
  ];

  return (
    <BluebyStage text={bluebyText} compact>
      <div className="flex flex-col gap-3 rounded-2xl border border-navy/10 bg-white/95 p-4 shadow-soft sm:p-5">
        <ol aria-label="Progreso de la configuracion" className="flex flex-wrap gap-2 text-sm">
          {steps.map((item, index) => (
            <li
              key={item.id}
              aria-current={step === item.id ? "step" : undefined}
              className={`rounded-full px-3 py-1.5 font-bold ${
                step === item.id ? "bg-indigo text-white" : "bg-mist text-navy/70"
              }`}
            >
              {index + 1} · {item.etiqueta}
            </li>
          ))}
        </ol>

        {step === "ubicacion" ? (
          <>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h1 className="text-2xl font-bold sm:text-3xl">Marca tu finca</h1>
              <button
                type="button"
                onClick={useMyUbicacion}
                disabled={locating}
                className="min-h-10 rounded-lg border-2 border-indigo px-4 py-1.5 text-base font-bold text-indigo hover:bg-mist disabled:opacity-50"
              >
                {locating ? "Buscando…" : "Usar mi ubicación"}
              </button>
            </div>

            {ubicacionError && (
              <p role="alert" className="text-sm font-semibold text-low">
                {ubicacionError}
              </p>
            )}
            <MapPicker
              value={selected ? { lat: selected.lat, lng: selected.lon } : null}
              onChange={({ lat, lng }) => {
                setSelected({ fincaId: "personalizado", lat, lon: lng });
                setUbicacionError(null);
              }}
              showLocateButton={false}
              showStatus={false}
            />
            <div className="flex flex-wrap items-center justify-between gap-3">
              {selected ? (
                <p className="rounded-full bg-foam px-3 py-1 text-sm font-bold text-fern">
                  ✓ Marked
                </p>
              ) : (
                <p className="text-sm text-navy/65">Toca el mapa para marcar tu parcela</p>
              )}
              <button
                type="button"
                disabled={!selected}
                onClick={() => setStep("cultivos")}
                className="min-h-10 rounded-lg bg-indigo px-6 py-1.5 font-bold text-white shadow-sm transition hover:bg-navy disabled:cursor-not-allowed disabled:opacity-40"
              >
                Continue
              </button>
            </div>
            {outsideTexas && (
              <p className="rounded-lg bg-straw px-3 py-2 text-sm font-semibold">
                Hecho para Texas — los resultados fuera del estado son solo ejemplos.
              </p>
            )}
          </>
        ) : step === "cultivos" ? (
          <div className="flex flex-col gap-4">
            <fieldset className="flex flex-col gap-3">
              <legend className="text-2xl font-bold sm:text-3xl">Tus cultivos</legend>
              <div className="grid gap-2 sm:grid-cols-2">
                {[
                  { value: true, etiqueta: "Siembro cultivos" },
                  { value: false, etiqueta: "Empezar de cero" },
                ].map((answer) => (
                  <label
                    key={String(answer.value)}
                    className={`flex min-h-14 cursor-pointer items-center gap-3 rounded-xl border-2 px-4 py-3 ${
                      tieneCultivos === answer.value
                        ? "border-fern bg-foam"
                        : "border-navy/15 bg-white hover:border-fern"
                    }`}
                  >
                    <input
                      type="radio"
                      name="tieneCultivos"
                      checked={tieneCultivos === answer.value}
                      onChange={() => setHasCultivos(answer.value)}
                      className="h-5 w-5 accent-indigo"
                    />
                    <span className="font-bold">{answer.etiqueta}</span>
                  </label>
                ))}
              </div>
            </fieldset>

            {tieneCultivos && (
              <fieldset className="flex flex-col gap-3">
                <legend className="text-lg font-bold">Selecciona lo que siembras</legend>
                {cargandoCultivos ? (
                  <p role="status" className="text-navy/70">
                    Cargando cultivos…
                  </p>
                ) : errorCultivos ? (
                  <div role="alert" className="rounded-lg bg-straw p-3">
                    <p>{errorCultivos}</p>
                    <button
                      type="button"
                      onClick={retryCultivos}
                      className="mt-2 font-bold text-indigo underline"
                    >
                      Intentar de nuevo
                    </button>
                  </div>
                ) : cultivos.length === 0 ? (
                  <p role="alert" className="rounded-lg bg-straw p-3">
                    No hay opciones de cultivos disponibles.
                  </p>
                ) : (
                  <div className="grid gap-2 sm:grid-cols-2">
                    {cultivos.map((cultivo) => (
                      <label
                        key={cultivo.id_cultivo}
                        className={`flex cursor-pointer items-center gap-3 rounded-lg border px-3 py-2.5 ${
                          actualCultivos.includes(cultivo.id_cultivo)
                            ? "border-fern bg-foam"
                            : "border-navy/15 bg-white"
                        }`}
                      >
                        <input
                          type="checkbox"
                          checked={actualCultivos.includes(cultivo.id_cultivo)}
                          onChange={(event) => {
                            setActualCultivos((selectedCultivos) =>
                              event.target.checked
                                ? [...selectedCultivos, cultivo.id_cultivo]
                                : selectedCultivos.filter((id) => id !== cultivo.id_cultivo),
                            );
                          }}
                          className="h-5 w-5 accent-indigo"
                        />
                        <span className="font-semibold">{NOMBRES_CULTIVOS[cultivo.id_cultivo]}</span>
                      </label>
                    ))}
                  </div>
                )}
                {tieneCultivos && actualCultivos.length === 0 && !cargandoCultivos && !errorCultivos && (
                  <p className="text-sm font-semibold text-low">Selecciona al menos un cultivo.</p>
                )}
              </fieldset>
            )}
            {errorCultivos && !tieneCultivos && (
              <div role="alert" className="rounded-lg bg-straw p-3">
                <p>{errorCultivos}</p>
                <button
                  type="button"
                  onClick={retryCultivos}
                  className="mt-2 font-bold text-indigo underline"
                >
                  Intentar de nuevo
                </button>
              </div>
            )}
            {!cargandoCultivos && !errorCultivos && cultivos.length === 0 && (
              <p role="alert" className="rounded-lg bg-straw p-3">
                No hay opciones de cultivos disponibles.
              </p>
            )}

            <div className="flex flex-wrap gap-3">
              <button
                type="button"
                onClick={() => setStep("ubicacion")}
                className="min-h-11 rounded-lg border-2 border-navy/25 px-5 py-2 font-bold hover:bg-mist"
              >
                Back
              </button>
              <button
                type="button"
                disabled={!canContinueFromCultivos}
                onClick={() => setStep("prioridad")}
                className="min-h-11 rounded-lg bg-indigo px-7 py-2 font-bold text-white shadow-sm transition hover:bg-navy disabled:cursor-not-allowed disabled:opacity-40"
              >
                Continue
              </button>
            </div>
          </div>
        ) : (
          <fieldset className="flex flex-col gap-3">
            <legend className="text-2xl font-bold sm:text-3xl">Tu objetivo</legend>
            <div className="grid gap-2 sm:grid-cols-2">
              {PRIORIDADES.map((option) => (
                <label
                  key={option.id}
                  className={`flex min-h-20 cursor-pointer items-start gap-3 rounded-xl border-2 p-3.5 transition-colors ${
                    prioridad === option.id
                      ? "border-fern bg-foam"
                      : "border-navy/15 bg-white hover:border-fern"
                  }`}
                >
                  <input
                    type="radio"
                    name="prioridad"
                    value={option.id}
                    checked={prioridad === option.id}
                    onChange={() => setPrioridad(option.id)}
                    className="mt-1 h-5 w-5 accent-indigo"
                  />
                  <span>
                    <span className="block font-bold">{option.etiqueta}</span>
                    <span className="mt-0.5 block text-sm text-navy/65">{option.hint}</span>
                  </span>
                </label>
              ))}
            </div>
            <div className="flex flex-wrap gap-3">
              <button
                type="button"
                onClick={() => setStep("cultivos")}
                className="min-h-11 rounded-lg border-2 border-navy/25 px-5 py-2 font-bold hover:bg-mist"
              >
                Back
              </button>
              <button
                type="button"
                disabled={!prioridad}
                onClick={goToComparison}
                className="min-h-11 rounded-lg bg-indigo px-7 py-2 font-bold text-white shadow-sm transition hover:bg-navy disabled:cursor-not-allowed disabled:opacity-40"
              >
                Comparar planes
              </button>
            </div>
          </fieldset>
        )}
      </div>
    </BluebyStage>
  );
}
