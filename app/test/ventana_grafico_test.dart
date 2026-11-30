import 'package:almacenero/data/price_repository.dart';
import 'package:almacenero/domain/ventana_grafico.dart';
import 'package:flutter_test/flutter_test.dart';

PrecioHistorial _p(String precio, DateTime fecha) => PrecioHistorial(
  id: '$precio-${fecha.toIso8601String()}',
  localId: 'l1',
  localNombre: 'Local',
  precio: precio,
  fecha: fecha,
);

void main() {
  final ahora = DateTime(2026, 11, 29, 10);

  group('ventanaDeRango', () {
    final precios = [
      _p('100', DateTime(2022, 3, 5, 12)),
      _p('200', DateTime(2026, 11, 20, 12)),
    ];

    test('todo va del primer al último precio', () {
      final v = ventanaDeRango(
        RangoGrafico.todo,
        ahora: ahora,
        precios: precios,
      );
      expect(v.desde, DateTime(2022, 3, 5, 12));
      expect(v.hasta, DateTime(2026, 11, 20, 12));
    });

    test('semana, mes y año se cuentan hacia atrás desde hoy', () {
      final s = ventanaDeRango(
        RangoGrafico.semana,
        ahora: ahora,
        precios: precios,
      );
      expect(s.desde, DateTime(2026, 11, 22, 10));
      expect(s.hasta, ahora);
      final m = ventanaDeRango(
        RangoGrafico.mes,
        ahora: ahora,
        precios: precios,
      );
      expect(m.desde, DateTime(2026, 10, 29, 10));
      final a = ventanaDeRango(
        RangoGrafico.anio,
        ahora: ahora,
        precios: precios,
      );
      expect(a.desde, DateTime(2025, 11, 29, 10));
    });

    test('un mes atrás no se pasa al mes siguiente (31 de marzo)', () {
      final v = ventanaDeRango(
        RangoGrafico.mes,
        ahora: DateTime(2026, 3, 31, 9),
        precios: [_p('100', DateTime(2026, 1, 5, 12))],
      );
      expect(v.desde, DateTime(2026, 2, 28, 9));
    });

    test('sin precios no rompe', () {
      final v = ventanaDeRango(RangoGrafico.todo, ahora: ahora, precios: []);
      expect(v.desde, ahora);
      expect(v.hasta, ahora);
    });
  });

  group('acotarVentana', () {
    final base = VentanaGrafico(DateTime(2026, 1, 1), DateTime(2026, 12, 31));

    test('no se sale de la base ni queda más corta que el mínimo', () {
      final afuera = acotarVentana(
        VentanaGrafico(DateTime(2025, 12, 1), DateTime(2026, 2, 1)),
        base,
        const Duration(days: 2),
      );
      expect(afuera.desde, DateTime(2026, 1, 1));
      expect(afuera.hasta, DateTime(2026, 3, 4));
      final chica = acotarVentana(
        VentanaGrafico(DateTime(2026, 5, 1), DateTime(2026, 5, 1, 1)),
        base,
        const Duration(days: 2),
      );
      expect(chica.hasta.difference(chica.desde), const Duration(days: 2));
    });
  });

  group('puntosDelGrafico', () {
    final precios = [
      _p('1000.00', DateTime(2025, 3, 2, 12)),
      _p('1100.00', DateTime(2025, 3, 20, 12)),
      _p('1200.00', DateTime(2025, 4, 5, 12)),
      _p('900.00', DateTime(2026, 1, 10, 12)),
    ];
    final todo = VentanaGrafico(precios.first.fecha, precios.last.fecha);

    test('precios: uno por precio, solo los de la ventana', () {
      final p = puntosDelGrafico(
        precios,
        ModoGrafico.precios,
        VentanaGrafico(DateTime(2025, 3, 10), DateTime(2025, 4, 30)),
      );
      expect(p.map((e) => e.valor), [1100.0, 1200.0]);
      expect(p.every((e) => e.cantidad == 1 && e.etiqueta == null), isTrue);
    });

    test(
      'por mes: promedio simple, cantidad, mínimo y máximo; sin rellenar',
      () {
        final p = puntosDelGrafico(precios, ModoGrafico.porMes, todo);
        expect(p.length, 3);
        expect(p[0].etiqueta, 'mar 2025');
        expect(p[0].valor, 1050.0);
        expect(p[0].cantidad, 2);
        expect(p[0].minimo, 1000.0);
        expect(p[0].maximo, 1100.0);
        expect(p[1].etiqueta, 'abr 2025');
        expect(p[1].cantidad, 1);
        expect(p[2].etiqueta, 'ene 2026');
      },
    );

    test('por año agrupa por año calendario', () {
      final p = puntosDelGrafico(precios, ModoGrafico.porAnio, todo);
      expect(p.map((e) => e.etiqueta), ['2025', '2026']);
      expect(p[0].valor, 1100.0);
      expect(p[0].cantidad, 3);
    });

    test('el promedio de un borde usa solo lo que cae en la ventana', () {
      final p = puntosDelGrafico(
        precios,
        ModoGrafico.porMes,
        VentanaGrafico(DateTime(2025, 3, 10), DateTime(2025, 4, 30)),
      );
      expect(p.first.etiqueta, 'mar 2025');
      expect(p.first.valor, 1100.0);
      expect(p.first.cantidad, 1);
    });

    test('la fecha del punto queda dentro de la ventana', () {
      final v = VentanaGrafico(DateTime(2025, 3, 10), DateTime(2025, 4, 30));
      for (final e in puntosDelGrafico(precios, ModoGrafico.porMes, v)) {
        expect(e.fecha.isBefore(v.desde), isFalse);
        expect(e.fecha.isAfter(v.hasta), isFalse);
      }
    });

    test('ventana sin precios: lista vacía', () {
      expect(
        puntosDelGrafico(
          precios,
          ModoGrafico.precios,
          VentanaGrafico(DateTime(2024), DateTime(2024, 2)),
        ),
        isEmpty,
      );
    });
  });

  group('leyendaGrafico', () {
    final precios = [
      _p('1000.00', DateTime(2026, 11, 2, 12)),
      _p('1100.00', DateTime(2026, 11, 20, 12)),
    ];
    final v = VentanaGrafico(precios.first.fecha, precios.last.fecha);

    test('precios sueltos dice cuántos y entre qué días', () {
      final p = puntosDelGrafico(precios, ModoGrafico.precios, v);
      expect(
        leyendaGrafico(ModoGrafico.precios, p, v),
        'Precios sueltos · 2 entre 02/11 y 20/11',
      );
    });

    test('promedio dice que es simple y cuántos precios entran', () {
      final p = puntosDelGrafico(precios, ModoGrafico.porMes, v);
      expect(
        leyendaGrafico(ModoGrafico.porMes, p, v),
        'Promedio simple por mes · 2 precios',
      );
      expect(
        leyendaGrafico(ModoGrafico.porAnio, p, v),
        'Promedio simple por año · 2 precios',
      );
    });

    test('un solo precio va en singular y con año si la ventana es larga', () {
      final largo = VentanaGrafico(
        DateTime(2021, 1, 1),
        DateTime(2026, 11, 20),
      );
      final p = puntosDelGrafico([precios.first], ModoGrafico.precios, largo);
      expect(
        leyendaGrafico(ModoGrafico.precios, p, largo),
        'Precios sueltos · 1 entre 01/01/21 y 20/11/26',
      );
    });
  });
}
