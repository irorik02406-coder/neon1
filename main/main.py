from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.scrollview import ScrollView
from kivy.uix.screenmanager import ScreenManager, Screen
from kivy.clock import Clock
from kivy.graphics import Color, RoundedRectangle
from kivy.metrics import dp
from kivy.core.text import LabelBase
import socket, threading, json, time, os

# --- кириллица ---
FONT_PATH = os.path.join(os.path.dirname(__file__), "DejaVuSans.ttf")
if os.path.exists(FONT_PATH):
    LabelBase.register(name="DejaVu", fn_regular=FONT_PATH)
    DEFAULT_FONT = "DejaVu"
else:
    DEFAULT_FONT = "Roboto"

SERVER_IP = "26.90.230.39"
PORT = 55555

# хелпер, чтобы каждый Label/TextInput не прописывать font_name
def F(**kw):
    kw.setdefault("font_name", DEFAULT_FONT)
    return kw


class ChatBubble(BoxLayout):
    def __init__(self, sender, text, t, is_me, **kwargs):
        super().__init__(**kwargs)
        self.orientation = 'vertical'
        self.size_hint_y = None
        self.bind(minimum_height=self.setter('height'))
        self.padding = (dp(10), dp(5))

        bg_color = (0, 1, 0.8, 1) if is_me else (0.17, 0.17, 0.22, 1)
        with self.canvas.before:
            Color(*bg_color)
            self.rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])
        self.bind(pos=self.update_rect, size=self.update_rect)

        lbl_sender = Label(text=sender, size_hint_y=None, height=dp(20),
                           halign='right' if is_me else 'left', valign='middle',
                           color=(0, 0, 0, 1) if is_me else (0.4, 0.85, 1, 1),
                           font_size=dp(12), **F())
        lbl_sender.bind(size=lbl_sender.setter('text_size'))

        lbl_text = Label(text=text, size_hint_y=None,
                         halign='right' if is_me else 'left', valign='top',
                         color=(0, 0, 0, 1) if is_me else (1, 1, 1, 1),
                         font_size=dp(16), **F())
        lbl_text.bind(width=lambda *x: lbl_text.setter('text_size')(lbl_text, (lbl_text.width, None)))
        lbl_text.bind(texture_size=lbl_text.setter('size'))

        lbl_time = Label(text=t, size_hint_y=None, height=dp(15),
                         halign='right', valign='bottom',
                         color=(0.3, 0.3, 0.3, 1) if is_me else (0.7, 0.7, 0.7, 1),
                         font_size=dp(10), **F())
        lbl_time.bind(size=lbl_time.setter('text_size'))

        self.add_widget(lbl_sender)
        self.add_widget(lbl_text)
        self.add_widget(lbl_time)

    def update_rect(self, *args):
        self.rect.pos = self.pos
        self.rect.size = self.size


class LoginScreen(Screen):
    def __init__(self, app, **kwargs):
        super().__init__(**kwargs)
        self.app = app
        layout = BoxLayout(orientation='vertical', padding=dp(40), spacing=dp(20))

        layout.add_widget(Label(text="NEON TG", font_size=dp(36), bold=True,
                                color=(0, 1, 0.8, 1), **F()))

        self.username = TextInput(hint_text="Юзернейм", multiline=False,
                                  size_hint_y=None, height=dp(50),
                                  background_color=(0.17, 0.17, 0.22, 1),
                                  foreground_color=(1, 1, 1, 1), **F())
        self.password = TextInput(hint_text="Пароль", password=True, multiline=False,
                                  size_hint_y=None, height=dp(50),
                                  background_color=(0.17, 0.17, 0.22, 1),
                                  foreground_color=(1, 1, 1, 1), **F())

        layout.add_widget(self.username)
        layout.add_widget(self.password)

        btn_login = Button(text="Войти", size_hint_y=None, height=dp(50),
                           background_color=(0, 1, 0.8, 1), color=(0, 0, 0, 1), **F())
        btn_login.bind(on_release=lambda x: self.app.do_login(self.username.text, self.password.text))

        btn_reg = Button(text="Регистрация", size_hint_y=None, height=dp(50),
                         background_color=(0.17, 0.17, 0.22, 1),
                         color=(0, 1, 0.8, 1), **F())
        btn_reg.bind(on_release=lambda x: self.app.do_register(self.username.text, self.password.text))

        layout.add_widget(btn_login)
        layout.add_widget(btn_reg)
        layout.add_widget(Label(**F()))

        self.add_widget(layout)


