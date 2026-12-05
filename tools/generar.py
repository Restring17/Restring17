"""Genera los assets pixel 1-bit del README de perfil.

Uso: uv run --no-project --with pillow python tools/generar.py
"""

import math
import random
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image

import fuente

ESCALA = 4
ANCHO = 240  # ancho común de rejilla: 240 * 4 = 960 px
SEMILLA = 17

NEGRO, GRIS, BLANCO = "#000000", "#7f7f7f", "#ffffff"
PALETA = {NEGRO: (0, 0, 0), GRIS: (127, 127, 127), BLANCO: (255, 255, 255)}

BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]

ASTRONAUTA = [
    "....WWWWW.....",
    "..WWWWWWWWW...",
    ".WWW.....WWW..",
    ".WW..G....WW..",
    ".WW.......WW..",
    ".WWW.....WWW..",
    "..WWWWWWWWW...",
    ".GWWWWWWWWWG..",
    "GWWGWWWWWGWWG.",
    "WW.WWGGGWW.WW.",
    "GW.WWWWWWW.WG.",
    "...WWWWWWW....",
    "...WWW.WWW....",
    "...WWG.GWW....",
    "..GWWW.WWWG...",
    "..WWWW.WWWW...",
]

HOGUERA = [
    "........W.......",
    ".......WW.......",
    ".......WGW......",
    "......WGGW..W...",
    ".....WGGGGW.WW..",
    "....WGG..GWWGW..",
    "...WGG....GGGW..",
    "...WG..W...GW...",
    "...WG.WGW..GW...",
    "....WGWGWGGW....",
    ".....WWGGWW.....",
    "..GG..WWWW..GG..",
    "...GGGG..GGGG...",
    "....GGGGGGGG....",
    "..GGG.GGGG.GGG..",
    "................",
]
FILAS_LLAMA = 11

STATS = [
    ("STR  JAVA / SPRING", 8),
    ("INT  PYTHON / FASTAPI", 8),
    ("WIS  SQL / POSTGRES", 7),
    ("DEF  TESTING / OWASP", 8),
    ("AGI  LINUX / DOCKER", 7),
    ("DEX  REACT / TS", 6),
]

INVENTARIO = [
    ("BACKEND", ["JAVA", "SPRING BOOT", "PYTHON", "FASTAPI", "PYDANTIC", "JWT"]),
    ("DATA", ["POSTGRESQL", "MYSQL", "SUPABASE", "MONGODB", "FLYWAY"]),
    ("FRONT", ["REACT", "TYPESCRIPT", "VITE", "TAILWIND"]),
    ("INFRA", ["LINUX", "DOCKER", "GITHUB ACTIONS", "RAILWAY", "RENDER", "VERCEL"]),
    ("QUALITY", ["JUNIT", "PITEST", "PYTEST", "MUTMUT", "GITLEAKS", "OWASP"]),
    ("AI", ["GEMINI API", "RAG", "OPENCV", "CLAUDE CODE"]),
]

CABECERAS = {
    "h-character": "> CHARACTER",
    "h-inventory": "> INVENTORY",
    "h-quest-log": "> QUEST LOG",
    "h-off-screen": "> OFF-SCREEN",
    "h-save-point": "> SAVE POINT",
}

for _sprite in (ASTRONAUTA, HOGUERA):
    assert len({len(f) for f in _sprite}) == 1, "sprite con filas desiguales"


# ---------------------------------------------------------------- SVG


def _path(celdas, color: str) -> str:
    if not celdas:
        return ""
    partes = []
    filas: dict[int, list[int]] = {}
    for x, y in set(celdas):
        filas.setdefault(y, []).append(x)
    for y in sorted(filas):
        xs = sorted(filas[y])
        inicio = previo = xs[0]
        for x in xs[1:] + [None]:
            if x is not None and x == previo + 1:
                previo = x
                continue
            n = previo - inicio + 1
            partes.append(f"M{inicio} {y}h{n}v1h-{n}z")
            if x is not None:
                inicio = previo = x
    return f'<path fill="{color}" d="{"".join(partes)}"/>'


