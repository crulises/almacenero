// Misiones por refrescar (parte B): lo que la app le pide a quien está en un local.

enum EstadoMisiones { ok, sinUbicacionPrecisa, fueraDeLocal, localNoHabilitado }

enum TipoMision { sinPrecio, refrescar }

/// Lo que la persona contesta cuando no la cumple (nunca suma karma).
enum RespuestaMision {
  rechazada('rechazada'),
  noEncontrado('no_encontrado');

  const RespuestaMision(this.valor);

  final String valor;
}

class LocalMision {
  const LocalMision({required this.id, required this.nombre});

  final String id;
  final String nombre;
}

class Mision {
  const Mision({
    required this.id,
    required this.ean,
    required this.nombre,
    required this.tipo,
    required this.motivo,
    required this.karma,
    this.marca,
    this.precioActual,
    this.edadDias,
  });

  final String id;
  final String ean;
  final String nombre;
  final String? marca;
  final TipoMision tipo;

  /// Por qué se pide («Precio de hace 30 días»), ya redactado por el backend.
  final String motivo;

  /// Karma extra que paga cumplirla.
  final int karma;

  /// Formato canónico, p. ej. "1234.50"; nulo en `sinPrecio`.
  final String? precioActual;
  final int? edadDias;

  factory Mision.fromJson(Map<String, dynamic> json) => Mision(
    id: json['id'] as String,
    ean: json['ean'] as String,
    nombre: json['nombre'] as String,
    marca: json['marca'] as String?,
    tipo: json['tipo'] == 'sin_precio'
        ? TipoMision.sinPrecio
        : TipoMision.refrescar,
    motivo: json['motivo'] as String,
    karma: json['karma'] as int,
    precioActual: json['precio_actual']?.toString(),
    edadDias: json['edad_dias'] as int?,
  );
}

class MisionesRespuesta {
  const MisionesRespuesta({
    required this.estado,
    required this.mensaje,
    this.local,
    this.misiones = const [],
  });

  /// Sin ubicación o fuera de un local: nada para mostrar, y el [mensaje] dice por qué.
  static const sinDatos = MisionesRespuesta(
    estado: EstadoMisiones.fueraDeLocal,
    mensaje: 'Acercate a un supermercado o despensa para ver misiones.',
  );

  final EstadoMisiones estado;
  final String mensaje;
  final LocalMision? local;
  final List<Mision> misiones;

  int get cantidad => misiones.length;

  MisionesRespuesta sin(String misionId) => MisionesRespuesta(
    estado: estado,
    mensaje: misiones.length > 1
        ? mensaje
        : 'Por ahora no hay nada para refrescar acá.',
    local: local,
    misiones: [
      for (final m in misiones)
        if (m.id != misionId) m,
    ],
  );

  factory MisionesRespuesta.fromJson(Map<String, dynamic> json) {
    final local = json['local'] as Map<String, dynamic>?;
    return MisionesRespuesta(
      estado: switch (json['estado']) {
        'ok' => EstadoMisiones.ok,
        'sin_ubicacion_precisa' => EstadoMisiones.sinUbicacionPrecisa,
        'local_no_habilitado' => EstadoMisiones.localNoHabilitado,
        _ => EstadoMisiones.fueraDeLocal,
      },
      mensaje: json['mensaje'] as String? ?? '',
      local: local == null
          ? null
          : LocalMision(
              id: local['id'] as String,
              nombre: local['nombre'] as String,
            ),
      misiones: [
        for (final m in json['misiones'] as List<dynamic>? ?? const [])
          Mision.fromJson(m as Map<String, dynamic>),
      ],
    );
  }
}
