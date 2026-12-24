"""Desenha as imagens do README do perfil (pasta assets/).

A tela inicial do topo é um papel de parede só, cortado em 13 pedaços, para
que cada ícone possa ser um link. Os pedaços são SVG sem nada de fora: o texto
vira contorno e os ícones são desenhados aqui.

    pip install fonttools brotli uharfbuzz
    python3 desenho/gerar.py

Para mudar um nome, uma cor ou um link, edite APPS, DOCA, AVISOS ou PASTAS e
rode de novo. Os links ficam no README.md.
"""
import io, json, math, pathlib
import uharfbuzz as hb
from fontTools.pens.basePen import BasePen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

AQUI = pathlib.Path(__file__).parent
SAIDA = AQUI.parent / "assets"
ICONES = json.loads((AQUI / "icones.json").read_text())


def n(v, casas=1):
    s = f"{v:.{casas}f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def junta(vals):
    """Números colados do jeito que o SVG aceita: 1.5 -2 .3 vira 1.5-2 .3."""
    s = ""
    for v in vals:
        t = n(v / 10).replace("-0.", "-.")
        t = t[1:] if t.startswith("0.") else t
        s += t if not s or t[0] == "-" else " " + t
    return s


class Pena(BasePen):
    """Escreve o contorno com comandos relativos e uma casa decimal."""

    def __init__(self, glifos):
        super().__init__(glifos)
        self.d, self.p, self.ult = [], (0, 0), ""

    def _vai(self, cmd, *pts):
        a = [(round(x * 10), round(y * 10)) for x, y in pts]
        v = junta([c for x, y in a for c in (x - self.p[0], y - self.p[1])])
        self.d.append((cmd if cmd != self.ult or cmd == "m" else "" if v[0] == "-" else " ") + v)
        self.p, self.ult = a[-1], cmd

    def _moveTo(self, p):
        if not self.d:
            self.p = (0, 0)
        self._vai("m", p)
        self.ini, self.ult = self.p, "m"

    def _lineTo(self, p):
        self._vai("l", p)

    def _curveToOne(self, a, b, c):
        self._vai("c", a, b, c)

    def _qCurveToOne(self, a, b):
        self._vai("q", a, b)

    def _closePath(self):
        self.d.append("z")
        self.p, self.ult = self.ini, ""


# --------------------------------------------------------------- texto em curva
_fontes = {}


def fonte(peso, opsz):
    if (peso, opsz) not in _fontes:
        f = instantiateVariableFont(TTFont(AQUI / "inter-latin.woff2"), {"wght": peso, "opsz": opsz})
        f.flavor = None
        b = io.BytesIO()
        f.save(b)
        _fontes[peso, opsz] = (f, f.getGlyphSet(), hb.Font(hb.Face(b.getvalue())))
    return _fontes[peso, opsz]


def texto(s, x, y, corpo, peso=500, ancora="meio", aperto=0.0):
    """Devolve o atributo d do texto. aperto é o espaço entre letras, em em."""
    f, glifos, fh = fonte(peso, 32 if corpo >= 28 else 14)
    e = corpo / f["head"].unitsPerEm
    buf = hb.Buffer()
    buf.add_str(s)
    buf.guess_segment_properties()
    hb.shape(fh, buf, {"kern": True, "liga": True})
    if any(i.codepoint == 0 for i in buf.glyph_infos):
        raise SystemExit(f"a fonte não tem algum caractere de: {s}")
    larg = sum(p.x_advance * e + aperto * corpo for p in buf.glyph_positions) - aperto * corpo
    cx = x - larg / 2 if ancora == "meio" else x - larg if ancora == "fim" else x
    pena = Pena(glifos)
    ordem = f.getGlyphOrder()
    for i, p in zip(buf.glyph_infos, buf.glyph_positions):
        glifos[ordem[i.codepoint]].draw(TransformPen(pena, (e, 0, 0, -e, cx + p.x_offset * e, y)))
        cx += p.x_advance * e + aperto * corpo
    texto.largura = larg
    return "".join(pena.d).replace("m", "M", 1)


# --------------------------------------------------------------- papel de parede
def curva(pontos):
    """Curva suave que passa pelos pontos (Hermite para Bézier)."""
    d = [f"M{n(pontos[0][0])} {n(pontos[0][1])}"]
    m = [((pontos[min(i + 1, len(pontos) - 1)][0] - pontos[max(i - 1, 0)][0]) / 2,
          (pontos[min(i + 1, len(pontos) - 1)][1] - pontos[max(i - 1, 0)][1]) / 2) for i in range(len(pontos))]
    for i in range(len(pontos) - 1):
        (x0, y0), (x1, y1) = pontos[i], pontos[i + 1]
        d.append(f"C{n(x0 + m[i][0] / 3)} {n(y0 + m[i][1] / 3)} {n(x1 - m[i + 1][0] / 3)} {n(y1 - m[i + 1][1] / 3)} {n(x1)} {n(y1)}")
    return "".join(d)


