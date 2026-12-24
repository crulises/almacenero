import 'package:flutter/foundation.dart';
import 'package:flutter/widgets.dart' show Widget;

import 'data/app_info.dart';
import 'data/flags_grafico.dart';
import 'data/local_repository.dart';
import 'data/location_service.dart';
import 'data/price_repository.dart';
import 'data/product_repository.dart';
import 'data/recientes.dart';
import 'data/sugerencia_repository.dart';
import 'data/user_repository.dart';
import 'domain/acontecimiento.dart';
import 'domain/mision.dart';
import 'ui/scan_screen.dart';

/// Lo que las pantallas necesitan del backend, como funciones. Así los tests
/// reemplazan solo lo que les importa, sin armar una red falsa.
Future<void> _sinInvitacion(String codigo) async {}

Future<void> _sinEnlaces(Uri url) async {}

Future<InfoApp> _infoDePrueba() async =>
    const InfoApp(build: BuildInfo.actual, apiUrl: '-', ips: [], servidor: '-');

Future<SugerenciaEnviada> _sinSugerir({
  required String ean,
  required Map<String, Object?> cambios,
  String? motivo,
}) async => SugerenciaEnviada(id: '-', tipo: 'correccion', estado: 'pendiente');

Future<String> _sinCambiarAlias(String alias) async => alias;

Future<List<Estandar>> _sinEstandares() async => const [];

void _sinEventos(String tipo, [Map<String, Object?> datos = const {}]) {}

Future<void> _sinVaciar() async {}

Future<List<Reciente>> _sinRecientes() async => const [];

Future<void> _sinGuardar(Reciente reciente) async {}

Future<Reciente?> _sinRefrescar(Reciente reciente) async => null;

Future<List<LocalDelProducto>> _sinLocalesDelProducto(
  String ean, {
  Ubicacion? ubicacion,
}) async => const [];

Future<List<PrecioHistorial>> _sinHistorialLocal(
  String ean,
  String localId,
) async => const [];

Future<List<Acontecimiento>> _sinAcontecimientos(String ean) async => const [];

Future<FlagsGrafico> _sinFlags() async => FlagsGrafico.apagados;

Future<void> _sinGoogle() async {}

Future<void> _sinEntrarGoogle({String? codigoInvitacion}) async {}

Future<bool> _noOculto() async => false;

Future<MisionesRespuesta> _sinMisiones(Ubicacion ubicacion) async =>
    MisionesRespuesta.sinDatos;

Future<void> _sinResponder(String misionId, RespuestaMision respuesta) async {}

Future<PrecioCargado> _sinPrecio({
  required String ean,
  required String localId,
  required Ubicacion ubicacion,
  String? misionId,
  String? precio,
}) async => const PrecioCargado(precioId: '-', karma: 0);

Future<int> _sinConfirmar({
  required String precioId,
  required Ubicacion ubicacion,
}) async => 0;

Future<PrecioCargado> _sinCorregir({
  required String ean,
  required String localId,
  required String precio,
  required Ubicacion ubicacion,
  required String corrigePrecioId,
}) async => const PrecioCargado(precioId: '-', karma: 0);

Future<PrecioCargado> _sinDesviado({
  required String ean,
  required String localId,
  required String precio,
  required Ubicacion ubicacion,
  String? misionId,
  String? corrigePrecioId,
}) async => const PrecioCargado(precioId: '-', karma: 0);

Widget _escaner() => const ScanScreen();

