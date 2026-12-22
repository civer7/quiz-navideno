"""Quiz Navideño en Vivo con la Ruleta del Grinch.

El estado vive en memoria, por eso se ejecuta con UN solo worker (ver render.yaml).
"""
import io
import os
import random
import re
import secrets
import threading
import time
from urllib.parse import parse_qs, urlsplit

import qrcode
from flask import Flask, jsonify, request, send_file, send_from_directory
from werkzeug.exceptions import HTTPException

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ROOM_TTL = 3 * 3600        # segundos sin actividad antes de borrar una sala
MAX_ROOMS = 500
MAX_PLAYERS = 100
POINTS = 1000
RETO_TIME = 15             # segundos del reto de la ruleta
RETO_BONUS = 1500
QUESTION_TIME = 10         # segundos para responder cada pregunta
RESULT_TIME = 2            # segundos mostrando el resultado antes de pasar sola
SPEED_BONUS = 500          # puntos extra máximos por responder rápido
TOP_N = 5                  # la ruleta elige entre los N primeros
ROULETTE_COUNT = 3         # ruletas sorpresa por partida, en momentos al azar
CODE_RE = re.compile(r"^[0-9]{6}$")


def Q(question, options, correct, mult=1, tag=None):
    return {"question": question, "options": options, "correct": correct,
            "points": POINTS * mult, "tag": tag}


QUESTIONS = [
    Q("¿En qué ciudad nació Jesús según los Evangelios?", ["Nazaret", "Belén", "Jerusalén", "Cafarnaúm"], 1),
    Q("¿Quién recibió el anuncio del nacimiento de Jesús por medio del ángel Gabriel?", ["Isabel", "Marta", "María", "Ana"], 2),
    Q("¿Qué regalo NO llevaron los Reyes Magos al Niño Jesús?", ["Oro", "Mirra", "Incienso", "Plata"], 3),
    Q("¿Cómo se llamaba el rey que se sintió amenazado por el nacimiento de Jesús?", ["Herodes", "César Augusto", "Poncio Pilato", "Arquelao"], 0, 2, "Estrella doble"),
    Q("¿Quiénes recibieron primero la noticia del nacimiento de Jesús según el Evangelio de Lucas?", ["Los Reyes Magos", "Los sacerdotes", "Los pastores", "Los escribas"], 2),
    Q("¿Qué oficio tenía José, el padre terrenal de Jesús?", ["Albañil", "Pescador", "Carpintero", "Herrero"], 2),
    Q("¿Qué estrella siguieron los Magos para encontrar al Niño Jesús?", ["La Estrella de Oriente", "La Estrella Polar", "Sirio", "Venus"], 0, 3, "El regalo del Gordo"),
    Q("¿A qué país huyeron María y José con el Niño Jesús para escapar de Herodes?", ["Siria", "Egipto", "Roma", "Grecia"], 1),
    Q("Según la tradición, ¿cuál de estos nombres NO corresponde a uno de los Reyes Magos?", ["Gaspar", "Melchor", "Baltasar", "Matías"], 3),
    Q("¿Qué significa el nombre «Emmanuel», asociado al nacimiento de Jesús?", ["Rey de paz", "Dios con nosotros", "Hijo prometido", "Luz del mundo"], 1, 5, "¡El Gran Final!"),
]

RETOS = [
    Q("¿Cómo se llama el reno de la nariz roja?", ["Rodolfo", "Cometa", "Trueno", "Cupido"], 0),
    Q("¿Qué personaje verde quiso robarse la Navidad?", ["Shrek", "El Grinch", "Hulk", "Yoda"], 1),
    Q("¿Cuántos Reyes Magos visitaron al Niño según la tradición?", ["Dos", "Tres", "Cuatro", "Doce"], 1),
]

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 4096
lock = threading.RLock()
rooms = {}

CSP = ("default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
       "script-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")


@app.after_request
def secure_headers(resp):
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["Content-Security-Policy"] = CSP
    if request.path.startswith("/api/"):
        resp.headers["Cache-Control"] = "no-store"
    return resp


