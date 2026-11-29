import 'package:material_ui/material_ui.dart';

import '../data/price_repository.dart';
import '../domain/historial.dart';
import '../domain/precio.dart';

/// Una marca vertical con un texto sobre una fecha: un acontecimiento (corte 23). Se dibuja
/// como una línea tenue con un marcador arriba; al tocarla se ve el texto y el día.
class MarcaGrafico {
  const MarcaGrafico({required this.fecha, required this.texto});

  final DateTime fecha;
  final String texto;
}

/// Evolución del precio de un producto en un local: una línea, con el eje vertical
/// **lineal** (sin escalas que exageren un cambio). Con un solo precio dibuja un punto.
class GraficoPrecios extends StatefulWidget {
  const GraficoPrecios({
    super.key,
    required this.precios,
    this.marcas = const [],
  });

  final List<PrecioHistorial> precios;
  final List<MarcaGrafico> marcas;

  @override
  State<GraficoPrecios> createState() => _GraficoPreciosState();
}

class _GraficoPreciosState extends State<GraficoPrecios> {
  /// Índice (en orden cronológico) del punto tocado; nulo si no hay ninguno.
  int? _tocado;

  /// Índice (entre las marcas que se dibujan) de la marca tocada; nulo si no hay ninguna.
  int? _marcaTocada;

  /// Hasta dónde (en píxeles, en horizontal) un toque «agarra» una línea de acontecimiento.
  static const _alcanceMarca = 14.0;

  /// Hasta dónde (en píxeles) un toque «agarra» el punto más cercano.
  static const _alcance = 32.0;

  static const _izquierda = 64.0;
  static const _derecha = 16.0;
  static const _arriba = 12.0;
  static const _abajo = 24.0;
  static const _anchoGlobo = 132.0;

  static String _firma(GraficoPrecios g) =>
      '${g.precios.map((p) => '${p.id}|${p.fecha.toIso8601String()}|${p.precio}').join(',')}'
      '#${g.marcas.map((m) => '${m.fecha.toIso8601String()}|${m.texto}').join(',')}';

  @override
  void didUpdateWidget(GraficoPrecios anterior) {
    super.didUpdateWidget(anterior);
    // Otros datos (otro local): lo tocado era un índice de la lista vieja, no vale más.
    if (_firma(anterior) != _firma(widget)) {
      _tocado = null;
      _marcaTocada = null;
    }
  }

  String _clave(DateTime f) {
    final l = f.toLocal();
    String dos(int n) => n.toString().padLeft(2, '0');
    return '${l.year}-${dos(l.month)}-${dos(l.day)}';
  }

  String _dia(DateTime f) {
    final l = f.toLocal();
    String dos(int n) => n.toString().padLeft(2, '0');
    return '${dos(l.day)}/${dos(l.month)}';
  }

