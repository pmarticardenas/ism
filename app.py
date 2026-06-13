"""
International Strategic Management - Practice
Aplicacion movil-friendly de Streamlit para practicar el test de International
Strategic Management.

Arquitectura adaptada de pmarticardenas/hr-exam (a su vez de
guimCC/computer-vision-exam-practice), simplificada a opcion multiple:
- question_bank.json es el banco de preguntas en runtime
- progreso por usuario en progress.sqlite3 (best-effort, no es una BD duradera)
- usuarios por nombre (cada persona elige un nombre; sin contrasena)

Las preguntas estan separadas por origen:
  - source == "examen_2025": las 40 preguntas del Examen Final 40% (oficiales,
    respuesta verificada en Aula Global)
  - source == "resto": banco de practica de ISM + examen de Strategic Management
    II + preguntas de clase
Cada pregunta indica ademas si su respuesta esta "verificada" (marcada en una
fuente oficial) o "por revisar" (deducida).
"""

import json
import random
import sqlite3
from collections import defaultdict, Counter
from datetime import datetime, timezone

import streamlit as st

BANK_PATH = "question_bank.json"
DB_PATH = "progress.sqlite3"
LETTERS = "abcdefgh"

SOURCE_LABELS = {"examen_2025": "Examen 2025", "resto": "El resto"}

st.set_page_config(page_title="ISM - Practica", page_icon="🌍", layout="centered")


# --------------------------------------------------------------------------
# Usuarios: se elige un nombre, el progreso se guarda por nombre. Sin
# contrasena (solo para companeros de clase, no son datos privados).
# --------------------------------------------------------------------------
def normalize_name(name: str) -> str:
    return "_".join(name.strip().lower().split())


def known_users():
    conn = db()
    rows = conn.execute(
        "SELECT user_id, MAX(updated) FROM progress GROUP BY user_id ORDER BY MAX(updated) DESC"
    ).fetchall()
    conn.close()
    return [r[0] for r in rows]


def name_gate():
    st.title("🌍 ISM - Practica de examen")
    st.write("Elige tu nombre para que tu progreso se guarde por separado.")

    existing = known_users()
    if existing:
        pick = st.selectbox("Continuar como", ["(nuevo nombre)"] + existing)
        if pick != "(nuevo nombre)":
            if st.button(f"Continuar como {pick}", type="primary", use_container_width=True):
                st.session_state.user_name = pick
                st.rerun()

    new_name = st.text_input("O escribe tu nombre", placeholder="p. ej. Pol")
    if st.button("Empezar", use_container_width=True, disabled=not new_name.strip()):
        st.session_state.user_name = normalize_name(new_name)
        st.rerun()

    st.caption("Sin contrasena: cualquiera puede elegir cualquier nombre. Solo para clase.")
    st.stop()


def current_user():
    name = st.session_state.get("user_name")
    if not name:
        return None
    return {"id": name, "name": name}


# --------------------------------------------------------------------------
# Datos
# --------------------------------------------------------------------------
@st.cache_data
def load_bank():
    with open(BANK_PATH, "r", encoding="utf-8") as f:
        bank = json.load(f)
    by_id = {q["id"]: q for q in bank}
    return bank, by_id


def topics_in_order(bank):
    seen = []
    for q in bank:
        if q["topic"] not in seen:
            seen.append(q["topic"])
    return sorted(seen)


# --------------------------------------------------------------------------
# Progreso (SQLite por usuario)
# --------------------------------------------------------------------------
def db():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.execute(
        """CREATE TABLE IF NOT EXISTS progress (
            user_id   TEXT NOT NULL,
            qid       TEXT NOT NULL,
            correct   INTEGER NOT NULL,
            answered  INTEGER NOT NULL DEFAULT 0,
            bookmark  INTEGER NOT NULL DEFAULT 0,
            updated   TEXT,
            PRIMARY KEY (user_id, qid)
        )"""
    )
    conn.commit()
    return conn


