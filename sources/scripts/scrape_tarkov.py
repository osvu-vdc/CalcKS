import json
import os
import re
from datetime import datetime, timezone
import requests
from bs4 import BeautifulSoup

# URL de ejemplo donde suelen listar códigos activos (puedes cambiarla por tu fuente favorita)
URL_FUENTE = "https://www.pcgamesn.com/escape-from-tarkov/codes"
OUTPUT_PATH = "sources/data/codigos_tarkov.json"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/128.0.0.0 Safari/537.36"
    )
}

def obtener_codigos():
    codigos = []
    try:
        resp = requests.get(URL_FUENTE, headers=HEADERS, timeout=20)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")

        # Estrategia genérica: buscar listas <ul> dentro del artículo principal
        # y extraer elementos con formato "CODIGO - Recompensa" o <strong>CODIGO</strong>
        for li in soup.select("article ul li, .entry-content ul li"):
            texto = " ".join(li.get_text(" ", strip=True).split())
            if not texto or len(texto) > 120:
                continue

            # Ignorar ítems de navegación o expirados obvios
            if any(p in texto.lower() for p in ["expired", "how to redeem", "step"]):
                continue

            strong = li.find("strong")
            if strong:
                posible_codigo = strong.get_text(strip=True).replace(":", "")
                # Los códigos suelen ser mayúsculas/números sin espacios de 4 a 25 caracteres
                if re.fullmatch(r"[A-Z0-9_-]{4,25}", posible_codigo):
                    recompensa = texto.replace(strong.get_text(strip=True), "", 1).lstrip(" :-–—")
                    codigos.append({
                        "codigo": posible_codigo,
                        "recompensa": recompensa or "Recompensa variada"
                    })

        # Eliminar duplicados preservando el orden
        vistos = set()
        codigos_unicos = []
        for item in codigos:
            if item["codigo"] not in vistos:
                vistos.add(item["codigo"])
                codigos_unicos.append(item)

        return codigos_unicos

    except Exception as e:
        print(f"Error durante el scraping: {e}")
        return []

def main():
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    codigos = obtener_codigos()

    data = {
        "ultima_actualizacion": datetime.now(timezone.utc).strftime("%d/%m/%Y %H:%M UTC"),
        "fuente": URL_FUENTE,
        "codigos": codigos
    }

    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"Guardados {len(codigos)} códigos en {OUTPUT_PATH}")

if __name__ == "__main__":
    main()
