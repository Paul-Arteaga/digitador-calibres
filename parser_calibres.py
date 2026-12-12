"""Convierte la transcripción de un audio en medidas: huerto, planta, fruto y calibre."""
import re
import unicodedata
from difflib import get_close_matches

UNIDADES = {
    "cero": 0, "un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5,
    "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12,
    "trece": 13, "catorce": 14, "quince": 15, "dieciseis": 16, "diecisiete": 17,
    "dieciocho": 18, "diecinueve": 19, "veinte": 20, "veintiun": 21, "veintiuno": 21,
    "veintidos": 22, "veintitres": 23, "veinticuatro": 24, "veinticinco": 25,
    "veintiseis": 26, "veintisiete": 27, "veintiocho": 28, "veintinueve": 29, "cien": 100,
}
DECENAS = {"treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60,
           "setenta": 70, "ochenta": 80, "noventa": 90}
DECIMAL = {"coma", "punto", "con"}


def sin_tildes(t: str) -> str:
    t = unicodedata.normalize("NFD", t)
    return "".join(c for c in t if unicodedata.category(c) != "Mn").lower()


def _tokens(texto: str):
    t = sin_tildes(texto)
    t = re.sub(r"(\d),(\d)", r"\1.\2", t)          # 19,2 -> 19.2
    t = re.sub(r"\b(n[°ºo]|numero|nro)\b\.?", " ", t)
    return re.findall(r"\d+(?:\.\d+)?|[a-zñ]+", t)


def _palabras_a_numeros(toks):
    """['diecinueve','coma','dos'] -> [('n',19.2,'19.2')]; deja las demás palabras como ('w',palabra)."""
    out, i = [], 0

    def leer_entero(j):
        tk = toks[j]
        if re.fullmatch(r"\d+", tk):
            return int(tk), tk, j + 1
        if tk in UNIDADES:
            v = UNIDADES[tk]
            return v, str(v), j + 1
        if tk in DECENAS:
            v = DECENAS[tk]
            if j + 2 < len(toks) + 0 and j + 2 <= len(toks) - 1 and toks[j + 1] == "y" and toks[j + 2] in UNIDADES and UNIDADES[toks[j + 2]] < 10:
                v += UNIDADES[toks[j + 2]]
                return v, str(v), j + 3
            return v, str(v), j + 1
        return None

    while i < len(toks):
        tk = toks[i]
        if re.fullmatch(r"\d+\.\d+", tk):
            out.append(("n", float(tk)))
            i += 1
            continue
        r = leer_entero(i)
        if r is None:
            out.append(("w", tk))
            i += 1
            continue
        v, _, j = r
        # parte decimal: "coma dos", "coma cero cinco", "coma quince"
        if j + 1 < len(toks) and toks[j] in DECIMAL:
            digs, k = "", j + 1
            while k < len(toks):
                d = leer_entero(k)
                if d is None:
                    break
                digs += d[1]
                k = d[2]
                if d[0] != 0:  # tras un dígito distinto de cero termina el decimal
                    break
            if digs:
                out.append(("n", float(f"{v}.{digs}")))
                i = k
                continue
        out.append(("n", float(v)))
        i = j
    return out


CORRECCION = re.compile(r"\b(de nuevo|otra vez|corrijo|correccion|perdon|me equivoque|equivoque|repito|borra|borrar|chuta|no no|mejor dicho|vamos denuevo|denuevo)\b")


