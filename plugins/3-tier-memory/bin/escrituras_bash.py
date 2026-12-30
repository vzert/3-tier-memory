#!/usr/bin/env python3
"""
3-tier-memory plugin (2.130.0, p-35c3a70dee): que ficheros ESCRIBE un comando de Bash cuando la ruta
va en una variable. Lo usa pendientes_afines.escribio_la_ficha.

Por que existe: buscar la ruta literal tras un `>` no ve las dos formas con que las sesiones crean su
ficha (medido el 2026-12-22 en transcripciones reales):

  SL=2026-12-22-x; F=$M/sessions/$SL.md; cat > "$F" <<'E'
  export S=2026-12-22-x; python3 - <<'E'
  open(f'memory/sessions/{os.environ["S"]}.md','x').write(t)

Y buscar la variable en cualquier sitio del comando haria de una lectura una escritura: el mismo
comando suele llevar la ficha nueva y la anterior (`F=… OLD=…; cat $OLD; cat > $F`).

Asi que se lee el comando como lo lee el shell, en orden: asignaciones, comillas, sustituciones,
heredocs y redirecciones. Cuenta como escrito:
  - el destino de `>`, `>>`, `>|`, `&>` y los ficheros de `tee`;
  - en un `python3 - <<X` o `python3 -c`, la ruta de un `open(…, "w"|"x")` o un `write_text`, si el
    script no leyo antes esa misma ruta. Leer y volver a escribir es CORREGIR una ficha que ya
    existia, y las sesiones corrigen asi tambien la ficha anterior, que es de otra.

Regla de diseno: ante la duda, no cuenta. Un valor que no se puede saber (`$(…)`, `$1`, un bucle, una
reasignacion condicional) queda como DESCONOCIDO y nunca casa; un comando que no se sabe leer
(comillas sin cerrar) no da ninguna escritura.

`ordenes_de(comando)` da ese mismo recorrido como lista de ordenes simples, para quien necesita saber
que orden nombra una ruta (paso_ajeno._bash_escribe_plan: `grep … plan` no es escribir el plan).
"""
# sella-huellas: no (solo analiza texto, no escribe nada)
import ast
import os
import re
import sys
import warnings

for _flujo in (sys.stdout, sys.stderr):
    if hasattr(_flujo, "reconfigure"):
        _flujo.reconfigure(encoding="utf-8")

DESCONOCIDO = "\0"      # trozo de una ruta que no se puede saber leyendo el comando
_NOMBRE = re.compile(r"[A-Za-z_]\w*")
_ASIGNA = re.compile(r"([A-Za-z_]\w*)(\+?)=")
_REDIR = re.compile(r"&>>|&>|<<<|<<-|<<|<>|<&|<|>>|>\||>&|>")
_LLANO = re.compile(r"[^\s'\"\\$`;&|<>()]+")
_PYTHON = re.compile(r"python[\d.]*(?:\.exe)?$")
_ABRE = ("if", "while", "until", "for", "case", "select")
_CIERRA = ("fi", "done", "esac")
_RESERVADAS = _ABRE + _CIERRA + ("then", "elif", "else", "do", "in", "!", "{", "}", "time")
_DECLARA = ("export", "local", "declare", "typeset", "readonly")


class Incierto(Exception):
    """El comando no se puede leer con seguridad."""


class _Entorno:
    """Las variables conocidas. `exportadas`: las que ve un proceso hijo (os.environ)."""

    def __init__(self, otro=None):
        self.valores = dict(otro.valores) if otro else {}
        self.exportadas = set(otro.exportadas) if otro else set()

    def pon(self, nombre, valor, condicional=False):
        previo = self.valores.get(nombre)
        # `[ -f $F ] || F=$OLD`: no se sabe con cual se queda.
        if condicional and previo is not None and previo != valor:
            valor = DESCONOCIDO
        self.valores[nombre] = valor


class _Orden:
    """Un comando simple: sus palabras y las asignaciones que lleva delante."""

    def __init__(self):
        self.palabras, self.asigna, self.entorno = [], [], None
        self.destinos, self.cuerpos = [], []    # lo que va tras `>`/`<<<`, y los heredocs
        self.script = None      # (cuerpo, argv, environ) de un `python3 - <<X` o `python3 -c`

    def texto(self):
        return " ".join([v for _, v in self.asigna] + self.palabras + self.destinos + self.cuerpos)