def mistura(a, b, t):
    pa, pb = ([int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in (a, b))
    return "#" + "".join(f"{round(u + (v - u) * t):02x}" for u, v in zip(pa, pb))


def papel(L, A, folhas, luzes=()):
    """Folhas de luz sobrepostas: cada uma acende na borda e apaga para dentro."""
    m = L
    defs = [f'<linearGradient id="noite" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="{n(L * .35)}" y2="{n(A)}">'
            '<stop stop-color="#0a0824"/><stop offset=".55" stop-color="#0d0a30"/><stop offset="1" stop-color="#07061a"/></linearGradient>']
    corpo = [f'<path fill="url(#noite)" d="M0 0H{n(L)}V{n(A)}H0z"/>']
    for i, f in enumerate(folhas):
        th = math.radians(f["giro"])
        cx, cy = f["em"][0] * m, f["em"][1] * m
        def tela(u, v):
            return cx + u * math.cos(th) - v * math.sin(th), cy + u * math.sin(th) + v * math.cos(th)
        us = [-1.5 + 3.0 * k / 22 for k in range(23)]
        borda = [tela(u * m, sum(a * math.sin(q * u * 2 * math.pi + p) for a, q, p in f["onda"]) * m) for u in us]
        linha = curva(borda)
        (ax, ay), (bx, by) = tela(1.5 * m, 3 * m), tela(-1.5 * m, 3 * m)
        uc = f.get("uc", 0) * m
        gx, gy = tela(uc, sum(a * math.sin(q * f.get("uc", 0) * 2 * math.pi + p) for a, q, p in f["onda"]) * m)
        def radial(ident, ru, rv, paradas):
            defs.append(f'<radialGradient id="{ident}" gradientUnits="userSpaceOnUse" cx="0" cy="0" r="1" '
                        f'gradientTransform="translate({n(gx)} {n(gy)})rotate({f["giro"]})scale({n(ru)} {n(rv)})">' + "".join(
                            f'<stop offset="{n(o, 2)}" stop-color="{c}" stop-opacity="{n(op, 2)}"/>' for o, c, op in paradas) + "</radialGradient>")
        a = f["a"]
        radial(f"f{i}", f["alcance"] * m, f["fundo"] * m, [
            (t, mistura(f["borda"], f["corpo"], min(1, t * 1.7)), a * (math.exp(-2.6 * t * t) * (1 - t ** 6))) for t in (0, .15, .3, .45, .6, .8, 1)])
        radial(f"r{i}", f["alcance"] * m * .8, f["fundo"] * m, [(0, f.get("fio", "#ffffff"), f.get("brilho", .6)), (.5, f.get("fio", "#ffffff"), f.get("brilho", .6) * .35), (1, "#ffffff", 0)])
        defs.append(f'<path id="l{i}" d="{linha}"/>')
        for larg, op in ((.11, .03), (.092, .035), (.075, .04), (.06, .045), (.046, .05), (.033, .055), (.021, .06), (.011, .07)):
            corpo.append(f'<use href="#l{i}" fill="none" stroke="#05030f" stroke-width="{n(larg * m)}" stroke-opacity="{op}"/>')
        corpo.append(f'<path fill="url(#f{i})" d="{linha}L{n(ax)} {n(ay)}L{n(bx)} {n(by)}z"/>')
        corpo.append(f'<use href="#l{i}" fill="none" stroke="url(#r{i})" stroke-width="1.3"/>')
    for k, (x, y, r, cor, op) in enumerate(luzes):
        defs.append(f'<radialGradient id="z{k}" gradientUnits="userSpaceOnUse" cx="{n(x * L)}" cy="{n(y * A)}" r="{n(r * L)}"><stop stop-color="{cor}" stop-opacity="{op}"/><stop offset="1" stop-color="{cor}" stop-opacity="0"/></radialGradient>')
        corpo.append(f'<path fill="url(#z{k})" d="M0 0H{n(L)}V{n(A)}H0z"/>')
    return "".join(defs), "".join(corpo)


INDIGO, VIOLETA, CEU, PESSEGO = "#4f46e5", "#7c3aed", "#38a3ff", "#ffb38a"
FOLHAS_GRANDE = [
    dict(giro=-58, em=(.95, .10), onda=[(.06, .9, .4), (.02, 2.1, 1)], alcance=1.2, fundo=.80, a=.75, borda="#6d5cff", corpo="#1a1466", brilho=.25),
    dict(giro=-46, em=(.93, .28), onda=[(.07, .8, 1.6), (.018, 1.9, .2)], alcance=1.0, fundo=.46, a=.92, borda=CEU, corpo="#2a1fa0", brilho=.55),
    dict(giro=-37, em=(.88, .47), onda=[(.075, .85, 2.5), (.02, 2.2, .9)], alcance=.95, fundo=.42, a=.95, borda="#a855f7", corpo="#3b1fb8", brilho=.6),
    dict(giro=-27, em=(.88, .63), onda=[(.065, .95, 3.3), (.016, 2.4, 2)], alcance=.72, fundo=.30, a=.95, borda=PESSEGO, corpo="#b32fd6", brilho=.8, fio="#ffe9dc"),
    dict(giro=-17, em=(.72, .74), onda=[(.055, .9, 4.0), (.018, 2.0, 1)], alcance=1.0, fundo=.36, a=.96, borda=VIOLETA, corpo="#1d1470", brilho=.5),
    dict(giro=-8, em=(.50, .86), onda=[(.04, .8, 4.9), (.012, 2.3, .4)], alcance=1.1, fundo=.34, a=.95, borda=INDIGO, corpo="#0b0826", brilho=.45),
]
FOLHAS_PEQUENA = [
    dict(giro=-50, em=(.92, .30), onda=[(.06, .9, .4), (.02, 2.1, 1)], alcance=1.5, fundo=1.1, a=.75, borda="#6d5cff", corpo="#1a1466", brilho=.25),
    dict(giro=-42, em=(.90, .66), onda=[(.08, .8, 1.6), (.018, 1.9, .2)], alcance=1.2, fundo=.62, a=.92, borda=CEU, corpo="#2a1fa0", brilho=.55),
    dict(giro=-34, em=(.86, .95), onda=[(.08, .85, 2.5), (.02, 2.2, .9)], alcance=1.1, fundo=.56, a=.95, borda="#a855f7", corpo="#3b1fb8", brilho=.6),
    dict(giro=-25, em=(.86, 1.20), onda=[(.07, .95, 3.3), (.016, 2.4, 2)], alcance=.8, fundo=.40, a=.95, borda=PESSEGO, corpo="#b32fd6", brilho=.8, fio="#ffe9dc"),
    dict(giro=-16, em=(.66, 1.42), onda=[(.06, .9, 4.0), (.018, 2.0, 1)], alcance=1.1, fundo=.50, a=.96, borda=VIOLETA, corpo="#1d1470", brilho=.5),
    dict(giro=-8, em=(.45, 1.62), onda=[(.045, .8, 4.9), (.012, 2.3, .4)], alcance=1.2, fundo=.5, a=.95, borda=INDIGO, corpo="#0b0826", brilho=.45),
]


# --------------------------------------------------------------- ícones de app
def _quadrado():
    """Cantos contínuos, como nos ícones do iOS. Lado 1, centro em 0,0."""
    pts = []
    for k in range(33):
        t = 2 * math.pi * k / 32
        c, s = math.cos(t), math.sin(t)
        pts.append((.5 * math.copysign(abs(c) ** (2 / 5), c), .5 * math.copysign(abs(s) ** (2 / 5), s)))
    return pts


def quadrado(cx, cy, lado):
    p = [(cx + x * lado, cy + y * lado) for x, y in _quadrado()]
    d = [f"M{n(p[0][0])} {n(p[0][1])}"]
    for i in range(32):
        a, b, c, e = p[(i - 1) % 32], p[i], p[(i + 1) % 32], p[(i + 2) % 32]
        d.append(f"C{n(b[0] + (c[0] - a[0]) / 6)} {n(b[1] + (c[1] - a[1]) / 6)} {n(c[0] - (e[0] - b[0]) / 6)} {n(c[1] - (e[1] - b[1]) / 6)} {n(c[0])} {n(c[1])}")
    return "".join(d) + "z"


def _attrs(a):
    nomes = {"strokeLinecap": "stroke-linecap", "strokeLinejoin": "stroke-linejoin", "strokeWidth": "stroke-width", "fillRule": "fill-rule", "clipRule": "clip-rule"}
    return " ".join(f'{nomes.get(k, k)}="{v}"' for k, v in a.items() if k not in ("stroke", "strokeWidth"))


def pecas(nome):
    return [(t, _attrs(a)) for t, a in ICONES["huge"][nome]]


MOLA = 'calcMode="spline" keySplines=".3 0 .2 1;.4 0 .3 1;.4 0 .3 1"'


def gesto(nome, gest):
    """Peças do ícone com o movimento dentro. t é o relógio do pedaço."""
    ps = pecas(nome)
    tag = lambda p, dentro="", extra="": f"<{p[0]} {p[1]} {extra}>{dentro}</{p[0]}>" if dentro else f"<{p[0]} {p[1]} {extra}/>"
    def tr(tipo, valores, dur=".7s", quando="0", tempos="0;.35;.7;1"):
        return f'<animateTransform attributeName="transform" type="{tipo}" values="{valores}" keyTimes="{tempos}" {MOLA} dur="{dur}" begin="t.begin+{quando}s"/>'
    def em_torno(cx, cy, miolo, anim):
        return f'<g transform="translate({cx} {cy})"><g>{anim}<g transform="translate({-cx} {-cy})">{miolo}</g></g></g>'
    if gest == "agenda":
        dias = '<clipPath id="dias"><path d="M0 12h24v10H0z"/><rect x="5" y="12" width="14" height="10"><animate attributeName="width" values="0;14" dur=".9s" begin="t.begin+.25s"/></rect></clipPath>'.replace('<path d="M0 12h24v10H0z"/>', "")
        return dias + f'<g>{tr("translate", "0 0;0 1.6;0 -.4;0 0")}{tag(ps[0])}</g>' + tag(ps[1]) + tag(ps[2]) + f'<g clip-path="url(#dias)">{tag(ps[3])}</g>'
    if gest == "pizza":
        return em_torno(12, 12, "".join(map(tag, ps)), tr("rotate", "0;-16;9;0", ".9s"))
    if gest == "hub":
        centros = [(17.25, 17.25), (17.25, 6.75), (6.75, 17.25), (6.75, 6.75)]
        ordem = [.36, .12, .24, 0]
        return "".join(em_torno(*c, tag(p), tr("scale", "1;.72;1.08;1", ".6s", q)) for p, c, q in zip(ps, centros, ordem))
    if gest == "traco":
        return "".join(tag(p, f'<animate attributeName="stroke-dashoffset" values="1;0" calcMode="spline" keySplines=".4 0 .2 1" keyTimes="0;1" dur="1.2s" begin="t.begin+{q}s"/>', 'pathLength="1" stroke-dasharray="1 1" stroke-dashoffset="0"') for p, q in zip(ps, (0, .15, .25, .35, .45, .5, .55, .6)))
    if gest == "busca":
        lupa = f'<g>{tag(ps[1])}<animateTransform attributeName="transform" type="translate" values="0 0;-2 -1.4;-3.2 .4;-1.2 1.2;0 0" dur="1.4s" begin="t.begin"/></g>'
        return tag(ps[0]) + tag(ps[2]) + lupa
    if gest == "camera":
        return tag(ps[0]) + em_torno(12, 12, tag(ps[1]), tr("scale", "1;.62;1.1;1", ".7s")) + em_torno(17.25, 6.75, tag(ps[2]), tr("scale", "1;2.6;1;1", ".7s", ".1"))
    if gest == "velas":
        a, b = ps[0], ps[1]
        return tag(ps[4]) + f'<g>{tr("translate", "0 0;0 -2.4;0 .8;0 0", "1.1s")}{tag(a)}{tag(ps[2])}</g><g>{tr("translate", "0 0;0 2.4;0 -.8;0 0", "1.1s", ".08")}{tag(b)}{tag(ps[3])}</g>'
    if gest == "pulo":
        return f'<g>{tr("translate", "0 0;0 -2.6;0 .4;0 0", ".7s")}{"".join(map(tag, ps))}</g>'
    if gest == "tremida":
        return em_torno(12, 12, "".join(map(tag, ps)), tr("rotate", "0;-13;11;0", ".6s"))
    raise SystemExit("gesto " + gest)


def escrito(d, op=1.0, corpo=14):
    """Texto branco com um halo escuro, para ler em cima das ondas."""
    return (f'<path d="{d}" fill="#fff"' + (f' fill-opacity="{op}"' if op < 1 else "") +
            f' stroke="#0a0626" stroke-opacity=".22" stroke-width="{n(corpo * .2)}" stroke-linejoin="round" paint-order="stroke"/>')


def app(cx, cy, lado, cores, nome, gest, ident="a", vivo=True):
    q = quadrado(cx, cy, lado)
    g = lado * .57
    ini = f'transform="translate({n(cx - g / 2, 2)} {n(cy - g / 2, 2)})scale({n(g / 24, 3)})" fill="none" stroke="#fff" stroke-width="1.6"'
    paradas = "".join(f'<stop offset="{n(i / (len(cores) - 1), 2)}" stop-color="{c}"/>' for i, c in enumerate(cores))
    defs = (f'<linearGradient id="{ident}c" x1=".15" y1="0" x2=".85" y2="1">{paradas}</linearGradient>'
            f'<linearGradient id="{ident}b" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#fff" stop-opacity=".75"/><stop offset=".45" stop-color="#fff" stop-opacity=".08"/><stop offset="1" stop-color="#fff" stop-opacity=".32"/></linearGradient>'
            f'<linearGradient id="{ident}l" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#fff" stop-opacity=".26"/><stop offset=".5" stop-color="#fff" stop-opacity="0"/></linearGradient>')
    sombra = "".join(f'<path fill="#04020f" fill-opacity="{op}" d="{quadrado(cx, cy + lado * dy, lado * e)}"/>' for e, dy, op in ((1.10, .07, .07), (1.05, .055, .10), (1.01, .035, .14)))
    miolo = sombra + f'<path fill="url(#{ident}c)" d="{q}"/><path fill="url(#{ident}l)" stroke="url(#{ident}b)" stroke-width="{n(max(.8, lado / 80), 2)}" d="{quadrado(cx, cy, lado * .988)}"/>'
    quieto = "".join(f"<{t} {a}/>" for t, a in pecas(nome))
    if not vivo:
        return defs, miolo + f"<g {ini}>{quieto}</g>"
    return defs, miolo + f'<g class="v"><g {ini}>{gesto(nome, gest)}</g></g><g class="q"><g {ini}>{quieto}</g></g>'


CALMO = "<style>.q{display:none}@media (prefers-reduced-motion:reduce){.v{display:none}.q{display:inline}}</style>"


def relogio(volta, atraso):
    """Um set que recomeça sozinho. Entre um gesto e outro nada é redesenhado."""
    return f'<rect width="0" height="0" fill="none"><set id="t" attributeName="x" to="0" dur="{volta}s" begin="{n(atraso, 2)}s;t.end"/></rect>'


def pedaco(caixa, defs, corpo, titulo, recorte=None):
    x, y, w, h = caixa
    r = ""
    if recorte:
        defs += f'<clipPath id="tela"><path d="{recorte}"/></clipPath>'
        corpo = f'<g clip-path="url(#tela)">{corpo}</g>'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{n(w)}" height="{n(h)}" viewBox="{n(x)} {n(y)} {n(w)} {n(h)}" preserveAspectRatio="xMidYMid slice" role="img">'
            f"<title>{titulo}</title>{CALMO}<defs>{defs}</defs>{corpo}</svg>\n")


