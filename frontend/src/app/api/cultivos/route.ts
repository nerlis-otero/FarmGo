import { readFile } from "node:fs/promises";
import path from "node:path";
import { NextResponse } from "next/server";
import { IDS_CULTIVOS } from "@/types/contracts";
import type { CultivoLevel, CultivoOption } from "@/types/crops";

function parseCsv(text: string): string[][] {
  const rows: string[][] = [];
  let row: string[] = [];
  let campo = "";
  let quoted = false;

  for (let index = 0; index < text.length; index += 1) {
    const character = text[index];
    if (character === '"') {
      if (quoted && text[index + 1] === '"') {
        campo += '"';
        index += 1;
      } else {
        quoted = !quoted;
      }
    } else if (character === "," && !quoted) {
      row.push(campo);
      campo = "";
    } else if (character === "\n" && !quoted) {
      row.push(campo.replace(/\r$/, ""));
      if (row.some((cell) => cell.length > 0)) rows.push(row);
      row = [];
      campo = "";
    } else {
      campo += character;
    }
  }

  if (campo.length > 0 || row.length > 0) {
    row.push(campo.replace(/\r$/, ""));
    if (row.some((cell) => cell.length > 0)) rows.push(row);
  }

  return rows;
}

function parseLevel(value: string): CultivoLevel {
  if (value === "bajo" || value === "medio" || value === "alto") return value;
  throw new Error(`Calificación de cultivo desconocida: ${value}`);
}

function parseBoolean(value: string): boolean {
  if (value === "true" || value === "si") return true;
  if (value === "false" || value === "no") return false;
  throw new Error(`Valor booleano no válido en el catálogo de cultivos: ${value}`);
}

function loadCultivoOptions(csv: string): CultivoOption[] {
  const [header, ...rows] = parseCsv(csv);
  if (!header || rows.length === 0) throw new Error("El catálogo de cultivos está vacío.");
  const columns = new Map(header.map((name, index) => [name, index]));

  function value(row: string[], column: string): string {
    const index = columns.get(column);
    if (index === undefined || row[index] === undefined) {
      throw new Error(`Falta la columna ${column} en el catálogo de cultivos.`);
    }
    return row[index];
  }

  return rows.map((row) => {
    const cultivoId = value(row, "id_cultivo");
    if (!IDS_CULTIVOS.includes(cultivoId as (typeof IDS_CULTIVOS)[number])) {
      throw new Error(`ID de cultivo no admitido en el catálogo: ${cultivoId}`);
    }

    const aguaMin = Number(value(row, "agua_mm_temporada_min"));
    const aguaMax = Number(value(row, "agua_mm_temporada_max"));
    if (!Number.isFinite(aguaMin) || !Number.isFinite(aguaMax)) {
      throw new Error(`Rango de uso de agua no válido para el cultivo: ${cultivoId}`);
    }

    return {
      id_cultivo: cultivoId as CultivoOption["id_cultivo"],
      family: value(row, "family"),
      drought_tolerance: parseLevel(value(row, "drought_tolerance")),
      agua_mm_temporada_min: aguaMin,
      agua_mm_temporada_max: aguaMax,
      fixes_nitrogen: parseBoolean(value(row, "fixes_nitrogen")),
      erosion_protection: parseLevel(value(row, "erosion_protection")),
      is_cover_cultivo: parseBoolean(value(row, "is_cover_cultivo")),
      planting_window_tx: value(row, "planting_window_tx"),
      verificado: parseBoolean(value(row, "verificado")),
    };
  });
}

export async function GET() {
  const candidatoPaths = [
    path.join(process.cwd(), "src", "datos", "crops.csv"),
    path.join(process.cwd(), "..", "datos", "crops.csv"),
    path.join(process.cwd(), "datos", "crops.csv"),
  ];

  let csv: string | null = null;
  for (const candidato of candidatoPaths) {
    try {
      csv = await readFile(/*turbopackIgnore: true*/ candidato, "utf8");
      break;
    } catch {
      // probar la siguiente ruta candidata
    }
  }

  if (csv) {
    try {
      return NextResponse.json(loadCultivoOptions(csv), {
        headers: { "Cache-Control": "no-store" },
      });
    } catch (parseError) {
      console.error("Error al analizar el CSV de cultivos:", parseError);
    }
  }

  return NextResponse.json(
    { error: "No se pudo cargar el catálogo de cultivos. Comprueba que cultivos.csv esté disponible." },
    { status: 500 },
  );
}
