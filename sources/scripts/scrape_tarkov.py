import json
import os
import re
from datetime import datetime, timezone
import requests
from bs4 import BeautifulSoup

URL_INSIDER = "https://insider-gaming.com/all-escape-from-tarkov-codes-rewards/"
OUTPUT_PATH = "sources/data/codigos_tarkov.json"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9"
}

def cargar_historial_previo():
    """Carga el JSON anterior para preservar la fecha en que se vio cada código."""
    if not os.path.exists(OUTPUT_PATH):
        return {}
    try:
        with open(OUTPUT_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        historial = {}
        for item in data.get("codigos", []):
            historial[item["codigo"]] = item.get("detectado_el")
        return historial
    except Exception:
        return {}

def es_codigo_valido(texto):
    limpio = texto.strip()
    # Acepta códigos como INSIDERGAMING, 4GAMER o con guiones como 6NU9-UFK1-W2TX-89RW-M96B
    return bool(re.fullmatch(r"[A-Z0-9][A-Z0-9-]{3,35}", limpio))

def scrape_insider_gaming():
    resp = requests.get(URL_INSIDER, headers=HEADERS, timeout=25)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    # 1. Fecha del artículo
    fecha_articulo = "No detectada"
    time_tag = soup.find("time")
    if time_tag:
        fecha_articulo = time_tag.get_text(" ", strip=True)

    codigos_activos = []
    codigos_antiguos = []
    seccion_actual = None

    # Buscar en todo el body para evitar que un cambio de contenedor nos deje afuera
    contenedor = soup.find("article") or soup.find("main") or soup.body or soup

    # Revisamos encabezados, párrafos (por si el título es <p><strong>) y elementos de lista
    for elem in contenedor.find_all(["h1", "h2", "h3", "h4", "h5", "p", "li"]):
        # Si un <li> tiene hijos complejos, igual obtenemos su texto plano
        texto = " ".join(elem.get_text(" ", strip=True).split())
        if not texto:
            continue
        texto_lower = texto.lower()

        # Detectar cambio de sección (sin importar si es h2, h3 o p)
        if elem.name != "li":
            if "confirmed active" in texto_lower and "escape from tarkov" in texto_lower:
                seccion_actual = "activo"
                print(f"[DEBUG] Entrando a sección ACTIVOS via <{elem.name}>: {texto[:60]}")
                continue
            elif "might have expired" in texto_lower or ("expired" in texto_lower and "codes" in texto_lower):
                seccion_actual = "posible_expirado"
                print(f"[DEBUG] Entrando a sección ANTIGUOS via <{elem.name}>: {texto[:60]}")
                continue
            elif "how to redeem" in texto_lower or "how to find" in texto_lower:
                if seccion_actual is not None:
                    print(f"[DEBUG] Saliendo de secciones via <{elem.name}>: {texto[:60]}")
                seccion_actual = None
                continue

        # Si estamos dentro de una sección, extraer los <li>
        if elem.name == "li" and seccion_actual:
            # Limpiar texto si viene como "CODIGO - descripción" o "CODIGO:"
            partes = re.split(r"\s[-–—:]\s|:", texto, maxsplit=1)
            posible_codigo = partes[0].strip().upper()

            if es_codigo_valido(posible_codigo):
                if seccion_actual == "activo":
                    codigos_activos.append(posible_codigo)
                else:
                    codigos_antiguos.append(posible_codigo)

    print(f"[DEBUG] Encontrados -> Activos: {len(codigos_activos)} | Antiguos: {len(codigos_antiguos)}")
    return fecha_articulo, codigos_activos, codigos_antiguos

def main():
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    historial = cargar_historial_previo()
    hoy_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    fecha_articulo, activos, antiguos = scrape_insider_gaming()

    lista_final = []
    vistos = set()

    for codigo in activos:
        if codigo in vistos:
            continue
        vistos.add(codigo)
        lista_final.append({
            "codigo": codigo,
            "estado": "activo",
            "fuente": "Insider Gaming",
            "detectado_el": historial.get(codigo) or hoy_iso
        })

    for codigo in antiguos:
        if codigo in vistos:
            continue
        vistos.add(codigo)
        lista_final.append({
            "codigo": codigo,
            "estado": "posible_expirado",
            "fuente": "Insider Gaming",
            "detectado_el": historial.get(codigo) or hoy_iso
        })

    data = {
        "ultima_actualizacion": datetime.now(timezone.utc).strftime("%d/%m/%Y %H:%M UTC"),
        "fecha_articulo": fecha_articulo,
        "total_activos": len(activos),
        "total_antiguos": len(antiguos),
        "fuente_url": URL_INSIDER,
        "codigos": lista_final
    }

    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"Artículo: {fecha_articulo}")
    print(f"Activos confirmados: {len(activos)} | Antiguos/Expirados: {len(antiguos)}")

if __name__ == "__main__":
    main()
