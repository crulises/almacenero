import 'package:almacenero/app_deps.dart';
import 'package:almacenero/data/api_client.dart';
import 'package:almacenero/data/location_service.dart';
import 'package:almacenero/data/price_repository.dart';
import 'package:almacenero/data/product_repository.dart';
import 'package:almacenero/data/user_repository.dart';
import 'package:almacenero/ui/product_screen.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

const _aceite = Producto(
  id: 'p1',
  ean: '7790070411112',
  nombre: 'Aceite de girasol',
);
const _aca = Ubicacion(lat: -34.6, lng: -58.4, precisionM: 12);

PrecioVigente _precio(
  String local, {
  String frescura = 'verde',
  int dias = 0,
  double? distanciaM = 40,
  bool vencido = false,
}) => PrecioVigente(
  localId: local,
  localNombre: 'Local $local',
  localVerificado: true,
  lat: -34.6,
  lng: -58.4,
  precio: '900.00',
  fecha: DateTime.now().subtract(Duration(days: dias)),
  edadDias: dias,
  frescura: frescura,
  vencido: vencido,
  distanciaM: distanciaM,
);

class _Mundo {
  List<PrecioVigente> precios = [];
  Object? errorAlEnviar;
  final llamadas = <String>[];
  int vigentesPedidos = 0;
  bool sinUbicacion = false;

  AppDeps deps() => AppDeps(
    loadMe: () async =>
        const Me(id: 'u1', alias: 'anon', karma: 0, ligada: true),
    loadProducto: (_) async => _aceite,
    obtenerUbicacion: () async {
      if (sinUbicacion) {
        throw const UbicacionException(UbicacionError.servicioApagado);
      }
      return _aca;
    },
    loadVigentes: (_, {ubicacion, referencia = false}) async {
      vigentesPedidos++;
      return precios;
    },
    loadHistorial: (_) async => const [],
    sigueIgual:
        ({
          required ean,
          required localId,
          required ubicacion,
          misionId,
          precio,
        }) async {
          llamadas.add('sigue:$ean:$localId:${misionId ?? '-'}');
          final e = errorAlEnviar;
          if (e != null) throw e;
          return const PrecioCargado(precioId: 'p', karma: 3, karmaSumado: 1);
        },
    abrirAjustes: () async {},
    guardarInvitacion: (_) async {},
    loadLocalesCerca: (_) => throw UnimplementedError(),
    crearLocal: ({required nombre, direccion, required ubicacion}) =>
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
    // Pantalla alta: que entren todas las filas sin scrollear.
    tester.view.physicalSize = const Size(800, 3000);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(
      MaterialApp(
        home: ProductScreen(ean: _aceite.ean, deps: m.deps()),
      ),
    );
    await tester.pumpAndSettle();
  }

  testWidgets('aparece en amarillo y rojo, no en verde', (tester) async {
    m.precios = [
      _precio('a', frescura: 'verde'),
      _precio('b', frescura: 'amarillo', dias: 10),
      _precio('c', frescura: 'rojo', dias: 30),
    ];
    await abrir(tester);
    expect(find.text('¿Sigue igual?'), findsNWidgets(2));
  });

  testWidgets('no aparece si el local está lejos o no hay ubicación', (
    tester,
  ) async {
    m.precios = [_precio('a', frescura: 'rojo', dias: 30, distanciaM: 20000)];
    await abrir(tester);
    expect(find.text('¿Sigue igual?'), findsNothing);

    m.sinUbicacion = true;
    m.precios = [_precio('a', frescura: 'rojo', dias: 30, distanciaM: null)];
    await abrir(tester);
    expect(find.text('¿Sigue igual?'), findsNothing);
  });

  testWidgets('al tocarlo repite el precio del local, recarga y avisa', (
    tester,
  ) async {
    m.precios = [_precio('b', frescura: 'rojo', dias: 30)];
    await abrir(tester);
    final antes = m.vigentesPedidos;
    await tester.tap(find.text('¿Sigue igual?'));
    await tester.pumpAndSettle();
    expect(m.llamadas, ['sigue:7790070411112:b:-']);
    expect(m.vigentesPedidos, greaterThan(antes));
    expect(find.textContaining('+1 karma'), findsOneWidget);
  });

  testWidgets('si el servidor lo rechaza por distancia lo explica', (
    tester,
  ) async {
    m.errorAlEnviar = ApiException(
      'x',
      statusCode: 403,
      detail: {'codigo': 'fuera_de_rango', 'distancia_m': 400},
    );
    m.precios = [_precio('b', frescura: 'rojo', dias: 30)];
    await abrir(tester);
    await tester.tap(find.text('¿Sigue igual?'));
    await tester.pumpAndSettle();
    expect(find.textContaining('Acercate'), findsOneWidget);
  });

  testWidgets('un 422 del servidor se muestra con su mensaje', (tester) async {
    m.errorAlEnviar = ApiException(
      'x',
      statusCode: 422,
      detail: {
        'codigo': 'ya_esta_fresco',
        'mensaje': 'ese precio es reciente: todavía no hace falta renovarlo',
      },
    );
    m.precios = [_precio('b', frescura: 'amarillo', dias: 10)];
    await abrir(tester);
    await tester.tap(find.text('¿Sigue igual?'));
    await tester.pumpAndSettle();
    expect(find.textContaining('ese precio es reciente'), findsOneWidget);
  });
}
