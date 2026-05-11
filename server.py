import socket
import threading
from datetime import datetime


# ---------- Colors ----------
class Colors:
    INFO = "\033[94m"
    CONNECT = "\033[92m"
    WARNING = "\033[93m"
    ERROR = "\033[91m"
    RESET = "\033[0m"


# ---------- Server config ----------
HOST = '0.0.0.0'
PORT = 10000

clients = {}
lock = threading.Lock()


# ---------- Broadcast helpers ----------
def broadcast_system(message: str):
    with lock:
        sockets = list(clients.values())

    for sock in sockets:
        try:
            sock.sendall(f"SYSTEM:{message}".encode('utf-8'))
        except:
            pass


def broadcast_users_list():
    with lock:
        users = ", ".join(clients.keys())
    broadcast_system(f"Online users: {users}")


# ---------- Client handler ----------
def handle_client(conn, addr):
    name = None

    try:
        conn.sendall("Enter your username:".encode('utf-8'))
        name = conn.recv(1024).decode('utf-8').strip()

        with lock:
            if name in clients:
                conn.sendall("ERROR:Username already in use. Connection closed.".encode('utf-8'))
                conn.close()
                return
            clients[name] = conn

        print(f"{Colors.CONNECT}[SERVER] {name} connected from {addr}{Colors.RESET}")
        conn.sendall(f"SYSTEM:Welcome {name}! You can now send messages.".encode('utf-8'))

        broadcast_users_list()

        while True:
            data = conn.recv(1024)
            if not data:
                break

            data_str = data.decode('utf-8').strip()

            if data_str == "/users":
                with lock:
                    users = ", ".join(clients.keys())
                conn.sendall(f"SYSTEM:Online users: {users}".encode('utf-8'))
                continue

            if data_str.startswith("all:"):
                msg = data_str[4:]
                with lock:
                    for user, sock in clients.items():
                        if user != name:
                            sock.sendall(f"USER:[Broadcast from {name}]: {msg}".encode('utf-8'))
                continue

            if data_str.startswith("to:"):
                try:
                    target_name, msg = data_str[3:].split(";", 1)
                except ValueError:
                    conn.sendall("SYSTEM:Invalid format. Use: to:<username>;<message>".encode('utf-8'))
                    continue

                with lock:
                    if target_name in clients:
                        timestamp = datetime.now().strftime("%H:%M:%S")
                        clients[target_name].sendall(
                            f"USER:[{timestamp}] From {name}: {msg}".encode('utf-8')
                        )
                        conn.sendall(f"SYSTEM:Message sent to {target_name}.".encode('utf-8'))
                    else:
                        conn.sendall(f"SYSTEM:User {target_name} is not online.".encode('utf-8'))
                continue

            conn.sendall("SYSTEM:Invalid command or format.".encode('utf-8'))

    except ConnectionResetError:
        print(f"{Colors.ERROR}[SERVER] {addr} disconnected unexpectedly{Colors.RESET}")

    finally:
        with lock:
            if name in clients:
                del clients[name]

        broadcast_system(f"User {name} disconnected.")
        broadcast_users_list()

        conn.close()
        print(f"{Colors.WARNING}[SERVER] {name} disconnected{Colors.RESET}")


# ---------- Server start ----------
def start_server():
    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_socket.bind((HOST, PORT))
    server_socket.listen()
    print(f"{Colors.INFO}[SERVER] Listening on {HOST}:{PORT}{Colors.RESET}")

    while True:
        conn, addr = server_socket.accept()
        threading.Thread(
            target=handle_client,
            args=(conn, addr),
            daemon=True
        ).start()


if __name__ == "__main__":
    start_server()