class AppDeps {
  const AppDeps({
    this.pantallaEscaneo = _escaner,
    this.loadLocalesDelProducto = _sinLocalesDelProducto,
    this.loadHistorialLocal = _sinHistorialLocal,
    this.loadAcontecimientos = _sinAcontecimientos,
    this.loadFlagsGrafico = _sinFlags,
    this.obtenerUbicacionSinPedir,
    this.loadMisiones = _sinMisiones,
    this.responderMision = _sinResponder,
    this.sigueIgual = _sinPrecio,
    this.cargarPrecioDeMision = _sinPrecio,
    this.confirmarPrecio = _sinConfirmar,
    this.corregirPrecio = _sinCorregir,
    this.cargarPrecioDesviado = _sinDesviado,
    this.leerRecientes = _sinRecientes,
    this.guardarReciente = _sinGuardar,
    this.refrescarReciente = _sinRefrescar,
    this.registrarEvento = _sinEventos,
    this.vaciarEventos = _sinVaciar,
    this.sugerir = _sinSugerir,
    this.cambiarAlias = _sinCambiarAlias,
    this.loadEstandares = _sinEstandares,
    this.guardarInvitacion = _sinInvitacion,
    this.ligarConGoogle = _sinGoogle,
    this.entrarConGoogle = _sinEntrarGoogle,
    this.descartarGooglePendiente = _sinDescartar,
    this.leerAvisoLigarOculto = _noOculto,
    this.ocultarAvisoLigar = _sinGoogle,
    this.loadInfoApp = _infoDePrueba,
    this.abrirEnlace = _sinEnlaces,
    this.cuentaBaja,
    this.despertando,
    this.verificarCada,
    required this.loadMe,
    required this.loadProducto,
    required this.obtenerUbicacion,
    required this.abrirAjustes,
    required this.loadLocalesCerca,
    required this.crearLocal,
    required this.cargarPrecio,
    required this.loadHistorial,
    required this.loadVigentes,
  });

  /// Anota un evento de producto (`producto.escaneado`, `app.abierta`). Síncrono y que
  /// nunca falla: la cola los manda aparte (docs/04 §11.2). En los tests no hace nada.
  final void Function(String tipo, [Map<String, Object?> datos])
  registrarEvento;

  /// Manda ya los eventos pendientes (al irse la app a segundo plano). Nunca lanza.
  final Future<void> Function() vaciarEventos;

  /// Guarda el código de invitación que el usuario escribió (primer arranque).
  final Future<void> Function(String codigo) guardarInvitacion;

  /// Cuentas ligables (corte 21). Liga la cuenta actual a un Google (la misma cuenta, con
  /// identidad); lanza `GoogleCancelado` / `GoogleYaLigado` (ver `AuthRepository`).
  final Future<void> Function() ligarConGoogle;

  /// Abre sesión con una cuenta ya ligada (reinstalación u otro celular). Con
  /// `codigoInvitacion` reintenta un Google nuevo que exigió invitación.
  final Future<void> Function({String? codigoInvitacion}) entrarConGoogle;

  /// «Volver» tras tocar «Iniciar sesión con Google» y que se pidiera el código: olvida el
  /// Google pendiente (el PIN vuelve al alta anónima).
  final void Function() descartarGooglePendiente;

  /// «Luego» de la tarjeta «Protegé tu cuenta»: se recuerda en el celular unos días.
  final Future<bool> Function() leerAvisoLigarOculto;
  final Future<void> Function() ocultarAvisoLigar;

  /// Abre un enlace en el navegador (pantalla «Acerca de»).
  final Future<void> Function(Uri url) abrirEnlace;

  /// Versión, servidor e IP del celular, para la pantalla «Acerca de».
  final Future<InfoApp> Function() loadInfoApp;

  /// Pasa a `true` cuando el backend avisa que la cuenta fue dada de baja, desde
  /// cualquier pantalla: la app entera se reemplaza por la pantalla de baja.
  final ValueListenable<bool>? cuentaBaja;

  /// `true` cuando un pedido tarda más de lo normal (el backend arranca en frío):
  /// la app muestra «Despertando servidor…» sobre cualquier pantalla.
  final ValueListenable<bool>? despertando;

  /// Cada cuánto la app consulta `/me` mientras está abierta, para enterarse de una
  /// baja (o un cambio de escalón) sin que la persona toque nada. `null` = no consulta
  /// (los tests).
  final Duration? verificarCada;

  /// Propone una corrección o un alta del catálogo (solo moderadores).
  final Future<SugerenciaEnviada> Function({
    required String ean,
    required Map<String, Object?> cambios,
    String? motivo,
  })
  sugerir;

  /// Cambia el alias propio; devuelve el que quedó guardado. Lanza `ApiException` si el
  /// servidor lo rechaza (en uso, reservado, tope diario…).
  final Future<String> Function(String alias) cambiarAlias;

