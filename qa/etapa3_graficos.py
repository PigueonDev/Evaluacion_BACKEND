"""Regresión de coordenadas y equivalentes textuales para español de Chile."""
from xml.etree import ElementTree

from django.template.loader import render_to_string
from django.test import SimpleTestCase
from django.utils.translation import override

from servicios.graficos import barras, linea


class GraficosTest(SimpleTestCase):
    def test_coordenadas_y_valores_en_espanol(self):
        serie = [{"etiqueta": "Zona A", "valor": 1}, {"etiqueta": "Zona B", "valor": 3},
                 {"etiqueta": "Zona C", "valor": 7}]
        with override("es-cl"):
            html = render_to_string("servicios/includes/graficos.html", {
                "grafico_carga": barras(serie), "grafico_tendencia": linea(serie),
                "titulo_carga": "Carga", "titulo_tendencia": "Tendencia",
            })
        arbol = ElementTree.fromstring(html)
        for forma in arbol.findall(".//rect") + arbol.findall(".//circle"):
            for atributo in ("x", "y", "width", "height", "cx", "cy"):
                if atributo in forma.attrib:
                    self.assertGreaterEqual(float(forma.attrib[atributo]), 0)
        self.assertEqual([n.text for n in arbol.findall(".//li")], ["Zona A: 1", "Zona B: 3", "Zona C: 7"] * 2)