@app.errorhandler(HTTPException)
def http_error(e):
    return jsonify(error=e.description), e.code


def fail(msg, status):
    return jsonify(error=msg), status


def body():
    d = request.get_json(silent=True)
    return d if isinstance(d, dict) else {}


def get_room(code):
    code = str(code or "").strip()
    g = rooms.get(code) if CODE_RE.match(code) else None
    if g:
        g["seen"] = time.time()
    return g


def is_host(g, token):
    return secrets.compare_digest(str(token or "").encode(), g["host"].encode())


def bump(g):
    g["rev"] += 1
    if g["phase"] != "result":
        g["rs"] = None
    elif not g.get("rs"):
        g["rs"] = time.time()    # momento en que se mostró el resultado


def purge():
    now = time.time()
    for code in [c for c, g in rooms.items() if now - g["seen"] > ROOM_TTL]:
        del rooms[code]


def new_code():
    while True:
        code = "".join(str(secrets.randbelow(10)) for _ in range(6))
        if code not in rooms:
            return code


def ranking(g):
    return sorted(g["players"].items(), key=lambda kv: (-kv[1]["score"], kv[1]["time"], kv[1]["name"].lower()))


def advance(g):
    if g["index"] + 1 >= len(QUESTIONS):
        g["phase"] = "finished"
        return
    g["index"] += 1
    g["phase"], g["winner"] = "question", None
    g["opened"] = time.time()
    for p in g["players"].values():
        p["answered"] = False


def start_roulette(g):
    top = ranking(g)[:TOP_N]
    hist = g.setdefault("reto_hist", set())   # quienes ya tuvieron reto
    pool = [kv for kv in top if kv[0] not in hist] or top
    g["roulette_done"].add(g["index"])
    q = RETOS[(len(g["roulette_done"]) - 1) % len(RETOS)]
    g["reto"] = {"target": secrets.choice(pool)[0], "candidates": [v["name"] for _, v in top],
                 "passed": False, "q": q, "out": None}
    hist.add(g["reto"]["target"])
    g["phase"] = "ruleta"


def resolve_reto(g, choice):
    r = g["reto"]
    p = g["players"][r["target"]]
    ok = choice == r["q"]["correct"]
    to = None
    if ok:
        delta = RETO_BONUS * (2 if r["passed"] else 1)
        p["score"] += delta
    else:
        delta = int(p["score"] * (0.75 if r["passed"] else 0.5))
        p["score"] -= delta
        others = [v for t, v in ranking(g) if t != r["target"]]
        if others:
            to = others[-1]      # el último de la tabla recibe los puntos
            to["score"] += delta
    r["out"] = {"ok": ok, "name": p["name"], "delta": delta, "to": to["name"] if to else None}
    g["phase"] = "reto_result"


@app.get("/")
def home():
    return send_from_directory(BASE_DIR, "index.html", max_age=0)


@app.get("/healthz")
def healthz():
    return jsonify(ok=True, rooms=len(rooms))


@app.get("/api/qr")
def qr_image():
    url = request.args.get("url", "")
    try:
        parsed = urlsplit(url)
        code = parse_qs(parsed.query).get("code", [""])[0]
    except ValueError:
        return fail("URL inválida", 400)
    if parsed.scheme not in ("http", "https") or parsed.netloc != request.host or len(url) > 500:
        return fail("URL inválida", 400)
    with lock:
        if get_room(code) is None:
            return fail("Sala inexistente", 404)
    buf = io.BytesIO()
    qrcode.make(url, box_size=8, border=2).save(buf, format="PNG")
    buf.seek(0)
    return send_file(buf, mimetype="image/png", max_age=0)


