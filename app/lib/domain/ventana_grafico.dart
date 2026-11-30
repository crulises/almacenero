import '../data/price_repository.dart';

/// Hasta dónde mira el gráfico del historial (corte 24). Se cuenta hacia atrás desde hoy,
/// salvo «todo», que va del primer al último precio.
enum RangoGrafico {
  semana('Semana'),
  mes('Mes'),
  anio('Año'),
  todo('Todo');

  const RangoGrafico(this.etiqueta);

  final String etiqueta;
}

/// Qué dibuja el gráfico: cada precio cargado, o un promedio por período. Lo elige la
/// persona; la app nunca cambia sola de uno a otro.
enum ModoGrafico {
  precios('Precios'),
  porMes('Por mes'),
  porAnio('Por año');

  const ModoGrafico(this.etiqueta);

  final String etiqueta;
}

/// El tramo de tiempo que se ve (rango + zoom).
class VentanaGrafico {
  const VentanaGrafico(this.desde, this.hasta);

  final DateTime desde;
  final DateTime hasta;

  Duration get largo => hasta.difference(desde);

  @override
  bool operator ==(Object other) =>
      other is VentanaGrafico && other.desde == desde && other.hasta == hasta;

  @override
  int get hashCode => Object.hash(desde, hasta);
}

/// Un punto del gráfico: un precio suelto o el promedio simple de un período.
class PuntoGrafico {
  const PuntoGrafico({
    required this.fecha,
    required this.valor,
    required this.cantidad,
    required this.minimo,
    required this.maximo,
    this.etiqueta,
    this.precio,
  });

  /// Dónde se dibuja en el eje del tiempo (siempre dentro de la ventana).
  final DateTime fecha;
  final double valor;

  /// Cuántos precios cargados entran en este punto (1 si es un precio suelto).
  final int cantidad;
  final double minimo;
  final double maximo;

  /// «mar 2025» o «2025» si es un promedio; nulo si es un precio suelto.
  final String? etiqueta;

  /// El precio original, solo en un punto suelto.
  final PrecioHistorial? precio;

  bool get esPromedio => etiqueta != null;
}

DateTime _restarMeses(DateTime f, int meses) {
  final total = f.year * 12 + (f.month - 1) - meses;
  final anio = total ~/ 12;
  final mes = total % 12 + 1;
  final ultimoDia = DateTime(anio, mes + 1, 0).day;
  final dia = f.day > ultimoDia ? ultimoDia : f.day;
  return f.isUtc
      ? DateTime.utc(anio, mes, dia, f.hour, f.minute, f.second)
      : DateTime(anio, mes, dia, f.hour, f.minute, f.second);
}

/// La ventana de un rango. «Todo» va del primer al último precio (como el gráfico de siempre);
/// los demás terminan hoy (o en el último precio, si por un reloj atrasado fuera posterior).
VentanaGrafico ventanaDeRango(
  RangoGrafico rango, {
  required DateTime ahora,
  required List<PrecioHistorial> precios,
}) {
  if (precios.isEmpty) return VentanaGrafico(ahora, ahora);
  var primero = precios.first.fecha;
  var ultimo = primero;
  for (final p in precios) {
    if (p.fecha.isBefore(primero)) primero = p.fecha;
    if (p.fecha.isAfter(ultimo)) ultimo = p.fecha;
  }
  if (rango == RangoGrafico.todo) return VentanaGrafico(primero, ultimo);
  final hasta = ahora.isBefore(ultimo) ? ultimo : ahora;
  final desde = switch (rango) {
    RangoGrafico.semana => hasta.subtract(const Duration(days: 7)),
    RangoGrafico.mes => _restarMeses(hasta, 1),
    _ => _restarMeses(hasta, 12),
  };
  return VentanaGrafico(desde, hasta);
}

/// Deja [v] dentro de [base] y con al menos [minimo] de largo (o todo [base], si es más
/// corto). Al corregir conserva el largo: desplaza la ventana, no la deforma.
VentanaGrafico acotarVentana(
  VentanaGrafico v,
  VentanaGrafico base,
  Duration minimo,
) {
  final tope = base.largo;
  final piso = minimo > tope ? tope : minimo;
  var largo = v.largo;
  if (largo < piso) largo = piso;
  if (largo > tope) largo = tope;
  var desde = v.desde;
  if (desde.isBefore(base.desde)) desde = base.desde;
  if (desde.add(largo).isAfter(base.hasta)) desde = base.hasta.subtract(largo);
  return VentanaGrafico(desde, desde.add(largo));
}

