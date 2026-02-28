# Datasets Sintéticos Bancarios Chilenos

Genera dos archivos Excel con transacciones bancarias sintéticas en contexto chileno, con **errores intencionales** para pruebas de conciliación bancaria y auditoría.

> ⚠️ Todos los datos son 100% sintéticos. No contienen información bancaria real.

## Estructura

```
Datasets Claude/
├── data/output/                    ← Excel generados aquí
│   ├── cartola_bancaria.xlsx
│   └── libro_auxiliar.xlsx
├── scripts/
│   ├── 1_generate_datasets.py     ← Script principal
│   └── config.py                  ← Configuración
├── utils/
│   └── generators.py              ← Lógica de generación
├── requirements.txt
└── README.md
```

## Instalación

```bash
pip install -r requirements.txt
```

## Uso

```bash
python scripts/1_generate_datasets.py
```

## Datasets generados

### cartola_bancaria.xlsx
Estado de cuenta bancario externo con campos: Fecha Operación, Fecha Valor, Glosa, RUT Origen/Destino, Cargos (CLP), Abonos (CLP), Saldo Disponible, Nº Documento, Banco/Institución.

### libro_auxiliar.xlsx
Registro contable interno (ERP) con campos: Fecha Contable, Nº Comprobante (EG-XXXX / IN-XXXX), RUT Auxiliar, Glosa Contable, Debe (CLP), Haber (CLP), Saldo, Código Transacción, Nº Referencia.

## Tipos de operación

El script genera transacciones representativas del sistema bancario chileno:

| Tipo | Glosa cartola (ejemplo) | Glosa libro (ejemplo) |
|------|-------------------------|-----------------------|
| TEF enviada/recibida | `TEF Recibida de Juan Pérez` | `Pago Factura 4521 Proveedor X` |
| PAC | `PAC Enel` | `Pago Automático Servicio Básico` |
| Giro ATM | `Giro ATM` | `Retiro Efectivo ATM` |
| Contribuciones | `Pago Contribuciones TGR` | `Pago Contribuciones Período` |
| Honorarios | `Pago Honorarios María González` | `Honorarios Neto Factura 3820` |
| Comisión banco | `Cobro Comisión Mantenimiento` | `Gasto Financiero Comisión Bancaria` |

## Errores intencionales

### Nivel 1 — Registro y formato (control interno bajo)

| Error | Alcance |
|-------|---------|
| Desfase de fechas ±1-3 días | ~30% filas |
| Cut-off de mes (30/31 → 01/02 del siguiente) | Últimos 2 días de cada mes |
| RUT con formato variable (12.345.678-9 / 12345678-9 / 123456789) | ~40-50% filas |
| Referencias incompletas / truncadas | ~8-10% filas |
| Glosas truncadas | ~4-5% filas |

### Nivel 2 — Materialidad y corte (riesgo de auditoría)

| Error | Alcance |
|-------|---------|
| Variación de montos ±1.5% con techo de $5.000 | ~15% filas (libro) |
| Error de transposición de dígitos si supera el techo | Incluido en variación |
| Honorarios: libro registra valor neto (retención 13.75%), cartola muestra bruto | Todas las filas HON |
| Campos vacíos | ~5% por columna |
| Variación de formato (mayúsculas, acentos, espacios) | ~20% filas |

### Nivel 3 — Estructurales (vulnerabilidades)

| Error | Alcance |
|-------|---------|
| Many-to-One: 1 depósito en cartola = 3-4 facturas individuales en libro | 3 grupos |
| Duplicado de comisiones bancarias en libro | ~30% de registros COM |
| Cheques girados y no cobrados (en libro, sin correlato en cartola) | 1-2 filas eliminadas |
| NULL en Nº Referencia (fuerza matching por monto + fecha) | ~3% filas |
| NULL en montos | ~3% por columna |
| Reordenamiento aleatorio | 100% dataset |

## Configuración

Edita `scripts/config.py` para ajustar:

```python
N_TRANSACCIONES      = 1000       # cantidad de filas
MONTO_MIN            = 5_000      # mínimo CLP (comisiones)
MONTO_MAX            = 50_000_000 # máximo CLP (pagos de capital)
SALDO_INICIAL        = 10_000_000
FECHA_INICIO         = "2024-01-01"
FECHA_FIN            = "2024-12-31"
RETENCION_HONORARIOS = 0.1375     # 13.75%

ERROR_RATES = {
    "desfase_dias":        (1, 3),
    "variacion_monto_pct": 0.015,
    "variacion_monto_cap": 5_000,
    "duplicados":          0.025,
    ...
}
```

## Dependencias

```
pandas
openpyxl
numpy
```