@app.post("/api/create")
def create():
    with lock:
        purge()
        if len(rooms) >= MAX_ROOMS:
            return fail("Servidor ocupado, intenta en unos minutos", 503)
        code, token = new_code(), secrets.token_urlsafe(32)
        rooms[code] = {"host": token, "players": {}, "index": -1, "phase": "lobby", "winner": None,
                       "rev": 0, "seen": time.time(), "opened": time.time(),
                       "reto": None, "roulette_done": set(),
                       "roulette_at": set(random.sample(range(1, len(QUESTIONS) - 1), ROULETTE_COUNT))}
    return jsonify(code=code, token=token)


@app.post("/api/join")
def join():
    d = body()
    name = " ".join(str(d.get("name", "")).split())[:24]
    if not name:
        return fail("Escribe tu nombre", 400)
    with lock:
        g = get_room(d.get("code"))
        if g is None:
            return fail("Sala inexistente", 404)
        if g["phase"] != "lobby":
            return fail("La partida ya comenzó", 409)
        if len(g["players"]) >= MAX_PLAYERS:
            return fail("Sala llena", 409)
        if any(p["name"].casefold() == name.casefold() for p in g["players"].values()):
            return fail("Ese nombre ya está en uso", 409)
        token = secrets.token_urlsafe(24)
        g["players"][token] = {"name": name, "score": 0, "time": 0.0, "answered": False}
        bump(g)
    return jsonify(token=token)


@app.post("/api/next")
def next_question():
    d = body()
    with lock:
        g = get_room(d.get("code"))
        if g is None:
            return fail("Sala inexistente", 404)
        if not is_host(g, d.get("token")):
            return fail("No autorizado", 403)
        ph = g["phase"]
        if ph not in ("lobby", "result", "ruleta", "reto_result"):
            return fail("Primero cierra la pregunta", 409)
        if ph == "lobby" and not g["players"]:
            return fail("Espera a que se una al menos un jugador", 409)
        if (ph == "result" and g["index"] in g["roulette_at"] and g["index"] not in g["roulette_done"]
                and len(g["players"]) >= 2):
            start_roulette(g)
        elif ph == "ruleta":
            g["phase"], g["opened"] = "reto", time.time()
        else:
            advance(g)
        bump(g)
    return jsonify(ok=True)


@app.post("/api/close")
def close():
    d = body()
    with lock:
        g = get_room(d.get("code"))
        if g is None:
            return fail("Sala inexistente", 404)
        if not is_host(g, d.get("token")):
            return fail("No autorizado", 403)
        if g["phase"] == "question":
            g["phase"] = "result"
        elif g["phase"] == "reto":
            resolve_reto(g, None)
        else:
            return fail("No hay pregunta abierta", 409)
        bump(g)
    return jsonify(ok=True)


