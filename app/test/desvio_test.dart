import 'package:almacenero/app_deps.dart';
import 'package:almacenero/data/api_client.dart';
import 'package:almacenero/data/local_repository.dart';
import 'package:almacenero/data/location_service.dart';
import 'package:almacenero/data/price_repository.dart';
import 'package:almacenero/data/product_repository.dart';
import 'package:almacenero/data/user_repository.dart';
import 'package:almacenero/ui/price_screen.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

const _aceite = Producto(id: 'p1', ean: '7790070411112', nombre: 'Aceite');
const _aca = Ubicacion(lat: -34.6, lng: -58.4, precisionM: 12);

void main() {
  final llamadas = <String>[];
  setUp(llamadas.clear);

  AppDeps deps() => AppDeps(
    loadMe: () async =>
        const Me(id: 'u1', alias: 'anon', karma: 0, ligada: true),
    loadProducto: (_) async => _aceite,
    obtenerUbicacion: () async => _aca,
    loadVigentes: (_, {ubicacion, referencia = false}) async => const [],
    loadHistorial: (_) async => const [],
    loadLocalesCerca: (_) async => const [
      Local(id: 'a', nombre: 'Local a', verificado: true, distanciaM: 40),
    ],
    abrirAjustes: () async {},
    guardarInvitacion: (_) async {},
    crearLocal: ({required nombre, direccion, required ubicacion}) =>
        throw UnimplementedError(),
    cargarPrecio:
        ({
          required ean,
          required localId,
          required precio,
          required ubicacion,
        }) async {
          llamadas.add('carga:$precio');
          throw ApiException(
            'x',
            statusCode: 422,
            detail: {'codigo': 'precio_desviado', 'anterior': '1200.00'},
          );
        },
    cargarPrecioDesviado:
        ({
          required ean,
          required localId,
          required precio,
          required ubicacion,
          misionId,
          corrigePrecioId,
        }) async {
          llamadas.add('confirmada:$precio');
          return const PrecioCargado(precioId: 'n', karma: 1);
        },
  );

  Future<void> cargar(WidgetTester tester) async {
    await tester.pumpWidget(
      MaterialApp(
        home: PriceScreen(producto: _aceite, deps: deps()),
      ),
    );
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField), '12000');
    await tester.tap(find.widgetWithText(FilledButton, 'Cargar precio'));
    await tester.pumpAndSettle();
  }

  testWidgets('pregunta mostrando los dos precios', (tester) async {
    await cargar(tester);
    expect(find.textContaining('12.000'), findsWidgets);
    expect(find.textContaining('1.200'), findsOneWidget);
    expect(find.text('Sí, guardar'), findsOneWidget);
  });

  testWidgets('«Corregir» no guarda y deja editar', (tester) async {
    await cargar(tester);
    await tester.tap(find.text('Corregir'));
    await tester.pumpAndSettle();
    expect(llamadas, ['carga:12000.00']);
    expect(tester.widget<TextField>(find.byType(TextField)).enabled, isTrue);
  });

  testWidgets('«Sí, guardar» manda la carga confirmada', (tester) async {
    await cargar(tester);
    await tester.tap(find.text('Sí, guardar'));
    await tester.pumpAndSettle();
    expect(llamadas, ['carga:12000.00', 'confirmada:12000.00']);
  });
}