APPS = [  # arquivo, nome, o que é, cores, ícone, gesto
    ("agenda", "Agenda", "Agendamento online", ["#ff8fb1", "#e0346f"], "Calendar03Icon", "agenda"),
    ("delivery", "Delivery", "Pedidos de restaurante", ["#ffb066", "#ee5a1c"], "Pizza01Icon", "pizza"),
    ("hub", "Hub", "Gestão da Eneven", ["#7d7bff", "#3b30c9"], "DashboardSquare01Icon", "hub"),
    ("mcps", "MCPs", "IA ligada a sistemas", ["#b08bff", "#6420d8"], "McpServerIcon", "traco"),
    ("cerebro", "Cérebro", "Memória para IA", ["#4fe0c0", "#0b8a86"], "AiBrain01Icon", "traco"),
    ("prospeccao", "Prospecção", "Fluxo n8n no WhatsApp", ["#56c2ff", "#0f6fdc"], "UserSearch01Icon", "busca"),
    ("social", "Social", "Posts automáticos", ["#ffb14a", "#f0416c", "#8a35d6"], "InstagramIcon", "camera"),
    ("winbot", "WinBot", "Estudo no MetaTrader", ["#4a4f63", "#14161f"], "ChartCandlestickIcon", "velas"),
]
DOCA = [
    ("portfolio", "Portfólio", ["#a78bfa", "#5b21d6"], "Briefcase01Icon", "pulo"),
    ("linkedin", "LinkedIn", ["#3d9bf0", "#0a58ad"], "Linkedin01Icon", "pulo"),
    ("whatsapp", "WhatsApp", ["#6be585", "#16a34a"], "WhatsappIcon", "tremida"),
    ("email", "E-mail", ["#6cc7ff", "#1b6ff0"], "Mail01Icon", "pulo"),
]
AVISOS = [  # o que a ilha do topo mostra: ícone, título, detalhe, cor do sinal
    ("agenda", "Eneven Agenda", "No ar", "#34d399"),
    ("mcps", "20 servidores MCP", "Código aberto", "#c4b5fd"),
    ("portfolio", "Aberto a oportunidades", "Presencial, híbrido ou remoto", "#34d399"),
]

