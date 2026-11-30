import 'package:almacenero/data/price_repository.dart';
import 'package:almacenero/ui/grafico_historial.dart';
import 'package:almacenero/ui/grafico_precios.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

PrecioHistorial _p(String precio, DateTime fecha) => PrecioHistorial(
  id: '$precio-${fecha.toIso8601String()}',
  localId: 'l1',
  localNombre: 'Local',
  precio: precio,
  fecha: fecha,
);

final _ahora = DateTime(2026, 11, 29, 10);

Future<void> _montar(
  WidgetTester tester,
  List<PrecioHistorial> precios, {
  List<MarcaGrafico> marcas = const [],
  bool zoom = true,
  bool promedios = true,
}) => tester.pumpWidget(
  MaterialApp(
    home: Scaffold(
      body: SizedBox(
        height: 330,
        child: GraficoHistorial(
          precios: precios,
          marcas: marcas,
          ahora: _ahora,
          zoomActivo: zoom,
          promediosActivo: promedios,
        ),
      ),
    ),
  ),
);

Finder _ficha(String rotulo, String texto) =>
    find.byKey(ValueKey('ficha-$rotulo-$texto'));

String _leyenda(WidgetTester tester) =>
    tester.widget<Text>(find.byKey(const ValueKey('leyenda-grafico'))).data!;

void main() {
  final varios = [
    _p('900.00', DateTime(2025, 3, 2, 12)),
    _p('1000.00', DateTime(2025, 3, 20, 12)),
    _p('1100.00', DateTime(2026, 6, 5, 12)),
    _p('1300.00', DateTime(2026, 11, 20, 12)),
  ];

  testWidgets('por defecto: Todo y precios sueltos, como siempre', (
    tester,
  ) async {
    await _montar(tester, varios);

    expect(tester.takeException(), isNull);
    expect(_leyenda(tester), 'Precios sueltos · 4 entre 02/03/25 y 20/11/26');
    expect(find.text('\$ 1.300'), findsOneWidget);
    expect(find.text('\$ 900'), findsOneWidget);
  });

  testWidgets('la persona elige promedio: la leyenda dice qué se promedia', (
    tester,
  ) async {
    await _montar(tester, varios);

    await tester.tap(_ficha('Ver', 'Por mes'));
    await tester.pump();
    expect(_leyenda(tester), 'Promedio simple por mes · 4 precios');

    await tester.tap(_ficha('Ver', 'Por año'));
    await tester.pump();
    expect(_leyenda(tester), 'Promedio simple por año · 4 precios');

    await tester.tap(_ficha('Ver', 'Precios'));
    await tester.pump();
    expect(_leyenda(tester), startsWith('Precios sueltos'));
    expect(tester.takeException(), isNull);
  });

  testWidgets('un rango sin precios no deja el gráfico vacío: dice el último', (
    tester,
  ) async {
    await _montar(tester, varios);

    await tester.tap(_ficha('Rango', 'Semana'));
    await tester.pump();

    expect(find.byType(GraficoPrecios), findsNothing);
    expect(_leyenda(tester), 'Sin precios en este rango');
    expect(find.text('Último precio: \$ 1.300,00 el 20/11/26'), findsOneWidget);
    expect(tester.takeException(), isNull);

    await tester.tap(_ficha('Rango', 'Todo'));
    await tester.pump();
    expect(find.byType(GraficoPrecios), findsOneWidget);
  });

  testWidgets('el rango Año deja afuera lo anterior', (tester) async {
    await _montar(tester, varios);

    await tester.tap(_ficha('Rango', 'Año'));
    await tester.pump();

    // Desde el 29/11/25: quedan el de junio y el de noviembre de 2026.
    expect(_leyenda(tester), startsWith('Precios sueltos · 2 entre '));
  });

  testWidgets('las marcas fuera del rango visible no se dibujan', (
    tester,
  ) async {
    final vieja = MarcaGrafico(fecha: DateTime(2025, 3, 10), texto: 'vieja');
    final nueva = MarcaGrafico(fecha: DateTime(2026, 8, 1), texto: 'nueva');
    await _montar(tester, varios, marcas: [vieja, nueva]);
    expect(find.byKey(const ValueKey('marca-2025-03-10')), findsOneWidget);
    expect(find.byKey(const ValueKey('marca-2026-08-01')), findsOneWidget);

    await tester.tap(_ficha('Rango', 'Año'));
    await tester.pump();

    expect(find.byKey(const ValueKey('marca-2025-03-10')), findsNothing);
    expect(find.byKey(const ValueKey('marca-2026-08-01')), findsOneWidget);
  });

  testWidgets('tocar un promedio dice período, cantidad, mínimo y máximo', (
    tester,
  ) async {
    await _montar(tester, [
      _p('1000.00', DateTime(2026, 11, 10, 12)),
      _p('1200.00', DateTime(2026, 11, 20, 12)),
    ]);
    await tester.tap(_ficha('Ver', 'Por mes'));
    await tester.pump();

    // Un solo punto, en el medio del área (izquierda 64, derecha 16, arriba 12, abajo 24).
    final area = find.byKey(const ValueKey('area-grafico'));
    final tam = tester.getSize(area);
    await tester.tapAt(
      tester.getTopLeft(area) +
          Offset(64 + (tam.width - 80) / 2, 12 + (tam.height - 36) / 2),
    );
    await tester.pump();

    expect(find.byKey(const ValueKey('punto-tocado')), findsOneWidget);
    expect(
      find.text(
        'nov 2026 · promedio \$ 1.100,00\n2 precios · mín \$ 1.000 · máx \$ 1.200',
      ),
      findsOneWidget,
    );
  });

  testWidgets('el pellizco acerca la ventana y «Todo» la reinicia', (
    tester,
  ) async {
    await _montar(tester, varios);
    final antes = _leyenda(tester);
    final area = find.byKey(const ValueKey('area-grafico'));
    final centro = tester.getCenter(area);

    final a = await tester.startGesture(centro - const Offset(20, 0));
    final b = await tester.startGesture(centro + const Offset(20, 0));
    await tester.pump();
    await a.moveBy(const Offset(-80, 0));
    await b.moveBy(const Offset(80, 0));
    await tester.pump();
    await a.up();
    await b.up();
    await tester.pump();

    expect(_leyenda(tester), isNot(antes));
    expect(tester.takeException(), isNull);

    await tester.tap(_ficha('Rango', 'Todo'));
    await tester.pump();
    expect(_leyenda(tester), antes);
  });

  testWidgets('con los dos interruptores apagados no hay fichas ni leyenda', (
    tester,
  ) async {
    await _montar(tester, varios, zoom: false, promedios: false);

    expect(_ficha('Rango', 'Mes'), findsNothing);
    expect(_ficha('Ver', 'Por mes'), findsNothing);
    expect(find.byKey(const ValueKey('leyenda-grafico')), findsNothing);
    expect(find.byType(GraficoPrecios), findsOneWidget);
    expect(find.text('\$ 1.300'), findsOneWidget);
  });

  testWidgets('apagar un interruptor deja de valer lo que se había elegido', (
    tester,
  ) async {
    await _montar(tester, varios);
    await tester.tap(_ficha('Ver', 'Por mes'));
    await tester.tap(_ficha('Rango', 'Año'));
    await tester.pump();
    expect(_leyenda(tester), startsWith('Promedio simple por mes'));

    await _montar(tester, varios, zoom: false, promedios: false);
    await tester.pump();
    expect(find.byKey(const ValueKey('leyenda-grafico')), findsNothing);
    expect(find.text('\$ 900'), findsOneWidget);
  });
}
