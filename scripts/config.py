"""
config.py — Configuración y constantes del proyecto.
"""
from pathlib import Path

# ─── Rutas ────────────────────────────────────────────────────────────────────
BASE_DIR   = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / "data" / "output"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# ─── Volumen ──────────────────────────────────────────────────────────────────
N_TRANSACCIONES = 1000

# ─── Rango de fechas (año 2024) ───────────────────────────────────────────────
FECHA_INICIO = "2024-01-01"
FECHA_FIN    = "2024-12-31"

# ─── Montos CLP ───────────────────────────────────────────────────────────────
MONTO_MIN = 50_000
MONTO_MAX = 10_000_000

# Saldo inicial de la cuenta
SALDO_INICIAL = 5_000_000

# ─── Bancos chilenos ──────────────────────────────────────────────────────────
BANCOS = [
    "Banco de Chile",
    "Banco Santander",
    "BancoEstado",
    "Banco BCI",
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

# ─── Nombres chilenos para transferencias ─────────────────────────────────────
NOMBRES_CHILENOS = [
    "Juan Pérez", "María González", "Carlos Muñoz", "Ana Rodríguez",
    "Luis Fernández", "Claudia Soto", "Roberto Jiménez", "Patricia López",
    "Alejandro Castro", "Valentina Morales", "Felipe Rojas", "Camila Torres",
    "Diego Vargas", "Natalia Reyes", "Sebastián Flores", "Daniela Herrera",
    "Andrés Contreras", "Bárbara Pizarro", "Cristóbal Ríos", "Javiera Mendoza",
]

# ─── Distribución de tipos de operación ──────────────────────────────────────
# (tipo, peso_relativo)
TIPOS_OPERACION = {
    "transferencia_out": 0.22,
    "transferencia_in":  0.18,
    "deposito":          0.08,
    "retiro":            0.07,
    "pago_luz":          0.05,
    "pago_agua":         0.04,
    "pago_gas":          0.03,
    "pago_internet":     0.05,
    "pago_celular":      0.04,
    "compra_pos":        0.16,
    "sueldo":            0.05,
    "pago_comercio_elec":0.03,
}

# ─── Tasas de error ───────────────────────────────────────────────────────────
ERROR_RATES = {
    "desfase_dias":       (1, 3),    # min/max días de desfase
    "variacion_monto":    0.02,      # ±2%
    "duplicados":         0.025,     # 2.5% de transacciones duplicadas
    "campos_vacios":      0.05,      # 5% de campos vacíos
    "valores_null":       0.03,      # 3% NULL completo
    "registros_faltantes":(1, 2),    # 1-2 registros ausentes
}

# ─── Archivos de salida ───────────────────────────────────────────────────────
ARCHIVO_CARTOLA = OUTPUT_DIR / "cartola_personal.xlsx"
ARCHIVO_LIBRO   = OUTPUT_DIR / "libro_banco.xlsx"