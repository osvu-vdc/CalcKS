import json
import os
import re
from datetime import datetime, timezone
import requests
from bs4 import BeautifulSoup

# Lista de fuentes (agrega o quita URLs fácilmente)
FUENTES = [
    {
        "nombre": "Escape from Tarkov Wiki",
        "url": "https://escapefromtarkov.fandom.com/wiki/Promo_codes"
    },
    {
        "nombre": "PCGamesN",
        "url": "https://www.pcgamesn.com/escape-from-tarkov/codes"
    },
    {
        "nombre": "Dexerto",
        "url": "https://www.dexerto.com/escape-from-tarkov/escape-from-tarkov-codes-2427645/"
    },
    {
        "nombre": "Eurogamer",
        "url": "https://www.eurogamer.net/escape-from-tarkov-codes"
    },
    {
        "nombre": "Insider Gaming",
        "url": "https://insider-gaming.com/all-escape-from-tarkov-codes-rewards/"
    }
]

OUTPUT_PATH = "sources/data/codigos_tarkov.json"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9,es;q=0.8"
}

# Palabras que suelen aparecer en secciones de expirados o ruido de navegación
PALABRAS_EXCLUIDAS = {
    "HTTPS", "HTTP", "HTML", "REDDIT", "TWITTER", "DISCORD", "YOUTUBE",
    "TWITCH", "STEAM", "TARKOV", "BATTLESTATE", "EXPIRED", "ACTIVE",
    "REDEEM", "CLICK", "HERE", "CODE", "CODES", "PROMO", "UPDATE", "UPDATED"
}

def es_codigo_valido(texto):
    limpio = texto.strip().strip(":-–—., ")
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{3,28}", limpio):
        return False
    if limpio in PALABRAS_EXCLUIDAS:
        return False
    # Evitar años solos como 2024, 2025, 2026
    if re.fullmatch(r"\d{4}", limpio):
        return False
    return True

def limpiar_recompensa(texto_completo, codigo):
    recompensa = texto_completo.replace(codigo, "", 1).strip(" :-–—|•\t\n")
    recompensa = " ".join(recompensa.split())
    return recompensa[:120] if recompensa else "Recompensa variada"

def extraer_de_html(html, nombre_fuente):
    soup = BeautifulSoup(html, "html.parser")
    encontrados = []

    # 1. Revisar tablas (muy común en la Wiki y guías actualizadas)
    for tr in soup.select("table tr"):
        celdas = [td.get_text(" ", strip=True) for td in tr.find_all(["td", "th"])]
        if not celdas:
            continue
        primera_celda = celdas[0].strip()
        if es_codigo_valido(primera_celda):
            recompensa = " | ".join(celdas[1:]) if len(celdas) > 1 else "Recompensa variada"
            # Descartar filas que explícitamente digan expired
            if "expired" not in " ".join(celdas).lower():
                encontrados.append({
                    "codigo": primera_celda,
                    "recompensa": recompensa[:120],
                    "fuente": nombre_fuente
                })

    # 2. Revisar listas <li> dentro del contenido principal
    for li in soup.select("article ul li, main ul li, .entry-content ul li, .mw-parser-output ul li"):
        texto = " ".join(li.get_text(" ", strip=True).split())
        if not texto or len(texto) > 160:
            continue
        if "expired" in texto.lower():
            continue

        for tag in li.find_all(["strong", "b", "code"]):
            posible = tag.get_text(strip=True).replace(":", "")
            if es_codigo_valido(posible):
                encontrados.append({
                    "codigo": posible,
                    "recompensa": limpiar_recompensa(texto, posible),
                    "fuente": nombre_fuente
                })
                break

    return encontrados

def main():
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    todos = []
    estado_fuentes = []

    for fuente in FUENTES:
        nombre = fuente["nombre"]
        url = fuente["url"]
        try:
            resp = requests.get(url, headers=HEADERS, timeout=20)
            resp.raise_for_status()
            items = extraer_de_html(resp.text, nombre)
            todos.extend(items)
            estado_fuentes.append({
                "nombre": nombre,
                "url": url,
                "status": "ok",
                "encontrados": len(items)
            })
            print(f"[OK] {nombre}: {len(items)} posibles códigos")
        except Exception as e:
            estado_fuentes.append({
                "nombre": nombre,
                "url": url,
                "status": f"error: {str(e)[:80]}",
                "encontrados": 0
            })
            print(f"[ERROR] {nombre}: {e}")

    # Deduplicar por código (conservando la primera aparición)
    vistos = set()
    codigos_unicos = []
    for item in todos:
        if item["codigo"] not in vistos:
            vistos.add(item["codigo"])
            codigos_unicos.append(item)

    data = {
        "ultima_actualizacion": datetime.now(timezone.utc).strftime("%d/%m/%Y %H:%M UTC"),
        "total": len(codigos_unicos),
        "fuentes": estado_fuentes,
        "codigos": codigos_unicos
    }

    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"Total guardados (sin duplicados): {len(codigos_unicos)}")

if __name__ == "__main__":
    main()