def record_answer(uid, qid, correct):
    conn = db()
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        """INSERT INTO progress (user_id, qid, correct, answered, updated)
           VALUES (?,?,?,1,?)
           ON CONFLICT(user_id, qid) DO UPDATE SET
             correct=excluded.correct, answered=1, updated=excluded.updated""",
        (uid, qid, 1 if correct else 0, now),
    )
    conn.commit()
    conn.close()


def toggle_bookmark(uid, qid):
    conn = db()
    now = datetime.now(timezone.utc).isoformat()
    cur = conn.execute(
        "SELECT bookmark FROM progress WHERE user_id=? AND qid=?", (uid, qid)
    ).fetchone()
    new = 0 if (cur and cur[0]) else 1
    conn.execute(
        """INSERT INTO progress (user_id, qid, correct, answered, bookmark, updated)
           VALUES (?,?,0,0,?,?)
           ON CONFLICT(user_id, qid) DO UPDATE SET bookmark=excluded.bookmark, updated=excluded.updated""",
        (uid, qid, new, now),
    )
    conn.commit()
    conn.close()
    return new


def get_progress(uid):
    conn = db()
    rows = conn.execute(
        "SELECT qid, correct, answered, bookmark FROM progress WHERE user_id=?", (uid,)
    ).fetchall()
    conn.close()
    out = {}
    for qid, correct, answered, bookmark in rows:
        out[qid] = {"correct": bool(correct), "answered": bool(answered), "bookmark": bool(bookmark)}
    return out


def reset_progress(uid):
    conn = db()
    conn.execute("DELETE FROM progress WHERE user_id=?", (uid,))
    conn.commit()
    conn.close()


# --------------------------------------------------------------------------
# Cola de sesion
# --------------------------------------------------------------------------
def build_queue(bank, prog, topic, source_filter, mode):
    pool = [q for q in bank if topic == "Todos los temas" or q["topic"] == topic]
    if source_filter == "Examen 2025":
        pool = [q for q in pool if q.get("source") == "examen_2025"]
    elif source_filter == "El resto":
        pool = [q for q in pool if q.get("source") == "resto"]

    if mode == "Sin contestar":
        pool = [q for q in pool if not prog.get(q["id"], {}).get("answered")]
    elif mode == "Solo falladas":
        pool = [q for q in pool if prog.get(q["id"], {}).get("answered") and not prog[q["id"]]["correct"]]
    elif mode == "Guardadas":
        pool = [q for q in pool if prog.get(q["id"], {}).get("bookmark")]

    ids = [q["id"] for q in pool]
    random.shuffle(ids)
    return ids


def start_session(bank, prog, topic, source_filter, mode):
    ids = build_queue(bank, prog, topic, source_filter, mode)
    st.session_state.queue = ids
    st.session_state.pos = 0
    st.session_state.session_correct = 0
    st.session_state.session_done = 0
    st.session_state.answered_current = None
    st.session_state.active = True


def badge(q):
    src = SOURCE_LABELS.get(q.get("source"), q.get("source", ""))
    star = " · ⭐ Examen 2025" if q.get("source") == "examen_2025" else f" · {src}"
    ver = "  ·  ✓ verificada" if q.get("verified") else "  ·  ⚠ por revisar"
    return q["topic"] + star + ver


