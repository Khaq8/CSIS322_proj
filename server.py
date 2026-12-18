import socket
import threading
import logging
import json
import time

HOST = "127.0.0.1"
PORT = 5000

MIN_PLAYERS = 3
COUNTDOWN_SECONDS = 15

game_state = {
    "phase": "WAITING",
    "players": {},
    "current_question": 0,
    "answers_received": set(),
    "max_players": 3,
    "question_start_time": 0,
    
}
game_lock = threading.RLock()

leaderboard = []
leaderboard_lock = threading.Lock()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.FileHandler("server.log", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger("QUIZ_SERVER")

questions = [
    {"id": 1, "question": "What does IP stand for in networking?",
     "options": ["A. Internet Protocol.", "B. Information Protocol", "C. Internal Protocol", "D. Internet Provider"],
     "answer": "A"},
    {"id": 2, "question": "Which port number is used by HTTP?",
     "options": ["A. 22", "B. 80", "C. 443", "D. 25"],
     "answer": "B"},
    {"id": 3, "question": "What does DNS stand for?",
     "options": ["A. Data Name Server", "B. Domain Name System", "C. Digital Network Service", "D. Domain Network Setup"],
     "answer": "B"},
    {"id": 4, "question": "Which of the following is NOT a layer in the OSI model?",
     "options": ["A. Transport", "B. Application", "C. Physical", "D. Internet"],
     "answer": "D"},
    {"id": 5, "question": "How many bits are in a byte?",
     "options": ["A. 4", "B. 16", "C. 32", "D. 8"],
     "answer": "D"},
]
TOTAL_QUESTIONS = len(questions)

def _recv_exact(sock, n):
    data = b""
    while len(data) < n:
        chunk = sock.recv(n - len(data))
        if not chunk:
            return None
        data += chunk
    return data


def send_message(sock, msg):
    try:
        data = json.dumps(msg).encode("utf-8")
        sock.sendall(len(data).to_bytes(4, "big") + data)
        return True
    except (BrokenPipeError, ConnectionResetError, OSError):
        return False


def recv_message(sock):
    length_data = _recv_exact(sock, 4)
    if length_data is None:
        return None
    length = int.from_bytes(length_data, "big")
    if length > 1_048_576:
        return None
    data = _recv_exact(sock, length)
    if data is None:
        return None
    try:
        return json.loads(data.decode("utf-8"))
    except json.JSONDecodeError:
        return None

def validate_name(name, existing_names):
    name = name.strip()
    if not name:
        return False, "Name cannot be empty"
    if len(name) > 20:
        return False, "Name too long (max 20 characters)"
    if name in existing_names:
        return False, "Name already taken"
    return True, ""


def broadcast(msg, exclude=None):
    if exclude is None:
        exclude = set()
    with game_lock:
        for addr, player in game_state["players"].items():
            if addr not in exclude and player["status"] in ("PLAYING", "FINISHED"):
                send_message(player["socket"], msg)


def build_leaderboard_data():
    with leaderboard_lock:
        sorted_players = sorted(leaderboard, key=lambda p: p["score"], reverse=True)
    return {
        "type": "leaderboard",
        "final": False,
        "players": [
            {"rank": i + 1, "name": p["name"], "score": p["score"], "total": TOTAL_QUESTIONS}
            for i, p in enumerate(sorted_players)
        ],
    }


def broadcast_leaderboard(final=False):
    msg = build_leaderboard_data()
    msg["final"] = final
    broadcast(msg)


def send_question_to_all():
    q = questions[game_state["current_question"]]
    msg = {
        "type": "question",
        "id": q["id"],
        "number": game_state["current_question"] + 1,
        "total": TOTAL_QUESTIONS,
        "question": q["question"],
        "options": q["options"],
    }
    broadcast(msg)


def check_all_answered():
    with game_lock:
        active = [a for a, p in game_state["players"].items() if p["status"] == "PLAYING"]
        if not active:
            return True
        qid = questions[game_state["current_question"]]["id"]
        return all(qid in game_state["players"][a]["answered"] for a in active)


def advance_question():
    with game_lock:
        game_state["current_question"] += 1
        game_state["answers_received"].clear()
        for p in game_state["players"].values():
            if p["status"] == "PLAYING":
                p["answered"] = set()
        if game_state["current_question"] >= TOTAL_QUESTIONS:
            _do_finish()
        else:
            send_question_to_all()
            game_state["question_start_time"] = time.time()


def _do_finish():
    with game_lock:
        for p in game_state["players"].values():
            if p["status"] == "PLAYING":
                p["status"] = "FINISHED"
    with leaderboard_lock:
        for p in game_state["players"].values():
            leaderboard.append({"name": p["name"], "score": p["score"]})
    broadcast_leaderboard(final=True)
    broadcast({"type": "game_over", "message": "Game finished!"})
    logger.info("GAME FINISHED - Final leaderboard:")
    with leaderboard_lock:
        for i, p in enumerate(sorted(leaderboard, key=lambda x: x["score"], reverse=True), 1):
            logger.info("  %d. %s | Score: %d/%d", i, p["name"], p["score"], TOTAL_QUESTIONS)


def start_game():
    with game_lock:
        if game_state["phase"] != "WAITING":
            return
        if len(game_state["players"]) < MIN_PLAYERS:
            logger.warning("Cannot start: need %d players, have %d", MIN_PLAYERS, len(game_state["players"]))
            return
        # Enter countdown phase instead of starting right away
        game_state["phase"] = "COUNTDOWN"
        timer = threading.Timer(COUNTDOWN_SECONDS, _begin_game_after_countdown)
        timer.daemon = True
        timer.start()
    logger.info("COUNTDOWN STARTED | %d seconds | Players: %d", COUNTDOWN_SECONDS, len(game_state["players"]))
    broadcast({
        "type": "countdown",
        "seconds": COUNTDOWN_SECONDS,
        "message": f"Game starting in {COUNTDOWN_SECONDS} seconds..."
    })

def _begin_game_after_countdown():
    with game_lock:
        if game_state["phase"] != "COUNTDOWN":
            return
        game_state["phase"] = "ACTIVE"
        game_state["current_question"] = 0
        game_state["answers_received"].clear()
        for p in game_state["players"].values():
            p["status"] = "PLAYING"
            p["answered"] = set()
            p["score"] = 0
    logger.info("GAME STARTED | Players: %d", len(game_state["players"]))
    send_question_to_all()
    game_state["question_start_time"] = time.time()

def reset_state():
    """Reset game state so a new game can start."""
    global leaderboard
    with game_lock:
        game_state["phase"] = "WAITING"
        game_state["players"] = {}
        game_state["current_question"] = 0
        game_state["answers_received"].clear()
        game_state["question_start_time"] = 0
    with leaderboard_lock:
        leaderboard.clear()
    logger.info("STATE RESET")

def handle_answer(player_addr, msg):
    with game_lock:
        if game_state["phase"] != "ACTIVE":
            return
        player = game_state["players"].get(player_addr)
        if not player or player["status"] != "PLAYING":
            return

        qid = msg.get("question_id")
        answer = msg.get("answer", "").strip().upper()

        if qid != questions[game_state["current_question"]]["id"]:
            logger.warning("STALE QUESTION | %s | expected %d got %s",
                           player["name"], questions[game_state["current_question"]]["id"], qid)
            return

        if qid in player["answered"]:
            logger.warning("DUPLICATE ANSWER | %s | Q%d", player["name"], qid)
            return

        if answer not in ("A", "B", "C", "D"):
            send_message(player["socket"], {
                "type": "result", "question_id": qid, "correct": False,
                "message": "INVALID INPUT! Please enter A, B, C, or D.",
                "score": player["score"],
            })
            return

        player["answered"].add(qid)
        correct = answer == questions[game_state["current_question"]]["answer"]
        if correct:
            player["score"] += 1

        logger.info("ANSWER | %s | Q%d/%d | %s -> %s | score=%d",
                    player["name"], game_state["current_question"] + 1,
                    TOTAL_QUESTIONS, answer, "CORRECT" if correct else "WRONG",
                    player["score"])

        send_message(player["socket"], {
            "type": "result", "question_id": qid, "correct": correct,
            "message": "Correct!" if correct else f"Wrong! Correct answer: {questions[game_state['current_question']]['answer']}",
            "score": player["score"],
        })

        if check_all_answered():
            advance_question()


def handle_disconnect(player_addr, name):
    with game_lock:
        player = game_state["players"].pop(player_addr, None)
    if not player:
        return

    if player["status"] == "PLAYING" and game_state["phase"] == "ACTIVE":
        with leaderboard_lock:
            leaderboard.append({"name": name, "score": player["score"]})
        logger.info("PLAYER LEFT | %s | score=%d", name, player["score"])
        broadcast({"type": "player_left", "name": name, "score": player["score"]})
        if check_all_answered():
            advance_question()
    else:
        broadcast({"type": "player_left", "name": name, "score": player["score"]})
        broadcast_leaderboard()


def handle_client(sock, address):
    name = "Unknown"
    addr = f"{address[0]}:{address[1]}"
    logger.info("NEW CONNECTION | %s", addr)
    try:
        msg = recv_message(sock)
        if not msg:
            return

        msg_type = msg.get("type")

        if msg_type == "reset":
            reset_state()
            send_message(sock, {"type": "reset_done"})
            return

        if msg_type != "join":
            send_message(sock, {"type": "error", "message": "Expected join message"})
            return

        raw_name = msg.get("name", "").strip()

        with game_lock:
            if game_state["phase"] == "ACTIVE":
                send_message(sock, {"type": "rejected",
                                     "message": "Game already in progress. Please try again later."})
                return
            if game_state["phase"] == "FINISHED":
                send_message(sock, {"type": "rejected",
                                     "message": "Game has ended. Server needs a restart or state reset."})
                return

            existing = {p["name"] for p in game_state["players"].values()}
            ok, err = validate_name(raw_name, existing)
            if not ok:
                send_message(sock, {"type": "rejected", "message": err})
                return

            if len(game_state["players"]) >= game_state["max_players"]:
                send_message(sock, {"type": "rejected",
                                     "message": f"Game full (max {game_state['max_players']} players)"})
                return

            name = raw_name
            game_state["players"][addr] = {
                "name": name, "socket": sock, "score": 0,
                "answered": set(), "status": "CONNECTED",
            }

        send_message(sock, {
            "type": "joined", "name": name,
            "player_count": len(game_state["players"]),
            "max_players": game_state["max_players"],
        })
        logger.info("PLAYER JOINED | %s | %s | %d/%d",
                    name, addr, len(game_state["players"]), game_state["max_players"])

        with game_lock:
            if len(game_state["players"]) >= 2 and game_state["phase"] == "WAITING":
                def _delayed_start():
                    time.sleep(3)
                    start_game()
                threading.Thread(target=_delayed_start, daemon=True).start()

        while True:
            msg = recv_message(sock)
            if not msg:
                break
            t = msg.get("type")
            if t == "answer":
                handle_answer(addr, msg)
            elif t == "reset":
                reset_state()
                send_message(sock, {"type": "reset_done"})
            elif t == "ping":
                send_message(sock, {"type": "pong"})

    except ConnectionResetError:
        logger.warning("DISCONNECTED | %s | reset", name)
    except Exception:
        logger.exception("ERROR | %s | %s", name, addr)
    finally:
        handle_disconnect(addr, name)
        sock.close()

def start_server():
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((HOST, PORT))
    srv.listen()
    logger.info("TCP QUIZ SERVER STARTED | %s:%d | %d questions | max %d players",
                HOST, PORT, TOTAL_QUESTIONS, game_state["max_players"])

    try:
        while True:
            csock, addr = srv.accept()
            threading.Thread(target=handle_client, args=(csock, addr), daemon=True).start()
    except KeyboardInterrupt:
        logger.info("SERVER SHUTTING DOWN")
    finally:
        srv.close()
        logger.info("SERVER STOPPED")


if __name__ == "__main__":
    start_server()
