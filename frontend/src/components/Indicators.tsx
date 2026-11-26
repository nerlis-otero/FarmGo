import { PUNTO_CALIFICACION, PALABRAS_CALIFICACION, calificacion } from "@/data/labels";
import type { Rotacion } from "@/types/recommendation";

function Indicator({
  etiqueta,
  meaning,
  puntaje,
  compact,
}: {
  etiqueta: string;
  meaning?: string;
  puntaje: number;
  compact?: boolean;
}) {
  const r = calificacion(puntaje);
  return (
    <li
      className={`flex items-center justify-between gap-3 rounded-lg bg-foam ${
        compact ? "px-2.5 py-1.5" : "px-3 py-2"
      }`}
    >
      <div className="min-w-0 flex-1">
        <p className="text-sm font-bold text-navy">{etiqueta}</p>
        {!compact && meaning && (
          <p className="text-xs leading-snug text-navy/70">{meaning}</p>
        )}
      </div>
      <span className="flex shrink-0 items-center gap-1.5 text-sm font-bold">
        <span className={`h-2.5 w-2.5 rounded-full ${PUNTO_CALIFICACION[r]}`} aria-hidden="true" />
        <span className="sr-only">{PALABRAS_CALIFICACION[r]}: </span>
        {puntaje}
      </span>
    </li>
  );
}

export default function Indicators({
  puntajes,
  compact = false,
}: {
  puntajes: Rotacion["puntajes"];
  compact?: boolean;
}) {
  return (
    <ul className={`flex flex-col ${compact ? "gap-1.5" : "gap-2"}`}>
      <Indicator
        etiqueta="Clima"
        meaning="Aptitud climática y cuánta agua pueden necesitar los cultivos."
        puntaje={puntajes.clima}
        compact={compact}
      />
      <Indicator
        etiqueta="Suelo"
        meaning="Cómo esta rotación puede proteger y favorecer el suelo."
        puntaje={puntajes.suelo}
        compact={compact}
      />
      <Indicator
        etiqueta="Mercado"
        meaning="Demanda de cultivos de ejemplo y potencial de ingresos, antes de costos."
        puntaje={puntajes.mercado}
        compact={compact}
      />
    </ul>
  );
}
