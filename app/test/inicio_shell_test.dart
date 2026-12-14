import 'package:almacenero/app_deps.dart';
import 'package:almacenero/data/location_service.dart';
import 'package:almacenero/data/user_repository.dart';
import 'package:almacenero/domain/mision.dart';
import 'package:almacenero/main.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

const _u = Ubicacion(lat: -34.6, lng: -58.4, precisionM: 10);

Mision _m(String id, String nombre) => Mision(
  id: id,
  ean: '77900700000$id',
  nombre: nombre,
  tipo: TipoMision.sinPrecio,
  motivo: 'Nadie lo cargó acá todavía',
  karma: 5,
);

MisionesRespuesta _ok(int n) => MisionesRespuesta(
  estado: EstadoMisiones.ok,
  mensaje: '',
  local: const LocalMision(id: 'l1', nombre: 'Día Sur'),
  misiones: [for (var i = 1; i <= n; i++) _m('$i', 'Producto $i')],
);

class _Mundo {
  Future<MisionesRespuesta> Function() misiones = () async => _ok(3);
  Future<Ubicacion> Function() ubicacion = () async => _u;
  int pedidos = 0;
  final eventos = <String>[];

  /// Para probar que al abrir NO se pide permiso de ubicación: si `sinPedir` está en `null`
  /// se usa `ubicacion` para todo (como antes).
  Future<Ubicacion> Function()? sinPedir;
  int ubicacionesSinPedir = 0;
  int ubicacionesPidiendo = 0;

  AppDeps deps() => AppDeps(
    loadMe: () async =>
        const Me(id: 'u1', alias: 'anon', karma: 0, ligada: true),
    obtenerUbicacion: () {
      ubicacionesPidiendo++;
      return ubicacion();
    },
    obtenerUbicacionSinPedir: sinPedir == null
        ? null
        : () {
            ubicacionesSinPedir++;
            return sinPedir!();
          },
    loadMisiones: (_) {
      pedidos++;
      return misiones();
    },
    registrarEvento: (tipo, [datos = const {}]) => eventos.add(tipo),
    guardarInvitacion: (_) async {},
    loadProducto: (_) => throw UnimplementedError(),
    abrirAjustes: () async {},
    loadLocalesCerca: (_) => throw UnimplementedError(),
    crearLocal: ({required nombre, direccion, required ubicacion}) =>
        throw UnimplementedError(),
    loadHistorial: (_) => throw UnimplementedError(),
    loadVigentes: (_, {ubicacion, referencia = false}) =>
        throw UnimplementedError(),
    cargarPrecio: ({
      required ean,
      required localId,
      required precio,
      required ubicacion,
    }) => throw UnimplementedError(),
  );
}

void main() {
  late _Mundo m;
  setUp(() => m = _Mundo());

  Future<void> abrir(WidgetTester tester) async {
    await tester.pumpWidget(AlmaceneroApp(deps: m.deps()));
    await tester.pumpAndSettle();
  }

  Finder enBarra(Finder f) =>
      find.descendant(of: find.byType(NavigationBar), matching: f);

  testWidgets('globito con la cantidad cuando hay misiones', (tester) async {
    await abrir(tester);
    expect(enBarra(find.text('Misiones')), findsOneWidget);
    expect(enBarra(find.text('3')), findsOneWidget);
  });

  testWidgets('sin globito fuera de un local', (tester) async {
    m.misiones = () async => MisionesRespuesta.sinDatos;
    await abrir(tester);
    expect(tester.widget<Badge>(find.byType(Badge)).isLabelVisible, false);
    expect(find.textContaining('Estás en'), findsNothing);
  });

  testWidgets('el aviso del inicio nombra el local y se cierra', (
    tester,
  ) async {
    await abrir(tester);
    expect(find.text('Estás en Día Sur · 3 misiones'), findsOneWidget);
    await tester.tap(find.byTooltip('Cerrar aviso'));
    await tester.pumpAndSettle();
    expect(find.textContaining('Estás en Día Sur'), findsNothing);
  });

  testWidgets('la pestaña Misiones muestra las misiones y lo registra', (
    tester,
  ) async {
    await abrir(tester);
    expect(m.eventos, contains('mision.mostrada'));
    await tester.tap(enBarra(find.text('Misiones')));
    await tester.pumpAndSettle();
    expect(find.text('Producto 1'), findsOneWidget);
    expect(m.eventos, contains('mision.abierta'));
    await tester.tap(enBarra(find.text('Inicio')));
    await tester.pumpAndSettle();
    expect(find.text('Escanear código'), findsOneWidget);
  });

  testWidgets('un error de red no rompe el inicio', (tester) async {
    m.misiones = () async => throw Exception('sin red');
    await abrir(tester);
    expect(find.text('Escanear código'), findsOneWidget);
    expect(tester.widget<Badge>(find.byType(Badge)).isLabelVisible, false);
  });

  testWidgets('sin ubicación no se piden misiones', (tester) async {
    m.ubicacion = () async =>
        throw const UbicacionException(UbicacionError.servicioApagado);
    await abrir(tester);
    expect(m.pedidos, 0);
    expect(find.text('Escanear código'), findsOneWidget);
  });

  group('ubicación', () {
    testWidgets('al abrir no pide permiso: lee la ubicación sin preguntar', (
      tester,
    ) async {
      m.sinPedir = () async => _u;
      await abrir(tester);
      expect(m.ubicacionesSinPedir, 1);
      expect(m.ubicacionesPidiendo, 0);
      expect(m.pedidos, 1);
    });

    testWidgets('sin permiso la pestaña lo explica y «Reintentar» sí lo pide', (
      tester,
    ) async {
      m.sinPedir = () async =>
          throw const UbicacionException(UbicacionError.permisoDenegado);
      await abrir(tester);
      await tester.tap(enBarra(find.text('Misiones')));
      await tester.pumpAndSettle();
      expect(find.textContaining('necesitamos tu ubicación'), findsOneWidget);
      expect(m.ubicacionesPidiendo, 0);

      await tester.tap(find.text('Reintentar'));
      await tester.pumpAndSettle();
      expect(m.ubicacionesPidiendo, 1); // acá sí: lo tocó la persona
      expect(find.text('Producto 1'), findsOneWidget);
    });

    testWidgets('si falla la ubicación no se insiste al volver a la app', (
      tester,
    ) async {
      m.sinPedir = () async =>
          throw const UbicacionException(UbicacionError.permisoDenegado);
      await abrir(tester);
      for (final e in [
        AppLifecycleState.inactive,
        AppLifecycleState.hidden,
        AppLifecycleState.paused,
        AppLifecycleState.hidden,
        AppLifecycleState.inactive,
        AppLifecycleState.resumed,
      ]) {
        tester.binding.handleAppLifecycleStateChanged(e);
      }
      await tester.pumpAndSettle();
      expect(m.ubicacionesSinPedir, 1);
    });
  });
}