class _Lector:
    def __init__(self, texto, entorno, escritas, prof=0, ordenes=None):
        if prof > 8:
            raise Incierto("demasiado anidado")
        self.t, self.i, self.n = texto, 0, len(texto)
        self.escritas, self.prof = escritas, prof
        self.ordenes = [] if ordenes is None else ordenes
        self.heredocs = []          # [(delimitador, quita_tabs, citado, orden)] a la espera de su cuerpo
        self.entorno = entorno

    # --- palabras -----------------------------------------------------------------------------
    def _dolar(self):
        """El valor de lo que empieza en `$`."""
        t, i = self.t, self.i
        if t.startswith("$((", i):
            self._salta_parentesis(i + 1)
            return DESCONOCIDO
        if t.startswith("$(", i):
            self.i = i + 2
            self._lista(_Entorno(self.entorno), hasta_parentesis=True)
            return DESCONOCIDO
        if t.startswith("${", i):
            fin = t.find("}", i)
            if fin < 0:
                raise Incierto("${ sin cerrar")
            dentro = t[i + 2:fin]
            if _NOMBRE.fullmatch(dentro):
                self.i = fin + 1
                return self.entorno.valores.get(dentro, DESCONOCIDO)
            # `${F%.md}`, `${1:-x}`: no se calcula. La llave que cierra puede ser otra.
            prof, j = 0, i + 1
            while j < self.n:
                prof += {"{": 1, "}": -1}.get(t[j], 0)
                j += 1
                if not prof:
                    break
            self.i = j
            return DESCONOCIDO
        m = _NOMBRE.match(t, i + 1)
        if m:
            self.i = m.end()
            return self.entorno.valores.get(m.group(0), DESCONOCIDO)
        if i + 1 < self.n and t[i + 1] in "0123456789@*#?$!-":
            self.i = i + 2
            return DESCONOCIDO
        self.i = i + 1
        return "$"

    def _salta_parentesis(self, i):
        prof = 0
        while i < self.n:
            prof += {"(": 1, ")": -1}.get(self.t[i], 0)
            i += 1
            if not prof:
                self.i = i
                return
        raise Incierto("parentesis sin cerrar")

    def _acento(self):
        fin = self.i + 1
        while fin < self.n and self.t[fin] != "`":
            fin += 2 if self.t[fin] == "\\" else 1
        if fin >= self.n:
            raise Incierto("acento sin cerrar")
        dentro = self.t[self.i + 1:fin].replace("\\`", "`")
        self.i = fin + 1
        _Lector(dentro, _Entorno(self.entorno), self.escritas, self.prof + 1, self.ordenes).todo()
        return DESCONOCIDO

    def _dobles(self):
        out = []
        self.i += 1
        while self.i < self.n:
            c = self.t[self.i]
            if c == '"':
                self.i += 1
                return "".join(out)
            if c == "\\" and self.i + 1 < self.n:
                sig = self.t[self.i + 1]
                if sig != "\n":
                    out.append(sig if sig in '$`"\\' else "\\" + sig)
                self.i += 2
            elif c == "$":
                out.append(self._dolar())
            elif c == "`":
                out.append(self._acento())
            else:
                out.append(c)
                self.i += 1
        raise Incierto("comillas sin cerrar")

    def _palabra(self):
        out = []
        t = self.t
        while self.i < self.n:
            m = _LLANO.match(t, self.i)
            if m:
                out.append(m.group(0))
                self.i = m.end()
                continue
            c = t[self.i]
            if c == "'" or t.startswith("$'", self.i):
                ansi = c == "$"
                j = self.i + (2 if ansi else 1)
                ini = j
                while j < self.n and t[j] != "'":
                    j += 2 if ansi and t[j] == "\\" else 1
                if j >= self.n:
                    raise Incierto("comillas sin cerrar")
                out.append(t[ini:j])
                self.i = j + 1
            elif c == '"':
                out.append(self._dobles())
            elif c == "\\":
                sig = t[self.i + 1:self.i + 2]
                if sig != "\n":
                    out.append(sig)
                self.i += 2
            elif c == "$":
                out.append(self._dolar())
            elif c == "`":
                out.append(self._acento())
            else:
                break
        return "".join(out)

    # --- comandos -----------------------------------------------------------------------------
    def todo(self):
        self._lista(self.entorno)

    def _espacios(self):
        while self.i < self.n:
            if self.t[self.i] in " \t\r":
                self.i += 1
            elif self.t.startswith("\\\n", self.i):
                self.i += 2
            else:
                return

    def _cuerpos(self):
        """Tras un salto de linea: el cuerpo de cada heredoc pendiente. No son comandos."""
        pendientes, self.heredocs = self.heredocs, []
        for delim, tabs, citado, orden in pendientes:
            lineas = []
            while True:
                if self.i >= self.n:
                    break
                j = self.t.find("\n", self.i)
                j = self.n if j < 0 else j
                linea = self.t[self.i:j]
                linea = linea.lstrip("\t") if tabs else linea
                self.i = min(j + 1, self.n)
                if linea.rstrip("\r") == delim:
                    break
                lineas.append(linea)
            orden.cuerpos.append("\n".join(lineas))
            self._python(orden, orden.cuerpos[-1], citado)

    def _python(self, orden, cuerpo=None, citado=True):
        """El script de `python3 - <<X` (cuerpo) o de `python3 -c '…'` (cuerpo None)."""
        p = orden.palabras
        if not p or orden.entorno is None or not _PYTHON.match(p[0].replace("\\", "/").rsplit("/", 1)[-1]):
            return
        k = 1
        while k < len(p) and p[k].startswith("-") and p[k] not in ("-", "-c"):
            k += 1
        es_c = k + 1 < len(p) and p[k] == "-c"
        if (cuerpo is None) != es_c:
            return
        if es_c:
            cuerpo, args = p[k + 1], p[k + 2:]
        elif k < len(p) and p[k] != "-":
            return                  # `python3 script.py <<X`: el heredoc son datos
        else:
            args = p[k + 1:]
        if not citado:
            # Sin comillas en el delimitador el shell expande el cuerpo antes de que lo lea Python.
            v = orden.entorno.valores
            cuerpo = re.sub(r"(?<!\\)\$(?:\{(\w+)\}|([A-Za-z_]\w*))",
                            lambda m: v.get(m.group(1) or m.group(2), DESCONOCIDO), cuerpo)
        cuerpo = cuerpo.replace(DESCONOCIDO, _MARCA)
        e = orden.entorno
        orden.script = (cuerpo, ["-"] + args, {k: e.valores[k] for k in e.exportadas if k in e.valores})
        self.escritas.extend(_creadas_por_python(*orden.script))

    def _cierra(self, orden, entorno, condicional):
        """Fin de un comando simple: aplica sus asignaciones y mira si escribe."""
        self.ordenes.append(orden)
        p = orden.palabras
        while p and p[0] == "sudo":
            p = orden.palabras = p[1:]
        if not p:
            for nombre, valor in orden.asigna:
                entorno.pon(nombre, valor, condicional)
            return
        cmd = p[0].rsplit("/", 1)[-1]
        if cmd == "env":
            p = orden.palabras = p[1:]
            while p and _ASIGNA.match(p[0]):
                nombre, valor = p.pop(0).split("=", 1)
                orden.asigna.append((nombre, valor))
        elif cmd in _DECLARA:
            for a in p[1:]:
                m = _ASIGNA.match(a)
                nombre = m.group(1) if m else a
                if m:
                    entorno.pon(nombre, a[m.end():], condicional)
                if cmd == "export":
                    entorno.exportadas.add(nombre)
            return
        elif cmd in ("read", "unset", "mapfile", "readarray", "printf", "getopts"):
            for a in p[1:]:
                if _NOMBRE.fullmatch(a) and a in entorno.valores:
                    entorno.valores[a] = DESCONOCIDO
        elif cmd == "tee":
            self.escritas.extend(a for a in p[1:] if not a.startswith("-"))
        # `S=x python3 -`: la asignacion solo la ve ese comando.
        orden.entorno = _Entorno(entorno)
        for nombre, valor in orden.asigna:
            orden.entorno.valores[nombre] = valor
            orden.entorno.exportadas.add(nombre)
        self._python(orden)

    def _lista(self, entorno, hasta_parentesis=False):
        """Lee comandos hasta el final, o hasta el `)` que cierra."""
        antes, self.entorno = self.entorno, entorno
        self.prof += 1
        if self.prof > 40:
            raise Incierto("demasiado anidado")
        orden, abiertos, tras_logico, hubo_case = _Orden(), 0, False, False
        t = self.t
        while True:
            self._espacios()
            fin = self.i >= self.n
            c = "" if fin else t[self.i]
            if fin or c in ";\n|)" or (c == "&" and not t.startswith("&>", self.i)):
                self._cierra(orden, entorno, bool(abiertos) or tras_logico)
                orden = _Orden()
                if fin:
                    if hasta_parentesis:
                        raise Incierto("parentesis sin cerrar")
                    break
                self.i += 1
                if c == ")":
                    if hasta_parentesis and not (hubo_case and abiertos):
                        break
                    if not hubo_case:
                        raise Incierto("parentesis de mas")
                elif c in "&|" and t.startswith(c, self.i):
                    self.i += 1
                    tras_logico = True
                    continue
                elif c == "\n":
                    self._cuerpos()
                tras_logico = False
                continue
            if c == "#":
                j = t.find("\n", self.i)
                self.i = self.n if j < 0 else j
                continue
            if t.startswith("((", self.i) and not orden.palabras:
                self._salta_parentesis(self.i)
                continue
            if c == "(":
                self.i += 1
                self._lista(_Entorno(entorno), hasta_parentesis=True)
                continue
            if t.startswith(("<(", ">("), self.i):
                self.i += 2
                self._lista(_Entorno(entorno), hasta_parentesis=True)
                orden.palabras.append(DESCONOCIDO)
                continue
            m = _REDIR.match(t, self.i)
            if m:
                self.i = m.end()
                self._espacios()
                op, ini = m.group(0), self.i
                destino = self._palabra()
                if op in ("<<", "<<-"):
                    crudo = t[ini:self.i]
                    citado = any(q in crudo for q in "'\"\\")
                    delim = re.sub(r"['\"\\]", "", crudo)
                    if not delim:
                        raise Incierto("heredoc sin delimitador")
                    self.heredocs.append((delim, op == "<<-", citado, orden))
                elif ">" in op and op != "<>":
                    self.escritas.append(destino)
                if op not in ("<", "<<", "<<-", "<&"):
                    orden.destinos.append(destino)
                continue
            m = _ASIGNA.match(t, self.i)
            if m and not orden.palabras:
                self.i = m.end()
                if t.startswith("(", self.i):       # F=(a b)
                    self.i += 1
                    self._lista(_Entorno(entorno), hasta_parentesis=True)
                    valor = DESCONOCIDO
                else:
                    valor = self._palabra()
                if m.group(2):
                    valor = entorno.valores.get(m.group(1), DESCONOCIDO) + valor
                orden.asigna.append((m.group(1), valor))
                continue
            ini = self.i
            palabra = self._palabra()
            if self.i == ini:
                raise Incierto("no avanza")
            if not orden.palabras and not orden.asigna:
                if palabra == "[[":
                    self._doble_corchete()
                    orden.palabras.append(palabra)
                    continue
                if palabra in _RESERVADAS:
                    abiertos += (palabra in _ABRE) - (palabra in _CIERRA)
                    hubo_case = hubo_case or palabra == "case"
                    if palabra in ("for", "select"):
                        self._espacios()
                        m = _NOMBRE.match(t, self.i)
                        if m:
                            entorno.valores[m.group(0)] = DESCONOCIDO
                            self.i = m.end()
                        orden.palabras.append(palabra)      # `in a b`: no es un comando
                    elif palabra == "case":
                        orden.palabras.append(palabra)
                    continue
            orden.palabras.append(palabra)
        self.prof -= 1
        self.entorno = antes

    def _doble_corchete(self):
        """`[[ $A > $B ]]` compara: ahi `>` no redirige."""
        while True:
            self._espacios()
            if self.i >= self.n:
                raise Incierto("[[ sin cerrar")
            ini = self.i
            if self._palabra() == "]]":
                return
            if self.i == ini:
                self.i += 1


