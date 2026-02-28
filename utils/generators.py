"""
generators.py — Funciones de generación de datos sintéticos bancarios chilenos.
"""
import random
import string
import numpy as np
import pandas as pd
from datetime import datetime, timedelta

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from scripts.config import (
    BANCOS, EMPRESAS_LUZ, EMPRESAS_AGUA, EMPRESAS_GAS,
    EMPRESAS_INET, EMPRESAS_CEL, TIENDAS_POS, EMPRESAS_EMPLEADORAS,
    NOMBRES_CHILENOS, TIPOS_OPERACION, MONTO_MIN, MONTO_MAX,
    FECHA_INICIO, FECHA_FIN, ERROR_RATES,
)

rng = np.random.default_rng(42)

# ─── Utilidades básicas ───────────────────────────────────────────────────────

def _fecha_aleatoria() -> datetime:
    inicio = datetime.strptime(FECHA_INICIO, "%Y-%m-%d")
    fin    = datetime.strptime(FECHA_FIN,    "%Y-%m-%d")
    delta  = (fin - inicio).days
    return inicio + timedelta(days=int(rng.integers(0, delta)))

def _monto_aleatorio(tipo: str) -> int:
    """Genera montos realistas según el tipo de operación."""
    if tipo == "sueldo":
        return int(rng.integers(800_000, 3_500_000))
    if tipo in ("pago_luz", "pago_agua", "pago_gas"):
        return int(rng.integers(15_000, 150_000))
    if tipo in ("pago_internet", "pago_celular"):
        return int(rng.integers(10_000, 60_000))
    if tipo == "retiro":
        return int(rng.choice([50_000, 100_000, 200_000, 500_000]))
    if tipo == "deposito":
        return int(rng.integers(100_000, 5_000_000))
    if tipo == "compra_pos":
        return int(rng.integers(2_000, 500_000))
    if tipo == "pago_comercio_elec":
        return int(rng.integers(5_000, 800_000))
    # transferencias
    return int(rng.integers(MONTO_MIN, MONTO_MAX))

def _referencia() -> str:
    """Referencia interna de 10 dígitos."""
    return "".join(random.choices(string.digits, k=10))

def _codigo_transaccion(tipo: str) -> str:
    prefijos = {
        "transferencia_out":  "TRF",
        "transferencia_in":   "TRF",
        "deposito":           "DEP",
        "retiro":             "RET",
        "pago_luz":           "SRV",
        "pago_agua":          "SRV",
        "pago_gas":           "SRV",
        "pago_internet":      "SRV",
        "pago_celular":       "SRV",
        "compra_pos":         "POS",
        "sueldo":             "ACR",
        "pago_comercio_elec": "ECM",
    }
    return prefijos.get(tipo, "OTR") + "".join(random.choices(string.digits, k=6))

# ─── Descripciones ────────────────────────────────────────────────────────────

def _descripcion(tipo: str) -> str:
    nombre  = random.choice(NOMBRES_CHILENOS)
    banco   = random.choice(BANCOS)
    empresa = random.choice(EMPRESAS_EMPLEADORAS)

    mapa = {
        "transferencia_out":  [
            f"Transferencia a {nombre}",
            f"Envío de dinero a {nombre} - {banco}",
            f"Pago a tercero {nombre}",
        ],
        "transferencia_in": [
            f"Transferencia desde {nombre}",
            f"Recepción de fondos - {nombre}",
            f"Depósito por transferencia de {nombre}",
        ],
        "deposito": [
            "Depósito en efectivo",
            "Depósito remoto",
            "Depósito en caja",
        ],
        "retiro": [
            "Retiro cajero automático",
            "Retiro en efectivo sucursal",
            "Giro cajero ATM",
        ],
        "pago_luz":  [f"Pago Luz {random.choice(EMPRESAS_LUZ)}"],
        "pago_agua": [f"Pago Agua {random.choice(EMPRESAS_AGUA)}"],
        "pago_gas":  [f"Pago Gas {random.choice(EMPRESAS_GAS)}"],
        "pago_internet": [f"Pago Internet {random.choice(EMPRESAS_INET)}"],
        "pago_celular":  [f"Pago Celular {random.choice(EMPRESAS_CEL)}"],
        "compra_pos": [
            f"Compra POS {random.choice(TIENDAS_POS)}",
            f"Pago en {random.choice(TIENDAS_POS)}",
        ],
        "sueldo": [
            f"Sueldo {empresa}",
            f"Remuneración {empresa}",
            f"Quincena {empresa}",
        ],
        "pago_comercio_elec": [
            "Pago comercio electrónico",
            "Compra online",
            "Pago e-commerce",
        ],
    }
    return random.choice(mapa.get(tipo, ["Transacción bancaria"]))

# ─── Generador base ───────────────────────────────────────────────────────────