class Lienzo:
    """Rejilla de celdas que se serializa a SVG nítido."""

    def __init__(self, ancho: int, alto: int, titulo: str):
        self.ancho, self.alto, self.titulo = ancho, alto, titulo
        self.capas: list[str] = []

    def capa(self, celdas_por_color: dict[str, list], animacion: str = "") -> None:
        cuerpo = "".join(_path(c, color) for color, c in celdas_por_color.items())
        self.capas.append(f"<g>{cuerpo}{animacion}</g>" if animacion else cuerpo)

    def marco(self, color: str = GRIS) -> None:
        w, h = self.ancho, self.alto
        borde = [(x, 0) for x in range(w)] + [(x, h - 1) for x in range(w)]
        borde += [(0, y) for y in range(h)] + [(w - 1, y) for y in range(h)]
        self.capa({color: borde})

    def svg(self) -> str:
        w, h = self.ancho, self.alto
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w * ESCALA}" '
            f'height="{h * ESCALA}" viewBox="0 0 {w} {h}" shape-rendering="crispEdges">'
            f"<title>{escape(self.titulo)}</title>"
            f'<rect width="{w}" height="{h}" fill="{NEGRO}"/>'
            + "".join(self.capas)
            + "</svg>\n"
        )


def _parpadeo(dur: float = 1.2) -> str:
    return (
        f'<animate attributeName="opacity" values="1;0" dur="{dur}s" '
        'calcMode="discrete" repeatCount="indefinite"/>'
    )


def _aparecer(momento: float, total: float) -> str:
    k = min(momento / total, 0.99)
    return (
        f'<animate attributeName="opacity" values="0;0;1" keyTimes="0;{k:.3f};1" '
        f'dur="{total}s" calcMode="discrete" fill="freeze"/>'
    )


def _caja(x: int, y: int, w: int, h: int):
    celdas = [(i, y) for i in range(x, x + w)] + [(i, y + h - 1) for i in range(x, x + w)]
    celdas += [(x, j) for j in range(y, y + h)] + [(x + w - 1, j) for j in range(y, y + h)]
    return celdas


def _sprite(filas: list[str], x: int, y: int) -> dict[str, list]:
    salida = {BLANCO: [], GRIS: []}
    for fy, fila in enumerate(filas):
        for fx, c in enumerate(fila):
            if c == "W":
                salida[BLANCO].append((x + fx, y + fy))
            elif c == "G":
                salida[GRIS].append((x + fx, y + fy))
    return salida


def cabecera(texto: str) -> str:
    lz = Lienzo(ANCHO, 13, texto)
    lz.capa({BLANCO: fuente.pixeles_texto(texto, 2, 3)})
    cx = 2 + fuente.ancho_texto(texto) + 4
    lz.capa({GRIS: fuente.pixeles_texto("▮", cx, 3)}, _parpadeo())
    puntos = [(x, 6) for x in range(cx + 10, ANCHO - 2, 3)]
    lz.capa({GRIS: puntos})
    return lz.svg()


def press_start() -> str:
    texto = "▶ PRESS START"
    lz = Lienzo(160, 18, "PRESS START")
    x = (160 - fuente.ancho_texto(texto, 2)) // 2
    lz.capa({BLANCO: fuente.pixeles_texto(texto, x, 2, 2)}, _parpadeo(1.4))
    return lz.svg()


def divisor() -> str:
    lz = Lienzo(ANCHO, 7, "divisor")
    centro = ANCHO // 2
    puntos = [(x, 3) for x in range(2, ANCHO - 2, 4) if abs(x - centro) > 8]
    lz.capa({GRIS: puntos})
    lz.capa({BLANCO: fuente.pixeles_texto("★", centro - 2, 0)})
    return lz.svg()


def stats() -> str:
    alto = 6 + len(STATS) * 11
    titulo = "Stats: " + ", ".join(f"{n} {v}/10" for n, v in STATS)
    lz = Lienzo(ANCHO, alto, titulo)
    lz.marco()
    barra_x, total = 136, 1.6
    for fila, (nombre, valor) in enumerate(STATS):
        y = 4 + fila * 11
        lz.capa({BLANCO: fuente.pixeles_texto(nombre, 6, y)})
        for i in range(10):
            sx = barra_x + i * 7
            if i < valor:
                celdas = [(sx + a, y + 1 + b) for a in range(6) for b in range(5)]
                lz.capa({BLANCO: celdas}, _aparecer(fila * 0.1 + i * 0.05, total))
            else:
                lz.capa({GRIS: _caja(sx, y + 1, 6, 5)})
        lz.capa({GRIS: fuente.pixeles_texto(f"LV{valor}", 212, y)})
    return lz.svg()


