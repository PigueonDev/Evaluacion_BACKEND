"""Contrato de lectura para indicadores, metas y notificaciones móviles."""

from rest_framework import serializers
from servicios.models import Periodo


SEMAFOROS = ("verde", "ambar", "rojo", "sin_metas")
AMBITOS_INDICADOR = ("municipal", "delegacion")
TIPOS_NOTIFICACION = (
    "actividad_pendiente", "actividad_antecedentes", "cumplimiento_bajo",
    "metas_faltantes", "ponderadores_incompletos", "compromiso_vencido", "compromiso_proximo",
)


def decimal(*, nullable=False, source=None):
    return serializers.DecimalField(
        max_digits=None, decimal_places=None, coerce_to_string=True, allow_null=nullable, source=source,
        help_text="Decimal exacto como cadena. Los porcentajes están en escala 0–100, con los topes del período.",
    )


class PeriodoSerializer(serializers.ModelSerializer):
    dias_laborales = serializers.IntegerField(source="dias_totales")
    tope_item = decimal()
    tope_cumplimiento = decimal()
    umbral_colectivo = decimal()
    umbral_ambar = decimal()

    class Meta:
        model = Periodo
        fields = ("id", "nombre", "fecha_inicio", "fecha_termino", "estado", "dias_laborales",
                  "tope_item", "tope_cumplimiento", "umbral_colectivo", "umbral_ambar")


class CatalogoSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    nombre = serializers.CharField()


class ItemSerializer(CatalogoSerializer):
    codigo = serializers.CharField()
    tipo_medicion = serializers.CharField()


class FuncionarioIndicadorSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    nombre = serializers.CharField(source="nombre_completo")
    cargo = CatalogoSerializer()
    delegacion = CatalogoSerializer()


class VersionMetaSerializer(serializers.Serializer):
    version = serializers.IntegerField()
    objetivo = decimal()
    ponderador = decimal()
    registrada_en = serializers.DateTimeField()


class MetaSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    periodo = serializers.IntegerField(source="periodo_id")
    item = ItemSerializer()
    cargo = serializers.IntegerField(source="cargo_id", allow_null=True)
    funcionario = serializers.IntegerField(source="funcionario_id", allow_null=True)
    meta_original = serializers.SerializerMethodField()
    meta_ajustada = decimal(source="objetivo")
    ponderador = decimal()
    version = serializers.IntegerField()

    def get_meta_original(self, meta) -> str:
        return format(meta.objetivo_base_ausencia if meta.objetivo_base_ausencia is not None else meta.objetivo, "f")


class MetaDetalleSerializer(MetaSerializer):
    versiones = VersionMetaSerializer(many=True)


class FilaIndicadorSerializer(serializers.Serializer):
    meta = MetaSerializer()
    avance = decimal()
    cumplimiento = decimal()
    ponderado = decimal()
    semaforo = serializers.ChoiceField(choices=SEMAFOROS)


class AjusteSerializer(serializers.Serializer):
    meta = serializers.IntegerField(source="meta_id")
    objetivo_anterior = decimal()
    objetivo_nuevo = decimal()


class ContextoIndicadorSerializer(serializers.Serializer):
    periodo = PeriodoSerializer()
    consultado_en = serializers.DateTimeField()
    fecha_corte = serializers.DateField()
    dias_transcurridos = serializers.IntegerField()
    esperado = decimal()


class IndicadorPersonalSerializer(ContextoIndicadorSerializer):
    funcionario = FuncionarioIndicadorSerializer()
    filas = FilaIndicadorSerializer(many=True)
    total = decimal(nullable=True)
    gestion = decimal(nullable=True)
    suma_ponderadores = decimal(nullable=True)
    semaforo = serializers.ChoiceField(choices=SEMAFOROS)
    cumple_minimo = serializers.BooleanField(allow_null=True)
    items_faltantes = serializers.ListField(child=serializers.CharField())
    configuracion = serializers.ChoiceField(choices=("completa", "incompleta", "sin_metas"))
    ausencias_computables = serializers.IntegerField()
    ajustes_autorizados = AjusteSerializer(many=True)
    felicitaciones = serializers.IntegerField()
    reclamos = serializers.IntegerField()
    bono = decimal()
    descuento = decimal()
    ingresos = serializers.IntegerField()
    pendientes = serializers.IntegerField()
    aprobadas = serializers.IntegerField()
    rechazadas = serializers.IntegerField()
    puntuables = serializers.IntegerField()
    alerta_rrhh = serializers.BooleanField()


class IndicadorColectivoSerializer(ContextoIndicadorSerializer):
    ambito = serializers.ChoiceField(choices=AMBITOS_INDICADOR)
    delegacion = CatalogoSerializer(allow_null=True)
    promedio = decimal(nullable=True)
    semaforo = serializers.ChoiceField(choices=SEMAFOROS)
    cumple_colectivo = serializers.BooleanField(allow_null=True)
    colaboradores = serializers.IntegerField()
    colaboradores_con_metas = serializers.IntegerField()
    ingresos = serializers.IntegerField()


class NotificacionSerializer(serializers.Serializer):
    tipo = serializers.ChoiceField(choices=TIPOS_NOTIFICACION)
    recurso = serializers.ChoiceField(choices=("actividad", "compromiso", "indicador_funcionario"))
    recurso_id = serializers.IntegerField()
    url = serializers.CharField()
    titulo = serializers.CharField()
    fecha = serializers.DateField()
    periodo = serializers.IntegerField(allow_null=True)
    estado = serializers.CharField(allow_null=True)
    semaforo = serializers.ChoiceField(choices=SEMAFOROS, allow_null=True)
