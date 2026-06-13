# 🌍 ISM - Practica de examen

Aplicacion de practica tipo test (opcion multiple) para la asignatura
**International Strategic Management**, hecha con Streamlit y pensada para usar
desde el movil. Misma idea que el repo `pmarticardenas/hr-exam`, pero con las
preguntas de tus PDFs.

## Que contiene

**200 preguntas** en `question_bank.json`, separadas por origen:

| Origen | Preguntas | Respuesta |
|---|---|---|
| ⭐ **Examen 2025** | 40 | Verificada (marcada en el Aula Global del Examen Final 40%) |
| **El resto** | 160 | Banco de practica de ISM + examen de Strategic Management II + preguntas de clase |

De las 200, **83 tienen respuesta verificada** (marcada en una fuente oficial) y
**117 son deducidas** ("por revisar"). Cada pregunta muestra una etiqueta:

- `✓ verificada`: la correcta esta marcada en una fuente oficial.
- `⚠ por revisar`: la correcta esta razonada por mi a partir de la teoria, pero
  no esta confirmada en ningun documento. Conviene contrastarla.

Las preguntas repetidas (por ejemplo, las que aparecian tanto en el banco de
practica como en el examen oficial) se han incluido **una sola vez**, quedandose
con la version verificada del examen.

## Funciones

- **Practicar**: sesiones aleatorias filtrando por tema y por origen
  (Todo / Examen 2025 / El resto) y por modo (Todas / Sin contestar / Solo
  falladas / Guardadas). Feedback inmediato con explicacion.
- **Explorar**: lee todas las preguntas, con o sin respuestas a la vista.
- **Progreso**: aciertos por origen y por tema; opcion de reiniciar.
- **Usuarios por nombre**: cada persona elige un nombre y su progreso se guarda
  por separado en `progress.sqlite3` (sin contrasena; pensado para clase).

## Ejecutar en local

```bash
pip install -r requirements.txt
streamlit run app.py
```

Se abre en `http://localhost:8501`.

## Publicar en Streamlit Community Cloud (gratis)

1. Sube esta carpeta a un repositorio de GitHub.
2. Entra en https://share.streamlit.io, conecta el repo y elige `app.py`.
3. Deploy. Te da una URL publica para abrir desde el movil.

> Nota sobre el progreso: `progress.sqlite3` se guarda en el disco del servidor.
> En Streamlit Community Cloud ese disco es efimero (se reinicia con cada
> redeploy o tras inactividad), asi que el progreso no es permanente. Para la
> practica diaria funciona; si quieres persistencia real habria que conectar una
> base de datos externa.

## Estructura

```
ism-exam/
├── app.py                 # la aplicacion
├── question_bank.json     # las 200 preguntas
├── requirements.txt
├── .gitignore
├── .streamlit/
│   └── config.toml        # tema
└── README.md
```

## Formato de cada pregunta

```json
{
  "id": "e25_01",
  "type": "multiple_choice",
  "topic": "Entry Modes",
  "source": "examen_2025",
  "origin": "Final Exam 40% (2024)",
  "verified": true,
  "format": "exam_mc",
  "question": "...",
  "options": ["...", "...", "...", "..."],
  "answer_letters": ["c"],
  "explanation": "..."
}
```

Las preguntas estan en ingles (tal cual el material original); la interfaz esta
en castellano.
