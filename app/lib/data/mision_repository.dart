import '../domain/mision.dart';
import 'authed_api.dart';
import 'location_service.dart';

/// Misiones por refrescar: las pide el backend según dónde está la persona.
class MisionRepository {
  MisionRepository({required this._api});

  final AuthedApi _api;

  /// Las misiones del local en el que está [ubicacion] (el backend las calcula y las reserva).
  Future<MisionesRespuesta> pedir(Ubicacion ubicacion) async =>
      MisionesRespuesta.fromJson(
        await _api.get(
          '/misiones?lat=${ubicacion.lat}&lng=${ubicacion.lng}'
          '&precision_m=${ubicacion.precisionM}',
        ),
      );

  /// «Ahora no» o «No lo encuentro». No suma karma.
  Future<void> responder(String misionId, RespuestaMision respuesta) async {
    await _api.post('/misiones/$misionId/responder', {
      'respuesta': respuesta.valor,
    });
  }
}
