import socket
import threading
import logging
from datetime import datetime

HOST = "127.0.0.1"
PORT = 5000
leaderboard = []
lock = threading.Lock()
clients = {}
clients_lock = threading.Lock()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.FileHandler("server.log", encoding="utf-8"),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger("QUIZ_SERVER")

questions = [
    {
        "question": "What does IP stand for in networking?",
        "options": ["A. Internet Protocol.", "B. Information Protocol", "C. Internal Protocol", "D. Internet Provider"],
        "answer": "A"
    },
    {
        "question": "Which port number is used by HTTP?",
        "options": ["A. 22", "B. 80", "C. 443", "D. 25"],
        "answer": "B"
    },
    {
        "question": "What does DNS stand for?",
        "options": ["A. Data Name Server", "B. Domain Name System", "C. Digital Network Service", "D. Domain Network Setup"],
        "answer": "B"
    },
    {
        "question": "Which of the following is NOT a layer in the OSI model?",
        "options": ["A. Transport", "B. Application", "C. Physical", "D. Internet"],
        "answer": "D"
    },
    {
        "question": "How many bits are in a byte?",
        "options": ["A. 4", "B. 16", "C. 32", "D. 8"],
        "answer": "D"
    }
]


def print_leaderboard():
    logger.info("========== LEADERBOARD ==========")

    with lock:
        sorted_players = sorted(
            leaderboard,
            key=lambda player: player["score"],
            reverse=True
        )

        for i, player in enumerate(sorted_players, start=1):
            logger.info(
                "%d. %s | Score: %d/%d",
                i,
                player["name"],
                player["score"],
                len(questions)
            )

    logger.info("=================================")


def update_client_status(address, name, status):
    with clients_lock:
        if address in clients:
            clients[address]["status"] = status
            clients[address]["last_update"] = datetime.now()

    logger.info(
        "CLIENT STATUS | Name: %s | Address: %s | Status: %s",
        name,
        address,
        status
    )


def handle_client(client_socket, address):

    name = "Unknown"
    completed = False
    score = 0

    logger.info("NEW CONNECTION | Address: %s", address)

    try:
        with clients_lock:
            clients[address] = {
                "name": name,
                "status": "CONNECTED",
                "last_update": datetime.now()
            }

        name_data = client_socket.recv(1024)

        if not name_data:
            logger.warning(
                "DISCONNECTED | Address: %s | Reason: No player name received",
                address
            )
            return
        name = name_data.decode().strip()
        with clients_lock:
            clients[address]["name"] = name

        update_client_status(address, name, "PLAYING")

        logger.info(
            "GAME STARTED | Player: %s | Address: %s",
            name,
            address
        )

        for i, q in enumerate(questions, start=1):

            while True:
                message = f"\nQuestion {i}: {q['question']}\n"

                for option in q["options"]:
                    message += option + "\n"

                message += "\nYour answer (A/B/C/D): "
                client_socket.sendall(message.encode())
                answer_data = client_socket.recv(1024)

                if not answer_data:
                    raise ConnectionError("Client closed connection")

                answer = answer_data.decode().strip().upper()
                if answer not in ["A", "B", "C", "D"]:

                    logger.warning(
                        "INVALID INPUT | Player: %s | Question: %d/%d | Input: %s",
                        name,
                        i,
                        len(questions),
                        repr(answer)
                    )

                    client_socket.sendall(
                        b"INVALID INPUT! Please enter A, B, C, or D."
                    )

                    continue

                if answer == q["answer"]:
                    score += 1
                    result = "Correct!"
                    answer_status = "CORRECT"
                else:
                    result = f"Wrong! Correct answer: {q['answer']}"
                    answer_status = "WRONG"

                logger.info(
                    "ANSWER | Player: %s | Question: %d/%d | "
                    "Answer: %s | Result: %s | Score: %d",
                    name,
                    i,
                    len(questions),
                    answer,
                    answer_status,
                    score
                )

                client_socket.sendall(result.encode())
                break

        final_message = (
            f"\nGame finished, {name}!\n"
            f"Your score: {score}/5\n"
        )

        client_socket.sendall(final_message.encode())
        completed = True

        with lock:
            leaderboard.append({
                "name": name,
                "score": score
            })

        update_client_status(address, name, "FINISHED")

        logger.info(
            "GAME FINISHED | Player: %s | Score: %d/%d",
            name,
            score,
            len(questions)
        )

        print_leaderboard()

    except ConnectionResetError:
        logger.warning(
            "DISCONNECTED | Player: %s | Address: %s | "
            "Reason: Connection reset unexpectedly | Progress: %d/%d",
            name,
            address,
            score,
            len(questions)
        )

    except BrokenPipeError:
        logger.warning(
            "DISCONNECTED | Player: %s | Address: %s | "
            "Reason: Connection lost while sending data",
            name,
            address
        )

    except ConnectionError as error:
        logger.warning(
            "DISCONNECTED | Player: %s | Address: %s | Reason: %s",
            name,
            address,
            error
        )

    except Exception:
        logger.exception(
            "ERROR | Player: %s | Address: %s",
            name,
            address
        )

    finally:
        if not completed:
            update_client_status(address, name, "DISCONNECTED")

        client_socket.close()
        with clients_lock:
            clients.pop(address, None)

        logger.info(
            "CONNECTION CLOSED | Player: %s | Address: %s",
            name,
            address
        )


def start_server():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((HOST, PORT))
    server.listen()
    logger.info("========================================")
    logger.info("TCP QUIZ SERVER STARTED")
    logger.info("Host: %s", HOST)
    logger.info("Port: %d", PORT)
    logger.info("Questions: %d", len(questions))
    logger.info("Waiting for clients...")
    logger.info("========================================")

    try:
        while True:
            client_socket, address = server.accept()
            logger.info(
                "ACCEPTED CONNECTION | Address: %s",
                address
            )
            thread = threading.Thread(
                target=handle_client,
                args=(client_socket, address),
                daemon=True
            )
            thread.start()

    except KeyboardInterrupt:
        logger.info("SERVER SHUTTING DOWN...")

    finally:
        server.close()
        logger.info("SERVER STOPPED")


if __name__ == "__main__":
    start_server()
