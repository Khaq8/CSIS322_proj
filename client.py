import socket
import json
import sys

HOST = "127.0.0.1"
PORT = 5000

def send_message(sock, msg):
    try:
        data = json.dumps(msg).encode("utf-8")
        sock.sendall(len(data).to_bytes(4, "big") + data)
        return True
    except (BrokenPipeError, ConnectionResetError, OSError):
        return False

def recv_message(sock):
    try:
        length_data = sock.recv(4)
        if not length_data:
            return None
        length = int.from_bytes(length_data, "big")
        if length > 1_048_576:
            raise ValueError("Message too large")
        data = b""
        while len(data) < length:
            chunk = sock.recv(length - len(data))
            if not chunk:
                return None
            data += chunk
        return json.loads(data.decode("utf-8"))
    except (json.JSONDecodeError, ValueError, ConnectionResetError, OSError):
        return None

def print_question(msg):
    print(f"\n{'='*50}")
    print(f"Question {msg['number']}/{msg['total']}: {msg['question']}")
    print(f"{'='*50}")
    for option in msg['options']:
        print(f"  {option}")
    print(f"{'='*50}")

def print_leaderboard(msg):
    print(f"\n{'='*50}")
    if msg.get('final'):
        print("🏆 FINAL LEADERBOARD 🏆")
    else:
        print("📊 CURRENT LEADERBOARD")
    print(f"{'='*50}")
    for player in msg['players']:
        status = "👑" if player['rank'] == 1 else "  "
        print(f"  {status} {player['rank']}. {player['name']}: {player['score']}/{player['total']}")
    print(f"{'='*50}")

def start_client():
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    client.settimeout(5.0)

    try:
        client.connect((HOST, PORT))
        client.settimeout(None)

        print("=" * 50)
        print("       TCP QUIZ GAME")
        print("=" * 50)

        while True:
            name = input("Enter your name: ").strip()
            if name:
                break
            print("Name cannot be empty!")

        send_message(client, {"type": "join", "name": name})

        response = recv_message(client)
        if not response:
            print("\nConnection error: No response from server")
            return

        if response.get("type") == "rejected":
            print(f"\n❌ {response.get('message', 'Connection rejected')}")
            return

        if response.get("type") != "joined":
            print(f"\nUnexpected response: {response}")
            return

        print(f"\n✅ Joined as '{name}' ({response['player_count']}/{response['max_players']} players)")
        print("Waiting for other players...")

        while True:
            msg = recv_message(client)
            if not msg:
                print("\n🔌 Connection lost")
                break

            msg_type = msg.get("type")

            if msg_type == "question":
                print_question(msg)
                while True:
                    answer = input("Your answer (A/B/C/D): ").strip().upper()
                    if answer in ["A", "B", "C", "D"]:
                        break
                    print("Please enter A, B, C, or D")
                
                send_message(client, {
                    "type": "answer",
                    "question_id": msg["id"],
                    "answer": answer
                })

            elif msg_type == "result":
                result_msg = msg.get("message", "")
                if msg.get("correct"):
                    print(f"\n✅ {result_msg}")
                else:
                    print(f"\n❌ {result_msg}")
                print(f"Current score: {msg.get('score', 0)}")

            elif msg_type == "leaderboard":
                print_leaderboard(msg)

            elif msg_type == "game_over":
                print(f"\n🎮 {msg.get('message', 'Game finished!')}")
                if msg.get("players"):
                    print_leaderboard({"players": msg["players"], "final": True})
                print("Thanks for playing!")
                break

            elif msg_type == "player_left":
                print(f"\n👋 {msg.get('name')} left the game (score: {msg.get('score', 0)})")

            elif msg_type == "server_shutdown":
                print(f"\n⚠️ {msg.get('message', 'Server shutting down')}")
                break

            elif msg_type == "error":
                print(f"\n⚠️ Server error: {msg.get('message')}")

            elif msg_type == "pong":
                pass
        

    except ConnectionRefusedError:
        print(f"\n❌ Could not connect to server at {HOST}:{PORT}")
        print("Make sure the server is running!")
    except ConnectionResetError:
        print("\n🔌 Server closed the connection")
    except ConnectionError as e:
        print(f"\n🔌 Connection error: {e}")
    except KeyboardInterrupt:
        print("\n\n👋 You left the game.")
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
    finally:
        try:
            client.close()
        except:
            pass

    input("\nPress Enter to exit...")

if __name__ == "__main__":
    start_client()
