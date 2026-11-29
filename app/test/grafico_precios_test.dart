import 'package:almacenero/data/price_repository.dart';
import 'package:almacenero/ui/grafico_precios.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

PrecioHistorial _p(String precio, int dia) => PrecioHistorial(
  id: '$precio-$dia',
  localId: 'l1',
  localNombre: 'Local',
  precio: precio,
  fecha: DateTime(2026, 11, dia, 12),
);

Future<void> _montar(
  WidgetTester tester,
  List<PrecioHistorial> precios, {
  List<MarcaGrafico> marcas = const [],
}) => tester.pumpWidget(
  MaterialApp(
    home: Scaffold(
      body: SizedBox(
        height: 240,
        child: GraficoPrecios(precios: precios, marcas: marcas),
      ),
    ),
  ),
);

void main() {
  testWidgets('dibuja máximo, mínimo y fechas extremas', (tester) async {
    await _montar(tester, [_p('1100.00', 20), _p('900.00', 10)]);

    expect(tester.takeException(), isNull);
    expect(find.text('\$ 1.100'), findsOneWidget);
    expect(find.text('\$ 900'), findsOneWidget);
    expect(find.text('10/11'), findsOneWidget);
    expect(find.text('20/11'), findsOneWidget);
  });

  testWidgets('un solo precio: un punto, sin romper', (tester) async {
    await _montar(tester, [_p('1000.00', 10)]);

    expect(tester.takeException(), isNull);
    expect(find.text('\$ 1.000'), findsOneWidget);
    expect(find.text('10/11'), findsOneWidget);
  });

  testWidgets('todos iguales: línea plana, sin dividir por cero', (
    tester,
  ) async {
    await _montar(tester, [_p('500.00', 1), _p('500.00', 5), _p('500.00', 9)]);

    expect(tester.takeException(), isNull);
    expect(find.text('\$ 500'), findsOneWidget);
  });

  testWidgets('tocar un punto muestra su precio y día; tocar lejos lo saca', (
    tester,
  ) async {
    await _montar(tester, [_p('1100.00', 20), _p('900.00', 10)]);
    final origen = tester.getTopLeft(find.byType(GraficoPrecios));
    final globo = find.byKey(const ValueKey('punto-tocado'));
    expect(globo, findsNothing);

    // El punto más viejo (900) queda en el borde izquierdo del área, abajo:
    // eje 880..1120, área de 204 px a partir de 12.
    await tester.tapAt(origen + const Offset(64, 12 + 220 / 240 * 204));
    await tester.pump();
    expect(globo, findsOneWidget);
    expect(find.text('\$ 900,00 · 10/11'), findsOneWidget);

    await tester.tapAt(origen + const Offset(400, 120));
    await tester.pump();
    expect(globo, findsNothing);
  });

  group('acontecimientos (marcas)', () {
    // Precios del 10/11 y del 20/11 a las 12; el área va de x=64 a x=784 (800 de ancho).
    final dos = [_p('1100.00', 20), _p('900.00', 10)];
    final suba = MarcaGrafico(
      fecha: DateTime(2026, 11, 15),
      texto: 'Aumento de combustibles 30%',
    );

    testWidgets('dibuja la marca dentro del rango y no las de afuera', (
      tester,
    ) async {
      await _montar(
        tester,
        dos,
        marcas: [
          suba,
          MarcaGrafico(fecha: DateTime(2026, 11, 5), texto: 'antes'),
          MarcaGrafico(fecha: DateTime(2026, 11, 25), texto: 'después'),
        ],
      );

      expect(tester.takeException(), isNull);
      expect(find.byKey(const ValueKey('marca-2026-11-15')), findsOneWidget);
      expect(find.byKey(const ValueKey('marca-2026-11-05')), findsNothing);
      expect(find.byKey(const ValueKey('marca-2026-11-25')), findsNothing);
    });

    testWidgets(
      'una marca del mismo día que el primer precio también se dibuja',
      (tester) async {
        // El precio es del 10/11 a las 12; el acontecimiento, del 10/11 (a las 00:00).
        await _montar(
          tester,
          dos,
          marcas: [
            MarcaGrafico(fecha: DateTime(2026, 11, 10), texto: 'mismo día'),
          ],
        );

        expect(tester.takeException(), isNull);
        expect(find.byKey(const ValueKey('marca-2026-11-10')), findsOneWidget);
      },
    );

    testWidgets('tocar la línea muestra el texto y el día', (tester) async {
      await _montar(tester, dos, marcas: [suba]);
      final origen = tester.getTopLeft(find.byType(GraficoPrecios));
      expect(find.byKey(const ValueKey('marca-tocada')), findsNothing);

      // 15/11 a las 00:00 = 4,5 de 10 días: x = 64 + 0,45 * 720 = 388.
      await tester.tapAt(origen + const Offset(390, 100));
      await tester.pump();

      expect(find.byKey(const ValueKey('marca-tocada')), findsOneWidget);
      expect(find.text('Aumento de combustibles 30% · 15/11'), findsOneWidget);
      expect(find.byKey(const ValueKey('punto-tocado')), findsNothing);
    });

    testWidgets('al cambiar los datos (otro local) el globo se cierra', (
      tester,
    ) async {
      await _montar(tester, dos, marcas: [suba]);
      final origen = tester.getTopLeft(find.byType(GraficoPrecios));
      await tester.tapAt(origen + const Offset(390, 100));
      await tester.pump();
      expect(find.byKey(const ValueKey('marca-tocada')), findsOneWidget);

      await _montar(tester, [_p('500', 10), _p('600', 20)], marcas: [suba]);
      await tester.pump();
      expect(find.byKey(const ValueKey('marca-tocada')), findsNothing);
    });

    testWidgets('un punto sobre la línea gana: se ve el precio, no el hecho', (
      tester,
    ) async {
      final enElPunto = MarcaGrafico(
        fecha: DateTime(2026, 11, 20, 12),
        texto: 'justo ahí',
      );
      await _montar(tester, dos, marcas: [enElPunto]);
      final origen = tester.getTopLeft(find.byType(GraficoPrecios));

      // El último punto (1100) queda en el borde derecho, arriba.
      await tester.tapAt(origen + const Offset(784, 12 + 20 / 240 * 204));
      await tester.pump();

      expect(find.byKey(const ValueKey('punto-tocado')), findsOneWidget);
      expect(find.byKey(const ValueKey('marca-tocada')), findsNothing);
    });

    testWidgets('con un solo precio y una marca no rompe', (tester) async {
      await _montar(
        tester,
        [_p('1000.00', 10)],
        marcas: [MarcaGrafico(fecha: DateTime(2026, 11, 10, 12), texto: 'x')],
      );

      expect(tester.takeException(), isNull);
      expect(find.byKey(const ValueKey('marca-2026-11-10')), findsOneWidget);
    });

    testWidgets('un texto de 120 caracteres no desborda', (tester) async {
      final largo = MarcaGrafico(
        fecha: DateTime(2026, 11, 15),
        texto: List.filled(120, 'a').join(),
      );
      await _montar(tester, dos, marcas: [largo]);
      final origen = tester.getTopLeft(find.byType(GraficoPrecios));

      await tester.tapAt(origen + const Offset(390, 100));
      await tester.pump();

      expect(tester.takeException(), isNull);
      expect(find.byKey(const ValueKey('marca-tocada')), findsOneWidget);
    });
  });
}
