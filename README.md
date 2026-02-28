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