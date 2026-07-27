"""
2_generate_oracle.py
Responsabilidad ÚNICA: generar el dataset curado ("oracle") para validar
el Escenario 1 de conciliador_bancario — cartola_bancaria.xlsx +
libro_auxiliar.xlsx con los 6 casos obligatorios garantizados por
construcción, más clasificacion_esperada.xlsx para comparar contra el
resultado real del conciliador.

No usa el generador probabilístico (utils/generators.py::generar_transacciones_base
y los aplicadores de errores) — cada fila se construye explícitamente en
utils/oracle.py para poder garantizar casos puntuales por fila, algo que
el pipeline escala-invariante existente no puede prometer determinísticamente.

Uso: python scripts/2_generate_oracle.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

from scripts.config import SALDO_INICIAL
from utils.oracle import (
    construir_y_verificar,
    HOY,
    TOLERANCIA_MONTO_PCT, TOLERANCIA_MONTO_ABS_MAX, TOLERANCIA_DIAS,
    TOLERANCIA_REFERENCIA, FACTOR_IVA, TOLERANCIA_IVA,
    ANTIGUEDAD_VIGENTE, ANTIGUEDAD_OBSERVACION,
)

BASE_DIR      = Path(__file__).resolve().parent.parent
OUTPUT_DIR    = BASE_DIR / "data" / "output" / "oracle"
ARCHIVO_CARTOLA = OUTPUT_DIR / "cartola_bancaria.xlsx"
ARCHIVO_LIBRO   = OUTPUT_DIR / "libro_auxiliar.xlsx"
ARCHIVO_CLASIFICACION = OUTPUT_DIR / "clasificacion_esperada.xlsx"

# ─── Estilos (mismo esquema visual que 1_generate_datasets.py) ────────────────
COLOR_HEADER_CARTOLA = "1F4E79"
COLOR_HEADER_LIBRO   = "1A5632"
COLOR_HEADER_CLASIF  = "7A1F3D"
COLOR_FILA_PAR       = "EBF3FB"
COLOR_FILA_PAR_LIBRO = "E9F5EE"
COLOR_FILA_PAR_CLASIF = "F5E9EE"
COLOR_BLANCO         = "FFFFFF"
FUENTE_BASE   = "Arial"
FUENTE_TAMANO = 10

borde_fino = Border(
    left=Side(style="thin", color="BFBFBF"), right=Side(style="thin", color="BFBFBF"),
    top=Side(style="thin", color="BFBFBF"), bottom=Side(style="thin", color="BFBFBF"),
)
borde_header = Border(bottom=Side(style="medium", color="FFFFFF"))


def _estilo_header(ws, fila: int, color_hex: str):
    for cell in ws[fila]:
        cell.font = Font(name=FUENTE_BASE, bold=True, color="FFFFFF", size=FUENTE_TAMANO)
        cell.fill = PatternFill("solid", start_color=color_hex)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = borde_header


def _estilo_datos(ws, n_filas: int, n_cols: int, color_par: str):
    for fila in range(2, n_filas + 2):
        color = color_par if fila % 2 == 0 else COLOR_BLANCO
        for col in range(1, n_cols + 1):
            cell = ws.cell(row=fila, column=col)
            cell.font = Font(name=FUENTE_BASE, size=FUENTE_TAMANO)
            cell.fill = PatternFill("solid", start_color=color)
            cell.alignment = Alignment(vertical="center")
            cell.border = borde_fino


def _formato_moneda(ws, col_idx: int, n_filas: int):
    fmt = '#,##0_-;[Red](#,##0)'
    for fila in range(2, n_filas + 2):
        cell = ws.cell(row=fila, column=col_idx)
        if cell.value is not None and not isinstance(cell.value, str):
            cell.number_format = fmt


def _ancho_columnas(ws, anchos: dict):
    for col_letra, ancho in anchos.items():
        ws.column_dimensions[col_letra].width = ancho


def _agregar_hoja_metadata(wb: Workbook, tipo: str, n_filas: int, casos_cubiertos: list[str]):
    ws = wb.create_sheet("Metadatos")
    ws.sheet_view.showGridLines = False
    info = [
        ("Documento",           tipo),
        ("Generado por",        "2_generate_oracle.py — dataset curado (no probabilístico)"),
        ("Fecha generación",    pd.Timestamp.now().strftime("%Y-%m-%d %H:%M")),
        ("'Hoy' usado (HOY)",   HOY.strftime("%Y-%m-%d")),
        ("Nº filas",            n_filas),
        ("Propósito",           "Validar Escenario 1 (oracle) de conciliador_bancario"),
        ("Fechas",              "Relativas a la fecha de generación — NO reproducible entre días"),
        ("Datos reales",        "NO — 100% sintético, construido fila por fila"),
    ]
    for i, (k, v) in enumerate(info, start=2):
        ws.cell(row=i, column=2, value=k).font = Font(name=FUENTE_BASE, bold=True, size=10)
        ws.cell(row=i, column=3, value=str(v)).font = Font(name=FUENTE_BASE, size=10)
    fila_casos = len(info) + 3
    ws.cell(row=fila_casos, column=2, value="Casos obligatorios cubiertos").font = Font(name=FUENTE_BASE, bold=True, size=10)
    for i, caso in enumerate(casos_cubiertos, start=fila_casos + 1):
        ws.cell(row=i, column=2, value=f"• {caso}").font = Font(name=FUENTE_BASE, size=10)
    ws.column_dimensions["B"].width = 30
    ws.column_dimensions["C"].width = 55


def _escribir_hoja(wb, titulo, df, color_header, color_par, anchos, formato_moneda_cols=()):
    ws = wb.active
    ws.title = titulo
    ws.sheet_view.showGridLines = False
    ws.row_dimensions[1].height = 28

    for col_idx, col_name in enumerate(df.columns, start=1):
        ws.cell(row=1, column=col_idx, value=col_name)
    _estilo_header(ws, 1, color_header)

    for row_idx, row in enumerate(df.itertuples(index=False), start=2):
        for col_idx, value in enumerate(row, start=1):
            cell = ws.cell(row=row_idx, column=col_idx)
            if value is None or value != value or value == "":
                cell.value = None
            else:
                cell.value = value

    _estilo_datos(ws, len(df), len(df.columns), color_par)
    for col in formato_moneda_cols:
        _formato_moneda(ws, col, len(df))
    _ancho_columnas(ws, anchos)
    ws.freeze_panes = "A2"
    return ws


# ─── Construcción de las 2 hojas de entrada (cartola / libro) ─────────────────

def _construir_excel_cartola(cartola) -> pd.DataFrame:
    cargos, abonos, saldos = [], [], []
    saldo = SALDO_INICIAL
    for c in cartola:
        if c.egreso:
            cargos.append(c.monto_abs); abonos.append(None); saldo -= c.monto_abs
        else:
            cargos.append(None); abonos.append(c.monto_abs); saldo += c.monto_abs
        saldos.append(int(saldo))
    return pd.DataFrame({
        "Fecha Operación":    [c.fecha_operacion.strftime("%Y-%m-%d") for c in cartola],
        "Fecha Valor":        [c.fecha_valor.strftime("%Y-%m-%d") for c in cartola],
        "Glosa":              [c.glosa for c in cartola],
        "RUT Origen/Destino": [c.rut for c in cartola],
        "Cargos (CLP)":       cargos,
        "Abonos (CLP)":       abonos,
        "Saldo Disponible":   saldos,
        "Nº Documento":       [c.nro_documento for c in cartola],
        "Banco/Institución":  [c.banco for c in cartola],
    })


def _construir_excel_libro(libro) -> pd.DataFrame:
    debe, haber, saldos = [], [], []
    saldo = SALDO_INICIAL
    for l in libro:
        if l.egreso:
            debe.append(l.monto_abs); haber.append(None); saldo -= l.monto_abs
        else:
            debe.append(None); haber.append(l.monto_abs); saldo += l.monto_abs
        saldos.append(int(saldo))
    return pd.DataFrame({
        "Fecha Contable":     [l.fecha_contable.strftime("%Y-%m-%d") for l in libro],
        "Nº Comprobante":     [l.nro_comprobante for l in libro],
        "RUT Auxiliar":       [l.rut for l in libro],
        "Glosa Contable":     [l.glosa for l in libro],
        "Debe (CLP)":         debe,
        "Haber (CLP)":        haber,
        "Saldo":              saldos,
        "Código Transacción": [l.codigo_tx for l in libro],
        "Nº Referencia":      [l.nro_referencia for l in libro],
    })


def escribir_cartola(df: pd.DataFrame, ruta: Path, casos: list[str]):
    wb = Workbook()
    _escribir_hoja(wb, "Cartola Bancaria", df, COLOR_HEADER_CARTOLA, COLOR_FILA_PAR,
                   {"A": 14, "B": 14, "C": 42, "D": 18, "E": 16, "F": 16, "G": 18, "H": 16, "I": 22},
                   formato_moneda_cols=[5, 6, 7])
    _agregar_hoja_metadata(wb, "Cartola Bancaria — Oracle Escenario 1", len(df), casos)
    wb.save(ruta)
    print(f"  ✓ Cartola oracle guardada → {ruta}")


def escribir_libro(df: pd.DataFrame, ruta: Path, casos: list[str]):
    wb = Workbook()
    _escribir_hoja(wb, "Libro Auxiliar", df, COLOR_HEADER_LIBRO, COLOR_FILA_PAR_LIBRO,
                   {"A": 14, "B": 14, "C": 18, "D": 44, "E": 16, "F": 16, "G": 18, "H": 18, "I": 16},
                   formato_moneda_cols=[5, 6, 7])
    _agregar_hoja_metadata(wb, "Libro Auxiliar — Oracle Escenario 1", len(df), casos)
    wb.save(ruta)
    print(f"  ✓ Libro oracle guardado → {ruta}")


def escribir_clasificacion_esperada(expected_df: pd.DataFrame, ruta: Path):
    df = expected_df.copy()
    for col in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[col]):
            df[col] = df[col].dt.strftime("%Y-%m-%d")

    wb = Workbook()
    _escribir_hoja(
        wb, "Clasificación Esperada", df, COLOR_HEADER_CLASIF, COLOR_FILA_PAR_CLASIF,
        anchos={
            "A": 12, "B": 26, "C": 16, "D": 16, "E": 16, "F": 14, "G": 18,
            "H": 16, "I": 14, "J": 16, "K": 18, "L": 26, "M": 24, "N": 24,
            "O": 34, "P": 14, "Q": 12, "R": 16, "S": 16, "T": 14, "U": 18,
            "V": 32, "W": 48,
        },
        formato_moneda_cols=[6, 9, 15, 16],
    )

    # ── Hoja resumen ──
    ws = wb.create_sheet("Resumen")
    ws.sheet_view.showGridLines = False
    conteo = expected_df["caso_obligatorio"].value_counts()
    filas = [("Caso obligatorio", "Nº filas")] + [(k, int(v)) for k, v in conteo.items()]
    for r, (a, b) in enumerate(filas, start=1):
        ws.cell(row=r, column=2, value=a)
        ws.cell(row=r, column=3, value=b)
        if r == 1:
            for c in (2, 3):
                ws.cell(row=r, column=c).font = Font(name=FUENTE_BASE, bold=True, size=10, color="FFFFFF")
                ws.cell(row=r, column=c).fill = PatternFill("solid", start_color=COLOR_HEADER_CLASIF)
        else:
            ws.cell(row=r, column=2).font = Font(name=FUENTE_BASE, size=10)
            ws.cell(row=r, column=3).font = Font(name=FUENTE_BASE, size=10)

    notas_inicio = len(filas) + 3
    notas = [
        "Metodología",
        f"- 'Hoy' usado para calcular antigüedad/tramos: {HOY.strftime('%Y-%m-%d')} (fecha de generación).",
        "  Si el conciliador se corre otro día, dias_antiguedad puede diferir en esa cantidad de días;",
        "  los tramos usan márgenes de seguridad (~10-15d / ~50-60d / ~150+d) para no cruzar el corte.",
        f"- Umbrales (conciliador_bancario/config/config.py L59-64, 82-84): monto ≤ min({TOLERANCIA_MONTO_PCT:.0%}, ${TOLERANCIA_MONTO_ABS_MAX:,}) | "
        f"fecha ±{TOLERANCIA_DIAS}d | referencia primeros {TOLERANCIA_REFERENCIA} chars (desempate) | "
        f"IVA ×{FACTOR_IVA} ±{TOLERANCIA_IVA:.0%} | Vigente <{ANTIGUEDAD_VIGENTE}d | Observación ≤{ANTIGUEDAD_OBSERVACION}d | Crítico >{ANTIGUEDAD_OBSERVACION}d.",
        "- Hallazgo de diseño (casos 3a y 3c): en el matcher real, la fecha NUNCA descarta un candidato,",
        "  solo degrada la certeza. 'Fecha fuera de rango' y 'Posible IVA sin match real' solo ocurren",
        "  cuando el candidato del libro ya fue consumido por otra fila de cartola con el mismo RUT",
        "  (colisión many-to-one) — no por una fecha lejana en aislamiento. Ver columna 'notas' por fila.",
        "- La verdad esperada fue derivada de forma independiente (lectura de conciliation/rules.py,",
        "  matcher.py, matcher_diagnostics.py y classifier.py), reimplementada en utils/oracle.py —",
        "  NO ejecutando el código de conciliador_bancario, para preservar el valor de un test oracle.",
    ]
    for i, linea in enumerate(notas):
        cell = ws.cell(row=notas_inicio + i, column=2, value=linea)
        cell.font = Font(name=FUENTE_BASE, bold=(i == 0), size=10)
    ws.column_dimensions["B"].width = 100

    wb.save(ruta)
    print(f"  ✓ Clasificación esperada guardada → {ruta}")


def main():
    print("=" * 65)
    print("  Generador de Dataset Oracle — Escenario 1 conciliador_bancario")
    print("=" * 65)

    print("\n[1/3] Construyendo filas curadas y verificando casos obligatorios...")
    cartola, libro, expected_df = construir_y_verificar()
    print(f"      Cartola: {len(cartola)} filas | Libro: {len(libro)} filas")
    print("      Auto-verificación: TODOS los casos obligatorios producen el resultado esperado ✓")

    casos = sorted(expected_df["caso_obligatorio"].unique().tolist())
    print(f"      Casos cubiertos: {', '.join(casos)}")

    print("\n[2/3] Formateando estructuras de salida (esquema COLUMNAS_CARTOLA/LIBRO)...")
    df_cartola_excel = _construir_excel_cartola(cartola)
    df_libro_excel   = _construir_excel_libro(libro)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print("\n[3/3] Exportando archivos Excel a data/output/oracle/...")
    escribir_cartola(df_cartola_excel, ARCHIVO_CARTOLA, casos)
    escribir_libro(df_libro_excel, ARCHIVO_LIBRO, casos)
    escribir_clasificacion_esperada(expected_df, ARCHIVO_CLASIFICACION)

    print("\n" + "=" * 65)
    print("  ¡Listo! Archivos generados en data/output/oracle/")
    print(f"  • cartola_bancaria.xlsx        ({len(df_cartola_excel)} filas)")
    print(f"  • libro_auxiliar.xlsx          ({len(df_libro_excel)} filas)")
    print(f"  • clasificacion_esperada.xlsx  ({len(expected_df)} filas)")
    print("=" * 65)


if __name__ == "__main__":
    main()
