"""
Calculadora SENAI 2.0 - Interface Gráfica
Inspirada na calculadora do Android "puro" (Material You), a mesma que vem
nos celulares Motorola.

Operações herdadas da versão de terminal ("calculadora senai feita pela claude.py"):
    adição, subtração, multiplicação, divisão, potência, raiz quadrada,
    porcentagem e fatorial  (+ extras científicos: sin, cos, tan, ln, log, π, e)

Como executar:
    python "calculadora senai interface grafica.py"
d
Dependências:
    - tkinter e sqlite3 (já vêm com o Python)
    - Pillow (opcional, deixa os botões redondos com bordas suaves)

Histórico:
    As contas ficam salvas no banco SQLite "historico_calculadora.db",
    criado automaticamente na mesma pasta deste arquivo.
"""
import math
import os
import re
import sqlite3
from datetime import datetime
import tkinter as tk
import tkinter.font as tkfont
from tkinter import messagebox

try:
    from PIL import Image, ImageDraw, ImageTk
    TEM_PIL = True
except ImportError:  # funciona sem Pillow, só com bordas menos suaves
    TEM_PIL = False


# ---------------------------------------------------------------------------
# Paleta de cores (Material You - tema escuro, igual ao Android 13/14)
# ---------------------------------------------------------------------------
CORES = {
    "fundo": "#111318",
    "texto": "#e2e2e9",
    "texto_secundario": "#8e9099",
    "erro": "#ffb4ab",
    "numero": ("#2a2d33", "#e2e2e9"),       # (fundo do botão, cor do texto)
    "operador": ("#3d4759", "#d6e3ff"),
    "limpar": ("#5a3d5c", "#ffd6f9"),
    "igual": ("#a8c8ff", "#062e6f"),
    "cientifico": ("#111318", "#c4c6d0"),
    "painel": "#1d2026",
}


def escolher_fonte(root):
    """Escolhe a fonte mais parecida com a do Android que estiver instalada."""
    disponiveis = set(tkfont.families(root))
    for nome in ("Google Sans", "Product Sans", "Roboto", "Noto Sans", "Cantarell", "DejaVu Sans"):
        if nome in disponiveis:
            return nome
    return "TkDefaultFont"


def clarear(cor_hex, fator):
    """Clareia uma cor hexadecimal (usado no hover/clique dos botões)."""
    r, g, b = (int(cor_hex[i:i + 2], 16) for i in (1, 3, 5))
    r = int(r + (255 - r) * fator)
    g = int(g + (255 - g) * fator)
    b = int(b + (255 - b) * fator)
    return f"#{r:02x}{g:02x}{b:02x}"


# ---------------------------------------------------------------------------
# Motor de cálculo (parser próprio e seguro, sem usar eval)
# ---------------------------------------------------------------------------
class ErroCalculo(Exception):
    """Erro com mensagem amigável para mostrar no visor."""


class ExpressaoIncompleta(Exception):
    """A expressão ainda está sendo digitada (ex.: '5 +')."""


FUNCOES = ("sin(", "cos(", "tan(", "ln(", "log(")
PADRAO_TOKEN = re.compile(
    r"\s*(?:"
    r"(?P<num>\d+(?:,\d*)?(?:E[+-]?\d+)?|,\d+)"
    r"|(?P<func>sin|cos|tan|ln|log)"
    r"|(?P<simb>[+\-−×÷*/^()%!√πe])"
    r")"
)


def tokenizar(texto):
    tokens = []
    pos = 0
    while pos < len(texto):
        m = PADRAO_TOKEN.match(texto, pos)
        if not m or m.end() == pos:
            raise ErroCalculo("Erro de formato")
        pos = m.end()
        if m.group("num"):
            tokens.append(("num", float(m.group("num").replace(",", "."))))
        elif m.group("func"):
            tokens.append(("func", m.group("func")))
        else:
            s = m.group("simb")
            s = {"−": "-", "×": "*", "÷": "/"}.get(s, s)
            tokens.append(("op", s))
    return tokens


