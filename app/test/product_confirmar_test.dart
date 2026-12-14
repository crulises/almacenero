import 'package:almacenero/app_deps.dart';
import 'package:almacenero/data/api_client.dart';
import 'package:almacenero/data/local_repository.dart';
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

PrecioVigente _precio({
  int confirmaciones = 0,
  bool esMio = false,
  bool yaVoto = false,
  double? distanciaM = 40,
  String frescura = 'verde',
}) => PrecioVigente(
  localId: 'a',
  localNombre: 'Local a',
  localVerificado: true,
  lat: -34.6,
  lng: -58.4,
  precio: '900.00',
  fecha: DateTime.now(),
  edadDias: 0,
  frescura: frescura,
  vencido: false,
  distanciaM: distanciaM,
  precioId: 'pr1',
  confirmaciones: confirmaciones,
  esMio: esMio,
  yaVoto: yaVoto,
);

class _Mundo {
  List<PrecioVigente> precios = [];
  Object? errorAlConfirmar;
  final llamadas = <String>[];
  int vigentesPedidos = 0;

  AppDeps deps() => AppDeps(
    loadMe: () async =>
        const Me(id: 'u1', alias: 'anon', karma: 0, ligada: true),
    loadProducto: (_) async => _aceite,
    obtenerUbicacion: () async => _aca,
    loadVigentes: (_, {ubicacion, referencia = false}) async {
      vigentesPedidos++;
      return precios;
    },
    loadHistorial: (_) async => const [],
    confirmarPrecio: ({required precioId, required ubicacion}) async {
      llamadas.add('confirma:$precioId');
      final e = errorAlConfirmar;
      if (e != null) throw e;
      return 1;
    },
    corregirPrecio:
        ({
          required ean,
          required localId,
          required precio,
          required ubicacion,
          required corrigePrecioId,
        }) async {
          llamadas.add('corrige:$localId:$precio:$corrigePrecioId');
          return const PrecioCargado(precioId: 'n', karma: 2, karmaSumado: 1);
        },
    abrirAjustes: () async {},
    guardarInvitacion: (_) async {},
    loadLocalesCerca: (_) async => const [
      Local(id: 'a', nombre: 'Local a', verificado: true, distanciaM: 40),
    ],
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

  testWidgets('sin confirmaciones no dice nada; con ellas, cuántas', (
    tester,
  ) async {
    m.precios = [_precio()];
    await abrir(tester);
    expect(find.textContaining('Confirmado por'), findsNothing);

    m.precios = [_precio(confirmaciones: 1)];
    await tester.pumpWidget(const SizedBox());
    await abrir(tester);
    expect(find.textContaining('Confirmado por 1 persona'), findsOneWidget);

    m.precios = [_precio(confirmaciones: 3)];
    await tester.pumpWidget(const SizedBox());
    await abrir(tester);
    expect(find.textContaining('Confirmado por 3 personas'), findsOneWidget);
  });

  testWidgets('«¿Está bien?» solo cerca, sobre lo ajeno y sin voto previo', (
    tester,
  ) async {
    m.precios = [_precio()];
    await abrir(tester);
    expect(find.text('¿Está bien?'), findsOneWidget);

    for (final p in [
      _precio(esMio: true),
      _precio(yaVoto: true),
      _precio(distanciaM: 20000),
    ]) {
      m.precios = [p];
      await tester.pumpWidget(const SizedBox());
      await abrir(tester);
      expect(find.text('¿Está bien?'), findsNothing);
    }
  });

  testWidgets(
    'sobre un precio viejo ajeno va «¿Está bien?» y no «¿Sigue igual?»',
    (tester) async {
      m.precios = [_precio(frescura: 'rojo')];
      await abrir(tester);
      expect(find.text('¿Está bien?'), findsOneWidget);
      expect(find.text('¿Sigue igual?'), findsNothing);
    },
  );

  testWidgets('«Sí» confirma, recarga y avisa', (tester) async {
    m.precios = [_precio()];
    await abrir(tester);
    final antes = m.vigentesPedidos;
    await tester.tap(find.text('Sí'));
    await tester.pumpAndSettle();
    expect(m.llamadas, ['confirma:pr1']);
    expect(m.vigentesPedidos, greaterThan(antes));
    expect(find.textContaining('+1 karma'), findsOneWidget);
  });

  testWidgets('si el precio ya cambió lo explica y recarga', (tester) async {
    m.errorAlConfirmar = ApiException(
      'x',
      statusCode: 409,
      detail: {
        'codigo': 'precio_cambio',
        'mensaje': 'ese precio ya cambió: mirá el nuevo antes de responder',
      },
    );
    m.precios = [_precio()];
    await abrir(tester);
    final antes = m.vigentesPedidos;
    await tester.tap(find.text('Sí'));
    await tester.pumpAndSettle();
    expect(find.textContaining('ese precio ya cambió'), findsOneWidget);
    expect(m.vigentesPedidos, greaterThan(antes));
  });

  testWidgets('«No» pide el precio y lo manda como corrección', (tester) async {
    m.precios = [_precio()];
    await abrir(tester);
    await tester.tap(find.text('No'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField), '1234,50');
    await tester.tap(find.widgetWithText(FilledButton, 'Cargar precio'));
    await tester.pumpAndSettle();
    expect(m.llamadas, ['corrige:a:1234.50:pr1']);
  });
}
