# 🍊 Digitador de calibres

Aplicación que convierte **audios de terreno** en una **planilla Excel lista**. El supervisor dicta las mediciones de calibre de fruta (huerto, planta, fruto y diámetro), sube los audios y la app llena la planilla automáticamente, sin digitar a mano.

Nació de un problema real en la medición semanal de curvas de calibre de naranja Valencia Late: 5 plantas × 30 frutos por huerto = 150 medidas que antes se digitaban una por una.

## Qué hace

- **Transcribe audios** (WhatsApp `.ogg`/`.opus`, `.mp3`, `.m4a`, `.wav`) en el PC con [Whisper](https://github.com/SYSTRAN/faster-whisper), sin enviar el audio a internet.
- **Interpreta el dictado**:
  - Detecta el huerto y lo asocia a la hoja correcta del Excel (coincidencia aproximada de nombres).
  - Detecta la planta y el número de fruto.
  - Entiende números en palabras: *"diecinueve coma dos"* → `19,2`.
  - **Aplica correcciones**: *"fruto 17, 24,1… chuta, vamos de nuevo, 17, 23,2"* → el fruto 17 queda en `23,2`.
- **Modo IA opcional** con Claude (API de Anthropic) para dictados desordenados o con errores de transcripción. Sin clave funciona con un motor de reglas propio.
- **Revisión antes de guardar**: muestra cada corrección aplicada, los frutos faltantes y las medidas fuera de rango. La grilla se puede editar.
- **Escribe en la planilla original** sin romper fórmulas ni formato (promedio, desviación estándar, moda, mediana y coeficiente de variación se recalculan solos).

## Flujo

```
Audios ──► Whisper (local) ──► Texto ──► Reglas / Claude ──► Grilla editable ──► Excel lleno
```

## Tecnologías

Python · Streamlit · faster-whisper · openpyxl · pandas · Anthropic API

## Uso

Requiere Python 3.10–3.12.

```bash
pip install -r requirements.txt
streamlit run app.py
```

En Windows basta con doble clic en `iniciar.bat` (crea el entorno e instala todo la primera vez).

1. Sube la planilla `.xlsx`.
2. Sube uno o varios audios (por ejemplo, uno por planta).
3. Toca **Transcribir audios**, revisa correcciones y avisos.
4. **Descargar Excel lleno**.

Para el modo IA, pega tu clave en el menú lateral o define la variable de entorno `ANTHROPIC_API_KEY`.

### Cómo dictar

> Huerto Potrerillo. Planta uno. Fruto uno, diecinueve coma dos. Fruto dos, dieciocho coma cuatro…

## Estructura

| Archivo | Rol |
|---|---|
| `app.py` | Interfaz Streamlit, transcripción y escritura del Excel |
| `parser_calibres.py` | Motor de reglas: números en palabras, correcciones, búsqueda de huerto |
| `ia.py` | Interpretación con Claude y validación del resultado |
| `iniciar.bat` / `iniciar.sh` | Lanzadores para Windows y Mac/Linux |

## Autor

**Paul Arteaga** — [github.com/Paul-Arteaga](https://github.com/Paul-Arteaga)
