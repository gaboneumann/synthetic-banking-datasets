"""
oracle.py — Motor de clasificación independiente + dataset curado para
validar el Escenario 1 (oracle) de conciliador_bancario.

No importa código de conciliador_bancario (acoplamiento cruzado entre
repos rompería el propósito de un test oracle: la verdad esperada debe
derivarse de forma independiente, no ejecutando el propio código bajo
prueba). Los umbrales y la jerarquía de reglas fueron leídos y confirmados
por el usuario contra conciliador_bancario/config/config.py (líneas 59-64,
82-84) y conciliador_bancario/conciliation/{rules,matcher,matcher_diagnostics,
classifier}.py, y se reimplementan aquí como funciones puras propias.

Hallazgo relevante para el diseño de los casos 3a y 3c (documentado en
Engram): en el matcher real, la fecha NUNCA descarta un candidato — solo
degrada la certeza (Exacto→Sugerido). Un candidato con RUT+monto (o
RUT+ratio IVA) coincidente SIEMPRE hace match, sin importar cuán lejos
esté la fecha. Por lo tanto, "fecha fuera de rango" y "posible IVA sin
match real" solo ocurren cuando el candidato del libro ya fue consumido
por OTRA fila de cartola con el mismo RUT (colisión many-to-one), no por
una fecha lejana en aislamiento. Los casos 3a y 3c se construyen aquí como
pares "ladrón/víctima" para reproducir esa condición real.
"""
from __future__ import annotations

import random
from dataclasses import dataclass

import pandas as pd

from utils.generators import (
    _generar_rut_base,
    _formatear_rut,
    _referencia,
    _glosa_cartola,
    _glosa_libro,
    _numero_comprobante,
    _codigo_transaccion,
)
from scripts.config import BANCOS

# ─── Umbrales (conciliador_bancario/config/config.py L59-64, 82-84) ───────────
TOLERANCIA_MONTO_PCT     = 0.02
TOLERANCIA_MONTO_ABS_MAX = 5_000
TOLERANCIA_DIAS          = 5
TOLERANCIA_REFERENCIA    = 6
FACTOR_IVA                = 1.19
TOLERANCIA_IVA            = 0.01
ANTIGUEDAD_VIGENTE       = 30
ANTIGUEDAD_OBSERVACION   = 90

CERTEZA_EXACTO   = "Exacto"
CERTEZA_SUGERIDO = "Sugerido"
CERTEZA_MANUAL   = "Manual"

FLAG_PARTIDA_CONCILIACION = "Partida en Conciliación"
FLAG_IVA                  = "Posible Neto vs Bruto (×1.19)"

MOTIVO_FECHA_FUERA_RANGO   = "Monto coincide pero fecha fuera de rango"
MOTIVO_MONTO_NO_ENCONTRADO = "Fecha coincide pero monto no encontrado"
MOTIVO_POSIBLE_IVA         = "Posible Neto vs Bruto (×1.19)"
MOTIVO_AUSENTE_EN_LIBRO    = "Transacción ausente en libro auxiliar"

HOY = pd.Timestamp.today().normalize()


# ─── Reglas puras (mirror de conciliation/rules.py) ────────────────────────────

def _montos_coinciden(a: float, b: float) -> bool:
    if pd.isna(a) or pd.isna(b):
        return False
    if a == 0 and b == 0:
        return True
    if a == 0 or b == 0:
        return False
    tol = min(abs(a) * TOLERANCIA_MONTO_PCT, TOLERANCIA_MONTO_ABS_MAX)
    return abs(a - b) <= tol


def _fechas_coinciden(fa: pd.Timestamp, fb: pd.Timestamp) -> bool:
    if pd.isna(fa) or pd.isna(fb):
        return False
    return abs((fa - fb).days) <= TOLERANCIA_DIAS


def _mismo_mes(fa: pd.Timestamp, fb: pd.Timestamp) -> bool:
    return fa.year == fb.year and fa.month == fb.month


def _detectar_iva(a: float, b: float) -> bool:
    if not a or not b:
        return False
    ratio = abs(a) / abs(b)
    return (
        abs(ratio - FACTOR_IVA) <= TOLERANCIA_IVA
        or abs(1 / ratio - FACTOR_IVA) <= TOLERANCIA_IVA
    )


