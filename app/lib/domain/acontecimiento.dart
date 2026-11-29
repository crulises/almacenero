/// Un hecho con fecha (cargado por un admin: «Aumento de combustibles 30%») que el gráfico del
/// historial dibuja como una línea vertical. Es contexto, no causa: la app no afirma que explique
/// un cambio de precio.
class Acontecimiento {
  const Acontecimiento({required this.fecha, required this.texto});

  /// El día calendario, a la medianoche **local** (no un instante UTC): un hecho del 20/11 cae
  /// el 20/11 para quien lo mira, en cualquier huso.
  final DateTime fecha;
  final String texto;

  factory Acontecimiento.fromJson(Map<String, dynamic> json) {
    final partes = (json['fecha'] as String).split('-').map(int.parse).toList();
    return Acontecimiento(
      fecha: DateTime(partes[0], partes[1], partes[2]),
      texto: json['texto'] as String,
    );
  }
}