# Un NUL no puede ir en el codigo que lee ast: dentro del script el hueco lleva esta marca.
_MARCA = "\ue000"


class _Python(ast.NodeVisitor):
    """Las rutas que un script crea. Solo sigue cadenas que se saben leyendo el script."""

    def __init__(self, argv, environ):
        self.argv, self.environ = argv, environ
        self.v, self.cond = {}, 0
        self.leidas, self.creadas = [], []      # [(linea, ruta)]
        self.fin = 0

    def valor(self, n):
        """str, lista de str, o None si no se sabe."""
        if isinstance(n, ast.Constant):
            return n.value if isinstance(n.value, (str, int)) and not isinstance(n.value, bool) else None
        if isinstance(n, ast.Name):
            return self.argv if n.id == "argv" else self.v.get(n.id)
        if isinstance(n, ast.Attribute) and n.attr == "argv":
            return self.argv
        if isinstance(n, ast.JoinedStr):
            out = ""
            for x in n.values:
                if isinstance(x, ast.FormattedValue):
                    v = self.valor(x.value) if x.format_spec is None and x.conversion == -1 else None
                    out += v if isinstance(v, str) else DESCONOCIDO
                else:
                    out += str(x.value)
            return out
        if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Add, ast.Div)):
            a, b = (self.valor(x) for x in (n.left, n.right))
            a, b = (x if isinstance(x, str) else DESCONOCIDO for x in (a, b))
            return a + ("/" if isinstance(n.op, ast.Div) else "") + b
        if isinstance(n, ast.Subscript):
            i = n.slice
            i = getattr(i, "value", i) if type(i).__name__ == "Index" else i      # Python 3.8
            if self._environ(n.value):
                return self.environ.get(self.valor(i))
            base = self.valor(n.value)
            if not isinstance(base, list):
                return None
            if isinstance(i, ast.Slice):
                a, b = (None if x is None else self.valor(x) for x in (i.lower, i.upper))
                ok = i.step is None and all(x is None or isinstance(y, int)
                                            for x, y in ((i.lower, a), (i.upper, b)))
                return base[a:b] if ok else None
            k = self.valor(i)
            return base[k] if isinstance(k, int) and -len(base) <= k < len(base) else None
        if isinstance(n, ast.Call):
            nombre = self._nombre(n.func)
            if nombre in ("get", "getenv") and n.args and (
                    nombre == "getenv" or self._environ(n.func.value)):
                return self.environ.get(self.valor(n.args[0]))
            if nombre in ("join", "Path", "PurePath") and n.args and not (
                    nombre == "join" and isinstance(n.func.value, ast.Constant)):
                partes = [self.valor(a) for a in n.args]
                return "/".join(p if isinstance(p, str) else DESCONOCIDO for p in partes)
            if nombre in ("str", "abspath", "expanduser") and len(n.args) == 1:
                return self.valor(n.args[0])
        return None

    @staticmethod
    def _nombre(f):
        return f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else ""

    @staticmethod
    def _environ(n):
        return (isinstance(n, ast.Name) and n.id == "environ") or \
            (isinstance(n, ast.Attribute) and n.attr == "environ")

    def visit(self, n):
        if isinstance(n, ast.stmt) and not hasattr(n, "body"):
            self.fin = getattr(n, "end_lineno", None) or n.lineno
        elif isinstance(n, ast.stmt):
            self.fin = n.lineno
        return super().visit(n)

    def _pon(self, destino, valor):
        if isinstance(destino, ast.Name):
            previo = self.v.get(destino.id)
            if self.cond and previo is not None and previo != valor:
                valor = None
            self.v[destino.id] = valor
        elif isinstance(destino, (ast.Tuple, ast.List)):
            igual = isinstance(valor, list) and len(valor) == len(destino.elts) \
                and not any(isinstance(d, ast.Starred) for d in destino.elts)
            for k, d in enumerate(destino.elts):
                self._pon(d, valor[k] if igual else None)

    def visit_Assign(self, n):
        self.visit(n.value)
        if isinstance(n.value, (ast.Tuple, ast.List)):
            valor = [self.valor(x) for x in n.value.elts]
        else:
            valor = self.valor(n.value)
        for d in n.targets:
            self._pon(d, valor)

    def visit_Name(self, n):
        # Todo nombre que se liga por otro camino (for, with, `+=`, comprension) deja de saberse.
        if not isinstance(n.ctx, ast.Load):
            self.v[n.id] = None

    def _funcion(self, n):
        antes = dict(self.v)
        a = n.args
        for x in a.args + a.kwonlyargs + getattr(a, "posonlyargs", []) + [a.vararg, a.kwarg]:
            if x is not None:
                self.v[x.arg] = None
        self.generic_visit(n)
        self.v = antes

    visit_FunctionDef = visit_AsyncFunctionDef = visit_Lambda = _funcion

    def _condicional(self, n):
        self.cond += 1
        self.generic_visit(n)
        self.cond -= 1

    visit_If = visit_While = visit_Try = _condicional

    def visit_For(self, n):
        self.visit(n.target)        # la variable del bucle se liga antes de leer el cuerpo
        self._condicional(n)

    def visit_Call(self, n):
        self.generic_visit(n)
        nombre = self._nombre(n.func)
        de_path = isinstance(n.func, ast.Attribute) and self._nombre(n.func.value) not in ("io", "codecs", "os")
        if nombre in ("write_text", "write_bytes", "read_text", "read_bytes") and de_path:
            ruta, modo = self.valor(n.func.value), "w" if nombre.startswith("write") else "r"
        elif nombre == "open":
            args = list(n.args) if not de_path else [n.func.value] + list(n.args)
            if not args:
                return
            ruta = self.valor(args[0])
            m = args[1] if len(args) > 1 else next((k.value for k in n.keywords if k.arg == "mode"), None)
            modo = "r" if m is None else self.valor(m)
        else:
            return
        if not isinstance(ruta, str) or not isinstance(modo, str):
            return
        ruta = ruta.replace(_MARCA, DESCONOCIDO)
        if ("w" in modo or "x" in modo) and "+" not in modo:
            self.creadas.append((self.fin, ruta))
        else:
            self.leidas.append((n.lineno, ruta))


