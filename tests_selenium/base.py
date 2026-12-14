"""Sesiones WebDriver y datos compartidos por los casos Selenium."""

import os
from pathlib import Path
from secrets import token_urlsafe
from urllib.parse import urlsplit
from unittest.mock import patch

from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.urls import reverse
from PIL import Image, ImageDraw
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait

from servicios.models import Actividad, Meta
from servicios.tests_perfiles import HOY, RELOJ, crear_escenario


class CasoNavegador(StaticLiveServerTestCase):
    host = "127.0.0.1"
    descripcion = "Actividad ficticia Selenium"
    tarea = "Comprobar señalización simulada"

    def setUp(self):
        self.clave = token_urlsafe(24)
        self.enterContext(patch("django.utils.timezone.now", return_value=RELOJ))
        crear_escenario(self, self.clave)
        self.funcionario = self.fichas["COS"]
        Meta.objects.create(
            periodo=self.periodo, funcionario=self.funcionario, item=self.item,
            objetivo=2, ponderador=100,
        )
        self.artefactos = Path(os.environ["SGR_SELENIUM_OUTPUT"])
        opciones = webdriver.ChromeOptions()
        for argumento in (
            "--headless", "--window-size=1440,1150", "--lang=es-CL",
            "--disable-background-networking", "--disable-search-engine-choice-screen",
        ):
            opciones.add_argument(argumento)
        opciones.add_experimental_option("prefs", {
            "credentials_enable_service": False, "profile.password_manager_enabled": False,
        })
        if ejecutable := os.getenv("SGR_CHROME"):
            opciones.binary_location = ejecutable
        ruta_driver = os.getenv("SGR_CHROMEDRIVER")
        self.browser = webdriver.Chrome(options=opciones, service=Service(ruta_driver))
        self.addCleanup(self.browser.quit)
        self.browser.set_page_load_timeout(20)
        self.wait = WebDriverWait(self.browser, 8)
        self.browser.execute_cdp_cmd("Network.enable", {})
        self.browser.execute_cdp_cmd("Network.setBlockedURLs", {
            "urls": ["https://*", "http://fonts.googleapis.com/*", "http://fonts.gstatic.com/*"],
        })
        from . import registro
        registro.navegador(self.browser.capabilities)

    def abrir(self, ruta, *args, query=""):
        self.browser.get(self.live_server_url + reverse(ruta, args=args) + query)

    def visible(self, selector):
        return self.wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, selector)))

    def texto(self, selector, esperado):
        self.wait.until(EC.text_to_be_present_in_element((By.CSS_SELECTOR, selector), esperado))

    def escribir(self, selector, valor):
        campo = self.visible(selector)
        campo.clear()
        campo.send_keys(valor)

    def pulsar(self, selector):
        boton = self.wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, selector)))
        self.browser.execute_script(
            "arguments[0].scrollIntoView({block: 'center', behavior: 'instant'})", boton,
        )
        self.wait.until(lambda driver: driver.execute_script(
            "const e=arguments[0], r=e.getBoundingClientRect();"
            "return e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));",
            boton,
        ))
        boton.click()

    def esperar_ruta(self, ruta):
        self.wait.until(lambda driver: urlsplit(driver.current_url).path == reverse(ruta))

    def ingresar(self, perfil="COS"):
        self.browser.delete_all_cookies()
        self.abrir("institucional:acceso")
        self.enviar_credenciales(perfil, self.clave)
        self.esperar_ruta("institucional:panel" if perfil == "CDD" else "institucional:mi_panel")

    def enviar_credenciales(self, perfil, clave):
        self.escribir('[name="username"]', self.fichas[perfil].usuario.username)
        self.escribir('[name="password"]', clave)
        self.pulsar('main button[type="submit"]')

    def captura(self, nombre):
        destino = self.artefactos / "capturas" / (nombre + ".png")
        self.assertTrue(self.browser.save_screenshot(str(destino)), f"No se guardó {destino.name}")

    def indicador_personal(self, esperado):
        selector = '#indicadores-funcionario .kpi-verde strong'
        self.texto(selector, esperado)
        self.assertEqual(self.visible(selector).text.strip(), esperado)

    def actividad_por_web(self):
        self.abrir("servicios:actividad_nueva")
        Select(self.visible("#id_periodo")).select_by_value(str(self.periodo.pk))
        Select(self.visible("#id_item")).select_by_value(str(self.item.pk))
        for selector, valor in (
            ("#id_descripcion", self.descripcion),
            ("#id_accion", "Verificar sistema ficticio"),
            ("#id_solicitante", "Entidad simulada"),
            ("#id_telefono", "000000000"),
            ("#id_tareas-0-descripcion", self.tarea),
        ):
            self.escribir(selector, valor)
        self.pulsar('main form:has(#id_item) button[type="submit"]')
        self.texto("main h1", "Actividad registrada")
        actividad = Actividad.objects.get(funcionario=self.funcionario, descripcion=self.descripcion)
        self.assertEqual(urlsplit(self.browser.current_url).path, reverse("servicios:actividad_detalle", args=[actividad.pk]))
        return actividad

    def completar_tarea(self):
        self.pulsar('main form[action*="/tareas/"] button[type="submit"]')
        self.texto("main .list-group .badge", "Realizada")

    def fotografiar(self, actividad):
        ruta = Path(os.environ["SGR_SELENIUM_MEDIA"]) / "foto-fixture.png"
        imagen = Image.new("RGB", (320, 180), "#cadcef")
        dibujo = ImageDraw.Draw(imagen)
        dibujo.rectangle((65, 40, 255, 140), fill="#23466b", outline="white", width=3)
        dibujo.text((95, 85), "IMAGEN SINTETICA QA", fill="white")
        imagen.save(ruta)
        self.escribir("#id_texto_tarea", self.tarea)
        self.visible("#id_archivo").send_keys(str(ruta))
        self.pulsar('main form[enctype="multipart/form-data"] button[type="submit"]')
        self.texto(".alert-success", "Captura enviada.")
        evidencia = actividad.evidencias.get(texto_tarea=self.tarea, autor=self.funcionario.usuario)
        self.assertEqual(evidencia.estado, "pendiente")
        self.assertTrue(evidencia.archivo.storage.exists(evidencia.archivo.name))
        self.imagen_visible("main img.captura-evidencia")
        return evidencia

    def imagen_visible(self, selector):
        self.wait.until(lambda d: d.execute_script(
            "const i=document.querySelector(arguments[0]); return i && i.complete && i.naturalWidth > 0",
            selector,
        ))

    def aprobar_evidencia(self, evidencia):
        self.ingresar("DEL")
        self.abrir("servicios:evidencias")
        accion = reverse("servicios:evidencia_revisar", args=[evidencia.pk])
        fila = f'main tr:has(form[action="{accion}"])'
        self.texto(fila, self.tarea)
        self.imagen_visible(f"{fila} img")
        self.pulsar(f'{fila} button[value="aprobar"]')
        self.texto(".alert-success", "Evidencia aprobada.")
        evidencia.refresh_from_db()
        self.assertEqual(evidencia.estado, "aprobada")
        validacion = evidencia.validaciones.get(decision="aprobada")
        self.assertEqual(validacion.verificador, self.fichas["DEL"].usuario)

    def aprobar_actividad(self, actividad):
        self.ingresar("DEL")
        self.abrir("servicios:aprobaciones")
        accion = reverse("servicios:actividad_revisar", args=[actividad.pk])
        self.pulsar(f'main form[action="{accion}"] button[value="aprobar"]')
        self.texto("main .estado-validada", "Aprobada")
        actividad.refresh_from_db()
        self.assertEqual(actividad.estado, "validada")
        self.assertEqual(actividad.revisada_por, self.fichas["DEL"].usuario)
        self.assertTrue(actividad.puntua)
