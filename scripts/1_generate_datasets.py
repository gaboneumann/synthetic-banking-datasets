"""
1_generate_datasets.py
Responsabilidad ÚNICA: Generar cartola_personal.xlsx y libro_banco.xlsx
con datos sintéticos bancarios chilenos y errores intencionales.

Uso: python scripts/1_generate_datasets.py
"""
import sys
from pathlib import Path

# Permitir imports desde raíz del proyecto
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import (
    Font, PatternFill, Alignment, Border, Side, numbers
)
from openpyxl.utils import get_column_letter

from scripts.config import (
    N_TRANSACCIONES, SALDO_INICIAL,
    ARCHIVO_CARTOLA, ARCHIVO_LIBRO,
)
from utils.generators import (
    generar_transacciones_base,
    construir_cartola,
    construir_libro,
    aplicar_errores_cartola,
    aplicar_errores_libro,
)

# ─── Estilos ──────────────────────────────────────────────────────────────────
COLOR_HEADER_CARTOLA = "1F4E79"   # azul oscuro
COLOR_HEADER_LIBRO   = "1A5632"   # verde oscuro
COLOR_FILA_PAR       = "EBF3FB"
COLOR_FILA_PAR_LIBRO = "E9F5EE"
COLOR_BLANCO         = "FFFFFF"

FUENTE_BASE  = "Arial"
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
        ("Generado por",      "Script Sintético Bancario Chile"),
        ("Fecha generación",  pd.Timestamp.now().strftime("%Y-%m-%d %H:%M")),
        ("Nº transacciones",  n_transacciones),
        ("Período",           "2024-01-01 al 2024-12-31"),
        ("Moneda",            "CLP (Peso Chileno)"),
        ("Uso",               "Dataset sintético con errores intencionales para pruebas"),
        ("Errores aplicados", "Básicos | Intermedios | Completos"),
    ]

    for i, (k, v) in enumerate(info, start=2):
        ws.cell(row=i, column=2, value=k).font = Font(name=FUENTE_BASE, bold=True, size=10)
        ws.cell(row=i, column=3, value=v).font = Font(name=FUENTE_BASE, size=10)

    ws.column_dimensions["B"].width = 22
    ws.column_dimensions["C"].width = 45

# ─── Escritura de Cartola ─────────────────────────────────────────────────────

def escribir_cartola(df: pd.DataFrame, ruta: Path):
    wb = Workbook()
    ws = wb.active
    ws.title = "Cartola Personal"
    ws.sheet_view.showGridLines = False
    ws.row_dimensions[1].height = 28

    # Cabecera
    for col_idx, col_name in enumerate(df.columns, start=1):
        ws.cell(row=1, column=col_idx, value=col_name)
    _estilo_header(ws, 1, COLOR_HEADER_CARTOLA)

    # Datos
    for row_idx, row in enumerate(df.itertuples(index=False), start=2):
        for col_idx, value in enumerate(row, start=1):
            cell = ws.cell(row=row_idx, column=col_idx)
            if value != value:  # NaN check
                cell.value = None
            elif value == "":
                cell.value = None
            else:
                cell.value = value

    _estilo_datos(ws, len(df), len(df.columns), COLOR_FILA_PAR)

    # Formato moneda para Cargo, Abono y Saldo (columnas 3, 4, 5)
    for col in [3, 4, 5]:
        _formato_moneda(ws, col, len(df))

    # Anchos
    _ancho_columnas(ws, {
        "A": 14, "B": 42, "C": 16, "D": 16,
        "E": 18, "F": 16, "G": 14, "H": 22,
    })

    # Freeze encabezado
    ws.freeze_panes = "A2"

    _agregar_hoja_metadata(wb, "Cartola Personal", len(df))

    # Hoja de errores aplicados
    ws_err = wb.create_sheet("Errores Aplicados")
    ws_err.sheet_view.showGridLines = False
    errores = [
        ("Nivel",       "Tipo de Error",                          "Alcance"),
        ("Básico",      "Desfase de fechas ±1-3 días",            "~30% filas"),
        ("Básico",      "Referencias incompletas/truncadas",      "~10% filas"),
        ("Básico",      "Descripciones truncadas",                "~5% filas"),
        ("Intermedio",  "Registros duplicados",                   "~2.5% filas"),
        ("Intermedio",  "Campos vacíos",                          "~5% por columna"),
        ("Intermedio",  "Variación de formato (mayús/espacios)",  "~20% filas"),
        ("Completo",    "Valores NULL en montos",                 "~3% por columna"),
        ("Completo",    "Reordenamiento aleatorio",               "100% del dataset"),
    ]
    for r, row in enumerate(errores, start=1):
        for c, val in enumerate(row, start=1):
            cell = ws_err.cell(row=r, column=c, value=val)
            if r == 1:
                cell.font = Font(name=FUENTE_BASE, bold=True, size=10, color="FFFFFF")
                cell.fill = PatternFill("solid", start_color=COLOR_HEADER_CARTOLA)
            else:
                cell.font = Font(name=FUENTE_BASE, size=10)
    ws_err.column_dimensions["A"].width = 14
    ws_err.column_dimensions["B"].width = 42
    ws_err.column_dimensions["C"].width = 20

    wb.save(ruta)
    print(f"  ✓ Cartola guardada → {ruta}")

