import ctypes
import hashlib
import os
import queue
import threading
import tkinter as tk
from tkinter import filedialog
from tkinter import font as tkfont

from tkinterdnd2 import DND_FILES, TkinterDnD

BLOQUE = 1024 * 1024  # 1 MB
ALGORITMOS = ("MD5", "SHA-256")

# ---------- Estilo ----------
FONDO = "#eaeef5"
TARJETA = "#ffffff"
CAMPO = "#f3f5fa"
TEXTO = "#1b2335"
SUAVE = "#5f6b80"
BORDE = "#b9c3d6"
ACENTO = "#3b55d9"
ACENTO_OSCURO = "#2c42b3"
ACENTO_CLARO = "#e6eaff"
VERDE, VERDE_CLARO = "#1b7a43", "#dcf3e5"
ROJO, ROJO_CLARO = "#bd2c2c", "#fbe3e3"
AMBAR, AMBAR_CLARO = "#8f5600", "#fdeed3"
GRIS_CLARO = "#dde3ee"

UI = "Segoe UI"
MONO = ("Consolas", 10)
ESCALA = 1.0


def px(n):
    return round(n * ESCALA)


def redondeado(lienzo, x1, y1, x2, y2, r, **opciones):
    puntos = (
        x1 + r, y1, x1 + r, y1, x2 - r, y1, x2 - r, y1, x2, y1,
        x2, y1 + r, x2, y1 + r, x2, y2 - r, x2, y2 - r, x2, y2,
        x2 - r, y2, x2 - r, y2, x1 + r, y2, x1 + r, y2, x1, y2,
        x1, y2 - r, x1, y2 - r, x1, y1 + r, x1, y1 + r, x1, y1,
    )
    return lienzo.create_polygon(puntos, smooth=True, **opciones)


def formato_tamano(n):
    valor = float(n)
    for unidad in ("B", "KB", "MB", "GB", "TB"):
        if valor < 1024 or unidad == "TB":
            break
        valor /= 1024
    return f"{n} B" if unidad == "B" else f"{valor:.2f} {unidad} ({n} bytes)"