# --------------------------------------------------------------------------
# UI
# --------------------------------------------------------------------------
def practice_view(bank, by_id, uid):
    prog = get_progress(uid)

    if not st.session_state.get("active"):
        st.subheader("Empezar una sesion de practica")
        topic = st.selectbox("Tema", ["Todos los temas"] + topics_in_order(bank))
        source_filter = st.radio(
            "Origen", ["Todo", "Examen 2025", "El resto"], horizontal=True
        )
        mode = st.radio(
            "Modo", ["Todas", "Sin contestar", "Solo falladas", "Guardadas"], horizontal=True
        )
        if st.button("Empezar", type="primary", use_container_width=True):
            start_session(bank, prog, topic, source_filter, mode)
            if not st.session_state.queue:
                st.warning("Ninguna pregunta coincide con ese filtro. Prueba otra combinacion.")
                st.session_state.active = False
            else:
                st.rerun()
        return

    queue = st.session_state.queue
    pos = st.session_state.pos

    if pos >= len(queue):
        total = st.session_state.session_done
        correct = st.session_state.session_correct
        st.success(
            f"Sesion completada: {correct}/{total} correctas"
            + (f" ({round(100*correct/total)}%)" if total else "")
        )
        if st.button("Nueva sesion", use_container_width=True):
            st.session_state.active = False
            st.rerun()
        return

    q = by_id[queue[pos]]
    st.progress(pos / len(queue), text=f"Pregunta {pos+1} de {len(queue)}")
    st.caption(badge(q))
    st.markdown(f"**{q['question']}**")

    answered = st.session_state.get("answered_current")
    labels = [f"{LETTERS[i]}. {opt}" for i, opt in enumerate(q["options"])]

    if answered is None:
        choice = st.radio("Elige una respuesta:", labels, index=None, key=f"radio_{q['id']}")
        col1, col2 = st.columns([1, 1])
        with col1:
            if st.button("Responder", type="primary", use_container_width=True, disabled=choice is None):
                picked = LETTERS[labels.index(choice)]
                is_correct = picked in q["answer_letters"]
                st.session_state.answered_current = picked
                st.session_state.session_done += 1
                if is_correct:
                    st.session_state.session_correct += 1
                record_answer(uid, q["id"], is_correct)
                st.rerun()
        with col2:
            bm = prog.get(q["id"], {}).get("bookmark")
            if st.button("★ Guardada" if bm else "☆ Guardar", use_container_width=True):
                toggle_bookmark(uid, q["id"])
                st.rerun()
    else:
        picked = answered
        correct_letters = q["answer_letters"]
        for i, opt in enumerate(q["options"]):
            ltr = LETTERS[i]
            prefix = ""
            if ltr in correct_letters:
                prefix = "✅ "
            elif ltr == picked:
                prefix = "❌ "
            st.markdown(f"{prefix}**{ltr}.** {opt}")
        if picked in correct_letters:
            st.success("Correcto")
        else:
            st.error(
                "Incorrecto. Respuesta correcta: "
                + ", ".join(c.upper() for c in correct_letters)
            )
        if not q.get("verified"):
            st.caption("⚠ Respuesta deducida (no marcada en una fuente oficial): conviene revisarla.")
        st.info(q["explanation"])

        with st.expander("Copiar texto de la pregunta"):
            txt = (
                q["question"] + "\n"
                + "\n".join(labels)
                + f"\nRespuesta: {', '.join(c.upper() for c in correct_letters)}\n"
                + f"Explicacion: {q['explanation']}"
            )
            st.code(txt, language="text")

        if st.button("Siguiente →", type="primary", use_container_width=True):
            st.session_state.pos += 1
            st.session_state.answered_current = None
            st.rerun()

    if st.button("Terminar sesion"):
        st.session_state.active = False
        st.rerun()