TELAS = {
    "grande": dict(L=844, topo=330, linha=164, doca=140, raio=40, folhas=FOLHAS_GRANDE, icone=88, rotulo=15, sub=12.5, icone_doca=76,
                   ilha=dict(y=16, w=124, h=36, W=348, H=64, ic=40, t=15, s=12.5)),
    "pequena": dict(L=320, topo=262, linha=98, doca=100, raio=30, folhas=FOLHAS_PEQUENA, icone=56, rotulo=11, sub=0, icone_doca=54,
                    ilha=dict(y=12, w=86, h=26, W=250, H=50, ic=32, t=12.5, s=11)),
}


def ilha(T):
    """Dynamic Island: abre, mostra um aviso, fecha. Parada, mostra o último."""
    i, cx = T["ilha"], T["L"] / 2
    volta, passo = 18, 5.6
    defs, avisos = "", []
    todos = {a[0]: (a[3], a[4], a[5]) for a in APPS} | {d[0]: (d[2], d[3], d[4]) for d in DOCA}
    esq = cx - i["W"] / 2
    meio = i["y"] + i["H"] / 2
    for k, (quem, tit, det, cor) in enumerate(AVISOS):
        cores, nome, g = todos[quem]
        d, desenho = app(esq + i["H"] / 2 + 2, meio, i["ic"], cores, nome, g, f"i{k}", vivo=False)
        defs += d
        tx = esq + i["H"] + i["ic"] * .16
        avisos.append(desenho + f'<path fill="#fff" d="{texto(tit, tx, meio - i["t"] * .16, i["t"], 600, "ini")}"/>'
                      f'<path fill="#fff" fill-opacity=".66" d="{texto(det, tx, meio + i["s"] * 1.12, i["s"], 450, "ini")}"/>'
                      f'<circle cx="{n(esq + i["W"] - i["H"] * .46)}" cy="{n(meio)}" r="{n(i["H"] * .075)}" fill="{cor}"/>'
                      f'<circle cx="{n(esq + i["W"] - i["H"] * .46)}" cy="{n(meio)}" r="{n(i["H"] * .15)}" fill="{cor}" fill-opacity=".25"/>')
    abre = ";".join(f"t.begin+{n(.8 + k * passo)}s" for k in range(3))
    fecha = ";".join(f"t.begin+{n(.8 + k * passo + 4.3)}s" for k in range(3))
    def vai(attr, a, b):
        s = (b - a) * .045
        return (f'<animate attributeName="{attr}" values="{n(a)};{n(b + s)};{n(b - s * .3)};{n(b)}" keyTimes="0;.5;.78;1" {MOLA} dur=".7s" begin="{abre}" fill="freeze"/>'
                f'<animate attributeName="{attr}" values="{n(b)};{n(a)}" keyTimes="0;1" calcMode="spline" keySplines=".5 0 .2 1" dur=".45s" begin="{fecha}" fill="freeze"/>')
    pilula = (f'<rect x="{n(cx - i["w"] / 2)}" y="{i["y"]}" width="{i["w"]}" height="{i["h"]}" rx="{n(i["h"] / 2)}" fill="#000">'
              + vai("x", cx - i["w"] / 2, esq) + vai("width", i["w"], i["W"]) + vai("height", i["h"], i["H"]) + vai("rx", i["h"] / 2, i["H"] / 2) + "</rect>")
    vivos = "".join(
        f'<g opacity="0"><use href="#av{k}"/><animate attributeName="opacity" values="0;1" dur=".3s" begin="t.begin+{n(1.15 + k * passo, 2)}s" fill="freeze"/>'
        f'<animate attributeName="opacity" values="1;0" dur=".2s" begin="t.begin+{n(.8 + k * passo + 4.2)}s" fill="freeze"/></g>' for k in range(len(avisos)))
    defs += "".join(f'<g id="av{k}">{a}</g>' for k, a in enumerate(avisos))
    lente = f'<circle cx="{n(cx + i["w"] / 2 - i["h"] / 2)}" cy="{n(i["y"] + i["h"] / 2)}" r="{n(i["h"] * .17)}" fill="#15142b"><animate attributeName="opacity" values="1;0" dur=".15s" begin="{abre}" fill="freeze"/><animate attributeName="opacity" values="0;1" dur=".3s" begin="{fecha.replace("s;", "s;")}" fill="freeze"/></circle>'
    parado = f'<rect x="{n(esq)}" y="{i["y"]}" width="{i["W"]}" height="{i["H"]}" rx="{n(i["H"] / 2)}" fill="#000"/><use href="#av2"/>'
    return defs, f'{relogio(volta, 0)}<g class="v">{pilula}{lente}{vivos}</g><g class="q">{parado}</g>'


