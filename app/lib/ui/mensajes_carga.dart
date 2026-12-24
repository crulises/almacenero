import '../data/api_client.dart';
import '../data/price_repository.dart';
import 'moderacion.dart';

/// Qué decirle a la persona cuando falla una carga rápida («Sigue igual», cumplir una misión):
/// lo que el servidor rechazó, en castellano y con qué hacer.
String mensajeErrorCargaRapida(Object e, String local) =>
    switch (clasificarErrorCarga(e)) {
      CargaError.fueraDeRango =>
        'Estás a ${distanciaFueraDeRango(e) ?? '?'} m de $local. '
            'Acercate al local para hacerlo.',
      CargaError.precisionBaja =>
        'Tu ubicación es muy imprecisa. Esperá a que mejore el GPS.',
      CargaError.limite => 'Hiciste muchas cargas seguidas. Esperá un rato.',
      CargaError.cuentaRestringida => mensajeRestringido(),
      CargaError.cuentaBaja => mensajeBaja,
      CargaError.precioCambio => _delServidor(e) ?? 'Ese precio ya cambió.',
      // 422: el servidor explica qué pasó («ese precio es reciente», «no hay precio para repetir»).
      CargaError.precioInvalido =>
        _delServidor(e) ?? 'No pudimos guardarlo. Probá de nuevo.',
      _ => 'No pudimos guardarlo. Probá de nuevo.',
    };

String? _delServidor(Object e) {
  if (e is! ApiException) return null;
  final d = e.detail;
  return d is Map && d['mensaje'] is String ? d['mensaje'] as String : null;
}
