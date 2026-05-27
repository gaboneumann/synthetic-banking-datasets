"""
generators.py — Funciones de generación de datos sintéticos bancarios chilenos.
Versión 2.0 — Nomenclatura profesional, RUT, errores Nivel 2 y 3.
"""
import random
import string
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from calendar import monthrange

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from scripts.config import (
    BANCOS, EMPRESAS_LUZ, EMPRESAS_AGUA, EMPRESAS_GAS,
    EMPRESAS_INET, EMPRESAS_CEL, TIENDAS_POS, EMPRESAS_EMPLEADORAS,
    NOMBRES_CHILENOS, PROVEEDORES, TIPOS_OPERACION,
    MONTO_MIN, MONTO_MAX, FECHA_INICIO, FECHA_FIN,
    ERROR_RATES, RETENCION_HONORARIOS, POOL_RUT_SIZE,
    PORCENTAJE_DATOS_CON_DESFASE, RANGOS_DESFASE_DIAS,
    RANGOS_MONTO, PROB_MONTO_MATCH, TOLERANCIA_MONTO_MATCH,
    MONTO_SPIKE_MIN, MONTO_SPIKE_MAX, N_TRANSACCIONES_SPIKE,
    PROB_DIVERGENT
)

rng = np.random.default_rng(42)

# ─── RUT ──────────────────────────────────────────────────────────────────────

def _generar_rut_base() -> tuple[int, str]:
    """Genera un RUT chileno válido con dígito verificador correcto."""
    numero = random.randint(5_000_000, 25_000_000)
    digits = [int(d) for d in str(numero)]
    factores = [2, 3, 4, 5, 6, 7]
    suma = 0
    for i, d in enumerate(reversed(digits)):
        suma += d * factores[i % len(factores)]
    resto = 11 - (suma % 11)
    if resto == 11:
        dv = "0"
    elif resto == 10:
        dv = "K"
    else:
        dv = str(resto)
    return numero, dv

def _formatear_rut(numero: int, dv: str, formato: int) -> str:
    """
    Formatos:
      0 → 12.345.678-9  (con puntos y guión)
      1 → 12345678-9    (solo guión)
      2 → 123456789     (solo números, sin guión)
    """
    if formato == 0:
        n = f"{numero:,}".replace(",", ".")
        return f"{n}-{dv}"
    elif formato == 1:
        return f"{numero}-{dv}"
    else:
        return f"{numero}" 

def _rut_aleatorio(formato: int | None = None) -> str:
    numero, dv = _generar_rut_base()
    fmt = formato if formato is not None else random.randint(0, 2)
    return _formatear_rut(numero, dv, fmt)

# ─── Fechas ───────────────────────────────────────────────────────────────────

def _fecha_aleatoria() -> datetime:
    inicio = datetime.strptime(FECHA_INICIO, "%Y-%m-%d")
    fin    = datetime.strptime(FECHA_FIN,    "%Y-%m-%d")
    delta  = (fin - inicio).days
    return inicio + timedelta(days=int(rng.integers(0, delta)))

def _es_ultimo_dia_mes(fecha: datetime) -> bool:
    _, ultimo = monthrange(fecha.year, fecha.month)
    return fecha.day == ultimo

def _fecha_cutoff(fecha: datetime) -> datetime:
    """
    Si la fecha cae en los últimos 2 días del mes,
    la desplaza al 1 o 2 del mes siguiente (simulación de corte contable).
    """
    min_d, max_d = ERROR_RATES["cutoff_dias"]
    delta = random.randint(min_d, max_d)
    nueva = fecha + timedelta(days=delta)
    return nueva

# ─── Montos ───────────────────────────────────────────────────────────────────

def _monto_aleatorio(tipo: str) -> int:
    if tipo == "sueldo":
        return int(rng.integers(800_000, 3_500_000))
    if tipo == "honorarios":
        # Monto bruto; la retención se aplica en el error
        return int(rng.integers(200_000, 2_000_000))
    if tipo in ("pago_luz", "pago_agua", "pago_gas"):
        return int(rng.integers(15_000, 150_000))
    if tipo in ("pago_internet", "pago_celular"):
        return int(rng.integers(10_000, 60_000))
    if tipo == "contribuciones_tgr":
        return int(rng.integers(50_000, 500_000))
    if tipo == "giro_atm":
        return int(rng.choice([50_000, 100_000, 200_000, 500_000]))
    if tipo == "deposito":
        return int(rng.integers(100_000, 5_000_000))
    if tipo == "compra_pos":
        return int(rng.integers(2_000, 500_000))
    if tipo == "pago_comercio_elec":
        return int(rng.integers(5_000, 800_000))
    if tipo == "comision_banco":
        return int(rng.integers(2_000, 10_000))
    if tipo == "pac":
        return int(rng.integers(10_000, 200_000))
    # TEF
    return int(rng.integers(MONTO_MIN, MONTO_MAX))