class Avaliador:
    """
    Gramática (do menor para o maior nível de prioridade):
        expressao := termo (('+' | '-') termo)*
        termo     := unario (('*' | '/') unario | multiplicação implícita)*
        unario    := '-' unario | potencia
        potencia  := posfixo ('^' unario)?
        posfixo   := primario ('!' | '%')*
        primario  := número | π | e | '(' expressao ')' | func primario | '√' unario
    """

    def __init__(self, texto, graus=True):
        self.tokens = tokenizar(texto)
        self.i = 0
        self.graus = graus

    # -- utilitários --------------------------------------------------------
    def atual(self):
        return self.tokens[self.i] if self.i < len(self.tokens) else (None, None)

    def eh(self, *simbolos):
        tipo, valor = self.atual()
        return tipo == "op" and valor in simbolos

    def avancar(self):
        self.i += 1

    def inicia_primario(self):
        tipo, valor = self.atual()
        return tipo in ("num", "func") or (tipo == "op" and valor in ("(", "π", "e", "√"))

    # -- regras da gramática ------------------------------------------------
    def calcular(self):
        if not self.tokens:
            raise ExpressaoIncompleta
        valor, _ = self.expressao()
        if self.i != len(self.tokens):
            raise ErroCalculo("Erro de formato")
        if isinstance(valor, float) and (math.isinf(valor) or math.isnan(valor)):
            raise ErroCalculo("Valor muito grande")
        return valor

    def expressao(self):
        valor, pct = self.termo()
        while self.eh("+", "-"):
            op = self.atual()[1]
            self.avancar()
            direita, dir_pct = self.termo()
            # Porcentagem "inteligente": 200 + 10% = 220 (igual ao celular)
            if dir_pct:
                direita = valor * direita
            valor = valor + direita if op == "+" else valor - direita
            pct = False
        return valor, pct

    def termo(self):
        valor, pct = self.unario()
        while True:
            if self.eh("*", "/"):
                op = self.atual()[1]
                self.avancar()
                direita, _ = self.unario()
                if op == "*":
                    valor *= direita
                else:
                    if direita == 0:
                        raise ErroCalculo("Não é possível dividir por zero")
                    valor /= direita
                pct = False
            elif self.inicia_primario():  # ex.: 2π, 3(4+1), 2√9
                direita, _ = self.unario()
                valor *= direita
                pct = False
            else:
                return valor, pct

    def unario(self):
        if self.eh("-"):
            self.avancar()
            valor, pct = self.unario()
            return -valor, pct
        if self.eh("+"):
            self.avancar()
            return self.unario()
        return self.potencia()

    def potencia(self):
        base, pct = self.posfixo()
        if self.eh("^"):
            self.avancar()
            expoente, _ = self.unario()
            try:
                resultado = base ** expoente
            except OverflowError:
                raise ErroCalculo("Valor muito grande")
            except ZeroDivisionError:
                raise ErroCalculo("Não é possível dividir por zero")
            if isinstance(resultado, complex):
                raise ErroCalculo("Resultado não é um número real")
            return resultado, False
        return base, pct

    def posfixo(self):
        valor = self.primario()
        pct = False
        while self.eh("!", "%"):
            if self.atual()[1] == "!":
                if valor < 0 or valor != int(valor):
                    raise ErroCalculo("Fatorial só de inteiros ≥ 0")
                if valor > 170:
                    raise ErroCalculo("Valor muito grande")
                valor = float(math.factorial(int(valor)))
                pct = False
            else:
                valor /= 100
                pct = True
            self.avancar()
        return valor, pct

    def primario(self):
        tipo, valor = self.atual()
        if tipo is None:
            raise ExpressaoIncompleta
        if tipo == "num":
            self.avancar()
            return valor
        if tipo == "func":
            self.avancar()
            if self.eh("("):
                self.avancar()
                arg, _ = self.expressao()
                self.fechar_parentese()
            else:
                arg = self.primario()
            return self.aplicar_funcao(valor, arg)
        if valor == "(":
            self.avancar()
            resultado, _ = self.expressao()
            self.fechar_parentese()
            return resultado
        if valor == "π":
            self.avancar()
            return math.pi
        if valor == "e":
            self.avancar()
            return math.e
        if valor == "√":
            self.avancar()
            arg, _ = self.unario()
            if arg < 0:
                raise ErroCalculo("Raiz de número negativo")
            return math.sqrt(arg)
        raise ExpressaoIncompleta

    def fechar_parentese(self):
        # parênteses não fechados são fechados automaticamente, como no Android
        if self.eh(")"):
            self.avancar()

    def aplicar_funcao(self, nome, x):
        if nome in ("sin", "cos", "tan"):
            angulo = math.radians(x) if self.graus else x
            if nome == "tan" and abs(math.cos(angulo)) < 1e-12:
                raise ErroCalculo("Tangente indefinida")
            return round(getattr(math, nome)(angulo), 12)
        if x <= 0:
            raise ErroCalculo("Logaritmo de número ≤ 0")
        return math.log(x) if nome == "ln" else math.log10(x)


def formatar_numero(valor):
    """Formata o número no padrão brasileiro (vírgula decimal)."""
    if abs(valor) < 1e-13:
        valor = 0.0
    if valor == int(valor) and abs(valor) < 1e15:
        texto = str(int(valor))
    else:
        texto = f"{valor:.12g}"
        if "e" in texto:
            mantissa, expoente = texto.split("e")
            texto = f"{mantissa}E{int(expoente)}"
    texto = texto.replace(".", ",")
    if texto.startswith("-"):
        texto = "−" + texto[1:]   # sinal de menos tipográfico, igual ao Android
    return texto


# ---------------------------------------------------------------------------
# Banco de dados SQLite (histórico permanente)
# ---------------------------------------------------------------------------
CAMINHO_BANCO = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                             "historico_calculadora.db")

NOMES_OPERACOES = [
    ("+", "Adição"), ("−", "Subtração"), ("×", "Multiplicação"), ("÷", "Divisão"),
    ("^", "Potência"), ("√", "Raiz Quadrada"), ("%", "Porcentagem"), ("!", "Fatorial"),
    ("sin", "Seno"), ("cos", "Cosseno"), ("tan", "Tangente"),
    ("ln", "Logaritmo natural"), ("log", "Logaritmo"),
]


