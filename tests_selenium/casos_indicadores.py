from .base import CasoNavegador


class Indicadores(CasoNavegador):
    def test_SEL_08_coincidencia_entre_perfiles(self):
        self.ingresar()
        self.indicador_personal("0,00 %")
        actividad = self.actividad_por_web()
        self.completar_tarea()
        self.aprobar_actividad(actividad)
        self.ingresar()
        self.indicador_personal("50,00 %")
        self.captura("SEL-08-panel-funcionario")
        for perfil, nombre in (("DEL", "delegado"), ("CDD", "coordinacion")):
            self.ingresar(perfil)
            fila = f'#indicadores-equipo tr[data-funcionario="{self.funcionario.pk}"]'
            self.texto(fila, self.funcionario.nombre_completo)
            indicador = self.visible(f"{fila} .semaforo").text
            self.assertRegex(indicador, r"^50,00 %(?:\s|$)")
            self.browser.execute_script("arguments[0].scrollIntoView({block:'center'})", self.visible(fila))
            self.captura(f"SEL-08-panel-{nombre}")
