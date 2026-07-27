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
    RANGOS_DESFASE_DIAS, RANGOS_MONTO,
    MONTO_SPIKE_MIN, MONTO_SPIKE_MAX, N_TRANSACCIONES_SPIKE,
    DISTRIBUCION_CATEGORIAS,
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

# ─── Partición de categorías ──────────────────────────────────────────────────

def _split_indices(idx_list: list, k: int) -> list[list]:
    """Reparte idx_list en k sublistas por posición (round-robin estable)."""
    buckets: list[list] = [[] for _ in range(k)]
    for pos, item in enumerate(idx_list):
        buckets[pos % k].append(item)
    return buckets


def _asignar_categorias(n: int) -> list[str]:
    """
    Devuelve una lista de n etiquetas de categoría que respeta
    DISTRIBUCION_CATEGORIAS con conteos exactos que SIEMPRE suman n.
    El remanente de redondeo se corrige sobre happy_path (el bucket
    más grande y tolerante). Se baraja con el rng sembrado.
    """
    counts = {k: round(n * v) for k, v in DISTRIBUCION_CATEGORIAS.items()}
    diff = n - sum(counts.values())    # puede ser +/- por redondeo
    counts["happy_path"] += diff       # absorber remanente en happy_path
    labels: list[str] = []
    for cat, cnt in counts.items():
        labels.extend([cat] * cnt)
    rng.shuffle(labels)                # rng sembrado (semilla 42)
    return labels


# ─── Generador base ───────────────────────────────────────────────────────────

def generar_transacciones_base(n: int) -> pd.DataFrame:
    tipos  = list(TIPOS_OPERACION.keys())
    pesos  = list(TIPOS_OPERACION.values())
    pool   = [_generar_rut_base() for _ in range(POOL_RUT_SIZE)]

    rows = []
    for i in range(n):
        tipo  = random.choices(tipos, weights=pesos)[0]
        fecha = _fecha_aleatoria()
        monto_cartola = _monto_lognormal(tipo)
        monto_libro = monto_cartola   # divergencia introducida SOLO por los applicadores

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
            "tx_id":           f"TX{i:04d}",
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
            df.at[idx, "monto_libro"] = spike_monto

    df = df.drop(columns=["idx"])
    df["categoria"] = _asignar_categorias(len(df))
    return df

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
        "tx_id":             df_base["tx_id"],
        "categoria":         df_base["categoria"],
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
        "tx_id":            df_base["tx_id"],
        "categoria":        df_base["categoria"],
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

def _generar_fechas_antiguas_distribuidas(n_partidas: int) -> list[str]:
    """
    Genera n_partidas fechas antiguas ancladas a FECHA_FIN, distribuidas
    equitativamente en los 4 rangos: 0-30, 31-60, 61-90, 91-120 días atrás.

    Distribución asegurada: ~25% en cada rango.
    Retorna lista de strings "%Y-%m-%d".
    """
    fechas = []
    ancla = pd.Timestamp(FECHA_FIN)

    # Distribuir uniformemente: n_partidas / 4 rangos
    partidas_por_rango = n_partidas // len(RANGOS_DESFASE_DIAS)
    residuo = n_partidas % len(RANGOS_DESFASE_DIAS)

    for rango_idx, (min_d, max_d) in enumerate(RANGOS_DESFASE_DIAS):
        n_en_este_rango = partidas_por_rango + (1 if rango_idx < residuo else 0)
        dias_list = rng.integers(min_d, max_d + 1, size=n_en_este_rango)
        for dias_atras in dias_list:
            fecha = ancla - timedelta(days=int(dias_atras))
            fechas.append(fecha.strftime("%Y-%m-%d"))

    rng.shuffle(fechas)
    return fechas


def construir_mapa_envejecimiento(df_base: pd.DataFrame) -> dict[str, str]:
    """
    Genera un mapa {tx_id: fecha_str} para el primer semilote de filas noise.
    Ambos applicadores usan este mapa para asignar la MISMA fecha envejecida
    en sus columnas respectivas, sin crear una discrepancia cartola/libro.
    """
    noise_tx = sorted(df_base.loc[df_base["categoria"] == "noise", "tx_id"].tolist())
    if not noise_tx:
        return {}
    aged_tx = _split_indices(noise_tx, 2)[0]   # primera mitad → envejecidas
    if not aged_tx:
        return {}
    fechas = _generar_fechas_antiguas_distribuidas(len(aged_tx))
    return dict(zip(aged_tx, fechas))