def _referencias_coinciden(ra: str, rb: str) -> bool:
    if not ra or not rb:
        return False
    return ra[:TOLERANCIA_REFERENCIA] == rb[:TOLERANCIA_REFERENCIA]


def _cuerpo_rut(rut: str) -> str:
    return rut.replace(".", "").split("-")[0]


def _fecha_cercana_mismo_mes(base: pd.Timestamp, delta_dias: int) -> pd.Timestamp:
    """delta_dias > 0. Si sumar cruza de mes, resta en su lugar (garantiza mismo mes)."""
    candidata = base + pd.Timedelta(days=delta_dias)
    if candidata.month != base.month:
        candidata = base - pd.Timedelta(days=delta_dias)
    return candidata


# ─── Motor de matching (mirror de matcher.py + matcher_diagnostics.py) ────────

def _evaluar_candidato(fila_c: dict, fila_l: dict) -> dict | None:
    if _cuerpo_rut(fila_c["rut"]) != _cuerpo_rut(fila_l["rut"]):
        return None

    # certeza_rut: el original (ruts_coinciden) da "exacto" solo si AMBOS lados
    # traen DV, "sugerido" si a alguno le falta. Este dataset siempre construye
    # RUTs con DV en ambos lados (formato=0, ver _nuevo_rut) — no es una
    # dimensión que se esté testeando aquí — así que certeza_rut es
    # provably "exacto" en todo momento. Se asserta en vez de recalcular la
    # detección de DV completa, para no reimplementar una rama que este
    # dataset nunca ejercita.
    assert "-" in fila_c["rut"] and "-" in fila_l["rut"], (
        "certeza_rut asumido Exacto pero falta DV en algún RUT — "
        "revisar _evaluar_candidato si se agregan RUTs sin DV al dataset."
    )
    certeza_rut = CERTEZA_EXACTO

    flag_iva = ""
    monto_c, monto_l = fila_c["monto"], fila_l["monto"]

    if _montos_coinciden(monto_c, monto_l):
        certeza_monto = CERTEZA_EXACTO if abs(monto_c - monto_l) == 0 else CERTEZA_SUGERIDO
    elif _detectar_iva(monto_c, monto_l):
        certeza_monto = CERTEZA_SUGERIDO
        flag_iva = FLAG_IVA
    else:
        return None

    fecha_valor, fecha_contable = fila_c["fecha_valor"], fila_l["fecha_contable"]
    mismo_mes_flag = _mismo_mes(fecha_valor, fecha_contable)
    dentro_rango   = _fechas_coinciden(fecha_valor, fecha_contable)

    flag_conciliacion = ""
    if not mismo_mes_flag:
        flag_conciliacion = FLAG_PARTIDA_CONCILIACION
        certeza_fecha = CERTEZA_SUGERIDO
    elif not dentro_rango:
        certeza_fecha = CERTEZA_SUGERIDO
    else:
        certeza_fecha = CERTEZA_EXACTO

    certeza_final = (
        CERTEZA_SUGERIDO
        if CERTEZA_SUGERIDO in (certeza_rut, certeza_monto, certeza_fecha)
        else CERTEZA_EXACTO
    )

    ref_ok = _referencias_coinciden(fila_c["nro_documento"], fila_l["nro_referencia"])
    partes = ["RUT", "Monto", "Fecha"]
    if ref_ok:
        partes.append("Referencia")
    if flag_iva:
        partes.append("IVA ×1.19")

    return {
        "certeza": certeza_final,
        "flag_conciliacion": flag_conciliacion,
        "flag_iva": flag_iva,
        "regla_aplicada": " + ".join(partes),
        "diff_monto": abs(monto_c - monto_l),
        "diff_dias": abs((fecha_valor - fecha_contable).days),
    }