def _monto_lognormal(tipo: str) -> int:
    """Genera monto con distribución lognormal según tipo de transacción."""
    # Determinar grupo
    grupo_key = None
    for key, config in RANGOS_MONTO.items():
        if tipo in config["tipos"]:
            grupo_key = key
            break

    if grupo_key is None:
        # Fallback para comisión y otros no mapeados
        if tipo == "comision_banco":
            return int(rng.integers(2_000, 10_000))
        return int(rng.integers(MONTO_MIN, MONTO_MAX))

    config = RANGOS_MONTO[grupo_key]
    mu_ln = config["mu_ln"]
    sigma_ln = config["sigma_ln"]
    min_val = config["min"]
    max_val = config["max"]

    # Muestrear de lognormal con máx 3 intentos de clipping
    for _ in range(3):
        monto = int(rng.lognormal(mu_ln, sigma_ln))
        if min_val <= monto <= max_val:
            return monto

    # Fallback a distribución uniforme si clipping falla
    return int(rng.integers(min_val, max_val + 1))

# ─── Referencias y códigos ────────────────────────────────────────────────────

def _referencia() -> str:
    return "".join(random.choices(string.digits, k=10))

def _numero_comprobante(tipo: str, indice: int) -> str:
    """
    Formato ERP: EG-XXXX para egresos, IN-XXXX para ingresos.
    """
    es_ingreso = tipo in ("tef_in", "deposito", "sueldo", "honorarios")
    prefijo = "IN" if es_ingreso else "EG"
    return f"{prefijo}-{indice:04d}"

def _codigo_transaccion(tipo: str) -> str:
    prefijos = {
        "tef_out":            "TEF",
        "tef_in":             "TEF",
        "pac":                "PAC",
        "deposito":           "DEP",
        "giro_atm":           "ATM",
        "pago_luz":           "SRV",
        "pago_agua":          "SRV",
        "pago_gas":           "SRV",
        "pago_internet":      "SRV",
        "pago_celular":       "SRV",
        "contribuciones_tgr": "TGR",
        "compra_pos":         "POS",
        "sueldo":             "ACR",
        "honorarios":         "HON",
        "comision_banco":     "COM",
        "pago_comercio_elec": "ECM",
    }
    return prefijos.get(tipo, "OTR") + "".join(random.choices(string.digits, k=6))

# ─── Glosas ───────────────────────────────────────────────────────────────────

def _glosa_cartola(tipo: str) -> str:
    """Glosas al estilo cartola bancaria (externas, concisas)."""
    nombre   = random.choice(NOMBRES_CHILENOS)
    banco    = random.choice(BANCOS)
    empresa  = random.choice(EMPRESAS_EMPLEADORAS)

    mapa = {
        "tef_out": [
            f"TEF Enviada a {nombre}",
            f"Transferencia Electrónica a {nombre} - {banco}",
            f"Envío TEF {nombre}",
        ],
        "tef_in": [
            f"TEF Recibida de {nombre}",
            f"Transferencia Electrónica desde {nombre}",
            f"Abono TEF {nombre} - {banco}",
        ],
        "pac": [
            f"PAC {random.choice(EMPRESAS_LUZ)}",
            f"PAC {random.choice(EMPRESAS_INET)}",
            f"PAC {random.choice(EMPRESAS_CEL)}",
        ],
        "deposito": [
            "Depósito en Efectivo",
            "Depósito Remoto",
            "Depósito en Caja",
            "Depósito Cheque",
        ],
        "giro_atm": [
            "Giro ATM",
            "Retiro Cajero Automático",
            "Giro Efectivo Sucursal",
        ],
        "pago_luz":  [f"Pago Luz {random.choice(EMPRESAS_LUZ)}"],
        "pago_agua": [f"Pago Agua {random.choice(EMPRESAS_AGUA)}"],
        "pago_gas":  [f"Pago Gas {random.choice(EMPRESAS_GAS)}"],
        "pago_internet": [f"Pago Internet {random.choice(EMPRESAS_INET)}"],
        "pago_celular":  [f"Pago Celular {random.choice(EMPRESAS_CEL)}"],
        "contribuciones_tgr": [
            "Pago Contribuciones TGR",
            "Contribuciones Bienes Raíces TGR",
        ],
        "compra_pos": [
            f"Compra POS {random.choice(TIENDAS_POS)}",
            f"Pago en {random.choice(TIENDAS_POS)}",
        ],
        "sueldo": [
            f"Sueldo {empresa}",
            f"Remuneración {empresa}",
            f"Centralización Remuneraciones {empresa}",
        ],
        "honorarios": [
            f"Pago Honorarios {random.choice(NOMBRES_CHILENOS)}",
            "Honorarios Profesionales",
        ],
        "comision_banco": [
            "Cobro Comisión Mantenimiento",
            "Comisión Administración Cuenta",
            "Cargo Comisión Mensual",
        ],
        "pago_comercio_elec": [
            "Pago Comercio Electrónico",
            "Compra Online",
            "Pago E-Commerce",
        ],
    }
    return random.choice(mapa.get(tipo, ["Transacción Bancaria"]))

