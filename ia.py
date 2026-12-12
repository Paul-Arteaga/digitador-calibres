"""Interpretación inteligente de la transcripción con Claude (API de Anthropic)."""
import json
import re

from parser_calibres import revisar

MODELO = "claude-sonnet-5-5"

INSTRUCCIONES = """Eres el digitador de un huerto de naranjas en Chile. Recibes la transcripción automática (puede tener errores) de un audio donde una persona dicta mediciones de calibre (diámetro en mm) de frutos.

Formato habitual: dice el huerto, la planta, y luego cada fruto con su medida. Ej: "fruto 17, 24,1" = el fruto 17 mide 24,1 mm. A veces no dice la palabra "fruto": "17, 24,1". A veces dice solo las medidas en orden.

Reglas:
- Hay hasta {np} plantas y {nf} frutos por planta (1 a {nf}).
- Si la persona se corrige ("chuta", "vamos de nuevo", "perdón", "no, era…", "me equivoqué", "repito"), la medida NUEVA reemplaza a la anterior de ese fruto. Si se corrige sin repetir el número de fruto, corrige el último fruto dicho.
- Si dice "borra" o anula un fruto sin dar nueva medida, ese fruto queda sin medida.
- Números en palabras: "diecinueve coma dos" = 19.2; "veinte coma cero cinco" = 20.05.
- Corrige errores evidentes de transcripción (ej. "19 2" cuando el patrón es 19,2), pero NUNCA inventes medidas que no se dijeron.
- Los calibres esperados están entre 5 y 60 mm.
- Huertos posibles: {huertos}. Devuelve el nombre de esa lista que corresponda, o null si no se dice.
- Si no se dice la planta, usa null.

Responde SOLO con JSON, sin texto extra:
{{"huerto": "Potrerillo", "plantas": [{{"planta": 1, "frutos": {{"1": 19.2, "2": 18.4}}}}], "correcciones": ["Planta 1, fruto 17: 24.1 → 23.2"], "dudas": ["texto breve de lo que no quedó claro"]}}"""


def interpretar_ia(texto, api_key, huertos, n_plantas=5, n_frutos=30, modelo=MODELO):
    import anthropic

    cliente = anthropic.Anthropic(api_key=api_key)
    msg = cliente.messages.create(
        model=modelo,
        max_tokens=4000,
        system=INSTRUCCIONES.format(np=n_plantas, nf=n_frutos, huertos=", ".join(huertos)),
        messages=[{"role": "user", "content": "Transcripción:\n" + texto}],
    )
    crudo = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
    m = re.search(r"\{.*\}", crudo, re.S)
    data = json.loads(m.group(0) if m else crudo)

    plantas = {}
    for p in data.get("plantas") or []:
        num = p.get("planta")
        num = int(num) if num is not None else None
        d = plantas.setdefault(num, {})
        for f, v in (p.get("frutos") or {}).items():
            if v is None:
                continue
            try:
                d[int(f)] = float(str(v).replace(",", "."))
            except ValueError:
                pass
    r = {"huerto": data.get("huerto"), "plantas": plantas,
         "avisos": [f"Duda: {x}" for x in data.get("dudas") or []],
         "correcciones": list(data.get("correcciones") or [])}
    return revisar(r, n_frutos)