def generar_transacciones_base(n: int) -> pd.DataFrame:
    """Genera n transacciones limpias ordenadas por fecha."""
    tipos = list(TIPOS_OPERACION.keys())
    pesos = list(TIPOS_OPERACION.values())

    rows = []
    for _ in range(n):
        tipo  = random.choices(tipos, weights=pesos)[0]
        fecha = _fecha_aleatoria()
        monto = _monto_aleatorio(tipo)
        rows.append({
            "fecha":      fecha,
            "tipo":       tipo,
            "descripcion": _descripcion(tipo),
            "monto":      monto,
            "referencia": _referencia(),
            "banco":      random.choice(BANCOS),
            "codigo":     _codigo_transaccion(tipo),
        })

    df = pd.DataFrame(rows).sort_values("fecha").reset_index(drop=True)
    return df

# ─── Construcción de Cartola Personal ─────────────────────────────────────────

def construir_cartola(df_base: pd.DataFrame, saldo_inicial: int) -> pd.DataFrame:
    """Transforma el DataFrame base en formato Cartola Personal."""
    es_cargo = df_base["tipo"].isin([
        "transferencia_out", "retiro", "compra_pos",
        "pago_luz", "pago_agua", "pago_gas",
        "pago_internet", "pago_celular", "pago_comercio_elec",
    ])

    cargos  = df_base["monto"].where(es_cargo,  0)
    abonos  = df_base["monto"].where(~es_cargo, 0)
    saldos  = saldo_inicial + (abonos - cargos).cumsum()

    cartola = pd.DataFrame({
        "Fecha Operación":      df_base["fecha"].dt.strftime("%Y-%m-%d"),
        "Descripción Operación": df_base["descripcion"],
        "Cargo (CLP)":          cargos.where(es_cargo),
        "Abono (CLP)":          abonos.where(~es_cargo),
        "Saldo Disponible":     saldos.astype(int),
        "Referencia Interna":   df_base["referencia"],
        "Número Cheque":        None,  # solo aplica ocasionalmente
        "Banco/Institución":    df_base["banco"],
    })
    return cartola

# ─── Construcción de Libro del Banco ─────────────────────────────────────────

def construir_libro(df_base: pd.DataFrame, saldo_inicial: int) -> pd.DataFrame:
    """Transforma el DataFrame base en formato Libro del Banco."""
    es_debito = df_base["tipo"].isin([
        "transferencia_out", "retiro", "compra_pos",
        "pago_luz", "pago_agua", "pago_gas",
        "pago_internet", "pago_celular", "pago_comercio_elec",
    ])

    debitos  = df_base["monto"].where(es_debito,  0)
    creditos = df_base["monto"].where(~es_debito, 0)
    balance  = saldo_inicial + (creditos - debitos).cumsum()

    fecha_contable = df_base["fecha"].dt.strftime("%Y-%m-%d")
    fecha_valor    = (df_base["fecha"] + pd.to_timedelta(
        rng.integers(0, 2, size=len(df_base)), unit="D"
    )).dt.strftime("%Y-%m-%d")

    libro = pd.DataFrame({
        "Fecha Contable":    fecha_contable,
        "Fecha Valor":       fecha_valor,
        "Descripción":       df_base["descripcion"],
        "Monto Débito":      debitos.where(es_debito),
        "Monto Crédito":     creditos.where(~es_debito),
        "Balance Corriente": balance.astype(int),
        "Código Transacción": df_base["codigo"],
        "Número Referencia": df_base["referencia"],
    })
    return libro

# ─── Aplicadores de errores ───────────────────────────────────────────────────

def _variar_descripcion(desc: str) -> str:
    """Aplica variaciones de formato: mayúsculas, espacios, acentos."""
    variaciones = [
        lambda s: s.upper(),
        lambda s: s.lower(),
        lambda s: s.title(),
        lambda s: "  " + s + "  ",
        lambda s: s.replace("á","a").replace("é","e").replace("í","i")
                   .replace("ó","o").replace("ú","u").replace("ñ","n"),
        lambda s: s.replace("Transferencia", "TRANSFERENCIA")
                   .replace("Pago", "PAGO")
                   .replace("Compra", "COMPRA"),
        lambda s: s.replace("/", "-"),
        lambda s: s.replace(" ", "  "),     # doble espacio
    ]
    return random.choice(variaciones)(desc)

def _truncar_referencia(ref: str) -> str:
    """Referencia parcial o con caracteres faltantes."""
    corte = random.randint(4, 8)
    return ref[:corte] + random.choice(["", "X", "??"])

