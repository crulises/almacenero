import 'authed_api.dart';

/// Qué partes del gráfico del historial están encendidas (corte 24). Las prende un admin desde
/// el panel (`config.grafico_zoom_activo` y `config.grafico_promedios_activo`); apagadas, el
/// gráfico se ve como antes. `zoom` incluye las fichas de rango y el pellizco.
class FlagsGrafico {
  const FlagsGrafico({this.zoom = false, this.promedios = false});

  static const apagados = FlagsGrafico();

  final bool zoom;
  final bool promedios;

  /// Lee `/config`. Sin red o ante cualquier error, queda todo apagado (lo seguro).
  static Future<FlagsGrafico> leer(AuthedApi api) async {
    try {
      var zoom = false;
      var promedios = false;
      for (final c in await api.getList('/config')) {
        if (c is! Map || c['rubro'] != null) continue;
        if (c['clave'] == 'grafico_zoom_activo') zoom = c['valor'] == true;
        if (c['clave'] == 'grafico_promedios_activo') {
          promedios = c['valor'] == true;
        }
      }
      return FlagsGrafico(zoom: zoom, promedios: promedios);
    } on Object {
      return apagados;
    }
  }
}
