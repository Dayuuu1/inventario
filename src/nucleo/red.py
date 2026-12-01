"""Trabajo en red: una PC principal (servidor) guarda los datos y las demás PCs (terminales) se conectan a ella.

- El servidor corre dentro de InventaPro en la PC principal (Ajustes › Red y terminales). Atiende por HTTP en la red
  local y responde a la búsqueda automática por difusión UDP.
- Cada terminal abre una sesión con su propia conexión SQLite en el servidor. La terminal usa `ConexionRemota`, que
  se comporta como una conexión de sqlite3 (execute, commit, rollback, filas por nombre e índice), así que todo el
  motor (ventas, inventario, SUNAT, restaurante…) funciona igual en red sin cambios.
- Todo viaja cifrado y autenticado con AES-256-GCM; la llave sale de la «clave de conexión» del servidor (scrypt).
  Quien no la tenga no puede leer ni escribir nada. Cada mensaje lleva la hora para que no se pueda reenviar.
- Varias cajas a la vez: las transacciones empiezan con BEGIN IMMEDIATE y SQLite las ordena (espera hasta 15 s).
  Si una terminal se cae a mitad de una transacción, el servidor la deshace a los 45 s para no bloquear a las demás.
"""

import base64
import hashlib
import http.client
import json
import os
import secrets
import socket
import sqlite3
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import config

PUERTO = 47651
PUERTO_BUSQUEDA = 47652
SAL = b"InventaPro/red/v1"
TOLERANCIA = 300           # segundos de diferencia de hora aceptados entre PCs
INACTIVA_EN_TRANSACCION = 45
INACTIVA = 15 * 60
PROHIBIDO = ("ATTACH", "DETACH", "VACUUM", "LOAD_EXTENSION")


class ErrorRed(ConnectionError):
    """No se pudo hablar con la PC principal (apagada, sin red, IP o clave incorrecta)."""


def nueva_clave():
    """Clave de conexión fácil de dictar: 4 + 4 caracteres sin letras que se confunden."""
    letras = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
    texto = "".join(secrets.choice(letras) for _ in range(8))
    return f"{texto[:4]}-{texto[4:]}"


def _llave(clave):
    clave = (clave or "").strip().upper().replace(" ", "")
    return hashlib.scrypt(clave.encode("utf-8"), salt=SAL, n=2 ** 14, r=8, p=1, dklen=32)


def _a_json(valor):
    if isinstance(valor, (bytes, bytearray, memoryview)):
        return {"$b": base64.b64encode(bytes(valor)).decode("ascii")}
    return valor


def _de_json(valor):
    if isinstance(valor, dict) and "$b" in valor:
        return base64.b64decode(valor["$b"])
    return valor


class _Sobre:
    """Cifra y descifra los mensajes con AES-256-GCM (la llave sale de la clave de conexión)."""

    def __init__(self, clave):
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        self.aes = AESGCM(_llave(clave))

    def cerrar(self, datos):
        datos = dict(datos, _t=time.time())
        nonce = os.urandom(12)
        crudo = json.dumps(datos, default=_a_json, ensure_ascii=False).encode("utf-8")
        return nonce + self.aes.encrypt(nonce, crudo, b"InventaPro")

    def abrir(self, cuerpo):
        from cryptography.exceptions import InvalidTag
        if len(cuerpo) < 28:
            raise PermissionError("Mensaje incompleto")
        try:
            crudo = self.aes.decrypt(cuerpo[:12], cuerpo[12:], b"InventaPro")
        except InvalidTag as e:
            raise PermissionError("La clave de conexión no coincide") from e
        datos = json.loads(crudo.decode("utf-8"))
        if abs(time.time() - float(datos.get("_t", 0))) > TOLERANCIA:
            raise PermissionError("La hora de las PCs no coincide (revisa la fecha y hora de Windows)")
        return datos


# ── Servidor (PC principal) ──

