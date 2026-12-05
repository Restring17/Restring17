"""Tarjeta pixel de stats de GitHub (la regenera a diario una GitHub Action).

Uso: GH_TOKEN=... python tools/stats_github.py Restring17 [salida.svg]
"""

import json
import os
import sys
import urllib.request
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import fuente
from generar import ANCHO, BLANCO, GRIS, Lienzo, _caja

CONSULTA = """
query($login: String!) {
  user(login: $login) {
    pullRequests { totalCount }
    repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 100) {
      totalCount
      nodes {
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name } }
        }
      }
    }
    contributionsCollection {
      totalCommitContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { contributionCount contributionLevel date } }
      }
    }
  }
}
"""

SEMANAS = 53
MAX_LENGUAJES = 5
EXCLUIR = {"HTML", "CSS", "Makefile"}  # marcado y build, no habilidades


@dataclass
class Datos:
    contribuciones: int
    commits: int
    prs: int
    repos: int
    estrellas: int
    racha: int
    niveles: list[str]
    lenguajes: list[tuple[str, float]]
    fecha: str


def sanear(texto: str) -> str:
    """Pasa a mayúsculas y cambia por '?' lo que la fuente no sabe dibujar."""
    return "".join(c if c in fuente.GLIFOS else "?" for c in texto.upper())


def racha(dias: list[int]) -> int:
    """Días seguidos con contribuciones; si hoy aún no hay, cuenta desde ayer."""
    if dias and dias[-1] == 0:
        dias = dias[:-1]
    total = 0
    for conteo in reversed(dias):
        if conteo == 0:
            break
        total += 1
    return total


def procesar(respuesta: dict, fecha: str) -> Datos:
    if respuesta.get("errors") or not (respuesta.get("data") or {}).get("user"):
        raise RuntimeError(f"Respuesta de GitHub inválida: {respuesta.get('errors')}")
    usuario = respuesta["data"]["user"]
    repos = usuario["repositories"]
    calendario = usuario["contributionsCollection"]["contributionCalendar"]

    tamanos: dict[str, int] = {}
    for repo in repos["nodes"]:
        for arista in repo["languages"]["edges"]:
            nombre = arista["node"]["name"]
            if nombre in EXCLUIR:
                continue
            tamanos[nombre] = tamanos.get(nombre, 0) + arista["size"]
    total = sum(tamanos.values()) or 1
    top = sorted(tamanos.items(), key=lambda kv: (-kv[1], kv[0]))[:MAX_LENGUAJES]
    lenguajes = [(sanear(n), round(t * 100 / total, 1)) for n, t in top]

    semanas = [s["contributionDays"] for s in calendario["weeks"]]
    dias = [d for s in semanas for d in s]
    relleno = 7 - len(semanas[0]) if semanas else 0  # alinea la primera semana parcial
    niveles = ["PAD"] * relleno + [d["contributionLevel"] for d in dias]

    return Datos(
        contribuciones=calendario["totalContributions"],
        commits=usuario["contributionsCollection"]["totalCommitContributions"],
        prs=usuario["pullRequests"]["totalCount"],
        repos=repos["totalCount"],
        estrellas=sum(r["stargazerCount"] for r in repos["nodes"]),
        racha=racha([d["contributionCount"] for d in dias]),
        niveles=niveles,
        lenguajes=lenguajes,
        fecha=fecha,
    )


def render(d: Datos) -> str:
    alto = 96 + len(d.lenguajes) * 10 + 2
    titulo = (
        f"Player stats: {d.contribuciones} contribuciones en el último año, {d.commits} commits, "
        f"{d.prs} PRs, {d.repos} repos, {d.estrellas} estrellas, racha de {d.racha} días. "
        "Lenguajes: " + ", ".join(f"{n} {p}%" for n, p in d.lenguajes)
    )
    lz = Lienzo(ANCHO, alto, titulo)
    lz.marco()

    def texto(t: str, x: int, y: int, color: str) -> None:
        lz.capa({color: fuente.pixeles_texto(sanear(t), x, y)})

    texto("PLAYER STATS", 6, 4, BLANCO)
    upd = f"UPD {d.fecha}"
    texto(upd, ANCHO - 6 - fuente.ancho_texto(upd), 4, GRIS)

    filas = [
        (("CONTRIB 1Y", d.contribuciones), ("STARS", d.estrellas)),
        (("COMMITS 1Y", d.commits), ("PRS", d.prs)),
        (("REPOS", d.repos), ("STREAK", f"{d.racha}D")),
    ]
    for i, ((l1, v1), (l2, v2)) in enumerate(filas):
        y = 18 + i * 10
        texto(l1, 6, y, GRIS)
        texto(str(v1), 72, y, BLANCO)
        texto(l2, 126, y, GRIS)
        texto(str(v2), 186, y, BLANCO)

    # Mapa de actividad: últimas 53 semanas, una celda 3x3 por día.
    columnas = -(-len(d.niveles) // 7)
    inicio = max(0, columnas - SEMANAS) * 7
    x0 = (ANCHO - (SEMANAS * 4 - 1)) // 2
    gris, blanco = [], []
    for i, nivel in enumerate(d.niveles[inicio:]):
        cx, cy = x0 + (i // 7) * 4, 50 + (i % 7) * 4
        if nivel == "NONE":
            gris.append((cx + 1, cy + 1))
        elif nivel in ("FIRST_QUARTILE", "SECOND_QUARTILE"):
            gris += [(cx + a, cy + b) for a in range(3) for b in range(3)]
        elif nivel in ("THIRD_QUARTILE", "FOURTH_QUARTILE"):
            blanco += [(cx + a, cy + b) for a in range(3) for b in range(3)]
    lz.capa({GRIS: gris, BLANCO: blanco})

    texto("SKILL TREE", 6, 84, GRIS)
    for i, (nombre, pct) in enumerate(d.lenguajes):
        y = 96 + i * 10
        texto(nombre[:11], 6, y, BLANCO)
        llenos = round(pct / 4)
        celdas_llenas, celdas_vacias = [], []
        for s in range(25):
            sx = 80 + s * 4
            if s < llenos:
                celdas_llenas += [(sx + a, y + 1 + b) for a in range(3) for b in range(5)]
            else:
                celdas_vacias += _caja(sx, y + 1, 3, 5)
        lz.capa({BLANCO: celdas_llenas, GRIS: celdas_vacias})
        texto(f"{pct:.0f}%", 186, y, GRIS)
    return lz.svg()


def consultar(login: str, token: str) -> dict:
    cuerpo = json.dumps({"query": CONSULTA, "variables": {"login": login}}).encode()
    peticion = urllib.request.Request(
        "https://api.github.com/graphql",
        data=cuerpo,
        headers={"Authorization": f"bearer {token}", "User-Agent": "profile-stats"},
    )
    with urllib.request.urlopen(peticion, timeout=30) as r:
        return json.load(r)


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        print("Falta GH_TOKEN o GITHUB_TOKEN", file=sys.stderr)
        return 2
    salida = Path(argv[2]) if len(argv) > 2 else Path(__file__).resolve().parent.parent / "assets" / "github-stats.svg"
    datos = procesar(consultar(argv[1], token), fecha=date.today().isoformat())
    salida.write_text(render(datos), encoding="utf-8")
    print(f"{salida} · {datos.contribuciones} contribuciones · racha {datos.racha}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