  @override
  Widget build(BuildContext context) {
    final precios = widget.precios;
    if (precios.isEmpty) return const SizedBox.shrink();
    final cronologicos = [...precios]
      ..sort((a, b) => a.fecha.compareTo(b.fecha));
    final valores = [for (final p in cronologicos) double.parse(p.precio)];
    final rango = rangoEje(valores);
    final minimo = valores.reduce((a, b) => a < b ? a : b);
    final maximo = valores.reduce((a, b) => a > b ? a : b);
    final desde = cronologicos.first.fecha;
    final hasta = cronologicos.last.fecha;
    final texto = Theme.of(context).textTheme.bodySmall;
    final color = Theme.of(context).colorScheme.primary;

    return Semantics(
      label:
          'Precio en el tiempo: de ${formatearPrecio(cronologicos.first.precio)} '
          'a ${formatearPrecio(cronologicos.last.precio)}',
      child: LayoutBuilder(
        builder: (context, c) {
          final alto = c.maxHeight - _arriba - _abajo;
          final ancho = c.maxWidth - _izquierda - _derecha;
          double y(double v) =>
              _arriba + (rango.max - v) / (rango.max - rango.min) * alto;
          double x(DateTime f) {
            final total = hasta.difference(desde).inMilliseconds;
            final t = total == 0
                ? 0.5
                : f.difference(desde).inMilliseconds / total;
            return _izquierda + t * ancho;
          }

          final puntos = [
            for (var i = 0; i < cronologicos.length; i++)
              Offset(x(cronologicos[i].fecha), y(valores[i])),
          ];
          // Solo las marcas dentro del rango del gráfico, contado por días: un hecho del mismo
          // día que el primer precio (que llega a medianoche, antes de la hora del precio)
          // también entra, y se dibuja pegado al borde.
          final dl = desde.toLocal();
          final primerDia = DateTime(dl.year, dl.month, dl.day);
          final marcas = [
            for (final m in widget.marcas)
              if (!m.fecha.isBefore(primerDia) && !m.fecha.isAfter(hasta)) m,
          ];
          final marcasX = [
            for (final m in marcas)
              x(m.fecha.isBefore(desde) ? desde : m.fecha),
          ];
          Widget rotulo(double v) => Positioned(
            left: 0,
            width: _izquierda - 6,
            top: y(v) - 8,
            child: Text(
              formatearPrecioCorto(
                valores.firstWhere((e) => e == v).toStringAsFixed(2),
              ),
              textAlign: TextAlign.right,
              style: texto,
            ),
          );

          // Lo más cercano a un toque: un punto de precio o una línea de acontecimiento. Si
          // están igual de cerca gana el punto (el precio es lo principal); una línea sola se
          // agarra solo cerca en horizontal.
          void tocar(Offset toque) {
            int? punto;
            var dPunto = _alcance;
            for (var i = 0; i < puntos.length; i++) {
              final d = (puntos[i] - toque).distance;
              if (d <= dPunto) {
                dPunto = d;
                punto = i;
              }
            }
            int? marca;
            var dMarca = _alcanceMarca;
            for (var i = 0; i < marcasX.length; i++) {
              final d = (marcasX[i] - toque.dx).abs();
              if (d <= dMarca) {
                dMarca = d;
                marca = i;
              }
            }
            if (punto != null && (marca == null || dPunto <= dMarca)) {
              marca = null;
            } else {
              punto = null;
            }
            if (punto != _tocado || marca != _marcaTocada) {
              setState(() {
                _tocado = punto;
                _marcaTocada = marca;
              });
            }
          }

          // Un índice viejo (la lista cambió de local) no debe salirse del rango.
          final tocado = _tocado != null && _tocado! < puntos.length
              ? _tocado
              : null;
          final marcaTocada =
              _marcaTocada != null && _marcaTocada! < marcas.length
              ? _marcaTocada
              : null;
          final anchoGloboMarca = (c.maxWidth - 16).clamp(0.0, 280.0);

          return GestureDetector(
            behavior: HitTestBehavior.opaque,
            onTapDown: (d) => tocar(d.localPosition),
            onHorizontalDragUpdate: (d) => tocar(d.localPosition),
            child: Stack(
              children: [
                Positioned.fill(
                  child: CustomPaint(
                    painter: _PintorLinea(
                      puntos: puntos,
                      color: color,
                      ejes: Theme.of(context).dividerColor,
                      izquierda: _izquierda,
                      derecha: c.maxWidth - _derecha,
                      abajo: _arriba + alto,
                      tocado: tocado == null ? null : puntos[tocado],
                      marcas: marcasX,
                    ),
                  ),
                ),
                for (final (i, m) in marcas.indexed)
                  Positioned(
                    left: marcasX[i] - 4,
                    top: 2,
                    child: Container(
                      key: ValueKey('marca-${_clave(m.fecha)}'),
                      width: 8,
                      height: 8,
                      decoration: BoxDecoration(
                        color: color.withValues(
                          alpha: marcaTocada == i ? 1 : 0.6,
                        ),
                        shape: BoxShape.circle,
                      ),
                    ),
                  ),
                rotulo(maximo),
                if (minimo != maximo) rotulo(minimo),
                Positioned(
                  left: _izquierda - 16,
                  bottom: 0,
                  child: Text(_dia(desde), style: texto),
                ),
                if (hasta != desde)
                  Positioned(
                    right: _derecha - 16,
                    bottom: 0,
                    child: Text(_dia(hasta), style: texto),
                  ),
                if (marcaTocada != null)
                  Positioned(
                    left: (marcasX[marcaTocada] - anchoGloboMarca / 2).clamp(
                      0.0,
                      c.maxWidth - anchoGloboMarca,
                    ),
                    top: 16,
                    width: anchoGloboMarca,
                    child: _Globo(
                      key: const ValueKey('marca-tocada'),
                      maxLineas: 3,
                      texto:
                          '${marcas[marcaTocada].texto} · '
                          '${_dia(marcas[marcaTocada].fecha)}',
                    ),
                  ),
                if (tocado != null)
                  Positioned(
                    left: (puntos[tocado].dx - _anchoGlobo / 2).clamp(
                      0.0,
                      c.maxWidth - _anchoGlobo,
                    ),
                    top: (puntos[tocado].dy - 40).clamp(0.0, c.maxHeight),
                    width: _anchoGlobo,
                    child: _Globo(
                      key: const ValueKey('punto-tocado'),
                      texto:
                          '${formatearPrecio(cronologicos[tocado].precio)} · '
                          '${_dia(cronologicos[tocado].fecha)}',
                    ),
                  ),
              ],
            ),
          );
        },
      ),
    );
  }
}