def browse_view(bank, uid):
    prog = get_progress(uid)
    st.subheader("Explorar preguntas")
    topic = st.selectbox("Tema", ["Todos los temas"] + topics_in_order(bank), key="browse_topic")
    source_filter = st.radio(
        "Origen", ["Todo", "Examen 2025", "El resto"], horizontal=True, key="browse_src"
    )
    show_ans = st.toggle("Mostrar respuestas", value=False)

    pool = [q for q in bank if topic == "Todos los temas" or q["topic"] == topic]
    if source_filter == "Examen 2025":
        pool = [q for q in pool if q.get("source") == "examen_2025"]
    elif source_filter == "El resto":
        pool = [q for q in pool if q.get("source") == "resto"]

    st.caption(f"{len(pool)} preguntas")
    for q in pool:
        state = prog.get(q["id"], {})
        mark = "✅" if state.get("answered") and state.get("correct") else (
            "❌" if state.get("answered") else "⬜")
        star = " ⭐" if q.get("source") == "examen_2025" else ""
        ver = "" if q.get("verified") else " ⚠"
        with st.expander(f"{mark} {q['question'][:80]}{star}{ver}"):
            for i, opt in enumerate(q["options"]):
                ltr = LETTERS[i]
                if show_ans and ltr in q["answer_letters"]:
                    st.markdown(f"**{ltr}. {opt}**  ✅")
                else:
                    st.markdown(f"{ltr}. {opt}")
            if show_ans:
                if not q.get("verified"):
                    st.caption("⚠ Respuesta deducida: conviene revisarla.")
                st.info(q["explanation"])


def stats_view(bank, uid):
    prog = get_progress(uid)
    st.subheader("Tu progreso")
    answered = sum(1 for v in prog.values() if v["answered"])
    correct = sum(1 for v in prog.values() if v["answered"] and v["correct"])
    st.metric("Contestadas", f"{answered}/{len(bank)}")
    if answered:
        st.metric("Acierto", f"{round(100*correct/answered)}%")

    st.write("**Por origen**")
    for src, label in SOURCE_LABELS.items():
        ids = [q["id"] for q in bank if q.get("source") == src]
        ans = sum(1 for qid in ids if prog.get(qid, {}).get("answered"))
        cor = sum(1 for qid in ids if prog.get(qid, {}).get("answered") and prog[qid]["correct"])
        st.write(
            f"{label}: {ans}/{len(ids)} contestadas"
            + (f", {round(100*cor/ans)}% acierto" if ans else "")
        )
        st.progress((ans / len(ids)) if ids else 0)

    st.write("**Por tema**")
    bank_by_topic = defaultdict(list)
    for q in bank:
        bank_by_topic[q["topic"]].append(q["id"])
    for topic in topics_in_order(bank):
        ids = bank_by_topic[topic]
        ans = sum(1 for qid in ids if prog.get(qid, {}).get("answered"))
        cor = sum(1 for qid in ids if prog.get(qid, {}).get("answered") and prog[qid]["correct"])
        st.write(
            f"{topic}: {ans}/{len(ids)} contestadas"
            + (f", {round(100*cor/ans)}% acierto" if ans else "")
        )
        st.progress((ans / len(ids)) if ids else 0)

    st.divider()
    with st.expander("⚠️ Reiniciar todo mi progreso"):
        st.caption("Esto borra solo TU progreso en este servidor. No se puede deshacer.")
        if st.button("Reiniciar", type="secondary"):
            reset_progress(uid)
            st.success("Progreso reiniciado.")
            st.rerun()


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def main():
    user = current_user()
    if user is None:
        name_gate()

    bank, by_id = load_bank()

    with st.sidebar:
        st.markdown(f"**{user['name']}**")
        if st.button("Cambiar de usuario"):
            st.session_state.pop("user_name", None)
            st.session_state.active = False
            st.rerun()
        st.divider()
        n_exam = sum(1 for q in bank if q.get("source") == "examen_2025")
        st.caption(
            f"{len(bank)} preguntas · {len(topics_in_order(bank))} temas\n\n"
            f"⭐ {n_exam} del Examen 2025 · {len(bank)-n_exam} del resto"
        )

    st.title("🌍 ISM - Practica de examen")
    tab_practice, tab_browse, tab_stats = st.tabs(["Practicar", "Explorar", "Progreso"])
    with tab_practice:
        practice_view(bank, by_id, user["id"])
    with tab_browse:
        browse_view(bank, user["id"])
    with tab_stats:
        stats_view(bank, user["id"])


if __name__ == "__main__":
    main()