def interpretar(texto: str, frutos_por_planta: int = 30):
    """Reglas sin IA. Devuelve {'huerto', 'plantas': {planta: {fruto: calibre}}, 'avisos', 'correcciones'}.
    Si un fruto se repite, gana la última medida (la persona se corrigió)."""
    # marca las frases de corrección con una palabra clave única
    t = CORRECCION.sub(" zcorrige ", sin_tildes(texto))
    items = _palabras_a_numeros(_tokens(t))
    huerto, planta, fruto_sig = None, None, 1
    plantas, avisos, correcciones = {}, [], []
    corrige = False

    def poner(f, v):
        d = plantas.setdefault(planta, {})
        if f in d and d[f] != v:
            correcciones.append(f"Planta {planta}, fruto {f}: {d[f]} → {v}")
        d[f] = v

    i = 0
    while i < len(items):
        kind, val = items[i]
        if kind == "w" and val == "zcorrige":
            corrige = True
            i += 1
            continue
        # número suelto: ¿es "fruto, medida" (17, 23.2) o solo una medida?
        if kind == "n" and i + 1 < len(items) and items[i + 1][0] == "n":
            n = val
            es_indice = float(n).is_integer() and 1 <= n <= frutos_por_planta and (
                n == fruto_sig or (corrige and n < fruto_sig))
            if es_indice:
                poner(int(n), items[i + 1][1])
                fruto_sig = int(n) + 1
                corrige = False
                i += 2
                continue
        if kind == "n" and corrige and fruto_sig > 1:  # "chuta, de nuevo, 23,2" -> corrige el último fruto
            poner(fruto_sig - 1, val)
            corrige = False
            i += 1
            continue
        if kind == "w" and val == "huerto":
            nombre = []
            i += 1
            while i < len(items) and not (items[i][0] == "w" and items[i][1] in ("planta", "fruto")):
                if items[i][0] == "w":
                    nombre.append(items[i][1])
                i += 1
            huerto = " ".join(nombre).strip() or huerto
            continue
        if kind == "w" and val == "planta":
            if i + 1 < len(items) and items[i + 1][0] == "n":
                planta = int(items[i + 1][1])
                fruto_sig = 1
                i += 2
                continue
        if kind == "w" and val == "fruto":
            if i + 1 < len(items) and items[i + 1][0] == "n":
                idx = int(items[i + 1][1])
                # siguiente número = calibre
                k = i + 2
                while k < len(items) and items[k][0] == "w" and items[k][1] not in ("fruto", "planta", "huerto"):
                    k += 1
                if k < len(items) and items[k][0] == "n":
                    poner(idx, items[k][1])
                    fruto_sig = idx + 1
                    corrige = False
                    i = k + 1
                    continue
                avisos.append(f"Fruto {idx} de la planta {planta} sin medida")
                i += 2
                continue
        if kind == "n":  # medida suelta sin la palabra "fruto"
            poner(fruto_sig, val)
            fruto_sig += 1
        i += 1
    return revisar({"huerto": huerto, "plantas": plantas, "avisos": avisos, "correcciones": correcciones},
                   frutos_por_planta)


def revisar(r, frutos_por_planta=30):
    """Agrega avisos de frutos faltantes, fuera de rango o con medidas raras."""
    avisos = r["avisos"]
    for p, fr in r["plantas"].items():
        malos = [f for f in fr if f < 1 or f > frutos_por_planta]
        for f in malos:
            avisos.append(f"Planta {p}: fruto {f} fuera de rango, ignorado")
            fr.pop(f)
        faltan = [f for f in range(1, frutos_por_planta + 1) if f not in fr]
        if faltan:
            avisos.append(f"Planta {p}: faltan frutos {', '.join(map(str, faltan))}")
        raros = [f"F{f}={v}" for f, v in sorted(fr.items()) if v < 5 or v > 60]
        if raros:
            avisos.append(f"Planta {p}: medidas raras {', '.join(raros)}")
    return r


def buscar_hoja(nombre_huerto, hojas: dict):
    """hojas = {nombre_hoja: nombre_huerto_en_C3}. Devuelve el nombre de hoja más parecido."""
    if not nombre_huerto:
        return None
    claves = {}
    for hoja, c3 in hojas.items():
        claves[sin_tildes(hoja).replace(".", "").strip()] = hoja
        if c3:
            claves[sin_tildes(str(c3)).strip()] = hoja
    q = sin_tildes(nombre_huerto)
    m = get_close_matches(q, list(claves), n=1, cutoff=0.5)
    if m:
        return claves[m[0]]
    for k, hoja in claves.items():  # coincidencia parcial: "bombas" -> "Cerro Las Bombas"
        if q in k or k in q:
            return hoja
    return None