class _PintorLinea extends CustomPainter {
  const _PintorLinea({
    required this.puntos,
    required this.color,
    required this.ejes,
    required this.izquierda,
    required this.derecha,
    required this.abajo,
    required this.marcas,
    required this.tocado,
  });

  final List<Offset> puntos;
  final Color color;
  final Color ejes;
  final double izquierda;
  final double derecha;
  final double abajo;
  final List<double> marcas;
  final Offset? tocado;

  @override
  void paint(Canvas canvas, Size size) {
    final eje = Paint()
      ..color = ejes
      ..strokeWidth = 1;
    canvas.drawLine(Offset(izquierda, abajo), Offset(derecha, abajo), eje);
    canvas.drawLine(Offset(izquierda, 0), Offset(izquierda, abajo), eje);
    final marca = Paint()
      ..color = color.withValues(alpha: 0.4)
      ..strokeWidth = 1.5;
    for (final mx in marcas) {
      canvas.drawLine(Offset(mx, 0), Offset(mx, abajo), marca);
    }
    final linea = Paint()
      ..color = color
      ..strokeWidth = 2.5
      ..style = PaintingStyle.stroke
      ..strokeJoin = StrokeJoin.round;
    if (puntos.length > 1) {
      final path = Path()..moveTo(puntos.first.dx, puntos.first.dy);
      for (final p in puntos.skip(1)) {
        path.lineTo(p.dx, p.dy);
      }
      canvas.drawPath(path, linea);
    }
    final relleno = Paint()..color = color;
    for (final p in puntos) {
      canvas.drawCircle(p, 4, relleno);
    }
    if (tocado != null) {
      canvas.drawCircle(
        tocado!,
        9,
        Paint()..color = color.withValues(alpha: 0.35),
      );
      canvas.drawCircle(tocado!, 5, Paint()..color = color);
    }
    // El último precio, resaltado.
    canvas.drawCircle(
      puntos.last,
      7,
      Paint()..color = color.withValues(alpha: 0.25),
    );
  }

  @override
  bool shouldRepaint(_PintorLinea anterior) =>
      anterior.puntos != puntos ||
      anterior.color != color ||
      anterior.marcas != marcas ||
      anterior.tocado != tocado;
}

/// El cartelito con el precio y el día del punto tocado.
class _Globo extends StatelessWidget {
  const _Globo({super.key, required this.texto, this.maxLineas = 1});

  final String texto;
  final int maxLineas;

  @override
  Widget build(BuildContext context) {
    final colores = Theme.of(context).colorScheme;
    return Container(
      alignment: Alignment.center,
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
      decoration: BoxDecoration(
        color: colores.inverseSurface,
        borderRadius: BorderRadius.circular(14),
      ),
      child: Text(
        texto,
        maxLines: maxLineas,
        overflow: TextOverflow.ellipsis,
        textAlign: TextAlign.center,
        style: TextStyle(
          color: colores.onInverseSurface,
          fontWeight: FontWeight.bold,
          fontSize: 12,
        ),
      ),
    );
  }
}
