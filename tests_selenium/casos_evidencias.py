from .base import CasoNavegador


class Evidencias(CasoNavegador):
    def preparar_carga(self):
        self.ingresar()
        self.indicador_personal("0,00 %")
        actividad = self.actividad_por_web()
        self.completar_tarea()
        return actividad, self.fotografiar(actividad)

    def test_SEL_05_carga_fotografica(self):
        actividad, evidencia = self.preparar_carga()
        self.assertEqual(evidencia.tarea, actividad.tareas.get())
        self.texto("main article .estado-pendiente", "Pendiente")
        self.browser.execute_script(
            "arguments[0].scrollIntoView({block:'center', behavior:'instant'})",
            self.visible("main img.captura-evidencia"),
        )
        self.captura("SEL-05-evidencia-cargada")
        self.abrir("institucional:mi_panel")
        self.indicador_personal("0,00 %")

    def test_SEL_06_revision_delegado(self):
        actividad, evidencia = self.preparar_carga()
        self.aprobar_evidencia(evidencia)
        self.abrir("servicios:evidencias", query="?estado=aprobada")
        fila = "main tbody tr:has(img.captura-evidencia)"
        self.texto(fila, self.tarea)
        self.texto(f"{fila} .estado-aprobada", "Aprobada")
        self.captura("SEL-06-revision-delegado")
        actividad.refresh_from_db()
        self.assertEqual(actividad.estado, "pendiente")
        self.assertFalse(actividad.puntua)
        self.ingresar()
        self.indicador_personal("0,00 %")