def _glosa_libro(tipo: str, num_factura: int | None = None) -> str:
    """Glosas al estilo libro auxiliar ERP (internas, descriptivas)."""
    proveedor = random.choice(PROVEEDORES)
    empresa   = random.choice(EMPRESAS_EMPLEADORAS)
    nombre    = random.choice(NOMBRES_CHILENOS)

    if num_factura is None:
        num_factura = random.randint(1000, 9999)

    mapa = {
        "tef_out":  [
            f"Pago Factura {num_factura} {proveedor}",
            f"Transferencia Proveedores {proveedor}",
        ],
        "tef_in":   [
            f"Cobro Factura {num_factura} Cliente",
            f"Ingreso TEF {nombre}",
        ],
        "pac":      [
            f"Pago Automático Servicio Básico",
            f"PAC Servicio Mensual",
        ],
        "deposito": [
            "Depósito en Cuenta Corriente",
            f"Ingreso Efectivo Caja",
        ],
        "giro_atm": [
            "Retiro Efectivo ATM",
            "Giro Caja Chica",
        ],
        "pago_luz":           [f"Pago Cuenta Luz Período"],
        "pago_agua":          [f"Pago Cuenta Agua Período"],
        "pago_gas":           [f"Pago Cuenta Gas Período"],
        "pago_internet":      [f"Pago Servicio Internet Mensual"],
        "pago_celular":       [f"Pago Plan Celular Corporativo"],
        "contribuciones_tgr": ["Pago Contribuciones Período"],
        "compra_pos":         [
            f"Gasto Operacional POS",
            f"Compra Insumos Operacionales",
        ],
        "sueldo": [
            f"Centralización Remuneraciones Mes {empresa}",
            f"Pago Nómina {empresa}",
        ],
        "honorarios": [
            f"Pago Boleta Honorarios {nombre}",
            f"Honorarios Neto Factura {num_factura}",
        ],
        "comision_banco": [
            "Gasto Financiero Comisión Bancaria",
            "Cargo Comisión Mantenimiento Cuenta",
        ],
        "pago_comercio_elec": [
            f"Compra Insumos E-Commerce",
            f"Gasto Plataforma Digital",
        ],
    }
    return random.choice(mapa.get(tipo, ["Registro Contable"]))

# ─── Generador base ───────────────────────────────────────────────────────────

# REEMPLAZAR la función completa con esto:




def generar_transacciones_base(n: int) -> tuple[pd.DataFrame, frozenset[int]]:
    tipos  = list(TIPOS_OPERACION.keys())
    pesos  = list(TIPOS_OPERACION.values())
    pool   = [_generar_rut_base() for _ in range(POOL_RUT_SIZE)]

    # Pre-sample shared divergent pool (~12% of row indices)
    n_divergent = max(1, int(n * PROB_DIVERGENT))
    divergent_indices = rng.choice(n, size=n_divergent, replace=False)
    divergent_idx = frozenset(int(x) for x in divergent_indices)

    rows = []
    for i in range(n):
        tipo  = random.choices(tipos, weights=pesos)[0]
        fecha = _fecha_aleatoria()
        monto_cartola = _monto_lognormal(tipo)

        # Gate monto divergence on divergent_idx membership
        if i in divergent_idx:
            # divergent rows — independent lognormal (no match intended)
            monto_libro = _monto_lognormal(tipo)
        else:
            # non-divergent rows — ±5% tolerance (match)
            tolerancia = rng.uniform(1.0 - TOLERANCIA_MONTO_MATCH, 1.0 + TOLERANCIA_MONTO_MATCH)
            monto_libro = int(monto_cartola * tolerancia)

        numero, dv = random.choice(pool)
        rut = _formatear_rut(numero, dv, formato=0)

        rows.append({
            "idx":             i,
            "fecha":           fecha,
            "tipo":            tipo,
            "glosa_cartola":   _glosa_cartola(tipo),
            "glosa_libro":     _glosa_libro(tipo, num_factura=random.randint(1000, 9999)),
            "monto_cartola":   monto_cartola,
            "monto_libro":     monto_libro,
            "rut":             rut,
            "referencia":      _referencia(),
            "banco":           random.choice(BANCOS),
            "codigo":          _codigo_transaccion(tipo),
            "num_comprobante": _numero_comprobante(tipo, i + 1),
        })

    df = pd.DataFrame(rows).sort_values("fecha").reset_index(drop=True)

    # Inyectar spikes: N_TRANSACCIONES_SPIKE montos altos en grupo_c (transferencias)
    grupo_c_indices = [i for i, row in df.iterrows()
                       if row["tipo"] in RANGOS_MONTO["grupo_c"]["tipos"]]
    if len(grupo_c_indices) >= N_TRANSACCIONES_SPIKE:
        spike_indices = grupo_c_indices[:N_TRANSACCIONES_SPIKE]
        for idx in spike_indices:
            spike_monto = int(rng.integers(MONTO_SPIKE_MIN, MONTO_SPIKE_MAX + 1))
            df.at[idx, "monto_cartola"] = spike_monto
            # Gate spike monto divergence on divergent_idx membership
            original_row_idx = int(df.at[idx, "idx"])
            if original_row_idx in divergent_idx:
                df.at[idx, "monto_libro"] = int(rng.integers(MONTO_SPIKE_MIN, MONTO_SPIKE_MAX + 1))
            else:
                df.at[idx, "monto_libro"] = int(spike_monto * rng.uniform(0.95, 1.05))

    # Remap divergent_idx from pre-sort row-creation indices to post-sort positions.
    # After sort_values + reset_index, each row's original creation index is in df["idx"].
    # We build a new frozenset using the current positional index of any row whose
    # original idx was in divergent_idx.
    sorted_original_idx = df["idx"].tolist()
    divergent_idx = frozenset(
        pos for pos, orig_idx in enumerate(sorted_original_idx)
        if orig_idx in divergent_idx
    )

    df = df.drop(columns=["idx"])
    return df, divergent_idx

# ─── Construcción de Cartola Bancaria ─────────────────────────────────────────

def construir_cartola(df_base: pd.DataFrame, saldo_inicial: int) -> pd.DataFrame:
    es_cargo = df_base["tipo"].isin([
        "tef_out", "giro_atm", "compra_pos", "pac",
        "pago_luz", "pago_agua", "pago_gas",
        "pago_internet", "pago_celular", "pago_comercio_elec",
        "contribuciones_tgr", "comision_banco",
    ])

    # Usar monto_cartola en lugar de monto
    cargos = df_base["monto_cartola"].where(es_cargo,  0)
    abonos = df_base["monto_cartola"].where(~es_cargo, 0)
    saldos = saldo_inicial + (abonos - cargos).cumsum()

    # Fecha Valor: depósitos con cheque tienen desfase de 24-48 hrs
    fecha_valor = df_base["fecha"].copy()
    mask_cheque = df_base["tipo"] == "deposito"
    fecha_valor[mask_cheque] = df_base.loc[mask_cheque, "fecha"] + pd.to_timedelta(
        rng.integers(1, 3, size=mask_cheque.sum()), unit="D"
    )

    cartola = pd.DataFrame({
        "Fecha Operación":   df_base["fecha"].dt.strftime("%Y-%m-%d"),
        "Fecha Valor":       fecha_valor.dt.strftime("%Y-%m-%d"),
        "Glosa":             df_base["glosa_cartola"],
        "RUT Origen/Destino": df_base["rut"],
        "Cargos (CLP)":      cargos.where(es_cargo),
        "Abonos (CLP)":      abonos.where(~es_cargo),
        "Saldo Disponible":  saldos.astype(int),
        "Nº Documento":      df_base["referencia"],
        "Banco/Institución": df_base["banco"],
    })
    return cartola

# ─── Construcción de Libro Auxiliar ──────────────────────────────────────────