def _diagnosticar_sin_match(fila_c: dict, libro_rows: list[dict]) -> tuple[str, dict | None, str]:
    cuerpo_c = _cuerpo_rut(fila_c["rut"])
    bucket = [l for l in libro_rows if _cuerpo_rut(l["rut"]) == cuerpo_c]

    for l in bucket:
        if _montos_coinciden(fila_c["monto"], l["monto"]):
            return MOTIVO_FECHA_FUERA_RANGO, l, ""
        if _detectar_iva(fila_c["monto"], l["monto"]):
            return MOTIVO_POSIBLE_IVA, l, FLAG_IVA
    for l in bucket:
        if _fechas_coinciden(fila_c["fecha_valor"], l["fecha_contable"]):
            return MOTIVO_MONTO_NO_ENCONTRADO, l, ""

    for l in libro_rows:
        if _montos_coinciden(fila_c["monto"], l["monto"]):
            return MOTIVO_FECHA_FUERA_RANGO, l, ""
    for l in libro_rows:
        if _fechas_coinciden(fila_c["fecha_valor"], l["fecha_contable"]):
            return MOTIVO_MONTO_NO_ENCONTRADO, l, ""

    return MOTIVO_AUSENTE_EN_LIBRO, None, ""


def hacer_matching_oracle(cartola_rows: list[dict], libro_rows: list[dict]) -> list[dict]:
    """Reimplementación fiel de hacer_matching(): jerarquía RUT→Monto→Fecha,
    primer candidato disponible en orden de archivo gana, consumo por índice."""
    indices_disponibles = set(range(len(libro_rows)))
    resultados = []

    for fila_c in cartola_rows:
        match_idx = None
        resultado_match = None
        cuerpo_c = _cuerpo_rut(fila_c["rut"])

        for idx_l in indices_disponibles:
            fila_l = libro_rows[idx_l]
            if _cuerpo_rut(fila_l["rut"]) != cuerpo_c:
                continue
            evaluacion = _evaluar_candidato(fila_c, fila_l)
            if evaluacion is not None:
                match_idx = idx_l
                resultado_match = evaluacion
                break

        if match_idx is not None:
            indices_disponibles.discard(match_idx)
            resultados.append({
                "tx_oracle_id": fila_c["tx_oracle_id"],
                "idx_libro": match_idx,
                "tipo_match": resultado_match["certeza"],
                "certeza": resultado_match["certeza"],
                "motivo": None,
                "flag_conciliacion": resultado_match["flag_conciliacion"],
                "flag_iva": resultado_match["flag_iva"],
                "regla_aplicada": resultado_match["regla_aplicada"],
                "diff_monto": resultado_match["diff_monto"],
                "diff_dias": resultado_match["diff_dias"],
                "libro_cercano": None,
            })
        else:
            motivo, libro_cercano, flag_iva = _diagnosticar_sin_match(fila_c, libro_rows)
            resultados.append({
                "tx_oracle_id": fila_c["tx_oracle_id"],
                "idx_libro": None,
                "tipo_match": CERTEZA_MANUAL,
                "certeza": CERTEZA_MANUAL,
                "motivo": motivo,
                "flag_conciliacion": "",
                "flag_iva": flag_iva,
                "regla_aplicada": "",
                "diff_monto": None,
                "diff_dias": None,
                "libro_cercano": libro_cercano,
            })

    return resultados


# ─── Clasificación (mirror de classifier.py) ───────────────────────────────────

def _calcular_tramo(dias: int) -> str:
    if dias < ANTIGUEDAD_VIGENTE:
        return "Vigente"
    elif dias <= ANTIGUEDAD_OBSERVACION:
        return "En Observación"
    else:
        return "Crítico"


def _calcular_accion(tipo_match: str, flag_iva: str, flag_conciliacion: str, motivo: str | None) -> str:
    if flag_iva:
        return "Revisar IVA — posible neto vs bruto"
    if flag_conciliacion:
        return "Partida en Conciliación — verificar cierre de mes"
    if tipo_match == CERTEZA_EXACTO:
        return "Aprobado — sin acción requerida"
    if tipo_match == CERTEZA_SUGERIDO:
        return "Revisar y aprobar match manualmente"
    mapa = {
        MOTIVO_FECHA_FUERA_RANGO:   "Revisar fecha — monto OK, desfase > 5 días",
        MOTIVO_MONTO_NO_ENCONTRADO: "Revisar monto — fecha OK, sin coincidencia",
        MOTIVO_POSIBLE_IVA:         "Verificar IVA — posible neto vs bruto",
        MOTIVO_AUSENTE_EN_LIBRO:    "Ausente en libro — verificar omisión",
    }
    return mapa.get(motivo, "Revisar manualmente") if motivo else "Revisar manualmente"


# ─── Construcción de RUTs y fechas auxiliares ──────────────────────────────────

