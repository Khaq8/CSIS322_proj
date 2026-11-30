import socket

HOST = "127.0.0.1"
PORT = 5000

def receive_message(client):
    data = client.recv(1024)

    if not data:
        raise ConnectionError("Server disconnected")

    return data.decode()

def start_client():

    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    try:
        client.connect((HOST, PORT))

        print("================================")
        print("          TCP QUIZ GAME")
        print("================================")

        name = input("Enter your name: ").strip()

        client.sendall(name.encode())

        for i in range(5):

            while True:
                question = receive_message(client)
                print("\n" + question)
                answer = input().strip().upper()
                client.sendall(answer.encode())
                result = receive_message(client)
                print("\n" + result)

                if result.startswith("INVALID INPUT"):
                    print("Please try again!")
                    continue
                break

        final_result = receive_message(client)
        print(final_result)

    except ConnectionError as error:
        print(f"\nConnection error: {error}")

    except KeyboardInterrupt:
        print("\nYou left the game.")

    finally:
        client.close()

if __name__ == "__main__":
    start_client()
