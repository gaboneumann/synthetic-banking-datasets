# Datasets Sintéticos Bancarios Chilenos

Genera dos archivos Excel con transacciones bancarias sintéticas en contexto chileno, con **errores intencionales** para pruebas de reconciliación y calidad de datos.

## Estructura

```
Datasets Claude/
├── data/output/                    ← Excel generados aquí
│   ├── cartola_personal.xlsx
│   └── libro_banco.xlsx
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

### cartola_personal.xlsx
Estado de cuenta bancario con campos: Fecha Operación, Descripción, Cargo, Abono, Saldo Disponible, Referencia Interna, Número Cheque, Banco/Institución.

### libro_banco.xlsx
Registro contable del banco con campos: Fecha Contable, Fecha Valor, Descripción, Monto Débito, Monto Crédito, Balance Corriente, Código Transacción, Número Referencia.

## Errores intencionales

| Nivel       | Error                              | Alcance          |
|-------------|-------------------------------------|------------------|
| Básico      | Desfase de fechas ±1-3 días        | ~30% filas       |
| Básico      | Variación de montos ±2%            | ~15% filas (libro)|
| Básico      | Referencias incompletas            | ~8-10% filas     |
| Básico      | Descripciones truncadas            | ~4-5% filas      |
| Intermedio  | Registros duplicados               | ~2.5% filas      |
| Intermedio  | Campos vacíos                      | ~5% por columna  |
| Intermedio  | Variación de formato               | ~20% filas       |
| Completo    | Valores NULL en montos             | ~3% por columna  |
| Completo    | Registros faltantes                | 1-2 filas (libro)|
| Completo    | Reordenamiento aleatorio           | 100% dataset     |

## Configuración

Edita `scripts/config.py` para ajustar:
- `N_TRANSACCIONES`: cantidad de filas (default: 1000)
- `MONTO_MIN` / `MONTO_MAX`: rango de montos CLP
- `SALDO_INICIAL`: saldo de partida
- `FECHA_INICIO` / `FECHA_FIN`: período del dataset
- `ERROR_RATES`: tasas de cada tipo de error