def aplicar_errores_cartola(cartola: pd.DataFrame) -> pd.DataFrame:
    """Aplica la estrategia completa de errores a la cartola."""
    df = cartola.copy()
    n  = len(df)

    # — Básico 1: Desfase de fechas ±1-3 días —
    min_d, max_d = ERROR_RATES["desfase_dias"]
    idx_desfase = rng.choice(n, size=int(n * 0.30), replace=False)
    for i in idx_desfase:
        fecha = pd.to_datetime(df.at[i, "Fecha Operación"])
        delta = random.randint(min_d, max_d) * random.choice([-1, 1])
        df.at[i, "Fecha Operación"] = (fecha + timedelta(days=delta)).strftime("%Y-%m-%d")

    # — Básico 2: Referencias incompletas —
    idx_ref = rng.choice(n, size=int(n * 0.10), replace=False)
    for i in idx_ref:
        df.at[i, "Referencia Interna"] = _truncar_referencia(str(df.at[i, "Referencia Interna"]))

    # — Básico 3: Descripciones truncadas —
    idx_trunc = rng.choice(n, size=int(n * 0.05), replace=False)
    for i in idx_trunc:
        desc = str(df.at[i, "Descripción Operación"])
        df.at[i, "Descripción Operación"] = desc[:max(5, len(desc)//2)] + "..."

    # — Intermedio 1: Duplicados (~2.5%) —
    n_dup = max(1, int(n * ERROR_RATES["duplicados"]))
    idx_dup = rng.choice(n, size=n_dup, replace=False)
    duplicados = df.iloc[idx_dup].copy()
    df = pd.concat([df, duplicados], ignore_index=True)

    # — Intermedio 2: Campos vacíos (~5%) —
    cols_vaciables = ["Descripción Operación", "Banco/Institución", "Número Cheque"]
    for col in cols_vaciables:
        if col in df.columns:
            idx_empty = rng.choice(len(df), size=int(len(df) * ERROR_RATES["campos_vacios"]), replace=False)
            df.loc[idx_empty, col] = ""

    # — Intermedio 3: Variación de formato en descripciones —
    idx_fmt = rng.choice(len(df), size=int(len(df) * 0.20), replace=False)
    for i in idx_fmt:
        df.at[i, "Descripción Operación"] = _variar_descripcion(
            str(df.at[i, "Descripción Operación"])
        )

    # — Completo 1: Valores NULL (~3%) —
    cols_null = ["Cargo (CLP)", "Abono (CLP)", "Saldo Disponible"]
    for col in cols_null:
        if col in df.columns:
            idx_null = rng.choice(len(df), size=int(len(df) * ERROR_RATES["valores_null"]), replace=False)
            df.loc[idx_null, col] = np.nan

    # — Completo 2: Reordenar aleatoriamente —
    df = df.sample(frac=1, random_state=99).reset_index(drop=True)

    return df

def aplicar_errores_libro(libro: pd.DataFrame) -> pd.DataFrame:
    """Aplica la estrategia completa de errores al libro del banco."""
    df = libro.copy()
    n  = len(df)

    # — Básico 1: Variación de montos ±2% —
    variacion = ERROR_RATES["variacion_monto"]
    idx_monto = rng.choice(n, size=int(n * 0.15), replace=False)
    for i in idx_monto:
        for col in ["Monto Débito", "Monto Crédito"]:
            if pd.notna(df.at[i, col]) and df.at[i, col] != 0:
                factor = 1 + random.uniform(-variacion, variacion)
                df.at[i, col] = round(df.at[i, col] * factor, -2)  # redondeo a centenas

    # — Básico 2: Referencias incompletas —
    idx_ref = rng.choice(n, size=int(n * 0.08), replace=False)
    for i in idx_ref:
        df.at[i, "Número Referencia"] = _truncar_referencia(str(df.at[i, "Número Referencia"]))

    # — Básico 3: Descripciones truncadas —
    idx_trunc = rng.choice(n, size=int(n * 0.04), replace=False)
    for i in idx_trunc:
        desc = str(df.at[i, "Descripción"])
        df.at[i, "Descripción"] = desc[:max(5, len(desc)//2)] + "..."

    # — Intermedio 1: Duplicados —
    n_dup = max(1, int(n * ERROR_RATES["duplicados"]))
    idx_dup = rng.choice(n, size=n_dup, replace=False)
    duplicados = df.iloc[idx_dup].copy()
    df = pd.concat([df, duplicados], ignore_index=True)

    # — Intermedio 2: Campos vacíos —
    cols_vaciables = ["Descripción", "Código Transacción"]
    for col in cols_vaciables:
        idx_empty = rng.choice(len(df), size=int(len(df) * ERROR_RATES["campos_vacios"]), replace=False)
        df.loc[idx_empty, col] = ""

    # — Intermedio 3: Variación de formato —
    idx_fmt = rng.choice(len(df), size=int(len(df) * 0.20), replace=False)
    for i in idx_fmt:
        df.at[i, "Descripción"] = _variar_descripcion(str(df.at[i, "Descripción"]))

    # — Completo 1: NULL en montos —
    for col in ["Monto Débito", "Monto Crédito", "Balance Corriente"]:
        idx_null = rng.choice(len(df), size=int(len(df) * ERROR_RATES["valores_null"]), replace=False)
        df.loc[idx_null, col] = np.nan

    # — Completo 2: Eliminar 1-2 registros —
    min_f, max_f = ERROR_RATES["registros_faltantes"]
    n_faltantes = random.randint(min_f, max_f)
    idx_eliminar = rng.choice(len(df), size=n_faltantes, replace=False)
    df = df.drop(index=idx_eliminar).reset_index(drop=True)

    # — Completo 3: Reordenar aleatoriamente —
    df = df.sample(frac=1, random_state=77).reset_index(drop=True)

    return df