def _creadas_por_python(cuerpo, argv, environ):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            arbol = ast.parse(cuerpo)
        v = _Python(argv, environ)
        v.visit(arbol)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return []
    # Una lectura anterior (o de la misma sentencia) de esa ruta: es una correccion, no una creacion.
    # Se compara el nombre del fichero: la misma ficha puede ir una vez absoluta y otra relativa.
    base = os.path.basename
    return [r for fin, r in v.creadas if not any(l <= fin and base(x) == base(r) for l, x in v.leidas)]


def escritas_por_bash(comando):
    """Las rutas que el comando escribe, con las variables puestas."""
    escritas = []
    try:
        _Lector(comando or "", _Entorno(), escritas).todo()
    except (Incierto, RecursionError):
        return []
    return [r.replace("\\", "/") for r in escritas]


def ordenes_de(comando):
    """Las ordenes simples del comando (`_Orden`: palabras, asigna, destinos, cuerpos), con las
    variables puestas, incluidas las de `$(…)`. None si no se sabe leer."""
    ordenes = []
    try:
        _Lector(comando or "", _Entorno(), [], ordenes=ordenes).todo()
    except (Incierto, RecursionError):
        return None
    return ordenes


# Llamadas que pueden escribir un fichero por otro camino que `open`/`write_text`.
_OTRA_VIA = ("system", "popen", "Popen", "run", "call", "check_call", "check_output", "exec", "eval",
             "copy", "copy2", "copyfile", "move", "rename", "FileInput", "input")