class _Sesion:
    def __init__(self, ruta, terminal, usuario):
        self.con = sqlite3.connect(ruta, check_same_thread=False, timeout=15)
        self.con.row_factory = sqlite3.Row
        self.con.execute("PRAGMA foreign_keys=ON")
        self.candado = threading.Lock()
        self.terminal = terminal
        self.usuario = usuario
        self.inicio = self.ultimo = time.time()
        self.consultas = 0


class ServidorDatos:
    """Atiende a las terminales. `iniciar()` lo pone en marcha en hilos de fondo; `detener()` lo apaga."""

    def __init__(self, ruta, clave, puerto=PUERTO, nombre=""):
        self.ruta = ruta
        self.puerto = int(puerto)
        self.nombre = nombre or config.TERMINAL
        self.sobre = _Sobre(clave)
        self.sesiones = {}
        self._candado = threading.Lock()
        self._http = None
        self._udp = None
        self._vivo = False

    # Arranque

    def iniciar(self):
        servidor = self

        class Atencion(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *_):
                pass

            def do_POST(self):
                largo = int(self.headers.get("Content-Length") or 0)
                cuerpo = self.rfile.read(largo)
                try:
                    pedido = servidor.sobre.abrir(cuerpo)
                    respuesta = servidor.atender(pedido, self.client_address[0])
                    codigo = 200
                except PermissionError as e:
                    respuesta, codigo = {"error": {"tipo": "PermissionError", "mensaje": str(e)}}, 403
                salida = servidor.sobre.cerrar(respuesta) if codigo == 200 else json.dumps(respuesta).encode()
                self.send_response(codigo)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Length", str(len(salida)))
                self.end_headers()
                self.wfile.write(salida)

        self._http = ThreadingHTTPServer(("0.0.0.0", self.puerto), Atencion)
        self._http.daemon_threads = True
        self.puerto = self._http.server_address[1]      # con puerto 0 el sistema elige uno libre
        self._vivo = True
        threading.Thread(target=self._http.serve_forever, daemon=True, name="red-http").start()
        threading.Thread(target=self._limpiar, daemon=True, name="red-limpieza").start()
        try:
            self._udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self._udp.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self._udp.bind(("0.0.0.0", PUERTO_BUSQUEDA))
            threading.Thread(target=self._responder_busqueda, daemon=True, name="red-busqueda").start()
        except OSError:
            self._udp = None      # otro programa usa el puerto: la búsqueda automática no estará, la IP sí
        return self

    def detener(self):
        self._vivo = False
        if self._http:
            self._http.shutdown()
            self._http.server_close()
        if self._udp:
            try:
                self._udp.close()
            except OSError:
                pass
        with self._candado:
            for sesion in self.sesiones.values():
                try:
                    sesion.con.rollback()
                    sesion.con.close()
                except sqlite3.Error:
                    pass
            self.sesiones.clear()

    def terminales(self):
        """Las terminales conectadas ahora (para Ajustes › Red y terminales)."""
        ahora_ = time.time()
        with self._candado:
            sesiones = sorted(self.sesiones.values(), key=lambda s: s.ultimo, reverse=True)
        # Una fila por PC: si una terminal se reconectó, cuenta una vez (con su sesión más reciente)
        por_pc = {}
        for s in sesiones:
            por_pc.setdefault(s.terminal, {"terminal": s.terminal, "usuario": s.usuario,
                                           "segundos": int(ahora_ - s.ultimo), "conectada": int(ahora_ - s.inicio),
                                           "consultas": s.consultas})
        return list(por_pc.values())

    # Atención

    def atender(self, pedido, ip):
        op = pedido.get("op")
        if op == "hola":
            return {"app": config.APP_NOMBRE, "version": config.APP_VERSION, "nombre": self.nombre,
                    "esquema": self._esquema()}
        if op == "abrir":
            sesion = _Sesion(self.ruta, f"{pedido.get('terminal') or '?'} ({ip})", pedido.get("usuario") or "")
            identificador = uuid.uuid4().hex
            with self._candado:
                self.sesiones[identificador] = sesion
            return {"sesion": identificador}
        with self._candado:
            sesion = self.sesiones.get(pedido.get("sesion"))
        if sesion is None:
            return {"error": {"tipo": "SesionPerdida", "mensaje": "La sesión con el servidor se cerró"}}
        with sesion.candado:
            sesion.ultimo = time.time()
            sesion.consultas += 1
            if pedido.get("usuario"):
                sesion.usuario = pedido["usuario"]
            try:
                return self._operar(sesion, op, pedido)
            except sqlite3.Error as e:
                return {"error": {"tipo": type(e).__name__, "mensaje": str(e)},
                        "en_transaccion": sesion.con.in_transaction}

    def _operar(self, sesion, op, pedido):
        con = sesion.con
        if op == "sql":
            sql = pedido["sql"]
            if sql.lstrip().upper().startswith(PROHIBIDO):
                raise sqlite3.OperationalError("Operación no permitida desde una terminal")
            parametros = [_de_json(p) for p in pedido.get("parametros") or []]
            cursor = con.execute(sql, parametros)
            columnas = [d[0] for d in cursor.description] if cursor.description else []
            filas = [[_a_json(v) for v in fila] for fila in cursor.fetchall()] if columnas else []
            return {"columnas": columnas, "filas": filas, "lastrowid": cursor.lastrowid,
                    "rowcount": cursor.rowcount, "en_transaccion": con.in_transaction}
        if op == "commit":
            con.commit()
        elif op == "rollback":
            con.rollback()
        elif op == "cerrar":
            con.rollback()
            con.close()
            with self._candado:
                self.sesiones.pop(pedido.get("sesion"), None)
            return {"ok": True, "en_transaccion": False}
        else:
            raise sqlite3.OperationalError(f"Operación desconocida: {op}")
        return {"ok": True, "en_transaccion": con.in_transaction}

    def _esquema(self):
        con = sqlite3.connect(self.ruta, timeout=5)
        try:
            return con.execute("PRAGMA user_version").fetchone()[0]
        finally:
            con.close()

    def _limpiar(self):
        while self._vivo:
            time.sleep(10)
            self.limpiar()

    def limpiar(self, ahora_=None):
        """Deshace las transacciones abandonadas (una terminal que se apagó) y cierra las sesiones viejas."""
        ahora_ = ahora_ or time.time()
        with self._candado:
            sesiones = list(self.sesiones.items())
        for clave, sesion in sesiones:
            inactiva = ahora_ - sesion.ultimo
            if inactiva > INACTIVA or (sesion.con.in_transaction and inactiva > INACTIVA_EN_TRANSACCION):
                if not sesion.candado.acquire(timeout=1):
                    continue
                try:
                    sesion.con.rollback()
                    if inactiva > INACTIVA:
                        sesion.con.close()
                        with self._candado:
                            self.sesiones.pop(clave, None)
                except sqlite3.Error:
                    pass
                finally:
                    sesion.candado.release()

    def _responder_busqueda(self):
        while self._vivo:
            try:
                mensaje, origen = self._udp.recvfrom(512)
            except OSError:
                return
            if mensaje.strip() == b"INVENTAPRO?":
                respuesta = json.dumps({"app": config.APP_NOMBRE, "nombre": self.nombre, "puerto": self.puerto,
                                        "version": config.APP_VERSION}).encode()
                try:
                    self._udp.sendto(respuesta, origen)
                except OSError:
                    pass


