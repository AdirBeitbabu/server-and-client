import socket
import threading
import tkinter as tk
from tkinter import ttk, messagebox

HOST = "127.0.0.1"
PORT = 10000


def safe_decode(b: bytes) -> str:
    return b.decode("utf-8", errors="replace")


class BubbleChat(tk.Frame):
    """אזור הודעות עם בועות (פשוט ומודרני יחסית)"""
    def __init__(self, master, bg="#ECE5DD"):
        super().__init__(master, bg=bg)
        self.bg = bg

        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0)
        self.scroll = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.scroll.set)

        self.inner = tk.Frame(self.canvas, bg=bg)
        self.inner_id = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")

        self.canvas.pack(side="left", fill="both", expand=True)
        self.scroll.pack(side="right", fill="y")

        self.inner.bind("<Configure>", self._on_inner_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)

        # scroll wheel (Windows)
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)

    def _on_inner_configure(self, _event=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas_configure(self, event):
        self.canvas.itemconfig(self.inner_id, width=event.width)

    def _on_mousewheel(self, event):
        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def add(self, text, side="left", kind="user"):
        row = tk.Frame(self.inner, bg=self.bg)
        row.pack(fill="x", pady=4, padx=10)

        if kind == "system":
            label = tk.Label(
                row, text=text, bg="#DDE3EA", fg="#2B2B2B",
                font=("Segoe UI", 9), padx=10, pady=6, wraplength=560, justify="center"
            )
            label.pack()
            self.after(0, lambda: self.canvas.yview_moveto(1.0))
            return

        bubble_bg, bubble_fg = "#FFFFFF", "#111111"
        if kind == "error":
            bubble_bg, bubble_fg = "#FDE2E1", "#8A0000"
        if side == "right":
            bubble_bg, bubble_fg = "#DCF8C6", "#111111"

        left_spacer = tk.Frame(row, bg=self.bg)
        right_spacer = tk.Frame(row, bg=self.bg)

        bubble = tk.Frame(row, bg=bubble_bg, padx=10, pady=6)
        label = tk.Label(
            bubble, text=text, bg=bubble_bg, fg=bubble_fg,
            font=("Segoe UI", 10), wraplength=560, justify="left"
        )
        label.pack()

        if side == "right":
            left_spacer.pack(side="left", fill="x", expand=True)
            bubble.pack(side="right", anchor="e")
        else:
            bubble.pack(side="left", anchor="w")
            right_spacer.pack(side="right", fill="x", expand=True)

        self.after(0, lambda: self.canvas.yview_moveto(1.0))


class ChatWindow:
    """חלון צ'אט עבור שם משתמש אחד (socket אחד)"""
    def __init__(self, master, username: str):
        self.master = master
        self.username = username
        self.sock = None
        self.connected = False

        self.win = tk.Toplevel(master)
        self.win.title(f"Chat — {username}")
        self.win.geometry("980x600")
        self.win.minsize(860, 520)
        self.win.protocol("WM_DELETE_WINDOW", self.on_close)

        # ttk styling
        style = ttk.Style(self.win)
        style.theme_use("clam")
        style.configure("Header.TFrame", background="#075E54")
        style.configure("Header.TLabel", background="#075E54", foreground="white", font=("Segoe UI", 11, "bold"))
        style.configure("SubHeader.TLabel", background="#075E54", foreground="#D7F7F0", font=("Segoe UI", 9))
        style.configure("TButton", padding=8)

        # header
        header = ttk.Frame(self.win, style="Header.TFrame")
        header.pack(fill="x")

        left = ttk.Frame(header, style="Header.TFrame")
        left.pack(side="left", padx=12, pady=10)
        ttk.Label(left, text=username, style="Header.TLabel").pack(anchor="w")
        self.status_var = tk.StringVar(value="Disconnected")
        ttk.Label(left, textvariable=self.status_var, style="SubHeader.TLabel").pack(anchor="w")

        right = ttk.Frame(header, style="Header.TFrame")
        right.pack(side="right", padx=12, pady=10)
        ttk.Button(right, text="Connect", command=self.connect).pack(side="left")
        ttk.Button(right, text="Disconnect", command=self.disconnect).pack(side="left", padx=(8, 0))
        ttk.Button(right, text="Users", command=self.request_users).pack(side="left", padx=(8, 0))

        # body
        body = tk.Frame(self.win, bg="#ECE5DD")
        body.pack(fill="both", expand=True)

        self.chat = BubbleChat(body, bg="#ECE5DD")
        self.chat.pack(side="left", fill="both", expand=True)

        side = tk.Frame(body, bg="#F7F7F7", width=240)
        side.pack(side="right", fill="y")

        tk.Label(side, text="Online Users", bg="#F7F7F7", fg="#444", font=("Segoe UI", 10, "bold")).pack(
            anchor="w", padx=10, pady=(10, 6)
        )

        self.users_list = tk.Listbox(side, font=("Segoe UI", 10))
        self.users_list.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.users_list.bind("<Double-Button-1>", self.on_user_double_click)

        # footer
        footer = tk.Frame(self.win, bg="#F0F0F0")
        footer.pack(fill="x")

        self.target_var = tk.StringVar(value="All")
        self.target_btn = ttk.Menubutton(footer, text="All ▼")
        self.target_menu = tk.Menu(self.target_btn, tearoff=0)
        self.target_btn["menu"] = self.target_menu
        self.target_btn.pack(side="left", padx=10, pady=10)

        self.msg_entry = ttk.Entry(footer)
        self.msg_entry.pack(side="left", fill="x", expand=True, padx=(0, 10), pady=10)
        self.msg_entry.bind("<Return>", lambda e: self.send_message())

        ttk.Button(footer, text="Send", command=self.send_message).pack(side="left", padx=(0, 10), pady=10)

        self.update_targets(["All"])

        self.chat.add("נפתח חלון צ'אט עבור המשתמש הזה. לחץ Connect כדי להתחבר.", kind="system")
        self.win.after(200, self.connect)

    # ---------- targets & users ----------
    def update_targets(self, targets):
        self.target_menu.delete(0, "end")
        for t in targets:
            self.target_menu.add_command(label=t, command=lambda v=t: self.set_target(v))

        if self.target_var.get() not in targets:
            self.set_target("All" if "All" in targets else targets[0])

    def set_target(self, target):
        self.target_var.set(target)
        self.target_btn.config(text=f"{target} ▼")

    def on_user_double_click(self, _event=None):
        sel = self.users_list.curselection()
        if not sel:
            return
        name = self.users_list.get(sel[0])
        if name:
            self.set_target(name)

    def update_users_list(self, usernames):
        self.users_list.delete(0, "end")
        for u in usernames:
            self.users_list.insert("end", u)

        targets = ["All"] + [u for u in usernames if u and u != self.username]
        self.update_targets(targets)

    # ---------- connection ----------
    def set_status(self, connected: bool):
        self.connected = connected
        self.status_var.set("Connected" if connected else "Disconnected")

    def connect(self):
        if self.connected:
            return

        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.connect((HOST, PORT))

            # handshake: prompt username
            _ = safe_decode(sock.recv(1024))
            sock.sendall(self.username.encode("utf-8"))

            # welcome/error
            resp = safe_decode(sock.recv(1024)).strip()
            if resp.startswith("ERROR:"):
                messagebox.showerror("Server error", resp[6:])
                sock.close()
                return

            self.sock = sock
            self.set_status(True)
            self.handle_incoming(resp)

            threading.Thread(target=self.receive_loop, daemon=True).start()
            self.request_users()

        except Exception as e:
            messagebox.showerror("Connection failed", str(e))
            self.disconnect()

    def disconnect(self):
        self.connected = False
        if self.sock:
            try:
                self.sock.close()
            except:
                pass
        self.sock = None
        self.set_status(False)
        self.chat.add("[Disconnected]", kind="system")
        self.update_users_list([])
        self.set_target("All")

    def on_close(self):
        self.disconnect()
        self.win.destroy()

    def receive_loop(self):
        while self.connected and self.sock:
            try:
                data = self.sock.recv(1024)
                if not data:
                    break
                msg = safe_decode(data)
                self.win.after(0, self.handle_incoming, msg)
            except:
                break

        if self.connected:
            self.win.after(0, self.chat.add, "Disconnected from server.", "left", "error")
        self.win.after(0, self.disconnect)

    # ---------- protocol handling ----------
    def handle_incoming(self, msg: str):
        msg = msg.strip()
        if not msg:
            return

        if msg.startswith("SYSTEM:"):
            text = msg[7:]
            self.chat.add(text, kind="system")

            if text.startswith("Online users:"):
                users_str = text.replace("Online users:", "").strip()
                usernames = [u.strip() for u in users_str.split(",") if u.strip()]
                self.update_users_list(usernames)

        elif msg.startswith("USER:"):
            text = msg[5:]
            self.chat.add(text, side="left", kind="user")

        elif msg.startswith("ERROR:"):
            self.chat.add(msg[6:], side="left", kind="error")

        else:
            self.chat.add(msg, side="left", kind="user")

    # ---------- actions ----------
    def request_users(self):
        if not self.connected or not self.sock:
            return
        try:
            self.sock.sendall("/users".encode("utf-8"))
        except:
            self.disconnect()

    def send_message(self):
        if not self.connected or not self.sock:
            return

        text = self.msg_entry.get().strip()
        if not text:
            return

        target = self.target_var.get()
        try:
            if target == "All":
                wire = f"all:{text}"
            else:
                wire = f"to:{target};{text}"

            self.sock.sendall(wire.encode("utf-8"))
            self.msg_entry.delete(0, "end")

            # show outgoing bubble (right)
            if target == "All":
                self.chat.add(f"To All: {text}", side="right", kind="user")
            else:
                self.chat.add(f"To {target}: {text}", side="right", kind="user")

        except:
            self.disconnect()


class LoginWindow:
    """חלונית התחברות שממנה פותחים כמה צ'אטים (כל אחד שם אחר)"""
    def __init__(self, root):
        self.root = root
        root.title("Login — Open Chat Window")
        root.geometry("420x220")
        root.resizable(False, False)

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TLabelframe.Label", font=("Segoe UI", 10, "bold"))
        style.configure("TButton", padding=8)

        box = ttk.Labelframe(root, text="Connect as user")
        box.pack(fill="both", expand=True, padx=14, pady=14)

        ttk.Label(box, text="Username:").pack(anchor="w", padx=8, pady=(10, 4))
        self.username_entry = ttk.Entry(box, width=30)
        self.username_entry.pack(fill="x", padx=8)
        self.username_entry.focus_set()
        self.username_entry.bind("<Return>", lambda e: self.open_chat())

        ttk.Button(box, text="Open Chat", command=self.open_chat).pack(padx=8, pady=(12, 6), fill="x")

        ttk.Label(
            box,
            text="Every username opens a separate chat window.\nUsernames must be unique (server rule).",
            foreground="gray"
        ).pack(anchor="w", padx=8, pady=(8, 0))

    def open_chat(self):
        username = self.username_entry.get().strip()
        if not username:
            messagebox.showerror("Error", "Please enter a username.")
            return

        ChatWindow(self.root, username)
        self.username_entry.delete(0, "end")
        self.username_entry.focus_set()


if __name__ == "__main__":
    root = tk.Tk()
    LoginWindow(root)
    root.mainloop()