class _Destinos(_Python):
    """A donde escribe un script: `destinos` lleva cada ruta, o None si no se sabe."""

    def __init__(self, argv, environ):
        super().__init__(argv, environ)
        self.destinos = []

    def visit_Call(self, n):
        antes = len(self.creadas), len(self.leidas)
        super().visit_Call(n)
        nombre = self._nombre(n.func)
        nuevas = self.creadas[antes[0]:] + self.leidas[antes[1]:]
        if nombre in ("open", "write_text", "write_bytes"):
            # Un `open` de lectura con ruta desconocida tampoco se sabe: su modo no quedo anotado.
            self.destinos.append(nuevas[-1][1] if nuevas else None)
        elif nombre in _OTRA_VIA or (
                nombre == "replace" and isinstance(n.func, ast.Attribute) and self._nombre(n.func.value) == "os"):
            self.destinos.append(None)


def solo_cita(orden, fichero):
    """True si la orden es un script de Python que nombra `fichero` solo dentro de un texto mas largo
    (la ficha que se escribe cita el plan) y abre unicamente ficheros que se saben y son otros. Ante
    la duda, False."""
    # Si no lo nombra, sigue siendo la escritura de otra orden: `scp host:plan copia; python3 - copia <<E`
    # edita la copia que luego vuelve al plan.
    if orden.script is None or fichero not in orden.script[0]:
        return False
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            arbol = ast.parse(orden.script[0])
        v = _Destinos(orden.script[1], orden.script[2])
        v.visit(arbol)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return False
    if any(fichero in a for a in orden.script[1]) or any(
            isinstance(n, ast.Constant) and isinstance(n.value, str)
            and n.value.strip().endswith(fichero) and not re.search(r"\s", n.value.strip())
            for n in ast.walk(arbol)):
        return False
    return bool(v.destinos) and all(
        d and DESCONOCIDO not in d and not d.endswith(fichero) for d in v.destinos)