# ─── Aplicadores de errores — Cartola ─────────────────────────────────────────

def aplicar_errores_cartola(
    cartola: pd.DataFrame,
    mapa_env: dict[str, str],
) -> pd.DataFrame:
    """
    Aplica errores intencionales a la cartola según la categoría de cada fila.

    Mecánicas (ADR-3 — cartola-side):
      noise         → desfase de fechas ±1-3 días, cut-off, glosa typo,
                       campos vacíos cosmético, fechas envejecidas (mapa_env)
      anomalias     → duplicado exacto (mismo tx_id en ambas vistas)
      happy_path /
      excepciones   → sin mutación en cartola (excepciones son libro-side)
    """
    df = cartola.copy()

    # ── Índices por categoría ──
    cat = df["categoria"]
    noise_idx = sorted(df.index[cat == "noise"].tolist())
    anom_idx  = sorted(df.index[cat == "anomalias_criticas"].tolist())

    # ── Noise: desfase de fechas cartola-side (libro mantiene fecha base) ──
    if noise_idx:
        min_d, max_d = ERROR_RATES["desfase_dias"]
        # Separar aged_tx del resto de noise para evitar solapamiento
        aged_tx_set = set(mapa_env.keys())
        desfase_candidates = [i for i in noise_idx
                               if df.at[i, "tx_id"] not in aged_tx_set]
        for i in desfase_candidates:
            fecha = pd.to_datetime(df.at[i, "Fecha Operación"])
            delta = random.randint(min_d, max_d) * random.choice([-1, 1])
            nueva_fecha = (fecha + timedelta(days=delta)).strftime("%Y-%m-%d")
            df.at[i, "Fecha Operación"] = nueva_fecha
            df.at[i, "Fecha Valor"]     = nueva_fecha

    # ── Noise: cut-off de mes (solo noise rows en últimos 2 días del mes) ──
    for i in noise_idx:
        fecha = pd.to_datetime(df.at[i, "Fecha Operación"])
        _, ultimo = monthrange(fecha.year, fecha.month)
        if fecha.day >= ultimo - 1:
            if random.random() < 0.40:
                nueva = _fecha_cutoff(fecha)
                df.at[i, "Fecha Operación"] = nueva.strftime("%Y-%m-%d")

    # ── Noise: glosa typo (segunda mitad de noise_idx) ──
    if noise_idx:
        glosa_sub = _split_indices(noise_idx, 2)[1]
        for i in glosa_sub:
            df.at[i, "Glosa"] = _variar_descripcion(str(df.at[i, "Glosa"]))

    # ── Noise: campos vacíos cosmético (subset noise) ──
    if noise_idx:
        n_vacios = max(1, int(len(noise_idx) * ERROR_RATES["campos_vacios"]))
        vacios_sub = noise_idx[:n_vacios]
        for col in ["Glosa", "Banco/Institución"]:
            if col in df.columns:
                for i in vacios_sub:
                    df.at[i, col] = ""

    # ── Noise: fechas envejecidas (mapa_env — cartola-side) ──
    tx_to_idx = {df.at[i, "tx_id"]: i for i in df.index}
    for tx_id, fecha_str in mapa_env.items():
        if tx_id in tx_to_idx:
            i = tx_to_idx[tx_id]
            df.at[i, "Fecha Operación"] = fecha_str
            df.at[i, "Fecha Valor"]     = fecha_str

    # ── Anomalias: duplicado exacto (keyed por tx_id para coherencia con libro) ──
    if anom_idx:
        anom_tx_sorted = sorted(df.loc[anom_idx, "tx_id"].tolist())
        dup_tx_ids = set(_split_indices(anom_tx_sorted, 3)[0])
        dup_rows = df[df["tx_id"].isin(dup_tx_ids)].copy()
        if not dup_rows.empty:
            df = pd.concat([df, dup_rows], ignore_index=True)

    return df

