import re

import pytest

from stats_github import Datos, procesar, racha, render, sanear

COLORES = {"#000000", "#ffffff", "#7f7f7f"}


def _respuesta(conteos, niveles=None):
    niveles = niveles or ["NONE"] * len(conteos)
    dias = [
        {"contributionCount": c, "contributionLevel": n, "date": f"2026-01-{i + 1:02d}"}
        for i, (c, n) in enumerate(zip(conteos, niveles))
    ]
    semanas = [{"contributionDays": dias[i:i + 7]} for i in range(0, len(dias), 7)]
    return {"data": {"user": {
        "pullRequests": {"totalCount": 4},
        "repositories": {"totalCount": 2, "nodes": [
            {"stargazerCount": 3, "languages": {"edges": [
                {"size": 300, "node": {"name": "Python"}},
                {"size": 100, "node": {"name": "Java"}},
            ]}},
            {"stargazerCount": 2, "languages": {"edges": [
                {"size": 100, "node": {"name": "Java"}},
            ]}},
        ]},
        "contributionsCollection": {
            "totalCommitContributions": 50,
            "contributionCalendar": {"totalContributions": sum(conteos), "weeks": semanas},
        },
    }}}


@pytest.mark.parametrize("dias, esperado", [
    ([0, 1, 1, 1], 3),
    ([1, 1, 0], 2),       # hoy sin contribuir todavía: cuenta desde ayer
    ([1, 0, 0], 0),
    ([], 0),
    ([2, 0, 1, 1, 0, 1], 1),
])
def test_racha(dias, esperado):
    assert racha(dias) == esperado


def test_procesar_agrega_estrellas_y_lenguajes():
    datos = procesar(_respuesta([1, 0, 2, 3]), fecha="2026-12-05")
    assert datos.estrellas == 5
    assert datos.repos == 2
    assert datos.prs == 4
    assert datos.commits == 50
    assert datos.contribuciones == 6
    assert datos.racha == 2
    assert datos.lenguajes == [("PYTHON", 60.0), ("JAVA", 40.0)]


def test_procesar_respuesta_con_errores_falla():
    with pytest.raises(RuntimeError):
        procesar({"errors": [{"message": "Bad credentials"}]}, fecha="2026-12-05")


def test_sanear_reemplaza_glifos_desconocidos():
    assert sanear("Jupyter Notebook") == "JUPYTER NOTEBOOK"
    assert sanear("C#") == "C#"
    assert sanear("Ñandú") == "?AND?"


def _datos(**extra):
    base = dict(
        contribuciones=446, commits=120, prs=7, repos=11, estrellas=8, racha=3,
        niveles=["NONE", "FIRST_QUARTILE", "FOURTH_QUARTILE"] * 120,
        lenguajes=[("PYTHON", 55.5), ("JAVA", 30.0), ("C#", 14.5)],
        fecha="2026-12-05",
    )
    base.update(extra)
    return Datos(**base)


def test_render_paleta_y_fondo():
    svg = render(_datos())
    assert {c.lower() for c in re.findall(r"#[0-9a-fA-F]{6}", svg)} <= COLORES
    assert 'fill="#000000"' in svg
    assert "<title>" in svg and "446" in svg


def test_render_sin_lenguajes_ni_actividad():
    svg = render(_datos(lenguajes=[], niveles=[], racha=0, contribuciones=0))
    assert svg.startswith("<svg")


def test_procesar_excluye_html_y_css():
    respuesta = _respuesta([1])
    respuesta["data"]["user"]["repositories"]["nodes"][0]["languages"]["edges"] += [
        {"size": 900, "node": {"name": "HTML"}},
        {"size": 900, "node": {"name": "CSS"}},
    ]
    datos = procesar(respuesta, fecha="2026-12-05")
    assert [n for n, _ in datos.lenguajes] == ["PYTHON", "JAVA"]
    assert sum(p for _, p in datos.lenguajes) == 100.0
