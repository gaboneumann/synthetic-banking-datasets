"""
config.py — Configuración y constantes del proyecto.
Versión 2.0 — Nomenclatura profesional bancaria chilena.
"""
from pathlib import Path

# ─── Rutas ────────────────────────────────────────────────────────────────────
BASE_DIR   = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / "data" / "output"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# ─── Volumen ──────────────────────────────────────────────────────────────────
N_TRANSACCIONES = 50  # Testing dataset pequeño para debugging de conciliación
POOL_RUT_SIZE = 300

# ─── Rango de fechas (año 2024) ───────────────────────────────────────────────
FECHA_INICIO = "2024-01-01"
FECHA_FIN    = "2024-12-31"

# ─── Montos CLP ───────────────────────────────────────────────────────────────
MONTO_MIN = 5_000          # comisiones bancarias
MONTO_MAX = 50_000_000     # pagos de capital

# ─── Rangos de Montos por Tipo de Transacción (Distribución Lognormal) ────────
RANGOS_MONTO = {
    "grupo_a": {  # Servicios básicos: luz, agua, gas, internet, celular, PAC
        "min": 15_000,
        "max": 200_000,
        "tipos": ["pago_luz", "pago_agua", "pago_gas", "pago_internet", "pago_celular", "pac"],
        "mu_ln": 10.7,  # ln(47_000 ~mediana)
        "sigma_ln": 0.9,
    },
    "grupo_b": {  # Compras operacionales: POS, e-commerce, contribuciones, giro ATM
        "min": 100_000,
        "max": 2_000_000,
        "tipos": ["compra_pos", "pago_comercio_elec", "contribuciones_tgr", "giro_atm"],
        "mu_ln": 13.0,  # ln(440_000 ~mediana)
        "sigma_ln": 0.95,
    },
    "grupo_c": {  # Transferencias/cobros: TEF, depósito, sueldo, honorarios
        "min": 500_000,
        "max": 5_000_000,
        "tipos": ["tef_out", "tef_in", "deposito", "sueldo", "honorarios"],
        "mu_ln": 13.8,  # ln(1_000_000 ~mediana)
        "sigma_ln": 1.0,
    },
}

# ─── Estrategia de Coincidencia de Montos (Cartola vs Libro) ──────────────────
PROB_MONTO_MATCH = 0.85          # 85% de filas coinciden (con tolerancia ±2%)
TOLERANCIA_MONTO_MATCH = 0.02    # ±2% de tolerancia en filas que coinciden (aligned with matcher)
PROB_DIVERGENT = 0.10            # Ratio: 90% matched, 10% divergent para alcanzar 85-95% match rate

# ─── Inyección de Spikes de Montos Altos ──────────────────────────────────────
MONTO_SPIKE_MIN = 10_000_000
MONTO_SPIKE_MAX = 20_000_000
N_TRANSACCIONES_SPIKE = 2  # Inyectar 2-3 transacciones con montos altos

# Saldo inicial de la cuenta
SALDO_INICIAL = 10_000_000

# ─── Bancos chilenos ──────────────────────────────────────────────────────────
BANCOS = [
    "Banco de Chile",
    "Banco Santander",
    "BancoEstado",
    "Banco BCI",
    "Scotiabank",
    "Banco Falabella",
    "Banco Ripley",
    "Banco Itaú",
    "Banco Security",
    "Banco Consorcio",
    "BICE",
    "Coopeuch",
]

# ─── Empresas de servicios chilenas ──────────────────────────────────────────
EMPRESAS_LUZ   = ["Enel", "CGE", "Saesa", "Frontel", "Chilquinta"]
EMPRESAS_AGUA  = ["Aguas Andinas", "Essbio", "Esval", "Nuevosur", "Aguas Araucanía"]
EMPRESAS_GAS   = ["Metrogas", "Gasco", "Abastible"]
EMPRESAS_INET  = ["Movistar", "Claro", "VTR", "Entel", "GTD", "WOM"]
EMPRESAS_CEL   = ["Entel", "Movistar", "Claro", "WOM", "Virgin Mobile"]
TIENDAS_POS    = [
    "Falabella", "Ripley", "Paris", "H&M", "Zara",
    "Lider", "Jumbo", "Santa Isabel", "Unimarc", "Tottus",
    "Shell", "Copec", "Petrobras", "YPF", "Esso",
    "McDonald's", "Burger King", "KFC", "Domino's", "Subway",
    "Farmacias Cruz Verde", "Farmacias Salcobrand", "Farmacias Ahumada",
]
EMPRESAS_EMPLEADORAS = [
    "Minera BHP", "CODELCO", "Falabella Retail", "Banco de Chile",
    "Entel S.A.", "Latam Airlines", "Cencosud", "ENAP",
    "Colbún S.A.", "Sodimac", "Arauco S.A.", "Ripley Corp",
]