@app.post("/api/answer")
def answer():
    d = body()
    with lock:
        g = get_room(d.get("code"))
        if g is None:
            return fail("Sala inexistente", 404)
        p = g["players"].get(str(d.get("token", "")))
        if p is None:
            return fail("Jugador no autorizado", 403)
        if g["phase"] != "question":
            return fail("Pregunta cerrada", 409)
        if p["answered"]:
            return fail("Ya respondiste", 409)
        choice = d.get("choice")
        if type(choice) is not int or not 0 <= choice < 4:
            return fail("Opción inválida", 400)
        if time.time() - g["opened"] > QUESTION_TIME + 1:
            g["phase"] = "result"
            bump(g)
            return fail("Se acabó el tiempo", 409)
        p["answered"] = True
        q = QUESTIONS[g["index"]]
        correct = choice == q["correct"]
        if correct:
            first = g["winner"] is None
            elapsed = time.time() - g["opened"]
            bonus = int(SPEED_BONUS * max(0, 1 - elapsed / QUESTION_TIME))
            p["score"] += (q["points"] if first else q["points"] // 2) + bonus
            p["time"] += elapsed
            if first:
                g["winner"] = p["name"]
        if all(x["answered"] for x in g["players"].values()):
            g["phase"] = "result"   # todos respondieron: no hace falta esperar
        bump(g)
    return jsonify(correct=correct)


@app.post("/api/reto")
def reto():
    d = body()
    with lock:
        g = get_room(d.get("code"))
        if g is None:
            return fail("Sala inexistente", 404)
        if g["phase"] != "reto" or str(d.get("token", "")) != g["reto"]["target"]:
            return fail("Este reto no es tuyo", 403)
        choice = d.get("choice")
        if type(choice) is not int or not 0 <= choice < 4:
            return fail("Opción inválida", 400)
        resolve_reto(g, choice)
        bump(g)
    return jsonify(ok=True)


@app.post("/api/pass")
def pass_reto():
    d = body()
    with lock:
        g = get_room(d.get("code"))
        if g is None:
            return fail("Sala inexistente", 404)
        r = g["reto"]
        if g["phase"] != "reto" or str(d.get("token", "")) != r["target"] or r["passed"]:
            return fail("No puedes pasar este reto", 403)
        top = [t for t, _ in ranking(g)[:TOP_N] if t != r["target"]] or [t for t in g["players"] if t != r["target"]]
        if not top:
            return fail("No hay a quién pasarlo", 409)
        nuevos = [t for t in top if t not in g.setdefault("reto_hist", set())] or top
        r["target"], r["passed"], g["opened"] = secrets.choice(nuevos), True, time.time()
        g["reto_hist"].add(r["target"])
        bump(g)
    return jsonify(ok=True)


@app.get("/api/state")
def state():
    token = request.headers.get("X-Token", "")
    with lock:
        g = get_room(request.args.get("code"))
        if g is None:
            return fail("Sala inexistente", 404)
        host, p = is_host(g, token), g["players"].get(token)
        if not host and p is None:
            return fail("Acceso no autorizado", 403)
        if g["phase"] == "question" and time.time() - g["opened"] > QUESTION_TIME + 1:
            g["phase"] = "result"    # se acabó el tiempo
            bump(g)
        if g["phase"] == "reto" and time.time() - g["opened"] > RETO_TIME + 2:
            resolve_reto(g, None)    # se acabó el tiempo del reto
            bump(g)
        if g["phase"] == "result" and g.get("rs") and time.time() - g["rs"] >= RESULT_TIME:
            # pasa sola a la siguiente pregunta (o a la ruleta, o al podio)
            if g["index"] in g["roulette_at"] and g["index"] not in g["roulette_done"] and len(g["players"]) >= 2:
                start_roulette(g)
            else:
                advance(g)
            bump(g)
        if request.args.get("rev") == str(g["rev"]):
            return jsonify(unchanged=True)
        q = QUESTIONS[g["index"]] if g["index"] >= 0 else None
        board = [{"name": v["name"], "score": v["score"], "time": v["time"]} for _, v in ranking(g)]
        data = {
            "rev": g["rev"], "phase": g["phase"], "number": g["index"] + 1, "total": len(QUESTIONS),
            "board": board, "winner": g["winner"],
            "answered_count": sum(v["answered"] for v in g["players"].values()),
            "seconds_left": max(0, round(QUESTION_TIME - (time.time() - g["opened"]))) if g["phase"] == "question" else None,
            "question": {"question": q["question"], "options": q["options"],
                         "points": q["points"], "tag": q["tag"]} if q else None,
            "me": None if host else {"name": p["name"], "score": p["score"], "answered": p["answered"]},
        }
        if q and g["phase"] in ("result", "finished"):
            data["correct"] = q["correct"]
        r = g["reto"]
        if r and g["phase"] in ("ruleta", "reto", "reto_result"):
            ph = g["phase"]
            data["reto"] = {
                "target": g["players"][r["target"]]["name"], "candidates": r["candidates"],
                "passed": r["passed"], "mine": (not host) and token == r["target"],
                "seconds_left": max(0, round(RETO_TIME - (time.time() - g["opened"]))) if ph == "reto" else RETO_TIME,
                "question": {"question": r["q"]["question"], "options": r["q"]["options"]} if ph != "ruleta" else None,
                "out": r["out"], "correct": r["q"]["correct"] if ph == "reto_result" else None,
                "bonus": RETO_BONUS,
            }
    return jsonify(data)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), threaded=True)
