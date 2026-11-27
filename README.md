# Historial de precios de vuelos

Consulta dos veces al día (3 a.m. y 3 p.m. hora CDMX) el precio más bajo en Google Flights (vía SerpApi) para las rutas de `rutas.json`, guarda cada consulta en `docs/historial.csv` y publica una gráfica en GitHub Pages.

Envía un correo cuando una ruta rompe su mínimo histórico **y** está por debajo de su `precio_meta`.

## Configuración (Settings → Secrets and variables → Actions)
| Secreto | Qué es |
|---|---|
| `SERPAPI_KEY` | Clave de serpapi.com |
| `SMTP_USER` | Tu Gmail que envía la alerta |
| `SMTP_PASS` | Contraseña de aplicación de Gmail |
| `ALERTA_CORREO` | Correo que recibe la alerta |

Para cambiar rutas, fechas o precio meta, edita `rutas.json`.
Para una consulta inmediata: pestaña Actions → "Consultar precios" → Run workflow.