def ips_locales():
    """Las IP de esta PC en la red local (para decírselas a las terminales)."""
    ips = set()
    try:
        prueba = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        prueba.connect(("10.255.255.255", 1))
        ips.add(prueba.getsockname()[0])
        prueba.close()
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(info[4][0])
    except OSError:
        pass
    return sorted(ip for ip in ips if not ip.startswith("127."))


def buscar_servidores(espera=1.5):
    """Pregunta por difusión quién es servidor de InventaPro en la red local: [{"ip", "nombre", "puerto"}]."""
    encontrados = {}
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        s.settimeout(0.3)
        s.sendto(b"INVENTAPRO?", ("255.255.255.255", PUERTO_BUSQUEDA))
        limite = time.time() + espera
        while time.time() < limite:
            try:
                datos, origen = s.recvfrom(1024)
            except socket.timeout:
                continue
            try:
                info = json.loads(datos.decode())
            except ValueError:
                continue
            if info.get("app") == config.APP_NOMBRE:
                encontrados[origen[0]] = {"ip": origen[0], "nombre": info.get("nombre", ""),
                                          "puerto": int(info.get("puerto") or PUERTO),
                                          "version": info.get("version", "")}
    except OSError:
        pass
    finally:
        s.close()
    return list(encontrados.values())


