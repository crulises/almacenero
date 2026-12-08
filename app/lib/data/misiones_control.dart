import 'package:flutter/foundation.dart';

import '../app_deps.dart';
import '../domain/mision.dart';
import 'location_service.dart';

/// Estado de las misiones en la app: las pide al abrir y al volver a primer plano (no más de
/// una vez cada 2 minutos), alimenta el globito de la barra inferior y el aviso del inicio.
/// Nunca estorba: si algo falla (sin red, sin GPS) el inicio sigue como si no hubiera misiones.
class MisionesControl extends ChangeNotifier {
  MisionesControl(this._deps);

  final AppDeps _deps;

  MisionesRespuesta respuesta = MisionesRespuesta.sinDatos;
  bool cargando = false;

  /// El último pedido falló (red): se conserva lo que había.
  bool conError = false;

  String? _avisoCerradoDe;
  DateTime? _ultimo;
  static const _cada = Duration(minutes: 2);

  /// Lo que dice el globito: 0 oculta el número.
  int get cantidad =>
      respuesta.estado == EstadoMisiones.ok ? respuesta.cantidad : 0;

  bool get mostrarAviso {
    final local = respuesta.local;
    return cantidad > 0 && local != null && _avisoCerradoDe != local.id;
  }

  /// [forzar] ignora el freno de 2 minutos. [pedirPermiso] (solo cuando lo toca la persona,
  /// «Reintentar») deja que aparezca el diálogo del GPS; solo, al abrir, nunca lo pide.
  Future<void> refrescar({
    bool forzar = false,
    bool pedirPermiso = false,
  }) async {
    if (cargando) return;
    final ultimo = _ultimo;
    if (!forzar &&
        ultimo != null &&
        DateTime.now().difference(ultimo) < _cada) {
      return;
    }
    cargando = true;
    notifyListeners();
    try {
      final Ubicacion? ubicacion = await _ubicacion(pedirPermiso);
      if (ubicacion == null) {
        respuesta = const MisionesRespuesta(
          estado: EstadoMisiones.sinUbicacionPrecisa,
          mensaje:
              'Para ver misiones necesitamos tu ubicación. Prendé el GPS, tocá '
              '«Reintentar» y dale permiso a la app.',
        );
        conError = false;
        _ultimo = DateTime.now(); // no se insiste al volver a la app
      } else {
        respuesta = await _deps.loadMisiones(ubicacion);
        conError = false;
        _ultimo = DateTime.now();
        final local = respuesta.local;
        if (cantidad > 0 && local != null) {
          _deps.registrarEvento('mision.mostrada', {
            'local_id': local.id,
            'cantidad': cantidad,
          });
        }
      }
    } on Object {
      conError = true;
    }
    cargando = false;
    if (!_cerrado) notifyListeners();
  }

  bool _cerrado = false;

  @override
  void dispose() {
    _cerrado = true;
    super.dispose();
  }

  Future<Ubicacion?> _ubicacion(bool pedirPermiso) async {
    try {
      final silenciosa = _deps.obtenerUbicacionSinPedir;
      return await (pedirPermiso || silenciosa == null
          ? _deps.obtenerUbicacion()
          : silenciosa());
    } on Object {
      return null;
    }
  }

  /// Se abrió la pestaña Misiones (métrica: qué tanto se mira).
  void abrioPestana() {
    final local = respuesta.local;
    if (local == null) return;
    _deps.registrarEvento('mision.abierta', {
      'local_id': local.id,
      'cantidad': cantidad,
    });
  }

  void cerrarAviso() {
    _avisoCerradoDe = respuesta.local?.id;
    notifyListeners();
  }

  /// Ya se cumplió o se contestó: sale de la lista sin volver a pedirla.
  void quitar(String misionId) {
    respuesta = respuesta.sin(misionId);
    notifyListeners();
  }
}