  /// Los estándares de carga (ayuda para quien sugiere).
  final Future<List<Estandar>> Function() loadEstandares;
  final Future<Me> Function() loadMe;
  final Future<Producto> Function(String ean) loadProducto;
  final Future<Ubicacion> Function() obtenerUbicacion;
  final Future<void> Function() abrirAjustes;
  final Future<List<Local>> Function(Ubicacion ubicacion) loadLocalesCerca;
  final Future<Local> Function({
    required String nombre,
    String? direccion,
    required Ubicacion ubicacion,
  })
  crearLocal;
  final Future<PrecioCargado> Function({
    required String ean,
    required String localId,
    required String precio,
    required Ubicacion ubicacion,
  })
  cargarPrecio;
  final Future<List<PrecioHistorial>> Function(String ean) loadHistorial;

  /// La ubicación sin pedir permiso (falla si no se dio). La usa la app sola, al abrir, para ver
  /// si hay misiones: consultar precios nunca tiene que abrir el diálogo del GPS. Si es `null`
  /// (tests) se usa [obtenerUbicacion].
  final Future<Ubicacion> Function()? obtenerUbicacionSinPedir;

  /// Misiones por refrescar (parte B): las del local donde está la persona, contestar una que
  /// no se cumple, «Sigue igual» (repite el último precio) y cargar un precio que cumple una
  /// misión. Los tests ponen las suyas; por defecto no hay misiones.
  final Future<MisionesRespuesta> Function(Ubicacion ubicacion) loadMisiones;
  final Future<void> Function(String misionId, RespuestaMision respuesta)
  responderMision;
  final Future<PrecioCargado> Function({
    required String ean,
    required String localId,
    required Ubicacion ubicacion,
    String? misionId,
    String? precio,
  })
  sigueIgual;

  /// Igual que [cargarPrecio], pero cumple la misión [misionId].
  final Future<PrecioCargado> Function({
    required String ean,
    required String localId,
    required Ubicacion ubicacion,
    String? misionId,
    String? precio,
  })
  cargarPrecioDeMision;

  /// «Sí»: el precio está bien. Devuelve el karma sumado.
  final Future<int> Function({
    required String precioId,
    required Ubicacion ubicacion,
  })
  confirmarPrecio;

  /// «No»: igual que [cargarPrecio], reemplazando el precio que se vio mal.
  final Future<PrecioCargado> Function({
    required String ean,
    required String localId,
    required String precio,
    required Ubicacion ubicacion,
    required String corrigePrecioId,
  })
  corregirPrecio;

  /// La carga que la persona confirmó tras el aviso por desvío.
  final Future<PrecioCargado> Function({
    required String ean,
    required String localId,
    required String precio,
    required Ubicacion ubicacion,
    String? misionId,
    String? corrigePrecioId,
  })
  cargarPrecioDesviado;

  /// Historial del producto en la pantalla «historial por local» (corte 22): los locales
  /// entre los que elegir y los precios de uno.
  final Future<List<LocalDelProducto>> Function(
    String ean, {
    Ubicacion? ubicacion,
  })
  loadLocalesDelProducto;
  final Future<List<PrecioHistorial>> Function(String ean, String localId)
  loadHistorialLocal;

  /// Los acontecimientos de un producto, para las líneas del gráfico del historial.
  final Future<List<Acontecimiento>> Function(String ean) loadAcontecimientos;

  /// Qué partes del gráfico del historial están encendidas (se prenden desde el panel).
  final Future<FlagsGrafico> Function() loadFlagsGrafico;
  final Future<List<PrecioVigente>> Function(
    String ean, {
    Ubicacion? ubicacion,
    bool referencia,
  })
  loadVigentes;

  /// La pantalla que lee el código de barras: vuelve con el EAN (`pop`) o con nada si se
  /// cancela. Los tests ponen una de mentira (no hay cámara).
  final Widget Function() pantallaEscaneo;

  /// Recientes (corte 20): lo guardado en el celular, anotar una consulta y refrescar una
  /// con red. Ninguna lanza: sin red se ve lo guardado.
  final Future<List<Reciente>> Function() leerRecientes;
  final Future<void> Function(Reciente reciente) guardarReciente;
  final Future<Reciente?> Function(Reciente reciente) refrescarReciente;
}

void _sinDescartar() {}