# ── Terminal ──

class FilaRemota(tuple):
    """Como sqlite3.Row: fila[0], fila["columna"], fila.keys() y dict(fila)."""

    def __new__(cls, valores, columnas):
        fila = super().__new__(cls, valores)
        fila._columnas = columnas
        return fila

    def __getitem__(self, clave):
        if isinstance(clave, str):
            return tuple.__getitem__(self, self._columnas[clave])
        return tuple.__getitem__(self, clave)

    def keys(self):
        return list(self._columnas)


class CursorRemoto:
    def __init__(self, respuesta):
        nombres = respuesta.get("columnas") or []
        indices = {n: i for i, n in enumerate(nombres)}
        self.description = [(n, None, None, None, None, None, None) for n in nombres] or None
        self._filas = [FilaRemota([_de_json(v) for v in f], indices) for f in respuesta.get("filas") or []]
        self.lastrowid = respuesta.get("lastrowid")
        self.rowcount = respuesta.get("rowcount", -1)
        self._i = 0

    def fetchone(self):
        if self._i >= len(self._filas):
            return None
        self._i += 1
        return self._filas[self._i - 1]

    def fetchall(self):
        filas, self._i = self._filas[self._i:], len(self._filas)
        return filas

    def __iter__(self):
        return iter(self.fetchall())


