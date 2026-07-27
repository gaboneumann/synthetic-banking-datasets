"""
1_generate_datasets.py
Responsabilidad ÚNICA: Generar cartola_bancaria.xlsx y libro_auxiliar.xlsx
con datos sintéticos bancarios chilenos y errores intencionales.
Versión 2.0 — Nomenclatura profesional, RUT, errores Nivel 2 y 3.

Uso: python scripts/1_generate_datasets.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from scripts.config import (
    N_TRANSACCIONES, SALDO_INICIAL,
    ARCHIVO_CARTOLA, ARCHIVO_LIBRO,
    DISTRIBUCION_CATEGORIAS,
)
from utils.generators import (
    generar_transacciones_base,
    construir_cartola,
    construir_libro,
    construir_mapa_envejecimiento,
    aplicar_errores_cartola,
    aplicar_errores_libro,
)

# ─── Estilos ──────────────────────────────────────────────────────────────────
COLOR_HEADER_CARTOLA = "1F4E79"
COLOR_HEADER_LIBRO   = "1A5632"
COLOR_FILA_PAR       = "EBF3FB"
COLOR_FILA_PAR_LIBRO = "E9F5EE"
COLOR_BLANCO         = "FFFFFF"

FUENTE_BASE   = "Arial"
FUENTE_TAMANO = 10

borde_fino = Border(
    left=Side(style="thin",   color="BFBFBF"),
    right=Side(style="thin",  color="BFBFBF"),
    top=Side(style="thin",    color="BFBFBF"),
    bottom=Side(style="thin", color="BFBFBF"),
)
borde_header = Border(
    bottom=Side(style="medium", color="FFFFFF"),
)

def _estilo_header(ws, fila: int, color_hex: str):
    for cell in ws[fila]:
        cell.font      = Font(name=FUENTE_BASE, bold=True, color="FFFFFF", size=FUENTE_TAMANO)
        cell.fill      = PatternFill("solid", start_color=color_hex)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border    = borde_header

def _estilo_datos(ws, n_filas: int, n_cols: int, color_par: str):
    for fila in range(2, n_filas + 2):
        color = color_par if fila % 2 == 0 else COLOR_BLANCO
        for col in range(1, n_cols + 1):
            cell = ws.cell(row=fila, column=col)
            cell.font      = Font(name=FUENTE_BASE, size=FUENTE_TAMANO)
            cell.fill      = PatternFill("solid", start_color=color)
            cell.alignment = Alignment(vertical="center")
            cell.border    = borde_fino

def _formato_moneda(ws, col_idx: int, n_filas: int):
    fmt = '#,##0_-;[Red](#,##0)'
    for fila in range(2, n_filas + 2):
        cell = ws.cell(row=fila, column=col_idx)
        if cell.value is not None and not isinstance(cell.value, str):
            cell.number_format = fmt

def _ancho_columnas(ws, anchos: dict):
    for col_letra, ancho in anchos.items():
        ws.column_dimensions[col_letra].width = ancho

def _agregar_hoja_metadata(wb: Workbook, tipo: str, n_transacciones: int):
    ws = wb.create_sheet("Metadatos")
    ws.sheet_view.showGridLines = False
    info = [
        ("Documento",         tipo),
        ("Generado por",      "Script Sintético Bancario Chile v2.0"),
        ("Fecha generación",  pd.Timestamp.now().strftime("%Y-%m-%d %H:%M")),
        ("Nº transacciones",  n_transacciones),
        ("Período",           "2024-01-01 al 2024-12-31"),
        ("Moneda",            "CLP (Peso Chileno)"),
        ("Uso",               "Dataset sintético con errores intencionales para auditoría"),
        ("Errores aplicados", "Nivel 1 | Nivel 2 | Nivel 3"),
        ("Datos reales",      "NO — 100% sintético"),
    ]
    for i, (k, v) in enumerate(info, start=2):
        ws.cell(row=i, column=2, value=k).font = Font(name=FUENTE_BASE, bold=True, size=10)
        ws.cell(row=i, column=3, value=v).font = Font(name=FUENTE_BASE, size=10)
    ws.column_dimensions["B"].width = 24
    ws.column_dimensions["C"].width = 48

# ─── Escritura de Cartola Bancaria ────────────────────────────────────────────

def escribir_cartola(df: pd.DataFrame, ruta: Path):
    wb = Workbook()
    ws = wb.active
    ws.title = "Cartola Bancaria"
    ws.sheet_view.showGridLines = False
    ws.row_dimensions[1].height = 28

    for col_idx, col_name in enumerate(df.columns, start=1):
        ws.cell(row=1, column=col_idx, value=col_name)
    _estilo_header(ws, 1, COLOR_HEADER_CARTOLA)

    for row_idx, row in enumerate(df.itertuples(index=False), start=2):
        for col_idx, value in enumerate(row, start=1):
            cell = ws.cell(row=row_idx, column=col_idx)
            if value != value or value == "":   # NaN o vacío
                cell.value = None
            else:
                cell.value = value

    _estilo_datos(ws, len(df), len(df.columns), COLOR_FILA_PAR)

    # Cargos(5), Abonos(6), Saldo(7)
    for col in [5, 6, 7]:
        _formato_moneda(ws, col, len(df))

    _ancho_columnas(ws, {
        "A": 14, "B": 14, "C": 42, "D": 18,
        "E": 16, "F": 16, "G": 18, "H": 16, "I": 22,
    })

    ws.freeze_panes = "A2"
    _agregar_hoja_metadata(wb, "Cartola Bancaria", len(df))

    # Hoja errores
    ws_err = wb.create_sheet("Errores Aplicados")
    ws_err.sheet_view.showGridLines = False
    errores = [
        ("Nivel",  "Tipo de Error",                              "Alcance"),
        ("MANUAL", "Desfase de fechas cartola vs libro (0-30, 31-60, 61-90, 90+ días)","50% filas"),
        ("N1",     "Desfase de fechas ±1-3 días",               "~30% filas"),
        ("N1",     "Cut-off de mes (30/31 → 01/02 siguiente)",   "Últimos 2 días de cada mes"),
        ("N1",     "RUT con formato variable",                   "~40% filas"),
        ("N1",     "Referencias incompletas/truncadas",          "~10% filas"),
        ("N1",     "Glosas truncadas",                           "~5% filas"),
        ("N2",     "Registros duplicados",                       "~2.5% filas"),
        ("N2",     "Campos vacíos",                              "~5% por columna"),
        ("N2",     "Variación de formato (mayús/espacios/tilde)","~20% filas"),
        ("N3",     "Valores NULL en montos",                     "~3% por columna"),
        ("N3",     "NULL en Nº Documento (fuerza match por monto+fecha)", "~3% filas"),
        ("N3",     "Reordenamiento aleatorio",                   "100% del dataset"),
    ]
    for r, row in enumerate(errores, start=1):
        for c, val in enumerate(row, start=1):
            cell = ws_err.cell(row=r, column=c, value=val)
            if r == 1:
                cell.font = Font(name=FUENTE_BASE, bold=True, size=10, color="FFFFFF")
                cell.fill = PatternFill("solid", start_color=COLOR_HEADER_CARTOLA)
            else:
                cell.font = Font(name=FUENTE_BASE, size=10)
    ws_err.column_dimensions["A"].width = 6
    ws_err.column_dimensions["B"].width = 50
    ws_err.column_dimensions["C"].width = 30

    wb.save(ruta)
    print(f"  ✓ Cartola bancaria guardada → {ruta}")

# ─── Escritura de Libro Auxiliar ─────────────────────────────────────────────

def escribir_libro(df: pd.DataFrame, ruta: Path):
    wb = Workbook()
    ws = wb.active
    ws.title = "Libro Auxiliar"
    ws.sheet_view.showGridLines = False
    ws.row_dimensions[1].height = 28

    for col_idx, col_name in enumerate(df.columns, start=1):
        ws.cell(row=1, column=col_idx, value=col_name)
    _estilo_header(ws, 1, COLOR_HEADER_LIBRO)

    for row_idx, row in enumerate(df.itertuples(index=False), start=2):
        for col_idx, value in enumerate(row, start=1):
            cell = ws.cell(row=row_idx, column=col_idx)
            if value != value or value == "":
                cell.value = None
            else:
                cell.value = value

    _estilo_datos(ws, len(df), len(df.columns), COLOR_FILA_PAR_LIBRO)

    # Debe(5), Haber(6), Saldo(7)
    for col in [5, 6, 7]:
        _formato_moneda(ws, col, len(df))

    _ancho_columnas(ws, {
        "A": 14, "B": 14, "C": 18, "D": 44,
        "E": 16, "F": 16, "G": 18, "H": 18, "I": 16,
    })

    ws.freeze_panes = "A2"
    _agregar_hoja_metadata(wb, "Libro Auxiliar de Banco", len(df))

    ws_err = wb.create_sheet("Errores Aplicados")
    ws_err.sheet_view.showGridLines = False
    errores = [
        ("Nivel",  "Tipo de Error",                                      "Alcance"),
        ("MANUAL", "Desfase de fechas cartola vs libro (0-30, 31-60, 61-90, 90+ días)","50% filas"),
        ("N1",     "RUT con formato variable (vs cartola)",              "~50% filas"),
        ("N1",     "Glosas genéricas vs. específicas en cartola",        "Diseño estructural"),
        ("N1",     "Variación mayúsculas y acentos en glosas",           "~20% filas"),
        ("N2",     "Variación montos ±1.5% con cap $5.000",             "~15% filas"),
        ("N2",     "Error de transposición si supera cap",              "Incluido en variación"),
        ("N2",     "Honorarios: neto vs bruto (retención 13.75%)",      "Todas las filas HON"),
        ("N2",     "Cut-off de mes en Fecha Contable",                  "Últimos 2 días de cada mes"),
        ("N2",     "Referencias incompletas",                            "~8% filas"),
        ("N2",     "NULL en Nº Referencia (fuerza match por monto+fecha)","~3% filas"),
        ("N3",     "Many-to-One: 1 depósito = 3-4 facturas individuales","3 grupos"),
        ("N3",     "Duplicado de comisiones bancarias",                  "~30% de filas COM"),
        ("N3",     "Cheques girados no cobrados (registros eliminados)", "1-2 filas"),
        ("N3",     "NULL en montos",                                     "~3% por columna"),
        ("N3",     "Reordenamiento aleatorio",                           "100% del dataset"),
    ]
    for r, row in enumerate(errores, start=1):
        for c, val in enumerate(row, start=1):
            cell = ws_err.cell(row=r, column=c, value=val)
            if r == 1:
                cell.font = Font(name=FUENTE_BASE, bold=True, size=10, color="FFFFFF")
                cell.fill = PatternFill("solid", start_color=COLOR_HEADER_LIBRO)
            else:
                cell.font = Font(name=FUENTE_BASE, size=10)
    ws_err.column_dimensions["A"].width = 6
    ws_err.column_dimensions["B"].width = 52
    ws_err.column_dimensions["C"].width = 30

    wb.save(ruta)
    print(f"  ✓ Libro auxiliar guardado → {ruta}")

# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    print("=" * 65)
    print("  Generador de Datasets Sintéticos Bancarios Chilenos v2.0")
    print("=" * 65)

    print(f"\n[1/3] Generando {N_TRANSACCIONES} transacciones base...")
    df_base = generar_transacciones_base(N_TRANSACCIONES)
    print(f"      {len(df_base)} transacciones generadas ✓")

    # Verificación de distribución de categorías
    props  = df_base["categoria"].value_counts(normalize=True).to_dict()
    counts = df_base["categoria"].value_counts().to_dict()
    print("      Distribución categorías (medida):")
    for k in DISTRIBUCION_CATEGORIAS:
        print(f"        {k:22s} {counts.get(k, 0):4d}  ({props.get(k, 0):.3f})")
    assert sum(counts.values()) == len(df_base), "La partición no suma N"

    # Mapa de fechas envejecidas para partidas noise (compartido entre ambas vistas)
    mapa_env = construir_mapa_envejecimiento(df_base)

    print("\n[2/3] Construyendo estructuras y aplicando errores intencionales...")
    cartola_limpia = construir_cartola(df_base, SALDO_INICIAL)
    libro_limpio   = construir_libro(df_base, SALDO_INICIAL)

    cartola_con_errores = aplicar_errores_cartola(cartola_limpia, mapa_env)
    libro_con_errores   = aplicar_errores_libro(libro_limpio, mapa_env)
    print(f"      Cartola final: {len(cartola_con_errores)} filas")
    print(f"      Libro final:   {len(libro_con_errores)} filas")

    # Reordenamiento unificado: ordenar por tx_id para mantener correspondencia posicional.
    # Las filas many-to-one (sufijo -a/-b/-c) quedan adyacentes a su padre.
    cartola_con_errores = cartola_con_errores.sort_values("tx_id").reset_index(drop=True)
    libro_con_errores   = libro_con_errores.sort_values("tx_id").reset_index(drop=True)

    # Eliminar columnas de tracking interno antes de exportar (no forman parte del output).
    cartola_con_errores = cartola_con_errores.drop(columns=["tx_id", "categoria"])
    libro_con_errores   = libro_con_errores.drop(columns=["tx_id", "categoria"])

    print("\n[3/3] Exportando archivos Excel...")
    escribir_cartola(cartola_con_errores, ARCHIVO_CARTOLA)
    escribir_libro(libro_con_errores,     ARCHIVO_LIBRO)

    print("\n" + "=" * 65)
    print("  ¡Listo! Archivos generados en data/output/")
    print(f"  • cartola_bancaria.xlsx  ({len(cartola_con_errores)} filas)")
    print(f"  • libro_auxiliar.xlsx    ({len(libro_con_errores)} filas)")
    print("=" * 65)

if __name__ == "__main__":
    main()