class MainScreen(Screen):
    def __init__(self, app, **kwargs):
        super().__init__(**kwargs)
        self.app = app
        self.layout = BoxLayout(orientation='vertical')

        self.title = Label(text="Чаты", size_hint_y=None, height=dp(50),
                           bold=True, font_size=dp(20),
                           color=(0, 1, 0.8, 1), **F())
        self.layout.add_widget(self.title)

        self.scroll = ScrollView()
        self.chat_list = BoxLayout(orientation='vertical', size_hint_y=None,
                                   spacing=dp(5), padding=dp(10))
        self.chat_list.bind(minimum_height=self.chat_list.setter('height'))
        self.scroll.add_widget(self.chat_list)
        self.layout.add_widget(self.scroll)

        nav = BoxLayout(size_hint_y=None, height=dp(60), spacing=dp(10), padding=dp(5))
        btn_chats = Button(text="Чаты", background_color=(0.17, 0.17, 0.22, 1), **F())
        btn_friends = Button(text="Друзья", background_color=(0.17, 0.17, 0.22, 1), **F())

        btn_chats.bind(on_release=lambda x: self.app.show_tab('chats'))
        btn_friends.bind(on_release=lambda x: self.app.show_tab('friends'))

        nav.add_widget(btn_chats)
        nav.add_widget(btn_friends)

        self.layout.add_widget(nav)
        self.add_widget(self.layout)

    def update_list(self, items, is_friends=False):
        self.chat_list.clear_widgets()
        for item in items:
            name = item.get("username") if not is_friends else item["username"]
            if is_friends and item.get("friend_status", -1) != -1:
                continue

            online = item.get("online", False) if not is_friends else False
            status = "● " if online else "○ "

            btn = Button(text=status + name, size_hint_y=None, height=dp(50),
                         background_color=(0.17, 0.17, 0.22, 1), halign='left', **F())
            btn.bind(on_release=lambda x, n=name: self.app.open_chat(n) if not is_friends else self.app.add_friend(n))
            self.chat_list.add_widget(btn)


class ChatScreen(Screen):
    def __init__(self, app, **kwargs):
        super().__init__(**kwargs)
        self.app = app
        self.layout = BoxLayout(orientation='vertical')

        header = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(10))
        btn_back = Button(text="<", size_hint_x=None, width=dp(50),
                          background_color=(0.17, 0.17, 0.22, 1), **F())
        btn_back.bind(on_release=lambda x: self.app.go_back())
        self.header_lbl = Label(text="Чат", bold=True, font_size=dp(18), **F())
        header.add_widget(btn_back)
        header.add_widget(self.header_lbl)
        self.layout.add_widget(header)

        self.scroll = ScrollView()
        self.msg_list = BoxLayout(orientation='vertical', size_hint_y=None,
                                  spacing=dp(5), padding=dp(10))
        self.msg_list.bind(minimum_height=self.msg_list.setter('height'))
        self.scroll.add_widget(self.msg_list)
        self.layout.add_widget(self.scroll)

        input_box = BoxLayout(size_hint_y=None, height=dp(60), spacing=dp(5), padding=dp(5))
        self.msg_input = TextInput(hint_text="Сообщение...", multiline=False,
                                   background_color=(0.17, 0.17, 0.22, 1), **F())
        btn_send = Button(text="Отправить", size_hint_x=None, width=dp(100),
                          background_color=(0, 1, 0.8, 1), color=(0, 0, 0, 1), **F())
        btn_send.bind(on_release=lambda x: self.app.send_text(self.msg_input.text))
        self.msg_input.bind(on_text_validate=lambda x: self.app.send_text(self.msg_input.text))

        input_box.add_widget(self.msg_input)
        input_box.add_widget(btn_send)
        self.layout.add_widget(input_box)

        self.add_widget(self.layout)

    def add_bubble(self, sender, text, t, is_me):
        bubble = ChatBubble(sender, text, t, is_me)
        self.msg_list.add_widget(bubble)
        Clock.schedule_once(lambda dt: setattr(self.scroll, 'scroll_y', 0), 0.1)

    def clear_messages(self):
        self.msg_list.clear_widgets()


