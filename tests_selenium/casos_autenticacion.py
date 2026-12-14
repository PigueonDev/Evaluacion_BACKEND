from urllib.parse import parse_qs, urlsplit

from django.conf import settings
from django.contrib.sessions.models import Session
from django.urls import reverse

from .base import CasoNavegador


class Autenticacion(CasoNavegador):
    def comprobar_redireccion(self):
        self.esperar_ruta("institucional:acceso")
        consulta = parse_qs(urlsplit(self.browser.current_url).query)
        self.assertEqual(consulta.get("next"), [reverse("institucional:mi_panel")])
        self.assertIsNone(self.browser.get_cookie(settings.SESSION_COOKIE_NAME))
        self.visible('main [name="username"]')

    def test_SEL_01_login_valido(self):
        self.ingresar()
        self.texto("main h1", "Mi panel")
        self.assertIsNotNone(self.browser.get_cookie(settings.SESSION_COOKIE_NAME))
        self.indicador_personal("0,00 %")
        self.captura("SEL-01-login-correcto")

    def test_SEL_02_login_invalido(self):
        self.abrir("institucional:acceso")
        self.enviar_credenciales("COS", self.clave + "-incorrecta")
        self.texto("main .alert-danger", "Usuario o contraseña incorrectos.")
        self.esperar_ruta("institucional:acceso")
        self.assertIsNone(self.browser.get_cookie(settings.SESSION_COOKIE_NAME))
        self.captura("SEL-02-login-incorrecto")

    def test_SEL_03_acceso_anonimo(self):
        self.abrir("institucional:mi_panel")
        self.comprobar_redireccion()
        self.captura("SEL-03-acceso-restringido")

    def test_SEL_10_cierre_sesion(self):
        self.ingresar()
        clave_sesion = self.browser.get_cookie(settings.SESSION_COOKIE_NAME)["value"]
        self.assertTrue(Session.objects.filter(session_key=clave_sesion).exists())
        self.pulsar("header button.cerrar-sesion")
        self.esperar_ruta("institucional:acceso")
        self.assertFalse(Session.objects.filter(session_key=clave_sesion).exists())
        self.abrir("institucional:mi_panel")
        self.comprobar_redireccion()
        self.captura("SEL-10-sesion-finalizada")
