import 'package:material_ui/material_ui.dart';

import '../data/price_repository.dart';
import '../domain/precio.dart';
import '../domain/ventana_grafico.dart';
import 'grafico_precios.dart';

/// El gráfico del historial con sus controles (corte 24): rango (semana, mes, año, todo),
/// qué se dibuja (precios sueltos o promedio por mes/año) y zoom. Por defecto muestra todo
/// lo que hay, con los precios tal cual. La persona decide cuándo ver promedios; la leyenda
/// siempre dice qué se está mirando.
class GraficoHistorial extends StatefulWidget {
  const GraficoHistorial({
    super.key,
    required this.precios,
    this.marcas = const [],
    this.ahora,
  });

  final List<PrecioHistorial> precios;
  final List<MarcaGrafico> marcas;

  /// «Hoy», para los rangos que se cuentan hacia atrás; en los tests se fija.
  final DateTime? ahora;

  @override
  State<GraficoHistorial> createState() => _GraficoHistorialState();
}

class _GraficoHistorialState extends State<GraficoHistorial> {
  RangoGrafico _rango = RangoGrafico.todo;
  ModoGrafico _modo = ModoGrafico.precios;

  /// El zoom actual dentro del rango; nulo = el rango entero.
  VentanaGrafico? _zoom;

  VentanaGrafico get _base => ventanaDeRango(
    _rango,
    ahora: widget.ahora ?? DateTime.now(),
    precios: widget.precios,
  );

  @override
  void didUpdateWidget(GraficoHistorial anterior) {
    super.didUpdateWidget(anterior);
    // Otro local u otros precios: el zoom de antes no vale más.
    if (!identical(anterior.precios, widget.precios)) _zoom = null;
  }

  @override
  Widget build(BuildContext context) {
    final texto = Theme.of(context).textTheme;
    final gris = Theme.of(context).colorScheme.onSurfaceVariant;
    final base = _base;
    final ventana = _zoom ?? base;
    final puntos = puntosDelGrafico(widget.precios, _modo, ventana);
    final ultimo = widget.precios.isEmpty
        ? null
        : widget.precios.reduce((a, b) => a.fecha.isAfter(b.fecha) ? a : b);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _Fichas<RangoGrafico>(
          rotulo: 'Rango',
          valores: RangoGrafico.values,
          elegido: _rango,
          etiqueta: (r) => r.etiqueta,
          alElegir: (r) => setState(() {
            _rango = r;
            _zoom = null;
          }),
        ),
        _Fichas<ModoGrafico>(
          rotulo: 'Ver',
          valores: ModoGrafico.values,
          elegido: _modo,
          etiqueta: (m) => m.etiqueta,
          alElegir: (m) => setState(() => _modo = m),
        ),
        Padding(
          padding: const EdgeInsets.fromLTRB(2, 2, 0, 4),
          child: Text(
            puntos.isEmpty
                ? 'Sin precios en este rango'
                : leyendaGrafico(_modo, puntos, ventana),
            key: const ValueKey('leyenda-grafico'),
            style: texto.bodySmall?.copyWith(color: gris),
          ),
        ),
        Expanded(
          child: puntos.isEmpty
              ? Center(
                  child: Text(
                    ultimo == null
                        ? ''
                        : 'Último precio: ${formatearPrecio(ultimo.precio)} el '
                              '${diaCorto(ultimo.fecha, conAnio: true)}',
                    key: const ValueKey('sin-precios-rango'),
                    textAlign: TextAlign.center,
                    style: texto.bodyMedium,
                  ),
                )
              : GraficoPrecios(
                  precios: widget.precios,
                  marcas: widget.marcas,
                  modo: _modo,
                  ventana: ventana,
                  base: base,
                  onVentana: (v) => setState(() => _zoom = v),
                ),
        ),
      ],
    );
  }
}

/// Una fila de fichas con un rótulo adelante: se elige una.
class _Fichas<T> extends StatelessWidget {
  const _Fichas({
    required this.rotulo,
    required this.valores,
    required this.elegido,
    required this.etiqueta,
    required this.alElegir,
  });

  final String rotulo;
  final List<T> valores;
  final T elegido;
  final String Function(T) etiqueta;
  final ValueChanged<T> alElegir;

  @override
  Widget build(BuildContext context) {
    final tema = Theme.of(context);
    return Row(
      children: [
        SizedBox(
          width: 44,
          child: Text(
            rotulo,
            style: tema.textTheme.bodySmall?.copyWith(
              color: tema.colorScheme.onSurfaceVariant,
            ),
          ),
        ),
        for (final v in valores)
          Padding(
            padding: const EdgeInsets.only(right: 6),
            child: ChoiceChip(
              key: ValueKey('ficha-$rotulo-${etiqueta(v)}'),
              label: Text(etiqueta(v)),
              labelStyle: const TextStyle(fontSize: 12),
              selected: v == elegido,
              showCheckmark: false,
              visualDensity: VisualDensity.compact,
              materialTapTargetSize: MaterialTapTargetSize.shrinkWrap,
              labelPadding: const EdgeInsets.symmetric(horizontal: 2),
              onSelected: (_) => alElegir(v),
            ),
          ),
      ],
    );
  }
}