def telas():
    for nome, T in TELAS.items():
        L, pasta = T["L"], SAIDA / "tela" / nome
        pasta.mkdir(parents=True, exist_ok=True)
        A = T["topo"] + 2 * T["linha"] + T["doca"]
        r = T["raio"]
        pd, pc = papel(L, A, T["folhas"])
        borda = f'M{r} 0H{L - r}C{n(L - r * .3)} 0 {L} {n(r * .3)} {L} {r}V{A - r}C{L} {n(A - r * .3)} {n(L - r * .3)} {A} {L - r} {A}H{r}C{n(r * .3)} {A} 0 {n(A - r * .3)} 0 {A - r}V{r}C0 {n(r * .3)} {n(r * .3)} 0 {r} 0z'
        # topo: ilha, nome e frase
        dd, ic = ilha(T)
        dd += (f'<linearGradient id="vidro" gradientUnits="userSpaceOnUse" x1="0" y1="{n(T["topo"] * .38)}" x2="0" y2="{n(T["topo"] * .8)}"><stop stop-color="#fff"/><stop offset=".55" stop-color="#ece8ff" stop-opacity=".9"/><stop offset="1" stop-color="#c9bfff" stop-opacity=".78"/></linearGradient>')
        cx = L / 2
        if nome == "grande":
            topo = (f'<path fill="#fff" fill-opacity=".86" d="{texto("Engenheiro de Software em São Paulo", cx, 126, 17, 600)}"/>'
                    f'<path fill="url(#vidro)" d="{texto("Ricardo Santos", cx, 218, 92, 700, aperto=-.035)}"/>'
                    f'<path fill="#fff" d="{texto("Levo problemas de negócio até a produção.", cx, 262, 22, 500, aperto=-.008)}"/>'
                    f'<path fill="#fff" fill-opacity=".86" d="{texto("Forward Deployed Engineer, Product Engineer e AI Solutions Engineer", cx, 292, 14.5, 450)}"/>')
        else:
            topo = (f'<path fill="#fff" fill-opacity=".86" d="{texto("Engenheiro de Software em São Paulo", cx, 88, 12, 600)}"/>'
                    f'<path fill="url(#vidro)" d="{texto("Ricardo", cx, 144, 56, 700, aperto=-.035)}{texto("Santos", cx, 195, 56, 700, aperto=-.035)}"/>'
                    f'<path fill="#fff" d="{texto("Levo problemas de negócio até a produção.", cx, 220, 14, 550, aperto=-.008)}"/>'
                    f'<path fill="#fff" fill-opacity=".88" d="{texto("Forward Deployed, Product e AI Solutions Engineer", cx, 240, 11.2, 500)}"/>')
        (pasta / "topo.svg").write_text(pedaco((0, 0, L, T["topo"]), pd + dd, pc + topo + ic, "Ricardo Santos", borda))
        # apps
        w = L / 4
        for k, (arq, rot, sub, cores, icone, g) in enumerate(APPS):
            x, y = (k % 4) * w, T["topo"] + (k // 4) * T["linha"]
            ax, ay = x + w / 2, y + T["icone"] / 2 + (T["linha"] - T["icone"] - T["rotulo"] * 1.5 - T["sub"] * 1.5) / 2
            dd, ic = app(ax, ay, T["icone"], cores, icone, g)
            by = ay + T["icone"] / 2 + T["rotulo"] * 1.45
            ic += escrito(texto(rot, ax, by, T["rotulo"], 600), corpo=T["rotulo"])
            if T["sub"]:
                ic += escrito(texto(sub, ax, by + T["sub"] * 1.42, T["sub"], 500), .88, T["sub"])
            (pasta / f"{arq}.svg").write_text(pedaco((x, y, w, T["linha"]), pd + dd, relogio(9, 1.2 + k * .55) + pc + ic, rot, borda))
        # doca
        y = T["topo"] + 2 * T["linha"]
        m = L * .024 if nome == "grande" else 8
        alt = T["doca"] - (m * 1.9 if nome == "grande" else 20)
        dx, dy, dr = m, y + (T["doca"] - alt - m * (1 if nome == "grande" else 1.2)), alt * .36
        vidro = (f'<linearGradient id="dv" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#fff" stop-opacity=".30"/><stop offset="1" stop-color="#fff" stop-opacity=".16"/></linearGradient>'
                 f'<linearGradient id="df" gradientUnits="userSpaceOnUse" x1="0" y1="{n(dy)}" x2="{n(L * .3)}" y2="{n(dy + alt)}"><stop stop-color="#fff" stop-opacity=".85"/><stop offset=".4" stop-color="#fff" stop-opacity=".18"/><stop offset="1" stop-color="#fff" stop-opacity=".5"/></linearGradient>')
        base = f'<rect x="{n(dx)}" y="{n(dy)}" width="{n(L - 2 * dx)}" height="{n(alt)}" rx="{n(dr)}" fill="url(#dv)" stroke="url(#df)" stroke-width="1.2"/>'
        for k, (arq, rot, cores, icone, g) in enumerate(DOCA):
            x = k * w
            dd, ic = app(x + w / 2, dy + alt / 2 - (T["rotulo"] * .62), T["icone_doca"] - T["rotulo"] * .9, cores, icone, g)
            ic += escrito(texto(rot, x + w / 2, dy + alt - T["rotulo"] * .62, T["rotulo"] * .88, 600), corpo=T["rotulo"])
            (pasta / f"{arq}.svg").write_text(pedaco((x, y, w, T["doca"]), pd + vidro + dd, relogio(11, 6 + k * .35) + pc + base + ic, rot, borda))


PASTAS = [  # título, o que tem dentro (texto) e os ícones: marca, fundo, traço
    ("Back-end", ["Node.js, NestJS,", "Express e Python"], [("Nodedotjs", "#5fa04e", "#fff"), ("Nestjs", "#e0234e", "#fff"), ("Express", "#1d1d22", "#fff"), ("Python", "#3776ab", "#fff")]),
    ("Front-end", ["React, Next.js, TypeScript,", "JavaScript, HTML e CSS"], [("React", "#20232a", "#61dafb"), ("Nextdotjs", "#000", "#fff"), ("Typescript", "#3178c6", "#fff"), ("Javascript", "#f7df1e", "#16140a"), ("Html5", "#e34f26", "#fff"), ("Css", "#663399", "#fff")]),
    ("Dados", ["PostgreSQL, MySQL,", "SQLite e Drizzle"], [("Postgresql", "#4169e1", "#fff"), ("Mysql", "#e8f1f7", "#00618a"), ("Sqlite", "#0f5b8c", "#fff"), ("Drizzle", "#111", "#c5f74f")]),
    ("Infra", ["Docker, Linux,", "Cloudflare e Vercel"], [("Docker", "#2496ed", "#fff"), ("Linux", "#fcc624", "#16140a"), ("Cloudflare", "#f38020", "#fff"), ("Vercel", "#000", "#fff")]),
    ("IA e automação", ["MCP, Claude API,", "n8n e webhooks"], [("Modelcontextprotocol", "#fff", "#111"), ("Claude", "#d97757", "#fff"), ("N8n", "#ea4b71", "#fff"), ("WebhookIcon", "#6d3df0", "#fff")]),
    ("Integrações", ["WhatsApp, Mercado Pago,", "Stripe e Meta"], [("Whatsapp", "#25d366", "#fff"), ("Mercadopago", "#ffe600", "#0a3a8c"), ("Stripe", "#635bff", "#fff"), ("Meta", "#0467df", "#fff")]),
    ("Ferramentas", ["Git, GitHub, VS Code,", "IntelliJ IDEA e Figma"], [("Git", "#f03c2e", "#fff"), ("Github", "#181717", "#fff"), ("Vscode", "#0078d4", "#fff"), ("Intellijidea", "#000", "#fff"), ("Figma", "#a259ff", "#fff")]),
    ("Estudando", ["Java e", "Spring Boot"], [("Java", "#fff", "#e0332c"), ("Springboot", "#6db33f", "#fff")]),
]


def marca(cx, cy, lado, nome, fundo, cor):
    g = lado * .6
    if nome in ICONES["huge"]:
        dentro = f'<g transform="translate({n(cx - g / 2, 2)} {n(cy - g / 2, 2)})scale({n(g / 24, 3)})" fill="none" stroke="{cor}" stroke-width="1.8">' + "".join(f"<{t} {a}/>" for t, a in pecas(nome)) + "</g>"
    else:
        m = ICONES["marcas"][nome]
        dentro = f'<path fill="{cor}" fill-rule="{"evenodd" if "caixa" in m else "nonzero"}" transform="translate({n(cx - g / 2, 2)} {n(cy - g / 2, 2)})scale({n(g / m.get("caixa", 24), 4)})" d="{m["path"]}"/>'
    return f'<path fill="{fundo}" stroke="url(#fio)" stroke-width="{n(max(.5, lado / 60), 2)}" d="{quadrado(cx, cy, lado)}"/>{dentro}'


TEMAS = {
    "claro": dict(titulo="#1f2328", texto="#59636e", pasta=("#efeafe", "#dcd3fb"), borda=("#ffffff", "#c9bdf3"), fio=("#fff", ".55", "#000", ".12"), balao="#e9e9eb"),
    "escuro": dict(titulo="#f0f6fc", texto="#9198a1", pasta=("#2c2554", "#1b1738"), borda=("#8f7fe0", "#352c66"), fio=("#fff", ".42", "#fff", ".10"), balao="#26252a"),
}


def pastas():
    """Biblioteca de Apps: uma pasta por área, com os nomes escritos embaixo."""
    (SAIDA / "stack").mkdir(exist_ok=True)
    for tam, (L, colunas, lado, passo, ft, fs) in {"grande": (844, 4, 132, 226, 16, 13), "pequena": (320, 2, 112, 192, 14, 11.5)}.items():
        linhas = -(-len(PASTAS) // colunas)
        A = linhas * passo - 14
        for tema, c in TEMAS.items():
            defs = (f'<linearGradient id="p" x1="0" y1="0" x2="1" y2="1"><stop stop-color="{c["pasta"][0]}"/><stop offset="1" stop-color="{c["pasta"][1]}"/></linearGradient>'
                    f'<linearGradient id="pb" x1="0" y1="0" x2="1" y2="1"><stop stop-color="{c["borda"][0]}"/><stop offset="1" stop-color="{c["borda"][1]}"/></linearGradient>'
                    f'<linearGradient id="fio" x1="0" y1="0" x2="0" y2="1"><stop stop-color="{c["fio"][0]}" stop-opacity="{c["fio"][1]}"/><stop offset="1" stop-color="{c["fio"][2]}" stop-opacity="{c["fio"][3]}"/></linearGradient>')
            corpo = ""
            for k, (tit, nomes, itens) in enumerate(PASTAS):
                w = L / colunas
                cx, cy = (k % colunas + .5) * w, (k // colunas) * passo + lado / 2 + 2
                corpo += f'<path fill="url(#p)" stroke="url(#pb)" d="{quadrado(cx, cy, lado)}"/>'
                ic, v = lado * .345, lado * .207
                cantos = [(-v, -v), (v, -v), (-v, v), (v, v)]
                grandes = itens if len(itens) <= 4 else itens[:3]
                for (dx, dy), it in zip(cantos, grandes):
                    corpo += marca(cx + dx, cy + dy, ic, *it)
                for (dx, dy), it in zip(cantos, itens[len(grandes):]):
                    corpo += marca(cx + v + dx * ic / lado * 1.22, cy + v + dy * ic / lado * 1.22, ic * .46, *it)
                y = cy + lado / 2 + ft * 1.45
                corpo += f'<path fill="{c["titulo"]}" d="{texto(tit, cx, y, ft, 650)}"/>'
                corpo += f'<path fill="{c["texto"]}" d="' + "".join(texto(l, cx, y + fs * 1.45 * (j + 1), fs, 450) for j, l in enumerate(nomes)) + '"/>'
            sufixo = f"{tam}-{tema}"
            (SAIDA / "stack" / f"{sufixo}.svg").write_text(
                f'<svg xmlns="http://www.w3.org/2000/svg" width="{L}" height="{A}" viewBox="0 0 {L} {A}" role="img"><title>Stack</title><defs>{defs}</defs>{corpo}</svg>\n')


def recado():
    """A frase dele como mensagem enviada. Digita, manda, fica como Entregue."""
    (SAIDA / "recado").mkdir(exist_ok=True)
    for tam, (L, linhas, corpo_t) in {
        "grande": (844, ["Prefiro uma coisa simples no ar", "do que uma obra-prima no meu computador."], 22),
        "pequena": (320, ["Prefiro uma coisa simples", "no ar do que uma obra-prima", "no meu computador."], 16),
    }.items():
        for tema, c in TEMAS.items():
            alt = corpo_t * 1.36
            ds = []
            larg = 0
            for l in linhas:
                texto(l, 0, 0, corpo_t, 480)
                larg = max(larg, texto.largura)
            px, py = corpo_t * 1.0, corpo_t * .72
            bw, bh, rr = larg + 2 * px, alt * len(linhas) + 2 * py, corpo_t * 1.12
            x1, y0 = L - corpo_t * .6, 2
            x0, y1 = x1 - bw, y0 + bh
            for j, l in enumerate(linhas):
                ds.append(texto(l, x0 + px, y0 + py + alt * (j + .5) + corpo_t * .36, corpo_t, 480, "ini"))
            k = corpo_t * .34
            def balao(x0):
                return (f"M{n(x0 + rr)} {n(y0)}H{n(x1 - rr)}Q{n(x1)} {n(y0)} {n(x1)} {n(y0 + rr)}V{n(y1 - rr * .55)}"
                        f"C{n(x1)} {n(y1 - k * .9)} {n(x1 + k * .7)} {n(y1 - k * .1)} {n(x1 + k * 1.5)} {n(y1)}C{n(x1 + k * .2)} {n(y1 + k * .25)} {n(x1 - k * 1.3)} {n(y1 - k * .1)} {n(x1 - k * 2)} {n(y1 - k * .8)}"
                        f"Q{n(x1 - rr * .75)} {n(y1)} {n(x1 - rr * 1.2)} {n(y1)}H{n(x0 + rr)}Q{n(x0)} {n(y1)} {n(x0)} {n(y1 - rr)}V{n(y0 + rr)}Q{n(x0)} {n(y0)} {n(x0 + rr)} {n(y0)}z")
            A = y1 + corpo_t * 1.5
            defs = f'<linearGradient id="b" gradientUnits="userSpaceOnUse" x1="{n(x0)}" y1="{n(y0)}" x2="{n(x1)}" y2="{n(y1)}"><stop stop-color="#8a5cf6"/><stop offset="1" stop-color="#5a2be0"/></linearGradient>'
            pw, ph = corpo_t * 3.3, corpo_t * 1.9
            pontos = "".join(f'<circle cx="{n(x1 - pw / 2 + (j - 1) * corpo_t * .62)}" cy="{n(y1 - ph / 2)}" r="{n(corpo_t * .19)}" fill="{c["texto"]}"><animate attributeName="opacity" values=".35;1;.35" dur=".9s" begin="t.begin+{n(j * .18, 2)}s" repeatCount="2"/></circle>' for j in range(3))
            digitando = f'<g opacity="0"><rect x="{n(x1 - pw)}" y="{n(y1 - ph)}" width="{n(pw)}" height="{n(ph)}" rx="{n(ph / 2)}" fill="{c["balao"]}"/>{pontos}<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;.08;.94;1" dur="2.1s" begin="t.begin"/></g>'
            msg = f'<path fill="url(#b)" d="{balao(x0)}"/><path fill="#fff" d="{"".join(ds)}"/>'
            entregue = f'<path fill="{c["texto"]}" d="{texto("Entregue", x1, A - corpo_t * .35, corpo_t * .62, 600, "fim")}"/>'
            some = '<animate attributeName="opacity" values="1;0;0" keyTimes="0;.05;1" dur="2.1s" begin="t.begin"/>'
            chega = (f'<g transform="translate({n(x1)} {n(y1)})"><g><animateTransform attributeName="transform" type="scale" values=".6;1.03;.995;1" keyTimes="0;.5;.78;1" {MOLA} dur=".55s" begin="t.begin+2.1s"/>'
                     f'<g transform="translate({n(-x1)} {n(-y1)})">{msg}</g></g></g>')
            corpo = f'{relogio(16, 3)}<g class="v">{digitando}<g>{some}{chega}{entregue}</g></g><g class="q">{msg}{entregue}</g>'
            (SAIDA / "recado" / f"{tam}-{tema}.svg").write_text(
                f'<svg xmlns="http://www.w3.org/2000/svg" width="{L}" height="{n(A)}" viewBox="0 0 {L} {n(A)}" role="img"><title>Prefiro uma coisa simples no ar do que uma obra-prima no meu computador.</title>{CALMO}<defs>{defs}</defs>{corpo}</svg>\n')


if __name__ == "__main__":
    telas()
    pastas()
    recado()