class NeonApp(App):
    def build(self):
        self.sock = None
        self.username = None
        self.logged_in = False
        self.current_chat = None
        self.users = []
        self.groups = []
        self.running = True
        self.current_tab = 'chats'

        self.sm = ScreenManager()
        self.login_screen = LoginScreen(self, name='login')
        self.main_screen = MainScreen(self, name='main')
        self.chat_screen = ChatScreen(self, name='chat')

        self.sm.add_widget(self.login_screen)
        self.sm.add_widget(self.main_screen)
        self.sm.add_widget(self.chat_screen)

        return self.sm

    def connect(self):
        if self.sock:
            return True
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            s.settimeout(10)
            s.connect((SERVER_IP, PORT))
            s.settimeout(None)
            self.sock = s
            threading.Thread(target=self.receive_loop, daemon=True).start()
            threading.Thread(target=self.ping_loop, daemon=True).start()
            return True
        except Exception as e:
            print(f"Ошибка сети: {e}")
            return False

    def ping_loop(self):
        while self.running:
            time.sleep(1)
            if self.sock:
                try:
                    self.sock.sendall(b'{"action":"ping"}\n')
                except:
                    pass

    def send_packet(self, obj):
        if not self.sock:
            return
        try:
            self.sock.sendall((json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8"))
        except:
            pass

    def receive_loop(self):
        buffer = ""
        while self.running and self.sock:
            try:
                data = self.sock.recv(1024 * 1024)
                if not data:
                    break
                buffer += data.decode("utf-8", errors="ignore")
                while "\n" in buffer:
                    line, buffer = buffer.split("\n", 1)
                    if not line.strip():
                        continue
                    try:
                        req = json.loads(line)
                    except:
                        continue
                    Clock.schedule_once(lambda dt, r=req: self.handle_packet(r), 0)
            except:
                break

    def handle_packet(self, req):
        status = req.get("status")
        if status == "ok":
            if req.get("registered"):
                print("Аккаунт создан")
            elif not self.logged_in:
                self.logged_in = True
                self.username = self.login_screen.username.text
                self.sm.current = 'main'
                self.send_packet({"action": "get_users"})
                self.send_packet({"action": "get_groups"})
        elif status == "error":
            print(f"Ошибка: {req.get('msg')}")
        elif req.get("action") == "users_list":
            self.users = req.get("data", [])
            self.refresh_main_list()
        elif req.get("action") == "groups_list":
            self.groups = req.get("data", [])
            self.refresh_main_list()
        elif req.get("action") == "history":
            if self.sm.current == 'chat':
                self.chat_screen.clear_messages()
                for m in req.get("data", []):
                    self.chat_screen.add_bubble(m["sender"], m["text"], m["time"],
                                                m["sender"] == self.username)
        elif req.get("action") == "new_msg":
            if self.current_chat == req["from"] and self.sm.current == 'chat':
                self.chat_screen.add_bubble(req["from"], req["text"], req["time"], False)
            elif req.get("from") == self.username and self.current_chat == req.get("to"):
                self.chat_screen.add_bubble(self.username, req["text"], req["time"], True)

    def refresh_main_list(self):
        if self.current_tab == 'chats':
            items = self.groups + [u for u in self.users if u.get("friend_status", -1) != -1]
            self.main_screen.update_list(items, is_friends=False)
        else:
            self.main_screen.update_list(self.users, is_friends=True)

    def do_login(self, u, p):
        if not self.connect():
            return
        self.username = u
        self.send_packet({"action": "login", "username": u, "password": p})

    def do_register(self, u, p):
        if not self.connect():
            return
        self.send_packet({"action": "register", "username": u, "password": p})

    def show_tab(self, tab):
        self.current_tab = tab
        self.main_screen.title.text = "Чаты" if tab == 'chats' else "Друзья"
        self.refresh_main_list()

    def open_chat(self, name):
        self.current_chat = name
        self.chat_screen.header_lbl.text = f"Чат: {name}"
        self.sm.current = 'chat'
        self.send_packet({"action": "get_history", "peer": name, "group_id": None})

    def send_text(self, text):
        if not text.strip():
            return
        self.send_packet({"action": "send_msg", "to": self.current_chat, "text": text})
        self.chat_screen.msg_input.text = ""

    def add_friend(self, name):
        self.send_packet({"action": "add_friend", "target": name})
        self.send_packet({"action": "get_users"})

    def go_back(self):
        self.sm.current = 'main'

    def on_stop(self):
        self.running = False
        if self.sock:
            try:
                self.sock.close()
            except:
                pass


# entrypoint для Chaquopy
def run_app():
    NeonApp().run()


if __name__ == '__main__':
    run_app()