class ConexionRemota:
    """Hace de conexión sqlite3 contra la base de la PC principal."""

    def __init__(self, servidor, clave, puerto=PUERTO, terminal=None, espera=12):
        self.servidor = servidor.strip()
        self.puerto = int(puerto or PUERTO)
        self.terminal = terminal or config.TERMINAL
        self.espera = espera
        self.sobre = _Sobre(clave)
        self.usuario = ""
        self.in_transaction = False
        self._http = None
        self._candado = threading.RLock()
        self.info = self._pedir({"op": "hola"})
        self.sesion = self._pedir({"op": "abrir", "terminal": self.terminal})["sesion"]

    def _pedir(self, datos, reintento=True):
        cuerpo = self.sobre.cerrar(datos)
        with self._candado:
            for intento in range(2):
                try:
                    if self._http is None:
                        self._http = http.client.HTTPConnection(self.servidor, self.puerto, timeout=self.espera)
                    self._http.request("POST", "/", body=cuerpo, headers={"Content-Type": "application/octet-stream"})
                    respuesta = self._http.getresponse()
                    contenido = respuesta.read()
                    break
                except (OSError, http.client.HTTPException) as e:
                    self._http = None
                    if intento or not reintento:
                        raise ErrorRed(f"Sin conexión con la PC principal ({self.servidor}): {e}") from e
        if respuesta.status == 403:
            try:
                mensaje = json.loads(contenido.decode())["error"]["mensaje"]
            except (ValueError, KeyError):
                mensaje = "Acceso denegado"
            raise ErrorRed(f"La PC principal rechazó la conexión: {mensaje}")
        try:
            datos_respuesta = self.sobre.abrir(contenido)
        except PermissionError as e:
            raise ErrorRed(f"Respuesta no válida del servidor: {e}") from e
        error = datos_respuesta.get("error")
        if error:
            if error["tipo"] == "SesionPerdida" and not self.in_transaction and datos.get("op") != "abrir":
                self.sesion = self._pedir({"op": "abrir", "terminal": self.terminal})["sesion"]
                return self._pedir(dict(datos, sesion=self.sesion), reintento=False)
            self.in_transaction = bool(datos_respuesta.get("en_transaccion", False))
            if error["tipo"] == "SesionPerdida":
                raise ErrorRed("Se perdió la conexión con la PC principal a mitad de una operación; vuelve a intentarlo")
            raise getattr(sqlite3, error["tipo"], sqlite3.Error)(error["mensaje"])
        if "en_transaccion" in datos_respuesta:
            self.in_transaction = bool(datos_respuesta["en_transaccion"])
        return datos_respuesta

    # La interfaz de sqlite3.Connection que usa el programa

    def execute(self, sql, parametros=()):
        respuesta = self._pedir({"op": "sql", "sesion": self.sesion, "sql": sql,
                                 "parametros": [_a_json(p) for p in parametros], "usuario": self.usuario})
        return CursorRemoto(respuesta)

    def commit(self):
        self._pedir({"op": "commit", "sesion": self.sesion})

    def rollback(self):
        self._pedir({"op": "rollback", "sesion": self.sesion})

    def close(self):
        try:
            self._pedir({"op": "cerrar", "sesion": self.sesion}, reintento=False)
        except (ErrorRed, sqlite3.Error):
            pass
        if self._http is not None:
            self._http.close()
            self._http = None

    def __enter__(self):
        return self

    def __exit__(self, tipo, valor, rastro):
        if tipo is None:
            self.commit()
        else:
            self.rollback()
        return False


def probar(servidor, clave, puerto=PUERTO):
    """Datos del servidor si la IP y la clave son correctas (lanza ErrorRed si no)."""
    conexion = ConexionRemota(servidor, clave, puerto, espera=6)
    try:
        return conexion.info
    finally:
        conexion.close()


# ── Configuración de este equipo (no va en la base compartida) ──

def _ruta_conexion():
    return os.path.join(config.DATOS_DIR, "conexion.json")


def leer_conexion():
    """{"modo": "local"|"terminal", "servidor", "puerto", "clave", "compartir": bool, "clave_servidor", ...}"""
    try:
        with open(_ruta_conexion(), encoding="utf-8") as archivo:
            datos = json.load(archivo)
    except (OSError, ValueError):
        datos = {}
    datos.setdefault("modo", "local")
    datos.setdefault("puerto", PUERTO)
    return datos


def guardar_conexion(**cambios):
    datos = leer_conexion()
    datos.update(cambios)
    os.makedirs(config.DATOS_DIR, exist_ok=True)
    temporal = _ruta_conexion() + ".tmp"
    with open(temporal, "w", encoding="utf-8") as archivo:
        json.dump(datos, archivo, ensure_ascii=False, indent=2)
    os.replace(temporal, _ruta_conexion())
    return datos


# ── El servidor de esta PC (uno por programa) ──

_servidor = None


def servidor_activo():
    return _servidor


def encender_servidor(ruta, clave, puerto=PUERTO, nombre=""):
    """Pone a atender a las terminales (si ya estaba encendido, lo deja como está)."""
    global _servidor
    if _servidor is None:
        _servidor = ServidorDatos(ruta, clave, puerto, nombre).iniciar()
    return _servidor


def apagar_servidor():
    global _servidor
    if _servidor is not None:
        _servidor.detener()
        _servidor = None