def inventario() -> str:
    x0, limite, alto_slot, gap = 52, ANCHO - 4, 11, 3
    slots, y = [], 4
    for categoria, items in INVENTARIO:
        slots.append(("cat", categoria, 5, y + 2))
        x = x0
        for item in items:
            w = fuente.ancho_texto(item) + 6
            if x + w > limite:
                x, y = x0, y + alto_slot + gap
            slots.append(("item", item, x, y))
            x += w + gap
        y += alto_slot + gap + 3
    titulo = "Inventario: " + "; ".join(f"{c}: {', '.join(i)}" for c, i in INVENTARIO)
    lz = Lienzo(ANCHO, y + 1, titulo)
    lz.marco()
    for tipo, texto, x, sy in slots:
        if tipo == "cat":
            lz.capa({GRIS: fuente.pixeles_texto(texto, x, sy)})
        else:
            w = fuente.ancho_texto(texto) + 6
            lz.capa({GRIS: _caja(x, sy, w, alto_slot), BLANCO: fuente.pixeles_texto(texto, x + 3, sy + 2)})
    return lz.svg()


def bgm() -> str:
    lz = Lienzo(ANCHO, 32, "BGM: Holding On To You - twenty one pilots")
    lz.marco()
    lz.capa({GRIS: fuente.pixeles_texto("BGM", 6, 6)})
    lz.capa({BLANCO: fuente.pixeles_texto("♪ HOLDING ON TO YOU", 30, 6)})
    lz.capa({GRIS: fuente.pixeles_texto("TWENTY ONE PILOTS", 30, 16)})
    rnd = random.Random(SEMILLA)
    barras, base = [], 21
    for i in range(8):
        alturas = [rnd.randint(2, 15) for _ in range(6)]
        alturas.append(alturas[0])
        ys = ";".join(str(base - a) for a in alturas)
        hs = ";".join(str(a) for a in alturas)
        dur = 0.9 + 0.1 * i
        barras.append(
            f'<rect x="{190 + i * 5}" y="{base - alturas[0]}" width="3" height="{alturas[0]}" fill="{BLANCO}">'
            f'<animate attributeName="y" values="{ys}" dur="{dur:.1f}s" calcMode="discrete" repeatCount="indefinite"/>'
            f'<animate attributeName="height" values="{hs}" dur="{dur:.1f}s" calcMode="discrete" repeatCount="indefinite"/>'
            "</rect>"
        )
    lz.capas.append("".join(barras))
    lz.capa({GRIS: [(x, 26) for x in range(6, ANCHO - 6)]})
    lz.capas.append(
        f'<rect x="6" y="25" width="3" height="3" fill="{BLANCO}">'
        f'<animate attributeName="x" values="6;{ANCHO - 9}" dur="40s" repeatCount="indefinite"/></rect>'
    )
    return lz.svg()


def save_point() -> str:
    lz = Lienzo(ANCHO, 28, "GAME SAVED - gracias por pasar")
    lz.marco()
    llama = HOGUERA[:FILAS_LLAMA]
    troncos = HOGUERA[FILAS_LLAMA:]
    espejo = [f[::-1] for f in llama]
    lz.capa(_sprite(troncos, 8, 6 + FILAS_LLAMA))
    anim_a = '<animate attributeName="opacity" values="1;0" dur="0.8s" calcMode="discrete" repeatCount="indefinite"/>'
    anim_b = '<animate attributeName="opacity" values="0;1" dur="0.8s" calcMode="discrete" repeatCount="indefinite"/>'
    lz.capa(_sprite(llama, 8, 6), anim_a)
    lz.capa(_sprite(espejo, 8, 6), anim_b)
    lz.capa({BLANCO: fuente.pixeles_texto("GAME SAVED", 32, 7)})
    lz.capa({GRIS: fuente.pixeles_texto("▮", 32 + fuente.ancho_texto("GAME SAVED") + 4, 7)}, _parpadeo())
    lz.capa({GRIS: fuente.pixeles_texto("GRACIAS POR PASAR · VUELVE PRONTO", 32, 17)})
    return lz.svg()


# ---------------------------------------------------------------- PNG