# ─── Escritura de Libro del Banco ─────────────────────────────────────────────

def escribir_libro(df: pd.DataFrame, ruta: Path):
    wb = Workbook()
    ws = wb.active
    ws.title = "Libro del Banco"
    ws.sheet_view.showGridLines = False
    ws.row_dimensions[1].height = 28

    for col_idx, col_name in enumerate(df.columns, start=1):
        ws.cell(row=1, column=col_idx, value=col_name)
    _estilo_header(ws, 1, COLOR_HEADER_LIBRO)

    for row_idx, row in enumerate(df.itertuples(index=False), start=2):
        for col_idx, value in enumerate(row, start=1):
            cell = ws.cell(row=row_idx, column=col_idx)
            if value != value:
                cell.value = None
            elif value == "":
                cell.value = None
            else:
                cell.value = value

    _estilo_datos(ws, len(df), len(df.columns), COLOR_FILA_PAR_LIBRO)

    # Moneda: Débito(4), Crédito(5), Balance(6)
    for col in [4, 5, 6]:
        _formato_moneda(ws, col, len(df))

    _ancho_columnas(ws, {
        "A": 14, "B": 14, "C": 42, "D": 16,
        "E": 16, "F": 18, "G": 18, "H": 16,
    })

    ws.freeze_panes = "A2"

    _agregar_hoja_metadata(wb, "Libro del Banco", len(df))

    ws_err = wb.create_sheet("Errores Aplicados")
    ws_err.sheet_view.showGridLines = False
    errores = [
        ("Nivel",       "Tipo de Error",                          "Alcance"),
        ("Básico",      "Variación de montos ±2%",                "~15% filas"),
        ("Básico",      "Referencias incompletas/truncadas",      "~8% filas"),
        ("Básico",      "Descripciones truncadas",                "~4% filas"),
        ("Intermedio",  "Registros duplicados",                   "~2.5% filas"),
        ("Intermedio",  "Campos vacíos",                          "~5% por columna"),
        ("Intermedio",  "Variación de formato (mayús/espacios)",  "~20% filas"),
        ("Completo",    "Valores NULL en montos",                 "~3% por columna"),
        ("Completo",    "Registros faltantes eliminados",         "1-2 filas"),
        ("Completo",    "Reordenamiento aleatorio",               "100% del dataset"),
    ]
    for r, row in enumerate(errores, start=1):
        for c, val in enumerate(row, start=1):
            cell = ws_err.cell(row=r, column=c, value=val)
            if r == 1:
                cell.font = Font(name=FUENTE_BASE, bold=True, size=10, color="FFFFFF")
                cell.fill = PatternFill("solid", start_color=COLOR_HEADER_LIBRO)
            else:
                cell.font = Font(name=FUENTE_BASE, size=10)
    ws_err.column_dimensions["A"].width = 14
    ws_err.column_dimensions["B"].width = 42
    ws_err.column_dimensions["C"].width = 20

    wb.save(ruta)
    print(f"  ✓ Libro del banco guardado → {ruta}")

# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    print("=" * 60)
    print("  Generador de Datasets Sintéticos Bancarios Chilenos")
    print("=" * 60)

    print(f"\n[1/4] Generando {N_TRANSACCIONES} transacciones base...")
    df_base = generar_transacciones_base(N_TRANSACCIONES)
    print(f"      {len(df_base)} transacciones generadas ✓")

    print("\n[2/4] Construyendo estructuras limpias...")
    cartola_limpia = construir_cartola(df_base, SALDO_INICIAL)
    libro_limpio   = construir_libro(df_base, SALDO_INICIAL)
    print("      Cartola y Libro construidos ✓")

    print("\n[3/4] Aplicando errores intencionales...")
    cartola_con_errores = aplicar_errores_cartola(cartola_limpia)
    libro_con_errores   = aplicar_errores_libro(libro_limpio)
    print(f"      Cartola final: {len(cartola_con_errores)} filas")
    print(f"      Libro final:   {len(libro_con_errores)} filas")

    print("\n[4/4] Exportando archivos Excel...")
    escribir_cartola(cartola_con_errores, ARCHIVO_CARTOLA)
    escribir_libro(libro_con_errores,     ARCHIVO_LIBRO)

    print("\n" + "=" * 60)
    print("  ¡Listo! Archivos generados en data/output/")
    print(f"  • cartola_personal.xlsx  ({len(cartola_con_errores)} filas)")
    print(f"  • libro_banco.xlsx       ({len(libro_con_errores)} filas)")
    print("=" * 60)

if __name__ == "__main__":
    main()