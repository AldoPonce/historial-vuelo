"""Consulta precios en Google Flights (vía SerpApi), guarda el historial y avisa por correo.

Variables de entorno:
  SERPAPI_KEY           clave de SerpApi (obligatoria)
  SMTP_USER, SMTP_PASS  cuenta de correo que envía (p. ej. Gmail con contraseña de aplicación)
  ALERTA_CORREO         a quién se envía la alerta
"""
import csv, json, os, smtplib, sys, urllib.parse, urllib.request
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path

RAIZ = Path(__file__).parent
HISTORIAL = RAIZ / "docs" / "historial.csv"  # GitHub Pages publica la carpeta docs/
FALLO_CORREO = False
CAMPOS = ["fecha_consulta", "ruta", "precio", "aerolinea", "escalas", "duracion_min"]


def consultar(ruta, moneda):
    tramos = ruta["tramos"]
    p = {"engine": "google_flights", "currency": moneda, "hl": "es", "gl": "mx",
         "api_key": os.environ["SERPAPI_KEY"]}
    if len(tramos) == 1:
        t = tramos[0]
        p.update(type="2", departure_id=t["de"], arrival_id=t["a"], outbound_date=t["fecha"])
    else:  # multidestino (open-jaw): un solo boleto
        p.update(type="3", multi_city_json=json.dumps(
            [{"departure_id": t["de"], "arrival_id": t["a"], "date": t["fecha"]} for t in tramos]))
    url = "https://serpapi.com/search.json?" + urllib.parse.urlencode(p)
    with urllib.request.urlopen(url, timeout=60) as r:
        datos = json.load(r)
    vuelos = [v for v in datos.get("best_flights", []) + datos.get("other_flights", []) if v.get("price")]
    if not vuelos:
        return None
    v = min(vuelos, key=lambda x: x["price"])
    segs = v.get("flights", [])
    return {"precio": v["price"],
            "aerolinea": " / ".join(sorted({s.get("airline", "?") for s in segs})),
            "escalas": max(len(segs) - 1, 0),
            "duracion_min": v.get("total_duration", "")}


def leer_historial():
    if not HISTORIAL.exists():
        return []
    with HISTORIAL.open() as f:
        return list(csv.DictReader(f))


def enviar_correo(asunto, cuerpo):
    usuario, clave, destino = (os.environ.get(k) for k in ("SMTP_USER", "SMTP_PASS", "ALERTA_CORREO"))
    if not (usuario and clave and destino):
        print("Sin datos de correo; alerta no enviada:", asunto)
        return
    m = EmailMessage()
    m["Subject"], m["From"], m["To"] = asunto, usuario, destino
    m.set_content(cuerpo)
    clave = "".join(clave.split())  # quita espacios y saltos de línea que se cuelan al pegar
    try:
        with smtplib.SMTP("smtp.gmail.com", 587, timeout=30) as s:
            s.starttls()
            s.login(usuario.strip(), clave)
            s.send_message(m)
        print("Alerta enviada:", asunto)
    except Exception as e:  # un correo fallido nunca debe impedir guardar los precios
        print(f"No se pudo enviar el correo ({type(e).__name__}: {e})", file=sys.stderr)
        global FALLO_CORREO
        FALLO_CORREO = True


def main():
    texto = (RAIZ / "rutas.json").read_text()
    config = json.loads(texto)
    (RAIZ / "docs").mkdir(exist_ok=True)
    (RAIZ / "docs" / "rutas.json").write_text(texto)  # la página lee los nombres de aquí
    historial = leer_historial()
    ahora = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    nuevas = []
    for ruta in config["rutas"]:
        try:
            r = consultar(ruta, config["moneda"])
        except Exception as e:  # una ruta fallida no detiene las demás
            print(f"Error en {ruta['id']}: {e}", file=sys.stderr)
            continue
        if not r:
            print(f"Sin resultados para {ruta['id']}")
            continue
        previos = [float(h["precio"]) for h in historial if h["ruta"] == ruta["id"]]
        minimo = min(previos) if previos else None
        # Alerta solo si rompe el mínimo histórico Y está bajo la meta (evita spam al inicio).
        if minimo is not None and r["precio"] < minimo and r["precio"] <= ruta["precio_meta"]:
            enviar_correo(
                f"✈️ Nuevo mínimo: {ruta['nombre']} a ${r['precio']:,} {config['moneda']}",
                f"{ruta['nombre']}\nPrecio: ${r['precio']:,} {config['moneda']} "
                f"(mínimo anterior ${minimo:,.0f})\nAerolínea: {r['aerolinea']} · escalas: {r['escalas']}\n")
        nuevas.append({"fecha_consulta": ahora, "ruta": ruta["id"], **r})
        print(f"{ruta['id']}: {r['precio']}")
    nuevo_archivo = not HISTORIAL.exists()
    HISTORIAL.parent.mkdir(exist_ok=True)
    with HISTORIAL.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS)
        if nuevo_archivo:
            w.writeheader()
        w.writerows(nuevas)
    if FALLO_CORREO:
        print("::warning::Los precios se guardaron, pero la alerta por correo falló. Revisa SMTP_USER y SMTP_PASS.")


if __name__ == "__main__":
    if "--probar-correo" in sys.argv:
        u, c = os.environ.get("SMTP_USER", ""), "".join(os.environ.get("SMTP_PASS", "").split())
        # Diagnóstico sin revelar valores: formato del usuario y largo de la contraseña (las de aplicación tienen 16 letras)
        print(f"SMTP_USER parece correo: {'@' in u and u.strip().endswith(('gmail.com','googlemail.com'))}; "
              f"SMTP_PASS: {len(c)} caracteres, solo letras: {c.isalpha()}")
        enviar_correo("✈️ Prueba del rastreador de vuelos", "Si te llegó este correo, las alertas funcionan.")
        sys.exit(1 if FALLO_CORREO else 0)
    main()
