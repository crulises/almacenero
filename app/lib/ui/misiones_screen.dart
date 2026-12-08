import 'package:material_ui/material_ui.dart';

import '../app_deps.dart';
import '../data/misiones_control.dart';
import '../data/price_repository.dart';
import '../domain/mision.dart';
import '../domain/precio.dart';
import 'moderacion.dart';
import 'price_screen.dart';
import '../data/product_repository.dart';

/// Pestaña «Misiones»: lo que conviene cargar o refrescar en el local donde estás. Se puede
/// ignorar sin culpa: «Ahora no» y «No lo encuentro» no suman karma, pero quedan registradas.
class MisionesScreen extends StatefulWidget {
  const MisionesScreen({super.key, required this.control, required this.deps});

  final MisionesControl control;
  final AppDeps deps;

  @override
  State<MisionesScreen> createState() => _MisionesScreenState();
}

class _MisionesScreenState extends State<MisionesScreen> {
  /// La misión que se está enviando: sus botones quedan quietos (no se toca dos veces).
  String? _ocupada;

  MisionesControl get _c => widget.control;

  void _avisar(String texto) =>
      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text(texto)));

  /// El resultado de cumplir: sale de la lista y se dice cuánto karma sumó.
  void _cumplida(Mision m, PrecioCargado r) {
    _c.quitar(m.id);
    _avisar(
      r.karmaSumado > 0
          ? '¡Gracias! +${r.karmaSumado} karma'
          : '¡Gracias! Ya estaba cargado: no suma karma esta vez',
    );
  }

  Future<void> _cargar(Mision m) async {
    final local = _c.respuesta.local!;
    final r = await Navigator.of(context).push<PrecioCargado>(
      MaterialPageRoute<PrecioCargado>(
        builder: (_) => PriceScreen(
          producto: Producto(
            id: m.ean,
            ean: m.ean,
            nombre: m.nombre,
            marca: m.marca,
          ),
          deps: widget.deps,
          localId: local.id,
          misionId: m.id,
        ),
      ),
    );
    if (r != null && mounted) _cumplida(m, r);
  }

  Future<void> _sigueIgual(Mision m) async {
    final local = _c.respuesta.local!;
    setState(() => _ocupada = m.id);
    try {
      final ubicacion = await widget.deps.obtenerUbicacion();
      final r = await widget.deps.sigueIgual(
        ean: m.ean,
        localId: local.id,
        ubicacion: ubicacion,
        misionId: m.id,
      );
      if (mounted) _cumplida(m, r);
    } on Object catch (e) {
      if (mounted) _avisar(_errorDeEnvio(e, local.nombre));
    }
    if (mounted) setState(() => _ocupada = null);
  }

  Future<void> _responder(Mision m, RespuestaMision respuesta) async {
    setState(() => _ocupada = m.id);
    try {
      await widget.deps.responderMision(m.id, respuesta);
      _c.quitar(m.id);
    } on Object {
      if (mounted) _avisar('No pudimos guardarlo. Probá de nuevo.');
    }
    if (mounted) setState(() => _ocupada = null);
  }

  String _errorDeEnvio(Object e, String local) =>
      switch (clasificarErrorCarga(e)) {
        CargaError.fueraDeRango =>
          'Estás a ${distanciaFueraDeRango(e) ?? '?'} m de $local. '
              'Acercate al local para hacerlo.',
        CargaError.precisionBaja =>
          'Tu ubicación es muy imprecisa. Esperá a que mejore el GPS.',
        CargaError.limite => 'Hiciste muchas cargas seguidas. Esperá un rato.',
        CargaError.cuentaRestringida => mensajeRestringido(),
        CargaError.cuentaBaja => mensajeBaja,
        _ => 'No pudimos guardarlo. Probá de nuevo.',
      };

  @override
  Widget build(BuildContext context) {
    final r = _c.respuesta;
    if (_c.cargando && r.misiones.isEmpty) {
      return const Center(child: CircularProgressIndicator());
    }
    if (r.estado != EstadoMisiones.ok || r.misiones.isEmpty) {
      return _Mensaje(
        texto: _c.conError
            ? 'No pudimos traer las misiones. Probá de nuevo en un rato.'
            : r.mensaje,
        onReintentar: () => _c.refrescar(forzar: true),
      );
    }
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Text(
          'Estás en ${r.local!.nombre}',
          style: Theme.of(context).textTheme.titleMedium,
        ),
        const SizedBox(height: 4),
        Text(
          'Son opcionales: si no te sirve una, la salteás.',
          style: Theme.of(context).textTheme.bodySmall,
        ),
        const SizedBox(height: 8),
        for (final m in r.misiones) _tarjeta(context, m),
      ],
    );
  }

  Widget _tarjeta(BuildContext context, Mision m) {
    final quieta = _ocupada != null;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    m.nombre,
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                ),
                Text('+${m.karma}'),
              ],
            ),
            if (m.marca != null) Text(m.marca!),
            const SizedBox(height: 4),
            Text(m.motivo),
            if (m.tipo == TipoMision.refrescar && m.precioActual != null)
              Text('Último precio: ${formatearPrecio(m.precioActual!)}'),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              children: [
                FilledButton(
                  onPressed: quieta ? null : () => _cargar(m),
                  child: const Text('Cargar'),
                ),
                if (m.tipo == TipoMision.refrescar)
                  OutlinedButton(
                    onPressed: quieta ? null : () => _sigueIgual(m),
                    child: const Text('Sigue igual'),
                  ),
                TextButton(
                  onPressed: quieta
                      ? null
                      : () => _responder(m, RespuestaMision.noEncontrado),
                  child: const Text('No lo encuentro'),
                ),
                TextButton(
                  onPressed: quieta
                      ? null
                      : () => _responder(m, RespuestaMision.rechazada),
                  child: const Text('Ahora no'),
                ),
              ],
            ),
            Text(
              '«No lo encuentro» y «Ahora no» no suman karma.',
              style: Theme.of(context).textTheme.bodySmall,
            ),
          ],
        ),
      ),
    );
  }
}

class _Mensaje extends StatelessWidget {
  const _Mensaje({required this.texto, required this.onReintentar});

  final String texto;
  final VoidCallback onReintentar;

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(texto, textAlign: TextAlign.center),
            const SizedBox(height: 16),
            OutlinedButton(
              onPressed: onReintentar,
              child: const Text('Reintentar'),
            ),
          ],
        ),
      ),
    );
  }
}
