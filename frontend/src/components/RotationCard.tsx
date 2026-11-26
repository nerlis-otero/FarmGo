import Link from "next/link";
import Indicators from "@/components/Indicators";
import { PALABRAS_GENERALES, PUNTO_CALIFICACION, calificacion, nombreRotacion } from "@/data/labels";
import type { Rotacion } from "@/types/recommendation";

type Props = { rotacion: Rotacion; esMejor: boolean; href: string };

export default function RotacionCard({ rotacion, esMejor, href }: Props) {
  const { puntajes } = rotacion;
  const overall = calificacion(puntajes.total);
  const title =
    rotacion.secuencia.length > 0 ? nombreRotacion(rotacion.secuencia) : rotacion.etiqueta;
  const whyLine =
    rotacion.porque.length > 110 ? `${rotacion.porque.slice(0, 107).trimEnd()}…` : rotacion.porque;

  return (
    <article
      className={`flex flex-col gap-3 rounded-xl bg-white p-4 ${
        esMejor ? "border-2 border-fern shadow-soft" : "border border-navy/15"
      }`}
    >
      <div className="flex flex-wrap items-center gap-2">
        {esMejor && (
          <p className="w-fit rounded-full bg-fern px-2.5 py-0.5 text-xs font-bold text-white">
            Mejor para tu objetivo
          </p>
        )}
        {rotacion.es_actual && (
          <p className="w-fit rounded-full bg-mist px-2.5 py-0.5 text-xs font-bold text-navy/80">
            Tus cultivos
          </p>
        )}
      </div>

      <h3 className="text-lg font-bold leading-snug">{title}</h3>

      <p className="flex items-center gap-2 font-bold">
        <span className={`h-3 w-3 rounded-full ${PUNTO_CALIFICACION[overall]}`} aria-hidden="true" />
        {PALABRAS_GENERALES[overall]}
        <span className="font-semibold text-navy/55">· {puntajes.total}</span>
      </p>

      <div className="border-t border-navy/10 pt-2.5">
        <Indicators puntajes={puntajes} compact />
      </div>

      <p className="line-clamp-2 text-sm leading-snug text-navy/70">{whyLine}</p>

      <Link
        href={href}
        className={`mt-auto rounded-lg px-4 py-2.5 text-center font-bold transition ${
          esMejor
            ? "bg-indigo text-white hover:bg-navy"
            : "border-2 border-navy/25 hover:bg-mist"
        }`}
      >
        See detalles
      </Link>
    </article>
  );
}