# ─── Proveedores para el libro auxiliar ──────────────────────────────────────
PROVEEDORES = [
    "Proveedor Insumos Norte S.A.",
    "Servicios Corporativos Ltda.",
    "Comercial del Pacífico SpA",
    "Importadora Sur S.A.",
    "Consultora Andina Ltda.",
    "Distribuidora Central S.A.",
    "Mantención Industrial SpA",
    "Logística Transporte S.A.",
    "Seguridad y Vigilancia Ltda.",
    "Cleaning Services SpA",
]

# ─── Nombres chilenos para transferencias ─────────────────────────────────────
NOMBRES_CHILENOS = [
    "Juan Pérez", "María González", "Carlos Muñoz", "Ana Rodríguez",
    "Luis Fernández", "Claudia Soto", "Roberto Jiménez", "Patricia López",
    "Alejandro Castro", "Valentina Morales", "Felipe Rojas", "Camila Torres",
    "Diego Vargas", "Natalia Reyes", "Sebastián Flores", "Daniela Herrera",
    "Andrés Contreras", "Bárbara Pizarro", "Cristóbal Ríos", "Javiera Mendoza",
]

# ─── Distribución de tipos de operación ──────────────────────────────────────
TIPOS_OPERACION = {
    "tef_out":            0.20,   # TEF enviada
    "tef_in":             0.16,   # TEF recibida
    "pac":                0.06,   # PAC (Pago Automático de Cuentas)
    "deposito":           0.07,   # Depósito efectivo/cheque
    "giro_atm":           0.07,   # Giro cajero automático
    "pago_luz":           0.05,
    "pago_agua":          0.03,
    "pago_gas":           0.03,
    "pago_internet":      0.04,
    "pago_celular":       0.04,
    "contribuciones_tgr": 0.02,   # Pago contribuciones TGR
    "compra_pos":         0.13,   # Compra punto de venta
    "sueldo":             0.04,
    "honorarios":         0.03,   # Boleta de honorarios (con retención)
    "comision_banco":     0.02,   # Cobro comisión mantenimiento
    "pago_comercio_elec": 0.01,
}

# ─── Tasas de error ───────────────────────────────────────────────────────────
ERROR_RATES = {
    # Nivel 1
    "desfase_dias":        (1, 3),    # min/max días de desfase general
    "cutoff_dias":         (1, 2),    # días que cruzan fin de mes
    "variacion_monto_pct": 0.015,     # ±1.5%
    "variacion_monto_cap": 5_000,     # techo absoluto de diferencia (si supera → error digitación)
    "rut_formatos":        3,         # número de formatos de RUT posibles
    # Nivel 2
    "duplicados":          0.025,     # 2.5%
    "campos_vacios":       0.05,      # 5%
    "valores_null":        0.03,      # 3%
    # Nivel 3
    "registros_faltantes": (1, 2),    # cheques no cobrados: 1-2 sin correlato en cartola
    "many_to_one_grupos":  3,         # número de grupos many-to-one a generar
}

# ─── Partidas con Desfase de Días ─────────────────────────────────────────────
# Porcentaje de datos con discrepancias de fechas entre cartola y libro
PORCENTAJE_DATOS_CON_DESFASE = 0.50   # 50% de los datos
# Rangos de días posibles (distribución aleatoria)
RANGOS_DESFASE_DIAS = [
    (0, 30),      # 0-30 días
    (31, 60),     # 31-60 días
    (61, 90),     # 61-90 días
    (91, 120),    # 90+ días (máx 120 para evitar valores extremos)
]

# ─── Retención honorarios ─────────────────────────────────────────────────────
RETENCION_HONORARIOS = 0.1375       # 13.75% retención boleta honorarios

# ─── Archivos de salida ───────────────────────────────────────────────────────
ARCHIVO_CARTOLA = OUTPUT_DIR / "cartola_bancaria.xlsx"
ARCHIVO_LIBRO   = OUTPUT_DIR / "libro_auxiliar.xlsx"