# ---------- Componentes visuales ----------
class Boton(tk.Canvas):
    def __init__(self, padre, texto, accion, primario=False):
        self.texto, self.accion = texto, accion
        self.fuente = tkfont.Font(root=padre, family=UI, size=9, weight="bold")
        super().__init__(
            padre, width=self.fuente.measure(texto) + px(28),
            height=self.fuente.metrics("linespace") + px(12),
            bg=padre["bg"], highlightthickness=0, cursor="hand2", takefocus=1,
        )
        if primario:
            self.normal, self.activo = (ACENTO, "white"), (ACENTO_OSCURO, "white")
        else:
            self.normal, self.activo = (ACENTO_CLARO, ACENTO), (ACENTO, "white")
        self.pintar(self.normal)
        for evento in ("<Enter>", "<FocusIn>"):
            self.bind(evento, lambda e: self.pintar(self.activo))
        for evento in ("<Leave>", "<FocusOut>"):
            self.bind(evento, lambda e: self.pintar(self.normal))
        for evento in ("<ButtonRelease-1>", "<Return>", "<space>"):
            self.bind(evento, lambda e: self.accion())

    def pintar(self, colores):
        fondo, texto = colores
        w, h = int(self["width"]), int(self["height"])
        self.delete("all")
        redondeado(self, 0, 0, w - 1, h - 1, px(8), fill=fondo)
        self.create_text(w // 2, h // 2, text=self.texto, fill=texto, font=self.fuente)


class Barra(tk.Canvas):
    def __init__(self, padre):
        super().__init__(padre, width=1, height=px(6), bg=GRIS_CLARO, highlightthickness=0)
        self.valor = 0
        self.bind("<Configure>", lambda e: self.poner(self.valor))

    def poner(self, valor):
        self.valor = valor
        self.delete("all")
        if valor:
            ancho = self.winfo_width() * valor / 100
            self.create_rectangle(0, 0, ancho, px(6), fill=ACENTO, width=0)


class ZonaSoltar(tk.Canvas):
    def __init__(self, padre):
        super().__init__(padre, width=1, height=px(130), bg=TARJETA, highlightthickness=0)
        self.texto, self.color, self.encima = "", SUAVE, False
        self.bind("<Configure>", lambda e: self.pintar())

    def poner(self, texto, color=SUAVE):
        self.texto, self.color = texto, color
        self.pintar()

    def resaltar(self, encima):
        self.encima = encima
        self.pintar()

    def pintar(self):
        w, h = self.winfo_width(), self.winfo_height()
        self.delete("all")
        color = ACENTO if self.encima else self.color
        redondeado(
            self, 2, 2, w - 3, h - 3, px(14),
            fill=ACENTO_CLARO if self.encima else CAMPO,
            outline=ACENTO if self.encima else BORDE, dash=(6, 4),
        )
        # Icono: flecha hacia una bandeja
        cx, y, g = w // 2, px(28), px(3)
        self.create_line(cx, y, cx, y + px(24), fill=color, width=g,
                         arrow="last", arrowshape=(px(9), px(10), px(6)))
        self.create_line(cx - px(18), y + px(20), cx - px(18), y + px(32),
                         cx + px(18), y + px(32), cx + px(18), y + px(20),
                         fill=color, width=g)
        self.create_text(
            cx, px(94), text="Suelta el archivo" if self.encima else self.texto,
            fill=color, font=(UI, 11, "bold"), width=max(1, w - px(40)), justify="center",
        )


class Resultado(tk.Canvas):
    def __init__(self, padre):
        super().__init__(padre, width=1, height=px(88), bg=FONDO, highlightthickness=0)
        self.datos = ("", "", "", SUAVE, GRIS_CLARO)
        self.bind("<Configure>", lambda e: self.pintar())

    def poner(self, *datos):
        self.datos = datos
        self.pintar()

    def pintar(self):
        simbolo, titulo, detalle, color, fondo = self.datos
        w, h = self.winfo_width(), self.winfo_height()
        self.delete("all")
        redondeado(self, 0, 0, w - 1, h - 1, px(16), fill=fondo)
        cx, cy, r = px(48), h // 2, px(22)
        self.create_oval(cx - r, cy - r, cx + r, cy + r, fill=color, width=0)
        self.create_text(cx, cy, text=simbolo, fill="white", font=(UI, 16, "bold"))
        self.create_text(px(88), cy - px(13), text=titulo, anchor="w",
                         fill=color, font=(UI, 15, "bold"))
        self.create_text(px(88), cy + px(15), text=detalle, anchor="w",
                         fill=TEXTO, font=(UI, 10))


class Tarjeta(tk.Canvas):
    def __init__(self, padre):
        self.margen = px(20)
        ancho_hash = tkfont.Font(root=padre, font=MONO).measure("0" * 64)
        super().__init__(padre, width=ancho_hash + px(28) + 2 * self.margen,
                         height=1, bg=FONDO, highlightthickness=0)
        self.dentro = tk.Frame(self, bg=TARJETA)
        self.ventana = self.create_window(
            self.margen, self.margen, anchor="nw", window=self.dentro
        )
        self.bind("<Configure>", self.ajustar)
        self.dentro.bind("<Configure>", self.ajustar)

    def ajustar(self, _evento=None):
        w = self.winfo_width()
        alto = self.dentro.winfo_reqheight() + 2 * self.margen
        self.itemconfigure(self.ventana, width=max(1, w - 2 * self.margen))
        if int(self["height"]) != alto:
            self.configure(height=alto)
        self.delete("fondo")
        redondeado(self, 0, 0, w - 1, alto - 1, px(18), fill=TARJETA, tags="fondo")
        self.tag_lower("fondo")


# ---------- Panel de archivo ----------
class PanelArchivo(Tarjeta):
    def __init__(self, padre, titulo, al_cambiar):
        super().__init__(padre)
        self.al_cambiar = al_cambiar
        self.cola = queue.Queue()
        self.trabajo = 0  # identifica el cálculo vigente; los anteriores se descartan
        self.estado = "vacio"  # vacio | calculando | listo | error
        self.hashes = {}

        cabecera = tk.Frame(self.dentro, bg=TARJETA)
        cabecera.pack(fill="x", pady=(0, px(12)))
        tk.Label(cabecera, text=titulo, bg=TARJETA, fg=TEXTO,
                 font=(UI, 13, "bold")).pack(side="left")
        Boton(cabecera, "Explorar...", self.explorar, primario=True).pack(side="right")

        self.zona = ZonaSoltar(self.dentro)
        self.zona.pack(fill="x")
        self.zona.poner("Arrastra aquí un archivo")
        self.zona.drop_target_register(DND_FILES)
        self.zona.dnd_bind("<<DropEnter>>", self.entrar)
        self.zona.dnd_bind("<<DropLeave>>", self.salir)
        self.zona.dnd_bind("<<Drop>>", self.soltar)

        self.barra = Barra(self.dentro)
        self.barra.pack(fill="x", pady=px(12))

        datos = tk.Frame(self.dentro, bg=TARJETA)
        datos.pack(fill="x")
        datos.columnconfigure(1, weight=1)
        self.info = {}
        for fila, campo in enumerate(("Nombre", "Ruta", "Tamaño")):
            tk.Label(datos, text=campo, bg=TARJETA, fg=SUAVE, font=(UI, 10)).grid(
                row=fila, column=0, sticky="w", pady=px(2))
            fuente = (UI, 10, "bold") if campo == "Nombre" else (UI, 10)
            self.info[campo], entrada = self.crear_campo(datos, TARJETA, fuente)
            entrada.grid(row=fila, column=1, sticky="ew", padx=(px(14), 0))

        self.vars_hash = {}
        for alg in ALGORITMOS:
            fila = tk.Frame(self.dentro, bg=TARJETA)
            fila.pack(fill="x", pady=(px(12), px(4)))
            tk.Label(fila, text=alg, bg=TARJETA, fg=TEXTO,
                     font=(UI, 10, "bold")).pack(side="left")
            Boton(fila, "Copiar", lambda a=alg: self.copiar(a)).pack(side="right")
            caja = tk.Frame(self.dentro, bg=CAMPO, padx=px(10), pady=px(9))
            caja.pack(fill="x")
            self.vars_hash[alg], entrada = self.crear_campo(caja, CAMPO, MONO)
            entrada.pack(fill="x")

        self.after(100, self.leer_cola)

    def crear_campo(self, padre, fondo, fuente):
        var = tk.StringVar()
        entrada = tk.Entry(
            padre, textvariable=var, state="readonly", readonlybackground=fondo,
            fg=TEXTO, font=fuente, relief="flat", bd=0, highlightthickness=0, width=1,
        )
        return var, entrada

    def entrar(self, evento):
        self.zona.resaltar(True)
        return evento.action

    def salir(self, evento):
        self.zona.resaltar(False)
        return evento.action

    def soltar(self, evento):
        self.zona.resaltar(False)
        rutas = self.tk.splitlist(evento.data)
        if rutas:
            self.cargar(rutas[0])
        return evento.action

    def explorar(self):
        ruta = filedialog.askopenfilename()
        if ruta:
            self.cargar(ruta)

    def cargar(self, ruta):
        self.limpiar()
        ruta = os.path.normpath(ruta)
        self.info["Nombre"].set(os.path.basename(ruta))
        self.info["Ruta"].set(ruta)
        if not os.path.isfile(ruta):
            self.fallo("No es un archivo válido")
            return
        try:
            tamano = os.path.getsize(ruta)
        except OSError as e:
            self.fallo(f"Error: {e}")
            return
        self.info["Tamaño"].set(formato_tamano(tamano))
        self.zona.poner("Calculando hashes...", ACENTO)
        self.estado = "calculando"
        self.al_cambiar()
        threading.Thread(
            target=self.calcular, args=(ruta, tamano, self.trabajo), daemon=True
        ).start()

    def calcular(self, ruta, tamano, trabajo):
        """Hilo secundario: no toca la interfaz, solo envía mensajes a la cola."""
        try:
            md5, sha256 = hashlib.md5(), hashlib.sha256()
            leido, ultimo = 0, -1
            with open(ruta, "rb") as f:
                while bloque := f.read(BLOQUE):
                    if trabajo != self.trabajo:
                        return
                    md5.update(bloque)
                    sha256.update(bloque)
                    leido += len(bloque)
                    pct = min(100, leido * 100 // tamano) if tamano else 100
                    if pct != ultimo:
                        ultimo = pct
                        self.cola.put((trabajo, "progreso", pct))
            resultado = {"MD5": md5.hexdigest(), "SHA-256": sha256.hexdigest()}
            self.cola.put((trabajo, "listo", resultado))
        except Exception as e:
            self.cola.put((trabajo, "error", str(e)))

    def leer_cola(self):
        try:
            while True:
                trabajo, tipo, dato = self.cola.get_nowait()
                if trabajo != self.trabajo:
                    continue
                if tipo == "progreso":
                    self.barra.poner(dato)
                elif tipo == "listo":
                    self.barra.poner(100)
                    self.hashes = dato
                    for alg in ALGORITMOS:
                        self.vars_hash[alg].set(dato[alg])
                    self.zona.poner("Listo. Arrastra otro para cambiarlo", ACENTO)
                    self.estado = "listo"
                    self.al_cambiar()
                else:
                    self.fallo(f"Error: {dato}")
        except queue.Empty:
            pass
        self.after(100, self.leer_cola)

    def fallo(self, mensaje):
        self.zona.poner(mensaje, ROJO)
        self.estado = "error"
        self.al_cambiar()

    def copiar(self, alg):
        valor = self.vars_hash[alg].get()
        if valor:
            self.clipboard_clear()
            self.clipboard_append(valor)

    def limpiar(self):
        self.trabajo += 1
        self.estado = "vacio"
        self.hashes = {}
        self.barra.poner(0)
        self.zona.poner("Arrastra aquí un archivo")
        for var in (*self.info.values(), *self.vars_hash.values()):
            var.set("")
        self.al_cambiar()


# ---------- Ventana principal ----------
class App(TkinterDnD.Tk):
    def __init__(self):
        global ESCALA
        super().__init__()
        ESCALA = max(1.0, self.winfo_fpixels("1i") / 96)
        self.title("Verificador de integridad")
        self.configure(bg=FONDO)

        marco = tk.Frame(self, bg=FONDO, padx=px(24), pady=px(20))
        marco.pack(fill="both", expand=True)
        marco.columnconfigure((0, 1), weight=1, uniform="tarjetas")

        cabecera = tk.Frame(marco, bg=FONDO)
        cabecera.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, px(16)))
        tk.Label(cabecera, text="Verificador de integridad", bg=FONDO, fg=TEXTO,
                 font=(UI, 20, "bold")).pack(side="left")
        Boton(cabecera, "Limpiar", self.limpiar).pack(side="right")

        self.original = PanelArchivo(marco, "Archivo original", self.comparar)
        self.original.grid(row=1, column=0, sticky="new", padx=(0, px(8)))
        self.comprobar = PanelArchivo(marco, "Archivo a comprobar", self.comparar)
        self.comprobar.grid(row=1, column=1, sticky="new", padx=(px(8), 0))

        self.resultado = Resultado(marco)
        self.resultado.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(px(16), 0))

        self.comparar()
        self.update_idletasks()
        self.minsize(self.winfo_reqwidth(), 1)
        self.resizable(True, False)

    def comparar(self):
        estados = [p.estado for p in (self.original, self.comprobar)]
        if "error" in estados:
            datos = ("!", "No se pudo comprobar", "Uno de los archivos no se pudo leer",
                     AMBAR, AMBAR_CLARO)
        elif "calculando" in estados:
            datos = ("…", "Calculando", "Leyendo los archivos", ACENTO, ACENTO_CLARO)
        elif "vacio" in estados:
            datos = ("?", "Sin comparar", "Selecciona los dos archivos", SUAVE, GRIS_CLARO)
        else:
            fallan = [
                a for a in ALGORITMOS
                if self.original.hashes[a] != self.comprobar.hashes[a]
            ]
            if fallan:
                datos = ("✕", "No íntegro", f"No coincide: {' y '.join(fallan)}",
                         ROJO, ROJO_CLARO)
            else:
                datos = ("✓", "Íntegro", "Coinciden MD5 y SHA-256", VERDE, VERDE_CLARO)
        self.resultado.poner(*datos)

    def limpiar(self):
        self.original.limpiar()
        self.comprobar.limpiar()


if __name__ == "__main__":
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)  # nitidez en Windows
    except (AttributeError, OSError):
        pass
    App().mainloop()