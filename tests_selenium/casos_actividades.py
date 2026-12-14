from .base import CasoNavegador


class Actividades(CasoNavegador):
    def test_SEL_04_registro_pendiente(self):
        self.ingresar()
        self.indicador_personal("0,00 %")
        actividad = self.actividad_por_web()
        self.assertEqual(actividad.estado, "pendiente")
        self.assertFalse(actividad.puntua)
        self.assertEqual(actividad.tareas.get().descripcion, self.tarea)
        self.abrir("institucional:mi_panel")
        self.texto("#indicadores-funcionario tbody .estado-pendiente", "Pendiente")
        self.texto("#indicadores-funcionario tbody", self.descripcion)
        self.indicador_personal("0,00 %")
        self.captura("SEL-04-actividad-pendiente")

    def test_SEL_07_aprobacion_puntuable(self):
        self.ingresar()
        self.indicador_personal("0,00 %")
        actividad = self.actividad_por_web()
        self.completar_tarea()
        evidencia = self.fotografiar(actividad)
        self.aprobar_evidencia(evidencia)
        self.ingresar()
        self.indicador_personal("0,00 %")
        self.aprobar_actividad(actividad)
        self.ingresar()
        self.texto("#indicadores-funcionario tbody .estado-validada", "Aprobada")
        self.indicador_personal("50,00 %")
        self.captura("SEL-07-actividad-aprobada")
