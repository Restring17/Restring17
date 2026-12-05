import re
from pathlib import Path

import pytest
from PIL import Image

import fuente
from generar import ESCALA, PALETA, generar

COLORES_SVG = {"#000000", "#ffffff", "#7f7f7f"}


@pytest.fixture(scope="module")
def assets(tmp_path_factory) -> list[Path]:
    return generar(tmp_path_factory.mktemp("assets"))


def test_genera_todos_los_assets(assets):
    nombres = {p.name for p in assets}
    esperados = {
        "banner.png", "press-start.svg", "divider.svg", "stats.svg",
        "inventory.svg", "bgm.svg", "save-point.svg",
        "h-character.svg", "h-inventory.svg", "h-quest-log.svg",
        "h-off-screen.svg", "h-save-point.svg",
    }
    assert esperados <= nombres


def test_paleta_monocroma_png(assets):
    for png in (p for p in assets if p.suffix == ".png"):
        colores = {c for _, c in Image.open(png).convert("RGB").getcolors(1 << 20)}
        assert colores <= set(PALETA.values()), png.name


def test_paleta_monocroma_svg(assets):
    for svg in (p for p in assets if p.suffix == ".svg"):
        colores = set(re.findall(r"#[0-9a-fA-F]{6}", svg.read_text()))
        assert {c.lower() for c in colores} <= COLORES_SVG, svg.name


def test_escala_entera(assets):
    for png in (p for p in assets if p.suffix == ".png"):
        ancho, alto = Image.open(png).size
        assert ancho % ESCALA == 0 and alto % ESCALA == 0, png.name


def test_deterministico(tmp_path):
    a = generar(tmp_path / "a")
    b = generar(tmp_path / "b")
    for pa, pb in zip(sorted(a), sorted(b)):
        assert pa.read_bytes() == pb.read_bytes(), pa.name


def test_svg_tiene_fondo_negro(assets):
    # Legible también con el tema claro de GitHub.
    for svg in (p for p in assets if p.suffix == ".svg"):
        assert 'fill="#000000"' in svg.read_text(), svg.name


def test_glifo_desconocido_falla():
    with pytest.raises(ValueError):
        fuente.pixeles_texto("ñ", 0, 0)


def test_ancho_texto():
    assert fuente.ancho_texto("AB") == 11
    assert fuente.ancho_texto("AB", escala=3) == 33
    assert fuente.ancho_texto("") == 0