def construir_libro(df_base: pd.DataFrame, saldo_inicial: int) -> pd.DataFrame:
    es_debito = df_base["tipo"].isin([
        "tef_out", "giro_atm", "compra_pos", "pac",
        "pago_luz", "pago_agua", "pago_gas",
        "pago_internet", "pago_celular", "pago_comercio_elec",
        "contribuciones_tgr", "comision_banco",
    ])

    # Usar monto_libro en lugar de monto
    debe   = df_base["monto_libro"].where(es_debito,  0)
    haber  = df_base["monto_libro"].where(~es_debito, 0)
    saldo  = saldo_inicial + (haber - debe).cumsum()

    libro = pd.DataFrame({
        "Fecha Contable":   df_base["fecha"].dt.strftime("%Y-%m-%d"),
        "Nº Comprobante":   df_base["num_comprobante"],
        "RUT Auxiliar":     df_base["rut"],
        "Glosa Contable":   df_base["glosa_libro"],
        "Debe (CLP)":       debe.where(es_debito),
        "Haber (CLP)":      haber.where(~es_debito),
        "Saldo":            saldo.astype(int),
        "Código Transacción": df_base["codigo"],
        "Nº Referencia":    df_base["referencia"],
    })
    return libro

# ─── Utilidades de error ──────────────────────────────────────────────────────

def _variar_descripcion(desc: str) -> str:
    variaciones = [
        lambda s: s.upper(),
        lambda s: s.lower(),
        lambda s: s.title(),
        lambda s: "  " + s + "  ",
        lambda s: s.replace("á","a").replace("é","e").replace("í","i")
                   .replace("ó","o").replace("ú","u").replace("ñ","n"),
        lambda s: s.replace("Transferencia", "TRANSFERENCIA")
                   .replace("Pago", "PAGO"),
        lambda s: s.replace("/", "-"),
        lambda s: s.replace(" ", "  "),
    ]
    return random.choice(variaciones)(desc)

def _truncar_referencia(ref: str) -> str:
    corte = random.randint(4, 8)
    return ref[:corte] + random.choice(["", "X", "??"])

def _variar_rut(rut_canónico: str) -> str:
    try:
        partes  = rut_canónico.replace(".", "").split("-")
        numero  = int(partes[0])
        dv      = partes[1]
        formato = random.randint(1, 2)
        return _formatear_rut(numero, dv, formato)
    except Exception:
        return rut_canónico

def _formatear_rut(numero: int, dv: str, formato: int) -> str:
    if formato == 0:
        n = f"{numero:,}".replace(",", ".")
        return f"{n}-{dv}"
    elif formato == 1:
        return f"{numero}-{dv}"
    else:
        return f"{numero}"    # ← CAMBIO: solo cuerpo sin DV ni guión

def _transponer_digitos(monto: float) -> float:
    """Intercambia dos dígitos adyacentes del monto (error de digitación)."""
    s = str(int(monto))
    if len(s) < 2:
        return monto
    i = random.randint(0, len(s) - 2)
    lista = list(s)
    lista[i], lista[i+1] = lista[i+1], lista[i]
    return float("".join(lista))

def _variar_monto_con_cap(monto: float) -> float:
    """
    Variación ±1.5% con techo de $5.000.
    Si la diferencia supera el cap → error de digitación (transposición).
    """
    if pd.isna(monto) or monto == 0:
        return monto
    pct = ERROR_RATES["variacion_monto_pct"]
    cap = ERROR_RATES["variacion_monto_cap"]
    diferencia = monto * random.uniform(-pct, pct)
    if abs(diferencia) > cap:
        # Supera el cap → simular error de digitación
        return _transponer_digitos(monto)
    return round(monto + diferencia, -2)   # redondeo a centenas CLP

# ─── Partidas Manuales con Desfase de Días ────────────────────────────────────

def _generar_fechas_antiguas_distribuidas(n_partidas: int) -> list[datetime]:
    """
    Genera n_partidas fechas antiguas desde hoy, distribuidas equitativamente
    en los 4 rangos: 0-30, 31-60, 61-90, 91-120 días atrás.

    Distribución asegurada: ~25% en cada rango.
    Retorna lista de fechas (datetime).
    """
    fechas = []
    hoy = datetime.now()

    # Distribuir uniformemente: n_partidas / 4 rangos
    partidas_por_rango = n_partidas // len(RANGOS_DESFASE_DIAS)
    residuo = n_partidas % len(RANGOS_DESFASE_DIAS)

    rango_idx = 0
    for min_d, max_d in RANGOS_DESFASE_DIAS:
        # Distribuir partidas en este rango
        n_en_este_rango = partidas_por_rango + (1 if rango_idx < residuo else 0)

        # Generar días aleatorios dentro del rango
        dias_list = rng.integers(min_d, max_d + 1, size=n_en_este_rango)

        for dias_atras in dias_list:
            fecha = hoy - timedelta(days=int(dias_atras))
            fechas.append(fecha)

        rango_idx += 1

    # Mezclar para aleatorizar orden
    rng.shuffle(fechas)
    return fechas

