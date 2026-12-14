from django.urls import reverse

from .base import CasoNavegador


class Seguridad(CasoNavegador):
    def test_SEL_09_aislamiento_territorial(self):
        self.ingresar("DEL")
        objetivo = self.actividad_externa
        self.abrir("servicios:consulta_actividad", objetivo.pk)
        self.visible("body")
        self.assertNotIn(objetivo.descripcion, self.visible("body").text)
        ruta = reverse("servicios:consulta_actividad", args=[objetivo.pk])
        estado = self.browser.execute_async_script(
            "const done=arguments[1]; fetch(arguments[0], {cache:'no-store'})"
            ".then(r=>done(r.status), ()=>done(null));",
            ruta,
        )
        self.assertEqual(estado, 404)
        self.captura("SEL-09-restriccion-territorial")
        self.ingresar("CDD")
        self.abrir("servicios:consulta_actividad", objetivo.pk)
        self.texto("main", objetivo.descripcion)