def banner() -> Image.Image:
    w, h = ANCHO, 80
    grilla = [[NEGRO] * w for _ in range(h)]

    def poner(x: int, y: int, color: str) -> None:
        if 0 <= x < w and 0 <= y < h:
            grilla[y][x] = color

    luna_x, luna_y, luna_r = 226, 50, 30
    zona_texto = (6, 10, 160, 76)

    def libre(x: int, y: int) -> bool:
        en_texto = zona_texto[0] <= x <= zona_texto[2] and zona_texto[1] <= y <= zona_texto[3]
        en_luna = (x - luna_x) ** 2 + (y - luna_y) ** 2 <= (luna_r + 3) ** 2
        en_astro = 164 <= x <= 200 and 0 <= y <= 36
        return not (en_texto or en_luna or en_astro)

    rnd = random.Random(SEMILLA)
    for _ in range(110):
        x, y = rnd.randrange(2, w - 2), rnd.randrange(2, h - 2)
        if libre(x, y):
            poner(x, y, BLANCO if rnd.random() < 0.6 else GRIS)
    for _ in range(6):
        x, y = rnd.randrange(4, w - 4), rnd.randrange(4, h - 4)
        if libre(x, y):
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                poner(x + dx, y + dy, GRIS)
            poner(x, y, BLANCO)

    # Luna con dithering ordenado (Bayer 4x4) en tres niveles.
    luz = (-0.62, -0.5, 0.6)
    norma = math.sqrt(sum(c * c for c in luz))
    luz = tuple(c / norma for c in luz)
    crateres = [(-0.35, -0.2, 0.18), (0.15, 0.25, 0.22), (-0.05, -0.55, 0.12), (0.45, -0.15, 0.1)]
    niveles = [NEGRO, GRIS, BLANCO]
    for y in range(luna_y - luna_r, luna_y + luna_r + 1):
        for x in range(luna_x - luna_r, luna_x + luna_r + 1):
            nx, ny = (x - luna_x) / luna_r, (y - luna_y) / luna_r
            d = nx * nx + ny * ny
            if d > 1:
                continue
            nz = math.sqrt(1 - d)
            i = max(0.0, nx * luz[0] + ny * luz[1] + nz * luz[2])
            if any((nx - cx) ** 2 + (ny - cy) ** 2 <= cr * cr for cx, cy, cr in crateres):
                i *= 0.72
            v = i * 2
            nivel = int(v)
            if v - nivel > BAYER[y % 4][x % 4] / 16:
                nivel += 1
            poner(x, y, niveles[min(nivel, 2)])

    # Astronauta a la deriva con su cable.
    ax, ay = 168, 3
    for color, celdas in _sprite(ASTRONAUTA, 0, 0).items():
        for x, y in celdas:
            for dx in range(2):
                for dy in range(2):
                    poner(ax + x * 2 + dx, ay + y * 2 + dy, color)
    for t in range(52):
        x = ax - 1 - t
        y = round(ay + 17 - t * 0.2 + 2 * math.sin(t / 5))
        poner(x, y, GRIS)

    # Texto.
    for x, y in fuente.pixeles_texto("RESTRING", 12, 14, 3):
        poner(x, y, BLANCO)
    for x, y in fuente.pixeles_texto("BACKEND DEVELOPER", 12, 42):
        poner(x, y, BLANCO)
    for x, y in fuente.pixeles_texto("JAVA · SPRING · FASTAPI", 12, 54):
        poner(x, y, GRIS)
    for x, y in fuente.pixeles_texto("P1 · LIMA, PE", 12, 66):
        poner(x, y, GRIS)

    # Marco.
    for x in range(w):
        poner(x, 0, GRIS)
        poner(x, h - 1, GRIS)
    for y in range(h):
        poner(0, y, GRIS)
        poner(w - 1, y, GRIS)

    img = Image.new("RGB", (w, h))
    img.putdata([PALETA[c] for fila in grilla for c in fila])
    return img.resize((w * ESCALA, h * ESCALA), Image.NEAREST)


# ---------------------------------------------------------------- main


def generar(salida: Path) -> list[Path]:
    salida.mkdir(parents=True, exist_ok=True)
    archivos: dict[str, str] = {
        "press-start.svg": press_start(),
        "divider.svg": divisor(),
        "stats.svg": stats(),
        "inventory.svg": inventario(),
        "bgm.svg": bgm(),
        "save-point.svg": save_point(),
    }
    archivos.update({f"{n}.svg": cabecera(t) for n, t in CABECERAS.items()})
    rutas = []
    for nombre, contenido in archivos.items():
        ruta = salida / nombre
        ruta.write_text(contenido, encoding="utf-8")
        rutas.append(ruta)
    ruta_banner = salida / "banner.png"
    banner().save(ruta_banner, optimize=True)
    rutas.append(ruta_banner)
    return rutas


if __name__ == "__main__":
    destino = Path(__file__).resolve().parent.parent / "assets"
    for ruta in generar(destino):
        print(ruta.relative_to(destino.parent))