def identificar_operacoes(expressao):
    """Lista as operações usadas na conta, ex.: '2+3×4' -> 'Adição, Multiplicação'."""
    # ignora o '−' de sinal (no começo ou logo depois de outro operador/parêntese)
    sem_sinal = re.sub(r"(^|[+−×÷^(√])−", r"\1", expressao)
    nomes = [nome for simbolo, nome in NOMES_OPERACOES if simbolo in sem_sinal]
    return ", ".join(nomes) or "Número"


class BancoHistorico:
    """Guarda, carrega e apaga as contas no SQLite."""

    def __init__(self, caminho=CAMINHO_BANCO):
        self.conexao = sqlite3.connect(caminho)
        self.conexao.execute("""
            CREATE TABLE IF NOT EXISTS historico (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                expressao  TEXT NOT NULL,
                resultado  TEXT NOT NULL,
                operacoes  TEXT NOT NULL,
                modo_angulo TEXT NOT NULL,
                data_hora  TEXT NOT NULL
            )
        """)
        self.conexao.commit()

    def salvar(self, expressao, resultado, modo_angulo):
        data_hora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.conexao.execute(
            "INSERT INTO historico (expressao, resultado, operacoes, modo_angulo, data_hora)"
            " VALUES (?, ?, ?, ?, ?)",
            (expressao, resultado, identificar_operacoes(expressao), modo_angulo, data_hora))
        self.conexao.commit()
        return data_hora

    def carregar(self, limite=500):
        """Retorna as contas da mais antiga para a mais nova."""
        linhas = self.conexao.execute(
            "SELECT expressao, resultado, data_hora FROM historico"
            " ORDER BY id DESC LIMIT ?", (limite,)).fetchall()
        return list(reversed(linhas))

    def limpar(self):
        self.conexao.execute("DELETE FROM historico")
        self.conexao.commit()

    def fechar(self):
        self.conexao.close()