def _nuevo_rut() -> str:
    numero, dv = _generar_rut_base()
    return _formatear_rut(numero, dv, formato=0)


def _dias_atras(n: int) -> pd.Timestamp:
    return HOY - pd.Timedelta(days=n)


@dataclass
class FilaCartola:
    tx_oracle_id: str
    caso_obligatorio: str
    rut: str
    fecha_operacion: pd.Timestamp
    fecha_valor: pd.Timestamp
    monto_abs: float
    egreso: bool
    glosa: str
    nro_documento: str
    banco: str
    notas: str = ""

    @property
    def monto(self) -> float:
        return -self.monto_abs if self.egreso else self.monto_abs


@dataclass
class FilaLibro:
    tx_oracle_id: str
    rut: str
    fecha_contable: pd.Timestamp
    monto_abs: float
    egreso: bool
    glosa: str
    nro_referencia: str
    nro_comprobante: str
    codigo_tx: str

    @property
    def monto(self) -> float:
        return -self.monto_abs if self.egreso else self.monto_abs


def construir_dataset_oracle() -> tuple[list[FilaCartola], list[FilaLibro]]:
    """
    Construye el set curado. El ORDEN de las filas de cartola es
    semánticamente significativo (determina qué fila consume qué
    candidato del libro en colisiones many-to-one) — no reordenar.
    """
    cartola: list[FilaCartola] = []
    libro: list[FilaLibro] = []
    contador = [0]

    def _next_id(prefijo: str) -> str:
        contador[0] += 1
        return f"{prefijo}{contador[0]:02d}"

    def _par_exacto(offset_dias: int, monto: float, tipo: str, caso: str, notas: str = "") -> str:
        """Crea un par cartola+libro que hace match Exacto limpio. Retorna el RUT usado."""
        rut = _nuevo_rut()
        fecha = _dias_atras(offset_dias)
        ref = _referencia()
        cid = _next_id("C")
        lid = _next_id("L")
        cartola.append(FilaCartola(
            tx_oracle_id=cid, caso_obligatorio=caso, rut=rut,
            fecha_operacion=fecha, fecha_valor=fecha, monto_abs=monto, egreso=True,
            glosa=_glosa_cartola(tipo), nro_documento=ref,
            banco=random.choice(BANCOS), notas=notas,
        ))
        libro.append(FilaLibro(
            tx_oracle_id=lid, rut=rut, fecha_contable=fecha, monto_abs=monto, egreso=True,
            glosa=_glosa_libro(tipo), nro_referencia=ref,
            nro_comprobante=_numero_comprobante(tipo, contador[0]),
            codigo_tx=_codigo_transaccion(tipo),
        ))
        return rut

    # ── Filler: 7 pares happy-path Exacto, sin relación con ningún caso ──
    fillers = [
        (5,   250_000,   "tef_out"),
        (8,   450_000,   "compra_pos"),
        (20,  90_000,    "pago_luz"),
        (35,  1_750_000, "tef_in"),
        (45,  620_000,   "giro_atm"),
        (115, 3_200_000, "deposito"),
        (130, 175_000,   "pac"),
    ]
    for offset, monto, tipo in fillers:
        _par_exacto(offset, monto, tipo, caso="filler")

    # ── Caso 1: Partida en Conciliación (mismo monto, meses distintos, matched Sugerido) ──
    ancla_mes = (HOY - pd.DateOffset(months=2)).to_period("M").to_timestamp(how="end").normalize()
    fecha_valor_c1 = ancla_mes                      # último día del mes ancla
    fecha_contable_c1 = ancla_mes + pd.Timedelta(days=2)  # 2º día del mes siguiente
    rut_c1 = _nuevo_rut()
    ref_c1 = _referencia()
    cid, lid = _next_id("C"), _next_id("L")
    cartola.append(FilaCartola(
        tx_oracle_id=cid, caso_obligatorio="caso_1_partida_conciliacion", rut=rut_c1,
        fecha_operacion=fecha_valor_c1, fecha_valor=fecha_valor_c1,
        monto_abs=2_345_000, egreso=True, glosa=_glosa_cartola("tef_out"),
        nro_documento=ref_c1, banco=random.choice(BANCOS),
        notas="Mismo monto exacto; el único desfase es fecha_valor vs fecha_contable cruzando fin de mes.",
    ))
    libro.append(FilaLibro(
        tx_oracle_id=lid, rut=rut_c1, fecha_contable=fecha_contable_c1,
        monto_abs=2_345_000, egreso=True, glosa=_glosa_libro("tef_out"),
        nro_referencia=ref_c1, nro_comprobante=_numero_comprobante("tef_out", contador[0]),
        codigo_tx=_codigo_transaccion("tef_out"),
    ))

    # ── Caso 3a: ladrón (Exacto, tramo Vigente) + víctima (Manual, motivo fecha) ──
    rut_3a = _nuevo_rut()
    fecha_l3a = _dias_atras(12)
    ref_3a_thief = _referencia()
    cid_thief, lid_3a = _next_id("C"), _next_id("L")
    cartola.append(FilaCartola(
        tx_oracle_id=cid_thief, caso_obligatorio="filler", rut=rut_3a,
        fecha_operacion=fecha_l3a, fecha_valor=fecha_l3a,
        monto_abs=1_000_000, egreso=True, glosa=_glosa_cartola("tef_out"),
        nro_documento=ref_3a_thief, banco=random.choice(BANCOS),
        notas=("Consume el único candidato del libro para este RUT (match Exacto). "
               "También sirve como demostración de tramo Vigente."),
    ))
    libro.append(FilaLibro(
        tx_oracle_id=lid_3a, rut=rut_3a, fecha_contable=fecha_l3a,
        monto_abs=1_000_000, egreso=True, glosa=_glosa_libro("tef_out"),
        nro_referencia=ref_3a_thief, nro_comprobante=_numero_comprobante("tef_out", contador[0]),
        codigo_tx=_codigo_transaccion("tef_out"),
    ))
    cid_victim = _next_id("C")
    fecha_victima_3a = _dias_atras(70)
    cartola.append(FilaCartola(
        tx_oracle_id=cid_victim, caso_obligatorio="caso_3a_fecha_fuera_rango", rut=rut_3a,
        fecha_operacion=fecha_victima_3a, fecha_valor=fecha_victima_3a,
        monto_abs=1_000_000, egreso=True, glosa=_glosa_cartola("tef_out"),
        nro_documento=_referencia(), banco=random.choice(BANCOS),
        notas=(f"RUT+monto coinciden con {lid_3a}, pero ese candidato ya fue consumido por "
               f"{cid_thief} (procesada antes). El motivo real es 'candidato exhausto', "
               "que el diagnóstico del conciliador reporta como fecha fuera de rango — "
               "el matcher real NO descarta candidatos por fecha en ningún caso."),
    ))

    # ── Caso 3b: RUT+fecha coinciden, monto no encontrado (aislado, tramo Observación) ──
    rut_3b = _nuevo_rut()
    fecha_l3b = _dias_atras(55)
    cid_3b, lid_3b = _next_id("C"), _next_id("L")
    fecha_c3b = _fecha_cercana_mismo_mes(fecha_l3b, 2)
    libro.append(FilaLibro(
        tx_oracle_id=lid_3b, rut=rut_3b, fecha_contable=fecha_l3b,
        monto_abs=800_000, egreso=True, glosa=_glosa_libro("tef_out"),
        nro_referencia=_referencia(), nro_comprobante=_numero_comprobante("tef_out", contador[0]),
        codigo_tx=_codigo_transaccion("tef_out"),
    ))
    cartola.append(FilaCartola(
        tx_oracle_id=cid_3b, caso_obligatorio="caso_3b_monto_no_encontrado", rut=rut_3b,
        fecha_operacion=fecha_c3b, fecha_valor=fecha_c3b,
        monto_abs=333_333, egreso=True, glosa=_glosa_cartola("tef_out"),
        nro_documento=_referencia(), banco=random.choice(BANCOS),
        notas="Monto muy distinto (no coincide ni por tolerancia ni por ratio IVA); fecha a 2 días del libro.",
    ))

    # ── Caso 2 (thief, matched Sugerido+IVA, tramo Crítico) + Caso 3c (victim, Manual) ──
    rut_23c = _nuevo_rut()
    fecha_l23c = _dias_atras(152)
    ref_thief_23c = _referencia()
    lid_23c = _next_id("L")
    libro.append(FilaLibro(
        tx_oracle_id=lid_23c, rut=rut_23c, fecha_contable=fecha_l23c,
        monto_abs=1_190_000, egreso=True, glosa="Honorarios Bruto (con IVA)",
        nro_referencia=ref_thief_23c, nro_comprobante=_numero_comprobante("honorarios", contador[0]),
        codigo_tx=_codigo_transaccion("honorarios"),
    ))
    cid_2_thief = _next_id("C")
    fecha_c2 = _fecha_cercana_mismo_mes(fecha_l23c, 2)
    cartola.append(FilaCartola(
        tx_oracle_id=cid_2_thief, caso_obligatorio="caso_2_neto_vs_bruto", rut=rut_23c,
        fecha_operacion=fecha_c2, fecha_valor=fecha_c2,
        monto_abs=1_000_000, egreso=True, glosa=_glosa_cartola("honorarios"),
        nro_documento=ref_thief_23c, banco=random.choice(BANCOS),
        notas=(f"monto_libro ({lid_23c}) = monto_cartola × 1.19 exacto (neto vs bruto). "
               "Consume el único candidato del libro para este RUT; también demuestra tramo Crítico."),
    ))
    cid_3c_victim = _next_id("C")
    fecha_victima_3c = _dias_atras(160)
    cartola.append(FilaCartola(
        tx_oracle_id=cid_3c_victim, caso_obligatorio="caso_3c_iva_sin_match", rut=rut_23c,
        fecha_operacion=fecha_victima_3c, fecha_valor=fecha_victima_3c,
        monto_abs=1_000_000, egreso=True, glosa=_glosa_cartola("honorarios"),
        nro_documento=_referencia(), banco=random.choice(BANCOS),
        notas=(f"Ratio ×1.19 contra el mismo candidato que {cid_2_thief} ya consumió — "
               "sin candidato disponible, el diagnóstico reporta 'Posible Neto vs Bruto' sin match real."),
    ))

    # ── Caso 3d: sin ningún candidato en el libro (RUT ausente por completo) ──
    rut_3d = _nuevo_rut()
    fecha_3d = _dias_atras(100)
    cid_3d = _next_id("C")
    cartola.append(FilaCartola(
        tx_oracle_id=cid_3d, caso_obligatorio="caso_3d_ausente_en_libro", rut=rut_3d,
        fecha_operacion=fecha_3d, fecha_valor=fecha_3d,
        monto_abs=4_321_555, egreso=True, glosa=_glosa_cartola("tef_out"),
        nro_documento=_referencia(), banco=random.choice(BANCOS),
        notas="RUT no existe en el libro; monto y fecha tampoco coinciden con ninguna fila (fallback global).",
    ))

    return cartola, libro