# ─── Aplicadores de errores — Libro Auxiliar ──────────────────────────────────

def aplicar_errores_libro(
    libro: pd.DataFrame,
    mapa_env: dict[str, str],
) -> pd.DataFrame:
    """
    Aplica errores intencionales al libro según la categoría de cada fila.

    Mecánicas (ADR-3 — libro-side):
      excepciones   → many-to-one (m2o), honorarios neto, comisión duplicada
      noise         → variación monto ±1.5%, RUT variante, glosa typo,
                       ref truncada, fechas envejecidas (mapa_env)
      anomalias     → duplicado exacto, monto grave, registros faltantes
      happy_path    → sin mutación
    """
    df = libro.copy()
    cat = df["categoria"]

    # ── tx_id objetivo por categoría (capturados ANTES de toda mutación) ──
    # El many-to-one hace reset_index(drop=True); cualquier índice posicional
    # capturado antes queda obsoleto. Por eso todo el targeting es por tx_id
    # (ADR-4): se resuelve a la posición actual recién al momento de aplicar.
    exc_tx   = sorted(df.loc[cat == "excepciones_negocio", "tx_id"].tolist())
    noise_tx = sorted(df.loc[cat == "noise", "tx_id"].tolist())
    anom_tx  = sorted(df.loc[cat == "anomalias_criticas", "tx_id"].tolist())

    # Sub-split de excepciones por tx_id (round-robin estable)
    if exc_tx:
        sub = _split_indices(exc_tx, 3)
        m2o_tx, hon_tx, com_tx = sub[0], sub[1], sub[2]
    else:
        m2o_tx, hon_tx, com_tx = [], [], []

    def _idx_de(tx_id: str) -> int | None:
        """Resuelve un tx_id a su posición actual en df (None si no existe)."""
        matches = df.index[df["tx_id"] == tx_id].tolist()
        return matches[0] if matches else None

    # ── Excepciones: many-to-one (por tx_id) ──
    if m2o_tx:
        filas_m2o = []
        idx_eliminar_m2o = []
        for tx in m2o_tx:
            i = _idx_de(tx)
            if i is None:
                continue
            fila_base = df.loc[i].copy()
            monto_total = fila_base["Haber (CLP)"] if pd.notna(fila_base.get("Haber (CLP)")) else fila_base.get("Debe (CLP)")
            if pd.isna(monto_total) or monto_total == 0:
                continue
            n_partes = random.randint(3, 4)
            cortes = sorted(rng.integers(1, int(monto_total), size=n_partes - 1).tolist())
            partes = ([cortes[0]]
                      + [cortes[k] - cortes[k-1] for k in range(1, len(cortes))]
                      + [int(monto_total) - cortes[-1]])
            for p, parte in enumerate(partes):
                nueva_fila = fila_base.copy()
                num_factura = random.randint(4000, 9999)
                nueva_fila["Glosa Contable"]  = f"Pago Factura {num_factura} {random.choice(['Proveedor A', 'Proveedor B', 'Proveedor C'])}"
                nueva_fila["Nº Comprobante"]  = str(fila_base["Nº Comprobante"]) + f"-{p+1}"
                nueva_fila["tx_id"]           = f"{fila_base['tx_id']}-{chr(ord('a') + p)}"
                if pd.notna(fila_base.get("Haber (CLP)")):
                    nueva_fila["Haber (CLP)"] = parte
                else:
                    nueva_fila["Debe (CLP)"]  = parte
                filas_m2o.append(nueva_fila)
            idx_eliminar_m2o.append(i)
        if idx_eliminar_m2o:
            df = df.drop(index=idx_eliminar_m2o).reset_index(drop=True)
        if filas_m2o:
            df = pd.concat([df, pd.DataFrame(filas_m2o)], ignore_index=True)

    # ── Excepciones: honorarios neto/bruto (por tx_id) ──
    for tx in hon_tx:
        i = _idx_de(tx)
        if i is None:
            continue
        for col in ["Haber (CLP)", "Debe (CLP)"]:
            val = df.at[i, col]
            if pd.notna(val) and val > 0:
                df.at[i, col] = round(float(val) * (1 - RETENCION_HONORARIOS), -2)
                df.at[i, "Glosa Contable"] = "Honorarios Neto (retención 13.75%)"
                break

    # ── Excepciones: comisión duplicada (por tx_id) ──
    com_idx_actual = df.index[df["tx_id"].isin(com_tx)].tolist()
    if com_idx_actual:
        dup_com = df.loc[com_idx_actual].copy()
        dup_com["Glosa Contable"] = "Cargo Comisión Duplicado"
        df = pd.concat([df, dup_com], ignore_index=True)

    # ── Noise: variación monto ±1.5% + RUT variante (por tx_id, libro-side) ──
    noise_idx_actual = df.index[df["tx_id"].isin(noise_tx)].tolist()
    for i in noise_idx_actual:
        for col in ["Debe (CLP)", "Haber (CLP)"]:
            val = df.at[i, col]
            if pd.notna(val) and val != 0:
                df.at[i, col] = _variar_monto_con_cap(float(val))
        df.at[i, "RUT Auxiliar"] = _variar_rut(str(df.at[i, "RUT Auxiliar"]))

    # ── Noise: glosa typo (primera mitad) / ref truncada (segunda mitad) por tx_id ──
    glosa_tx = _split_indices(noise_tx, 2)[0]
    ref_tx   = _split_indices(noise_tx, 2)[1]
    for tx in glosa_tx:
        i = _idx_de(tx)
        if i is not None:
            df.at[i, "Glosa Contable"] = _variar_descripcion(str(df.at[i, "Glosa Contable"]))
    for tx in ref_tx:
        i = _idx_de(tx)
        if i is not None:
            df.at[i, "Nº Referencia"] = _truncar_referencia(str(df.at[i, "Nº Referencia"]))

    # ── Noise: fechas envejecidas (mapa_env — libro-side) ──
    tx_to_idx = {df.at[i, "tx_id"]: i for i in df.index}
    for tx_id, fecha_str in mapa_env.items():
        if tx_id in tx_to_idx:
            df.at[tx_to_idx[tx_id], "Fecha Contable"] = fecha_str

    # ── Anomalias: split tx_id-keyed en 3 sub-tipos (ADR-4) ──
    if anom_tx:
        splits = _split_indices(anom_tx, 3)
        dup_tx_ids   = set(splits[0])
        grave_tx_ids = set(splits[1])
        falt_tx_ids  = set(splits[2])

        # Duplicado exacto (mismos tx_ids que cartola → coherencia cross-view)
        dup_rows = df[df["tx_id"].isin(dup_tx_ids)].copy()
        if not dup_rows.empty:
            df = pd.concat([df, dup_rows], ignore_index=True)

        # Monto grave: fuera del ±1.5% tolerancia
        for i in df.index[df["tx_id"].isin(grave_tx_ids)].tolist():
            for col in ["Haber (CLP)", "Debe (CLP)"]:
                val = df.at[i, col]
                if pd.notna(val) and val > 0:
                    base = float(val)
                    # Alternancia par→lognormal / impar→transposición
                    if i % 2 == 0:
                        nuevo = float(_monto_lognormal(str(df.at[i, "Código Transacción"])[:3].lower()))
                    else:
                        nuevo = float(_transponer_digitos(base))
                    # Garantizar divergencia grave: si por azar quedó dentro de
                    # ±1.5% (p.ej. transposición de ceros finales por el redondeo
                    # a centenas), forzar un error de monto inequívoco (+30%).
                    if base and abs(nuevo - base) / base <= ERROR_RATES["variacion_monto_pct"]:
                        nuevo = round(base * 1.30, -2)
                    df.at[i, col] = nuevo
                    break

        # Registros faltantes: DROP de libro (cartola los mantiene)
        falt_indices = df.index[df["tx_id"].isin(falt_tx_ids)].tolist()
        if falt_indices:
            df = df.drop(index=falt_indices).reset_index(drop=True)

    return df