# ---------------------------------------------------------------------------
# Botão arredondado com animação (círculo -> quadrado arredondado ao tocar)
# ---------------------------------------------------------------------------
class BotaoRedondo(tk.Canvas):
    ESCALA = 4  # supersampling para bordas suaves
    _cache = {}

    def __init__(self, master, texto, estilo, comando, fonte, tamanho_fonte=0.36,
                 forma_pilula=True):
        super().__init__(master, bg=CORES["fundo"], highlightthickness=0, bd=0,
                         cursor="hand2")
        self.texto = texto
        self.cor_fundo, self.cor_texto = CORES[estilo]
        self.estilo = estilo
        self.comando = comando
        self.familia = fonte
        self.tamanho_fonte = tamanho_fonte
        self.forma_pilula = forma_pilula

        self.progresso = 0.0    # 0 = redondo, 1 = "apertado"
        self.alvo = 0.0
        self.hover = False
        self._animando = False
        self._imagem = None

        self.bind("<Configure>", lambda e: self.desenhar())
        self.bind("<Enter>", self._entrar)
        self.bind("<Leave>", self._sair)
        self.bind("<ButtonPress-1>", self._apertar)
        self.bind("<ButtonRelease-1>", self._soltar)

    # -- eventos ------------------------------------------------------------
    def _entrar(self, _):
        self.hover = True
        self.desenhar()

    def _sair(self, _):
        self.hover = False
        self.alvo = 0.0
        self._animar()

    def _apertar(self, _):
        self.alvo = 1.0
        self._animar()

    def _soltar(self, evento):
        self.alvo = 0.0
        self._animar()
        if 0 <= evento.x <= self.winfo_width() and 0 <= evento.y <= self.winfo_height():
            self.comando()

    def piscar(self):
        """Animação quando a tecla correspondente é usada no teclado físico."""
        self.alvo = 1.0
        self._animar()
        self.after(110, self._sair_animado)

    def _sair_animado(self):
        self.alvo = 0.0
        self._animar()

    # -- animação -----------------------------------------------------------
    def _animar(self):
        if self._animando:
            return
        self._animando = True
        self._passo()

    def _passo(self):
        diferenca = self.alvo - self.progresso
        if abs(diferenca) < 0.04:
            self.progresso = self.alvo
            self._animando = False
            self.desenhar()
            return
        self.progresso += diferenca * 0.45
        self.desenhar()
        self.after(14, self._passo)

    # -- desenho ------------------------------------------------------------
    def _cor_atual(self):
        if self.estilo == "cientifico":
            if self.progresso > 0.05:
                return clarear(CORES["painel"], 0.08 * self.progresso + 0.03)
            return clarear(CORES["painel"], 0.03) if self.hover else None
        cor = self.cor_fundo
        if self.hover:
            cor = clarear(cor, 0.06)
        if self.progresso > 0:
            cor = clarear(cor, 0.12 * self.progresso)
        return cor

    def _imagem_forma(self, w, h, raio, cor):
        chave = (w, h, raio, cor)
        if chave not in self._cache:
            s = self.ESCALA
            img = Image.new("RGBA", (w * s, h * s), (0, 0, 0, 0))
            ImageDraw.Draw(img).rounded_rectangle(
                (0, 0, w * s - 1, h * s - 1), radius=raio * s, fill=cor)
            img = img.resize((w, h), Image.LANCZOS)
            if len(self._cache) > 600:
                self._cache.clear()
            self._cache[chave] = ImageTk.PhotoImage(img)
        return self._cache[chave]

    def desenhar(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 4 or h < 4:
            return
        margem = max(3, int(min(w, h) * 0.05))
        bw, bh = w - 2 * margem, h - 2 * margem
        if not self.forma_pilula:  # força círculo perfeito
            lado = min(bw, bh)
            bw = bh = lado
        raio_max = min(bw, bh) // 2
        raio = int(raio_max - (raio_max - raio_max * 0.45) * self.progresso)
        cor = self._cor_atual()

        if cor:
            x0, y0 = (w - bw) // 2, (h - bh) // 2
            if TEM_PIL:
                self._imagem = self._imagem_forma(bw, bh, raio, cor)
                self.create_image(x0, y0, image=self._imagem, anchor="nw")
            else:
                self._retangulo_arredondado(x0, y0, x0 + bw, y0 + bh, raio, cor)

        tamanho = max(10, int(min(bw, bh) * self.tamanho_fonte))
        self.create_text(w / 2, h / 2, text=self.texto, fill=self.cor_texto,
                         font=(self.familia, -tamanho))

    def _retangulo_arredondado(self, x1, y1, x2, y2, r, cor):
        pontos = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
                  x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
        self.create_polygon(pontos, smooth=True, fill=cor, outline=cor)


# ---------------------------------------------------------------------------
# Aplicativo
# ---------------------------------------------------------------------------
class CalculadoraApp:
    OPERADORES = ("+", "−", "×", "÷", "^")

    def __init__(self, root):
        self.root = root
        self.fonte = escolher_fonte(root)
        self.tokens = []          # expressão como lista de pedaços (facilita o ⌫)
        self.acabou_de_calcular = False
        self.graus = True
        self.cientifico_aberto = False
        self.botoes_tecla = {}

        # histórico salvo no SQLite: [(expressão, resultado, data_hora)]
        self.banco = BancoHistorico()
        self.historico = self.banco.carregar()

        root.title("Calculadora SENAI")
        root.configure(bg=CORES["fundo"])
        root.geometry("400x760")
        root.minsize(320, 580)
        root.protocol("WM_DELETE_WINDOW", self.fechar)

        self._montar_barra_superior()
        self._montar_visor()
        self._montar_cientifico()
        self._montar_teclado()
        self._montar_historico()
        self._atualizar_lista_historico()
        self._ligar_teclado_fisico()
        self.atualizar_visor()

    def fechar(self):
        self.banco.fechar()
        self.root.destroy()

    # ======================= montagem da interface =========================
    def _montar_barra_superior(self):
        barra = tk.Frame(self.root, bg=CORES["fundo"])
        barra.pack(fill="x", padx=12, pady=(10, 0))

        self.rotulo_modo = tk.Label(barra, text="DEG", bg=CORES["fundo"],
                                    fg=CORES["texto_secundario"],
                                    font=(self.fonte, 11, "bold"))
        self.rotulo_modo.pack(side="left", padx=6)

        menu_btn = tk.Label(barra, text="⋮", bg=CORES["fundo"], fg=CORES["texto"],
                            font=(self.fonte, 20), cursor="hand2", padx=8)
        menu_btn.pack(side="right")
        hist_btn = tk.Label(barra, text="Histórico", bg=CORES["fundo"],
                            fg=CORES["texto_secundario"], font=(self.fonte, 11),
                            cursor="hand2", padx=8)
        hist_btn.pack(side="right")
        hist_btn.bind("<Button-1>", lambda e: self.alternar_historico())

        self.menu = tk.Menu(self.root, tearoff=0, bg=CORES["painel"], fg=CORES["texto"],
                            activebackground=CORES["operador"][0],
                            activeforeground=CORES["texto"], bd=0,
                            font=(self.fonte, 11))
        self.menu.add_command(label="Histórico", command=self.alternar_historico)
        self.menu.add_command(label="Limpar histórico", command=self.limpar_historico)
        self.menu.add_separator()
        self.menu.add_command(label="Ajuda", command=self.mostrar_ajuda)
        menu_btn.bind("<Button-1>",
                      lambda e: self.menu.tk_popup(e.x_root - 150, e.y_root + 10))

    def _montar_visor(self):
        self.visor = tk.Frame(self.root, bg=CORES["fundo"])
        self.visor.pack(fill="both", expand=True, padx=24)

        self.rotulo_anterior = tk.Label(self.visor, text="", anchor="e",
                                        bg=CORES["fundo"], fg=CORES["texto_secundario"],
                                        font=(self.fonte, 16))
        self.rotulo_anterior.pack(side="top", fill="x", pady=(10, 0))

        espaco = tk.Frame(self.visor, bg=CORES["fundo"])
        espaco.pack(side="top", fill="both", expand=True)

        self.fonte_expressao = tkfont.Font(family=self.fonte, size=-64)
        self.rotulo_expressao = tk.Label(self.visor, text="", anchor="e",
                                         bg=CORES["fundo"], fg=CORES["texto"],
                                         font=self.fonte_expressao)
        self.rotulo_expressao.pack(side="top", fill="x")

        self.rotulo_resultado = tk.Label(self.visor, text="", anchor="e",
                                         bg=CORES["fundo"], fg=CORES["texto_secundario"],
                                         font=(self.fonte, -34))
        self.rotulo_resultado.pack(side="top", fill="x", pady=(0, 12))
        self.visor.bind("<Configure>", lambda e: self.atualizar_visor())

    def _montar_cientifico(self):
        self.painel_cientifico = tk.Frame(self.root, bg=CORES["fundo"])
        self.painel_cientifico.pack(fill="x", padx=14)

        linha1 = [("√", lambda: self.inserir_funcao("√")),
                  ("π", lambda: self.inserir_constante("π")),
                  ("^", lambda: self.inserir_operador("^")),
                  ("!", lambda: self.inserir_posfixo("!"))]
        self.linhas_extras = [
            [("DEG", self.alternar_graus),
             ("sin", lambda: self.inserir_funcao("sin(")),
             ("cos", lambda: self.inserir_funcao("cos(")),
             ("tan", lambda: self.inserir_funcao("tan("))],
            [("ln", lambda: self.inserir_funcao("ln(")),
             ("log", lambda: self.inserir_funcao("log(")),
             ("e", lambda: self.inserir_constante("e")),
             ("x²", self.inserir_quadrado)],
        ]

        self.frame_linha1 = tk.Frame(self.painel_cientifico, bg=CORES["fundo"])
        self.frame_linha1.pack(fill="x")
        for col, (texto, cmd) in enumerate(linha1):
            b = BotaoRedondo(self.frame_linha1, texto, "cientifico", cmd, self.fonte,
                             tamanho_fonte=0.5)
            b.configure(height=46)
            b.grid(row=0, column=col, sticky="nsew")
            self.frame_linha1.columnconfigure(col, weight=1, uniform="sci")
        self.botao_expandir = BotaoRedondo(self.frame_linha1, "▾", "cientifico",
                                           self.alternar_cientifico, self.fonte,
                                           tamanho_fonte=0.5)
        self.botao_expandir.configure(height=46, width=56)
        self.botao_expandir.grid(row=0, column=4, sticky="nsew")
        self.frame_linha1.columnconfigure(4, weight=0)

        self.frame_extras = tk.Frame(self.painel_cientifico, bg=CORES["fundo"])
        self.botao_graus = None
        for lin, linha in enumerate(self.linhas_extras):
            for col, (texto, cmd) in enumerate(linha):
                b = BotaoRedondo(self.frame_extras, texto, "cientifico", cmd, self.fonte,
                                 tamanho_fonte=0.42)
                b.configure(height=46)
                b.grid(row=lin, column=col, sticky="nsew")
                if texto == "DEG":
                    self.botao_graus = b
            tk.Frame(self.frame_extras, bg=CORES["fundo"], width=56).grid(row=lin, column=4)
        for col in range(4):
            self.frame_extras.columnconfigure(col, weight=1, uniform="sci")

    def _montar_teclado(self):
        teclado = tk.Frame(self.root, bg=CORES["fundo"])
        teclado.pack(fill="both", expand=True, padx=10, pady=(4, 14))
        self.teclado = teclado

        layout = [
            [("AC", "limpar", self.limpar_tudo), ("( )", "operador", self.inserir_parenteses),
             ("%", "operador", lambda: self.inserir_posfixo("%")),
             ("÷", "operador", lambda: self.inserir_operador("÷"))],
            [("7", "numero", None), ("8", "numero", None), ("9", "numero", None),
             ("×", "operador", lambda: self.inserir_operador("×"))],
            [("4", "numero", None), ("5", "numero", None), ("6", "numero", None),
             ("−", "operador", lambda: self.inserir_operador("−"))],
            [("1", "numero", None), ("2", "numero", None), ("3", "numero", None),
             ("+", "operador", lambda: self.inserir_operador("+"))],
            [("0", "numero", None), (",", "numero", self.inserir_virgula),
             ("⌫", "numero", self.apagar), ("=", "igual", self.calcular)],
        ]
        for lin, linha in enumerate(layout):
            teclado.rowconfigure(lin, weight=1, uniform="lin")
            for col, (texto, estilo, cmd) in enumerate(linha):
                if cmd is None:
                    cmd = (lambda d=texto: self.inserir_digito(d))
                tamanho = 0.30 if texto == "( )" else 0.36
                b = BotaoRedondo(teclado, texto, estilo, cmd, self.fonte,
                                 tamanho_fonte=tamanho)
                b.grid(row=lin, column=col, sticky="nsew")
                self.botoes_tecla[texto] = b
        for col in range(4):
            teclado.columnconfigure(col, weight=1, uniform="col")

        # segurar o ⌫ apaga tudo (igual ao Android)
        apagar = self.botoes_tecla["⌫"]
        apagar.bind("<ButtonPress-1>", lambda e: (apagar._apertar(e), self._agendar_apagar_tudo()), add="")
        apagar.bind("<ButtonRelease-1>", lambda e: (self._cancelar_apagar_tudo(), apagar._soltar(e)), add="")
        self._id_apagar_tudo = None
        self._apagou_tudo = False

    def _montar_historico(self):
        self.painel_historico = tk.Frame(self.root, bg=CORES["painel"])
        topo = tk.Frame(self.painel_historico, bg=CORES["painel"])
        topo.pack(fill="x", padx=16, pady=(14, 6))
        tk.Label(topo, text="Histórico", bg=CORES["painel"], fg=CORES["texto"],
                 font=(self.fonte, 16, "bold")).pack(side="left")
        fechar = tk.Label(topo, text="✕", bg=CORES["painel"], fg=CORES["texto"],
                          font=(self.fonte, 16), cursor="hand2")
        fechar.pack(side="right")
        fechar.bind("<Button-1>", lambda e: self.alternar_historico())
        limpar = tk.Label(topo, text="Limpar", bg=CORES["painel"], fg=CORES["igual"][0],
                          font=(self.fonte, 12), cursor="hand2", padx=12)
        limpar.pack(side="right")
        limpar.bind("<Button-1>", lambda e: self.limpar_historico())

        self.lista_historico = tk.Listbox(
            self.painel_historico, bg=CORES["painel"], fg=CORES["texto"], bd=0,
            highlightthickness=0, selectbackground=CORES["operador"][0],
            selectforeground=CORES["texto"], activestyle="none",
            font=(self.fonte, 14), justify="right")
        self.lista_historico.pack(fill="both", expand=True, padx=16, pady=(0, 16))
        self.lista_historico.bind("<<ListboxSelect>>", self._usar_item_historico)
        self.historico_aberto = False

    # ============================ ações ====================================
    def _ultimo(self):
        return self.tokens[-1] if self.tokens else ""

    def _continuar_ou_recomecar(self, manter_resultado):
        """Depois do '=', decide se começa uma conta nova ou continua do resultado."""
        if self.acabou_de_calcular:
            self.acabou_de_calcular = False
            self.rotulo_anterior.config(text="")
            if not manter_resultado:
                self.tokens = []

    def _numero_atual(self):
        """Retorna o número que está sendo digitado no fim da expressão."""
        texto = ""
        for t in reversed(self.tokens):
            if re.fullmatch(r"[\d,E+\-]+", t) and (t[0].isdigit() or t == ","):
                texto = t + texto
            else:
                break
        return texto

    def inserir_digito(self, d):
        self._continuar_ou_recomecar(manter_resultado=False)
        if self._ultimo() in (")", "%", "!", "π", "e"):
            self.tokens.append("×")
        self.tokens.append(d)
        self.atualizar_visor()

    def inserir_virgula(self):
        self._continuar_ou_recomecar(manter_resultado=False)
        if "," in self._numero_atual() or "E" in self._numero_atual():
            return
        if not self._ultimo() or not self._ultimo()[-1].isdigit():
            self.tokens.append("0")
        self.tokens.append(",")
        self.atualizar_visor()

    def inserir_operador(self, op):
        self._continuar_ou_recomecar(manter_resultado=True)
        ultimo = self._ultimo()
        if not self.tokens or ultimo == "(" or ultimo.endswith("("):
            if op == "−":           # permite número negativo no começo
                self.tokens.append(op)
                self.atualizar_visor()
            return
        if ultimo == "√":
            if op == "−":
                self.tokens.append(op)
                self.atualizar_visor()
            return
        if ultimo in self.OPERADORES:
            if op == "−" and ultimo in ("×", "÷", "^"):
                self.tokens.append(op)    # ex.: 5 × −2
            else:
                # troca o operador (e remove um '−' de sinal pendurado)
                while self.tokens and self.tokens[-1] in self.OPERADORES:
                    self.tokens.pop()
                if self.tokens:
                    self.tokens.append(op)
        else:
            self.tokens.append(op)
        self.atualizar_visor()

    def inserir_posfixo(self, simbolo):
        self._continuar_ou_recomecar(manter_resultado=True)
        ultimo = self._ultimo()
        if ultimo and (ultimo[-1].isdigit() or ultimo in (")", "%", "!", "π", "e")):
            self.tokens.append(simbolo)
            self.atualizar_visor()

    def inserir_quadrado(self):
        self._continuar_ou_recomecar(manter_resultado=True)
        ultimo = self._ultimo()
        if ultimo and (ultimo[-1].isdigit() or ultimo in (")", "%", "!", "π", "e")):
            self.tokens += ["^", "2"]
            self.atualizar_visor()

    def inserir_funcao(self, func):
        self._continuar_ou_recomecar(manter_resultado=False)
        ultimo = self._ultimo()
        if ultimo and (ultimo[-1].isdigit() or ultimo in (")", "%", "!", "π", "e")):
            self.tokens.append("×")
        self.tokens.append(func)
        self.atualizar_visor()

    def inserir_constante(self, c):
        self.inserir_funcao(c)

    def inserir_parenteses(self):
        self._continuar_ou_recomecar(manter_resultado=True)
        abertos = sum(t.count("(") for t in self.tokens) - self.tokens.count(")")
        ultimo = self._ultimo()
        pode_fechar = ultimo and (ultimo[-1].isdigit() or ultimo in (")", "%", "!", "π", "e"))
        if abertos > 0 and pode_fechar:
            self.tokens.append(")")
        else:
            if pode_fechar:
                self.tokens.append("×")
            self.tokens.append("(")
        self.atualizar_visor()

    def apagar(self):
        if self._apagou_tudo:
            self._apagou_tudo = False
            return
        if self.acabou_de_calcular:
            self.limpar_tudo()
            return
        if self.tokens:
            self.tokens.pop()
        self.atualizar_visor()

    def _agendar_apagar_tudo(self):
        self._apagou_tudo = False
        self._id_apagar_tudo = self.root.after(600, self._apagar_tudo_segurando)

    def _cancelar_apagar_tudo(self):
        if self._id_apagar_tudo:
            self.root.after_cancel(self._id_apagar_tudo)
            self._id_apagar_tudo = None

    def _apagar_tudo_segurando(self):
        self._apagou_tudo = True
        self._id_apagar_tudo = None
        self.limpar_tudo()

    def limpar_tudo(self):
        self.tokens = []
        self.acabou_de_calcular = False
        self.rotulo_anterior.config(text="")
        self.atualizar_visor()

    def alternar_graus(self):
        self.graus = not self.graus
        texto = "DEG" if self.graus else "RAD"
        self.rotulo_modo.config(text=texto)
        if self.botao_graus:
            self.botao_graus.texto = texto
            self.botao_graus.desenhar()
        self.atualizar_visor()

    def alternar_cientifico(self):
        self.cientifico_aberto = not self.cientifico_aberto
        if self.cientifico_aberto:
            self.frame_extras.pack(fill="x")
            self.botao_expandir.texto = "▴"
        else:
            self.frame_extras.pack_forget()
            self.botao_expandir.texto = "▾"
        self.botao_expandir.desenhar()

    # ====================== cálculo e visor ================================
    def _avaliar(self):
        texto = "".join(self.tokens)
        return Avaliador(texto, graus=self.graus).calcular()

    def calcular(self):
        if not self.tokens or self.acabou_de_calcular:
            return
        expressao = "".join(self.tokens)
        try:
            resultado = formatar_numero(self._avaliar())
        except ExpressaoIncompleta:
            self._mostrar_erro("Expressão incompleta")
            return
        except ErroCalculo as erro:
            self._mostrar_erro(str(erro))
            return
        except (OverflowError, ValueError):
            self._mostrar_erro("Valor muito grande")
            return

        modo = "DEG" if self.graus else "RAD"
        try:
            data_hora = self.banco.salvar(expressao, resultado, modo)
        except sqlite3.Error:
            data_hora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.historico.append((expressao, resultado, data_hora))
        self._atualizar_lista_historico()
        self.rotulo_anterior.config(text=f"{expressao} =")
        self.tokens = [resultado]
        self.acabou_de_calcular = True
        self.atualizar_visor()

    def _mostrar_erro(self, mensagem):
        self.rotulo_resultado.config(text=mensagem, fg=CORES["erro"])

    def atualizar_visor(self):
        texto = "".join(self.tokens)
        self._ajustar_fonte(texto or "0")
        self.rotulo_expressao.config(text=texto or "0")

        previa = ""
        if self.tokens and not self.acabou_de_calcular:
            tem_operacao = any(not re.fullmatch(r"[\d,]+", t) for t in self.tokens)
            if tem_operacao:
                try:
                    previa = formatar_numero(self._avaliar())
                except Exception:
                    previa = ""
        self.rotulo_resultado.config(text=previa, fg=CORES["texto_secundario"])

    def _ajustar_fonte(self, texto):
        """Diminui a fonte do visor conforme a conta fica comprida (igual ao Android)."""
        largura = max(self.visor.winfo_width() - 4, 100)
        tamanho = 72 if self.acabou_de_calcular else 64
        while tamanho > 30:
            self.fonte_expressao.configure(size=-tamanho)
            if self.fonte_expressao.measure(texto) <= largura:
                break
            tamanho -= 2
        # se ainda não couber, mostra só o final da conta
        if self.fonte_expressao.measure(texto) > largura:
            while texto and self.fonte_expressao.measure("…" + texto) > largura:
                texto = texto[1:]
            self.root.after_idle(lambda t="…" + texto: self.rotulo_expressao.config(text=t))

    # ============================ histórico ================================
    def alternar_historico(self):
        self.historico_aberto = not self.historico_aberto
        if self.historico_aberto:
            self.painel_historico.place(relx=0, rely=0, relwidth=1, relheight=0.6)
            self.painel_historico.lift()
        else:
            self.painel_historico.place_forget()

    LINHAS_POR_ITEM = 4  # data, conta, resultado, linha em branco

    def _atualizar_lista_historico(self):
        self.lista_historico.delete(0, "end")
        if not self.historico:
            self.lista_historico.insert("end", "Nenhuma conta ainda")
            return
        for expressao, resultado, data_hora in reversed(self.historico):
            try:
                data = datetime.strptime(data_hora, "%Y-%m-%d %H:%M:%S").strftime("%d/%m/%Y %H:%M")
            except ValueError:
                data = data_hora
            self.lista_historico.insert("end", data)
            self.lista_historico.itemconfig("end", fg=CORES["texto_secundario"])
            self.lista_historico.insert("end", f"{expressao}")
            self.lista_historico.insert("end", f"= {resultado}")
            self.lista_historico.itemconfig("end", fg=CORES["igual"][0])
            self.lista_historico.insert("end", "")

    def _usar_item_historico(self, _):
        selecao = self.lista_historico.curselection()
        if not selecao or not self.historico:
            return
        indice = len(self.historico) - 1 - selecao[0] // self.LINHAS_POR_ITEM
        if 0 <= indice < len(self.historico):
            resultado = self.historico[indice][1]
            self._continuar_ou_recomecar(manter_resultado=False)
            if self.tokens and self._ultimo() not in self.OPERADORES and self._ultimo() != "(":
                self.tokens = []
            self.tokens.append(resultado)
            self.alternar_historico()
            self.atualizar_visor()

    def limpar_historico(self):
        if not self.historico:
            return
        if not messagebox.askyesno("Limpar histórico",
                                   "Apagar todas as contas salvas? Isso não pode ser desfeito.",
                                   parent=self.root):
            return
        self.banco.limpar()
        self.historico.clear()
        self._atualizar_lista_historico()

    def mostrar_ajuda(self):
        janela = tk.Toplevel(self.root, bg=CORES["painel"])
        janela.title("Ajuda")
        janela.transient(self.root)
        texto = (
            "Como usar\n\n"
            "• Toque nos números e operações para montar a conta;\n"
            "  o resultado aparece em cinza enquanto você digita.\n"
            "• = mostra o resultado. Continue com um operador para\n"
            "  aproveitar o resultado na próxima conta.\n"
            "• ⌫ apaga o último item. Segure para apagar tudo.\n"
            "• ( ) abre ou fecha parênteses automaticamente.\n"
            "• 200 + 10% = 220   |   50% = 0,5\n"
            "• ▾ abre as funções científicas (sin, cos, tan, ln, log...).\n"
            "• DEG/RAD alterna entre graus e radianos.\n\n"
            "Teclado físico\n\n"
            "• Números, + - * / ^ ( ) % ! e vírgula/ponto\n"
            "• Enter calcula, Backspace apaga, Esc limpa tudo\n\n"
            "As contas ficam salvas no Histórico (banco SQLite) mesmo\n"
            "depois de fechar o app. Use \"Limpar\" para apagá-las."
        )
        tk.Label(janela, text=texto, justify="left", bg=CORES["painel"], fg=CORES["texto"],
                 font=(self.fonte, 11), padx=24, pady=20).pack()
        ok = BotaoRedondo(janela, "OK", "igual", janela.destroy, self.fonte, 0.4)
        ok.configure(bg=CORES["painel"], width=120, height=50)
        ok.pack(pady=(0, 18))

    # ========================= teclado físico ==============================
    def _ligar_teclado_fisico(self):
        mapa = {
            "+": ("+", lambda: self.inserir_operador("+")),
            "-": ("−", lambda: self.inserir_operador("−")),
            "*": ("×", lambda: self.inserir_operador("×")),
            "x": ("×", lambda: self.inserir_operador("×")),
            "/": ("÷", lambda: self.inserir_operador("÷")),
            "^": (None, lambda: self.inserir_operador("^")),
            "%": ("%", lambda: self.inserir_posfixo("%")),
            "!": (None, lambda: self.inserir_posfixo("!")),
            ",": (",", self.inserir_virgula),
            ".": (",", self.inserir_virgula),
            "=": ("=", self.calcular),
            "p": (None, lambda: self.inserir_constante("π")),
            "r": (None, lambda: self.inserir_funcao("√")),
        }

        def ao_digitar(evento):
            if self.historico_aberto and evento.keysym == "Escape":
                self.alternar_historico()
                return
            ch = evento.char
            botao, acao = None, None
            if ch.isdigit():
                botao, acao = ch, (lambda: self.inserir_digito(ch))
            elif ch in mapa:
                botao, acao = mapa[ch]
            elif ch in "()":
                acao = (lambda: self._parentese_teclado(ch))
                botao = "( )"
            elif evento.keysym in ("Return", "KP_Enter"):
                botao, acao = "=", self.calcular
            elif evento.keysym == "BackSpace":
                botao, acao = "⌫", self.apagar
            elif evento.keysym in ("Escape", "Delete"):
                botao, acao = "AC", self.limpar_tudo
            if acao:
                acao()
                if botao in self.botoes_tecla:
                    self.botoes_tecla[botao].piscar()

        self.root.bind("<Key>", ao_digitar)

    def _parentese_teclado(self, ch):
        self._continuar_ou_recomecar(manter_resultado=True)
        if ch == "(":
            ultimo = self._ultimo()
            if ultimo and (ultimo[-1].isdigit() or ultimo in (")", "%", "!", "π", "e")):
                self.tokens.append("×")
            self.tokens.append("(")
        else:
            abertos = sum(t.count("(") for t in self.tokens) - self.tokens.count(")")
            if abertos > 0:
                self.tokens.append(")")
        self.atualizar_visor()


def main():
    root = tk.Tk()
    CalculadoraApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
