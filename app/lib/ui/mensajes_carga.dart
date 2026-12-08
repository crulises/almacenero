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
      CargaError.noEncontrado =>
        'Este local todavía no tiene un precio de este producto para repetir.',
      _ => 'No pudimos guardarlo. Probá de nuevo.',
    };