def aplicar_partidas_manuales_desfasadas(
    cartola: pd.DataFrame,
    libro: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, list[int]]:
    """
    Reemplaza fechas del 50% de los datos con fechas antiguas distribuidas
    aleatoriamente en los 4 rangos desde hoy: 0-30, 31-60, 61-90, 90-120 días.

    Las partidas tendrán antigüedad variable, simulando que fueron procesadas
    en diferentes fechas del pasado reciente.

    Retorna: (cartola_modificada, libro_modificado, índices_partidas_manuales)
    """
    cartola = cartola.copy()
    libro = libro.copy()

    # Calcular cantidad de partidas (50% de los datos)
    n_total = len(cartola)
    n_partidas = max(1, int(n_total * PORCENTAJE_DATOS_CON_DESFASE))

    # Seleccionar índices aleatorios (sin reemplazo)
    idx_seleccionados = rng.choice(len(cartola), size=n_partidas, replace=False)

    # Generar fechas antiguas distribuidas en los 4 rangos
    fechas_antiguas = _generar_fechas_antiguas_distribuidas(n_partidas)

    # Reemplazar fechas con fechas antiguas distribuidas
    for idx, fecha_antigua in zip(idx_seleccionados, fechas_antiguas):
        fecha_str = fecha_antigua.strftime("%Y-%m-%d")

        # Actualizar Fecha Operación en cartola
        cartola.iloc[idx, cartola.columns.get_loc("Fecha Operación")] = fecha_str

        # Actualizar Fecha Valor en cartola (mantener consistencia)
        cartola.iloc[idx, cartola.columns.get_loc("Fecha Valor")] = fecha_str

        # Actualizar Fecha Contable en libro (mismo índice)
        if idx < len(libro):
            libro.iloc[idx, libro.columns.get_loc("Fecha Contable")] = fecha_str

    return cartola, libro, list(idx_seleccionados)

# ─── Aplicadores de errores — Cartola ─────────────────────────────────────────