const _meses = [
  'ene',
  'feb',
  'mar',
  'abr',
  'may',
  'jun',
  'jul',
  'ago',
  'sep',
  'oct',
  'nov',
  'dic',
];

/// Los puntos que se dibujan para [ventana]. En [ModoGrafico.precios], cada precio de la
/// ventana. En los otros, uno por mes o año calendario (hora local) con el **promedio simple**
/// de los precios de la ventana que caen ahí; un período sin precios no tiene punto.
List<PuntoGrafico> puntosDelGrafico(
  List<PrecioHistorial> precios,
  ModoGrafico modo,
  VentanaGrafico ventana,
) {
  final dentro = [
    for (final p in precios)
      if (!p.fecha.isBefore(ventana.desde) && !p.fecha.isAfter(ventana.hasta))
        p,
  ]..sort((a, b) => a.fecha.compareTo(b.fecha));
  if (modo == ModoGrafico.precios) {
    return [
      for (final p in dentro)
        PuntoGrafico(
          fecha: p.fecha,
          valor: double.parse(p.precio),
          cantidad: 1,
          minimo: double.parse(p.precio),
          maximo: double.parse(p.precio),
          precio: p,
        ),
    ];
  }
  final porAnio = modo == ModoGrafico.porAnio;
  final grupos = <(int, int), List<double>>{};
  for (final p in dentro) {
    final l = p.fecha.toLocal();
    grupos
        .putIfAbsent((l.year, porAnio ? 1 : l.month), () => [])
        .add(double.parse(p.precio));
  }
  return [
    for (final MapEntry(key: (anio, mes), value: valores) in grupos.entries)
      () {
        final inicio = porAnio ? DateTime(anio) : DateTime(anio, mes);
        final fin = porAnio ? DateTime(anio + 1) : DateTime(anio, mes + 1);
        final a = inicio.isBefore(ventana.desde) ? ventana.desde : inicio;
        final b = fin.isAfter(ventana.hasta) ? ventana.hasta : fin;
        return PuntoGrafico(
          fecha: a.add(b.difference(a) ~/ 2),
          valor: valores.reduce((x, y) => x + y) / valores.length,
          cantidad: valores.length,
          minimo: valores.reduce((x, y) => x < y ? x : y),
          maximo: valores.reduce((x, y) => x > y ? x : y),
          etiqueta: porAnio ? '$anio' : '${_meses[mes - 1]} $anio',
        );
      }(),
  ];
}

/// «02/11», o «02/11/26» cuando la ventana es larga y el día solo sería ambiguo.
String diaCorto(DateTime f, {bool conAnio = false}) {
  final l = f.toLocal();
  String dos(int n) => n.toString().padLeft(2, '0');
  final base = '${dos(l.day)}/${dos(l.month)}';
  return conAnio ? '$base/${dos(l.year % 100)}' : base;
}

/// Si en el eje conviene mostrar el año.
bool ventanaConAnio(VentanaGrafico v) => v.largo.inDays > 300;

String _precios(int n) => n == 1 ? '1 precio' : '$n precios';

/// Lo que se dice sobre lo que se está viendo (principio 4: el límite de lo que se sabe).
String leyendaGrafico(
  ModoGrafico modo,
  List<PuntoGrafico> puntos,
  VentanaGrafico ventana,
) {
  if (modo == ModoGrafico.precios) {
    final anio = ventanaConAnio(ventana);
    return 'Precios sueltos · ${puntos.length} entre '
        '${diaCorto(ventana.desde, conAnio: anio)} y '
        '${diaCorto(ventana.hasta, conAnio: anio)}';
  }
  final total = puntos.fold<int>(0, (s, p) => s + p.cantidad);
  final periodo = modo == ModoGrafico.porMes ? 'mes' : 'año';
  return 'Promedio simple por $periodo · ${_precios(total)}';
}

/// «1 precio» / «3 precios», para el globo de un promedio.
String cantidadDePrecios(int n) => _precios(n);