def verificar_dataset_oracle(cartola: list[FilaCartola], libro: list[FilaLibro]) -> pd.DataFrame:
    """
    Corre el motor de matching sobre las filas construidas y arma el
    DataFrame de clasificación esperada. Lanza AssertionError si algún
    caso obligatorio no produjo el resultado que su construcción pretendía
    — protege contra colisiones accidentales de RUT/monto/fecha.
    """
    cartola_rows = [{
        "tx_oracle_id": c.tx_oracle_id, "rut": c.rut, "monto": c.monto,
        "fecha_valor": c.fecha_valor, "nro_documento": c.nro_documento,
    } for c in cartola]
    libro_rows = [{
        "tx_oracle_id": l.tx_oracle_id, "rut": l.rut, "monto": l.monto,
        "fecha_contable": l.fecha_contable, "nro_referencia": l.nro_referencia,
    } for l in libro]

    resultados = hacer_matching_oracle(cartola_rows, libro_rows)
    resultados_por_id = {r["tx_oracle_id"]: r for r in resultados}

    filas_expected = []
    errores = []

    for c in cartola:
        r = resultados_por_id[c.tx_oracle_id]
        idx_l = r["idx_libro"]
        l = libro[idx_l] if idx_l is not None else None
        l_cercano = r["libro_cercano"]

        dias_antiguedad = (HOY - c.fecha_operacion).days
        tramo = _calcular_tramo(dias_antiguedad)
        accion = _calcular_accion(r["tipo_match"], r["flag_iva"], r["flag_conciliacion"], r["motivo"])

        # ── Aserciones por caso obligatorio ──
        caso = c.caso_obligatorio
        if caso == "filler":
            if r["tipo_match"] != CERTEZA_EXACTO:
                errores.append(f"{c.tx_oracle_id} (filler) esperaba Exacto, obtuvo {r['tipo_match']}")
        elif caso == "caso_1_partida_conciliacion":
            if not (r["tipo_match"] == CERTEZA_SUGERIDO and r["flag_conciliacion"] == FLAG_PARTIDA_CONCILIACION):
                errores.append(f"{c.tx_oracle_id} (caso 1) esperaba Sugerido+flag_conciliacion, obtuvo {r}")
        elif caso == "caso_2_neto_vs_bruto":
            if not (r["tipo_match"] == CERTEZA_SUGERIDO and r["flag_iva"] == FLAG_IVA):
                errores.append(f"{c.tx_oracle_id} (caso 2) esperaba Sugerido+flag_iva, obtuvo {r}")
        elif caso == "caso_3a_fecha_fuera_rango":
            if not (r["tipo_match"] == CERTEZA_MANUAL and r["motivo"] == MOTIVO_FECHA_FUERA_RANGO):
                errores.append(f"{c.tx_oracle_id} (caso 3a) esperaba Manual+{MOTIVO_FECHA_FUERA_RANGO!r}, obtuvo {r}")
        elif caso == "caso_3b_monto_no_encontrado":
            if not (r["tipo_match"] == CERTEZA_MANUAL and r["motivo"] == MOTIVO_MONTO_NO_ENCONTRADO):
                errores.append(f"{c.tx_oracle_id} (caso 3b) esperaba Manual+{MOTIVO_MONTO_NO_ENCONTRADO!r}, obtuvo {r}")
        elif caso == "caso_3c_iva_sin_match":
            if not (r["tipo_match"] == CERTEZA_MANUAL and r["motivo"] == MOTIVO_POSIBLE_IVA):
                errores.append(f"{c.tx_oracle_id} (caso 3c) esperaba Manual+{MOTIVO_POSIBLE_IVA!r}, obtuvo {r}")
        elif caso == "caso_3d_ausente_en_libro":
            if not (r["tipo_match"] == CERTEZA_MANUAL and r["motivo"] == MOTIVO_AUSENTE_EN_LIBRO):
                errores.append(f"{c.tx_oracle_id} (caso 3d) esperaba Manual+{MOTIVO_AUSENTE_EN_LIBRO!r}, obtuvo {r}")

        filas_expected.append({
            "tx_oracle_id":              c.tx_oracle_id,
            "caso_obligatorio":          caso,
            "fecha_operacion_cartola":   c.fecha_operacion,
            "fecha_valor_cartola":       c.fecha_valor,
            "rut_cartola":               c.rut,
            "monto_cartola":             c.monto,
            "nro_documento_cartola":     c.nro_documento,
            "rut_libro_esperado":        l.rut if l else "",
            "monto_libro_esperado":      l.monto if l else None,
            "fecha_contable_libro_esp":  l.fecha_contable if l else None,
            "tipo_match_esperado":       r["tipo_match"],
            "certeza_esperada":          r["certeza"],
            "regla_aplicada_esperada":   r["regla_aplicada"],
            "flag_conciliacion_esperado": r["flag_conciliacion"],
            "flag_iva_esperado":         r["flag_iva"],
            "motivo_esperado":           r["motivo"] or "",
            "diff_monto_esperado":       r["diff_monto"],
            "diff_dias_esperado":        r["diff_dias"],
            "monto_cercano_esperado":    l_cercano["monto"] if l_cercano else None,
            "fecha_cercana_esperada":    l_cercano["fecha_contable"] if l_cercano else None,
            "dias_antiguedad":           dias_antiguedad,
            "tramo_antiguedad_esperado": tramo,
            "accion_recomendada_esperada": accion,
            "notas":                     c.notas,
        })

    if errores:
        raise AssertionError(
            "Auto-verificación del dataset oracle FALLÓ — "
            f"{len(errores)} caso(s) no produjeron el resultado esperado:\n"
            + "\n".join(f"  - {e}" for e in errores)
        )

    return pd.DataFrame(filas_expected)


def construir_y_verificar() -> tuple[list[FilaCartola], list[FilaLibro], pd.DataFrame]:
    cartola, libro = construir_dataset_oracle()
    expected_df = verificar_dataset_oracle(cartola, libro)
    return cartola, libro, expected_df