def aplicar_errores_cartola(
    cartola: pd.DataFrame,
    idx_partidas_manuales: list[int] | None = None,
    divergent_idx: frozenset[int] | None = None,
) -> pd.DataFrame:
    df = cartola.copy()
    n  = len(df)

    if divergent_idx is None:
        divergent_idx = frozenset()

    # Excluir partidas manuales de errores que modifiquen fechas
    if idx_partidas_manuales is None:
        idx_partidas_manuales = []
    idx_partidas_manuales = set(idx_partidas_manuales)

    # ── Nivel 1: Desfase de fechas ±1-3 días (30% filas) ──
    # EXCLUIR partidas manuales
    min_d, max_d = ERROR_RATES["desfase_dias"]
    candidatos = [i for i in range(n) if i not in idx_partidas_manuales]
    n_desfase = int(n * 0.30)
    idx_desfase = rng.choice(candidatos, size=min(n_desfase, len(candidatos)), replace=False)
    for i in idx_desfase:
        fecha = pd.to_datetime(df.at[i, "Fecha Operación"])
        delta = random.randint(min_d, max_d) * random.choice([-1, 1])
        df.at[i, "Fecha Operación"] = (fecha + timedelta(days=delta)).strftime("%Y-%m-%d")

    # ── Nivel 1: Cut-off de mes (fechas al 30/31 → 01/02 del siguiente) ──
    for i in range(n):
        fecha = pd.to_datetime(df.at[i, "Fecha Operación"])
        _, ultimo = monthrange(fecha.year, fecha.month)
        if fecha.day >= ultimo - 1:   # últimos 2 días del mes
            if random.random() < 0.40:   # 40% de esas fechas se desplazan
                nueva = _fecha_cutoff(fecha)
                df.at[i, "Fecha Operación"] = nueva.strftime("%Y-%m-%d")

    # ── Nivel 1: RUT con formato variable (solo filas divergentes) ──
    idx_rut = rng.choice(n, size=int(n * 0.40), replace=False)
    for i in idx_rut:
        if i in divergent_idx:
            df.at[i, "RUT Origen/Destino"] = _variar_rut(str(df.at[i, "RUT Origen/Destino"]))

    # ── Nivel 1: Referencias incompletas (10% filas, solo divergentes) ──
    idx_ref = rng.choice(n, size=int(n * 0.10), replace=False)
    for i in idx_ref:
        if i in divergent_idx:
            df.at[i, "Nº Documento"] = _truncar_referencia(str(df.at[i, "Nº Documento"]))

    # ── Nivel 1: Glosas truncadas (5% filas) ──
    idx_trunc = rng.choice(n, size=int(n * 0.05), replace=False)
    for i in idx_trunc:
        desc = str(df.at[i, "Glosa"])
        df.at[i, "Glosa"] = desc[:max(5, len(desc)//2)] + "..."

    # ── Nivel 2: Duplicados (~2.5%) ──
    n_dup    = max(1, int(n * ERROR_RATES["duplicados"]))
    idx_dup  = rng.choice(n, size=n_dup, replace=False)
    duplicados = df.iloc[idx_dup].copy()
    df = pd.concat([df, duplicados], ignore_index=True)

    # ── Nivel 2: Campos vacíos (~5%) ──
    for col in ["Glosa", "Banco/Institución"]:
        if col in df.columns:
            idx_empty = rng.choice(len(df), size=int(len(df) * ERROR_RATES["campos_vacios"]), replace=False)
            df.loc[idx_empty, col] = ""

    # ── Nivel 2: Variación de formato descripciones (20% filas) ──
    idx_fmt = rng.choice(len(df), size=int(len(df) * 0.20), replace=False)
    for i in idx_fmt:
        df.at[i, "Glosa"] = _variar_descripcion(str(df.at[i, "Glosa"]))

    # ── Nivel 3: NULL en montos (~3%) ──
    for col in ["Cargos (CLP)", "Abonos (CLP)", "Saldo Disponible"]:
        if col in df.columns:
            idx_null = rng.choice(len(df), size=int(len(df) * ERROR_RATES["valores_null"]), replace=False)
            df.loc[idx_null, col] = np.nan

    # ── Nivel 3: NULL en Nº Documento (~3%) ──
    idx_null_ref = rng.choice(len(df), size=int(len(df) * ERROR_RATES["valores_null"]), replace=False)
    df.loc[idx_null_ref, "Nº Documento"] = np.nan

    # ── Nivel 3: Reordenamiento aleatorio ──
    df = df.sample(frac=1, random_state=99).reset_index(drop=True)

    return df

# ─── Aplicadores de errores — Libro Auxiliar ──────────────────────────────────

def aplicar_errores_libro(
    libro: pd.DataFrame,
    idx_partidas_manuales: list[int] | None = None,
    divergent_idx: frozenset[int] | None = None,
) -> pd.DataFrame:
    df = libro.copy()
    n  = len(df)

    if divergent_idx is None:
        divergent_idx = frozenset()

    # Excluir partidas manuales de errores que modifiquen fechas
    if idx_partidas_manuales is None:
        idx_partidas_manuales = []
    idx_partidas_manuales = set(idx_partidas_manuales)

    # ── Nivel 1: Glosas genéricas vs. específicas ya diferenciadas en construcción ──

    # ── Nivel 1: RUT con formato variable (inconsistente vs cartola) ──
    idx_rut = rng.choice(n, size=int(n * 0.50), replace=False)
    for i in idx_rut:
        if i not in divergent_idx:
            continue
        df.at[i, "RUT Auxiliar"] = _variar_rut(str(df.at[i, "RUT Auxiliar"]))

    # ── Nivel 1: Variación de mayúsculas y acentos en glosas (20%) ──
    idx_fmt = rng.choice(n, size=int(n * 0.20), replace=False)
    for i in idx_fmt:
        df.at[i, "Glosa Contable"] = _variar_descripcion(str(df.at[i, "Glosa Contable"]))

    # ── Nivel 2: Variación de montos ±1.5% con cap $5.000 (15% filas divergentes) ──
    idx_monto = rng.choice(n, size=int(n * 0.15), replace=False)
    for i in idx_monto:
        if i not in divergent_idx:
            continue
        for col in ["Debe (CLP)", "Haber (CLP)"]:
            val = df.at[i, col]
            if pd.notna(val) and val != 0:
                df.at[i, col] = _variar_monto_con_cap(float(val))

    # ── Nivel 2: Honorarios neto vs bruto (solo filas divergentes) ──
    # Identificar filas de honorarios por el código HON
    idx_hon = df.index[df["Código Transacción"].str.startswith("HON", na=False)].tolist()
    for i in idx_hon:
        if i not in divergent_idx:
            continue
        col = "Haber (CLP)"
        val = df.at[i, col]
        if pd.notna(val) and val > 0:
            # Libro registra el neto (bruto × (1 - 13.75%))
            df.at[i, col] = round(val * (1 - RETENCION_HONORARIOS), -2)

    # ── Nivel 2: Cut-off de mes en Fecha Contable ──
    # EXCLUIR partidas manuales
    for i in range(n):
        if i in idx_partidas_manuales:
            continue
        fecha = pd.to_datetime(df.at[i, "Fecha Contable"])
        _, ultimo = monthrange(fecha.year, fecha.month)
        if fecha.day >= ultimo - 1:
            if random.random() < 0.35:
                nueva = _fecha_cutoff(fecha)
                df.at[i, "Fecha Contable"] = nueva.strftime("%Y-%m-%d")

    # ── Nivel 2: Referencias incompletas (8% filas divergentes) ──
    idx_ref = rng.choice(n, size=int(n * 0.08), replace=False)
    for i in idx_ref:
        if i not in divergent_idx:
            continue
        df.at[i, "Nº Referencia"] = _truncar_referencia(str(df.at[i, "Nº Referencia"]))

    # ── Nivel 2: NULL en Nº Referencia (~3%) — fuerza matching por monto+fecha ──
    idx_null_ref = rng.choice(n, size=int(n * ERROR_RATES["valores_null"]), replace=False)
    df.loc[idx_null_ref, "Nº Referencia"] = np.nan

    # ── Nivel 3: Many-to-One ──
    # Un depósito en cartola = suma de N registros individuales en libro
    # Se crean grupos de 3-4 filas cuya suma equivale a una sola transacción
    n_grupos = min(ERROR_RATES["many_to_one_grupos"], max(1, n // 10))  # Limitar a disponible
    if n_grupos > 0:
        idx_many = rng.choice(n, size=n_grupos, replace=False)
        filas_many_to_one = []
        idx_eliminar = []
        for i in idx_many:
            fila_base = df.loc[i].copy()  # Usar .loc en lugar de .iloc
            monto_total = fila_base["Haber (CLP)"] if pd.notna(fila_base["Haber (CLP)"]) else fila_base["Debe (CLP)"]
            if pd.isna(monto_total) or monto_total == 0:
                continue
            n_partes = random.randint(3, 4)
            # Dividir el monto en partes no iguales
            cortes = sorted(rng.integers(1, int(monto_total), size=n_partes - 1).tolist())
            partes = [cortes[0]] + [cortes[k] - cortes[k-1] for k in range(1, len(cortes))] + [int(monto_total) - cortes[-1]]
            for p, parte in enumerate(partes):
                nueva_fila = fila_base.copy()
                num_factura = random.randint(4000, 9999)
                nueva_fila["Glosa Contable"] = f"Pago Factura {num_factura} {random.choice(['Proveedor A', 'Proveedor B', 'Proveedor C'])}"
                nueva_fila["Nº Comprobante"] = fila_base["Nº Comprobante"] + f"-{p+1}"
                if pd.notna(fila_base["Haber (CLP)"]):
                    nueva_fila["Haber (CLP)"] = parte
                else:
                    nueva_fila["Debe (CLP)"] = parte
                filas_many_to_one.append(nueva_fila)
            idx_eliminar.append(i)

        # Eliminar TODAS las filas originales de una vez, luego agregar las nuevas
        if idx_eliminar:
            df = df.drop(index=idx_eliminar).reset_index(drop=True)
        if filas_many_to_one:
            df = pd.concat([df, pd.DataFrame(filas_many_to_one)], ignore_index=True)

    # ── Nivel 3: Registros duplicados de comisión (~2.5%) ──
    idx_com = df.index[df["Código Transacción"].str.startswith("COM", na=False)].tolist()
    if idx_com:
        n_dup_com = max(1, int(len(idx_com) * 0.30))
        idx_dup   = random.sample(idx_com, min(n_dup_com, len(idx_com)))
        duplicados_com = df.iloc[idx_dup].copy()
        df = pd.concat([df, duplicados_com], ignore_index=True)

    # ── Nivel 3: Campos vacíos (~5%) ──
    for col in ["Glosa Contable", "Código Transacción"]:
        if col in df.columns:
            idx_empty = rng.choice(len(df), size=int(len(df) * ERROR_RATES["campos_vacios"]), replace=False)
            df.loc[idx_empty, col] = ""

    # ── Nivel 3: NULL en montos (~3%) ──
    for col in ["Debe (CLP)", "Haber (CLP)", "Saldo"]:
        if col in df.columns:
            idx_null = rng.choice(len(df), size=int(len(df) * ERROR_RATES["valores_null"]), replace=False)
            df.loc[idx_null, col] = np.nan

    # ── Nivel 3: Eliminar 1-2 registros (cheques girados y no cobrados) ──
    min_f, max_f = ERROR_RATES["registros_faltantes"]
    n_faltantes  = random.randint(min_f, max_f)
    if len(df) > n_faltantes:
        idx_eliminar = rng.choice(len(df), size=n_faltantes, replace=False)
        df = df.drop(index=idx_eliminar).reset_index(drop=True)

    # ── Nivel 3: Reordenamiento aleatorio ──
    df = df.sample(frac=1, random_state=77).reset_index(drop=True)

    return df