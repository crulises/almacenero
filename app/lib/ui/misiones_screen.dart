import 'package:material_ui/material_ui.dart';

import '../app_deps.dart';
import '../data/misiones_control.dart';
import '../domain/mision.dart';

/// Pestaña «Misiones»: lo que conviene cargar o refrescar en el local donde estás.
class MisionesScreen extends StatelessWidget {
  const MisionesScreen({super.key, required this.control, required this.deps});

  final MisionesControl control;
  final AppDeps deps;

  @override
  Widget build(BuildContext context) {
    final r = control.respuesta;
    if (control.cargando && r.misiones.isEmpty) {
      return const Center(child: CircularProgressIndicator());
    }
    if (r.estado != EstadoMisiones.ok || r.misiones.isEmpty) {
      return _Mensaje(
        texto: control.conError
            ? 'No pudimos traer las misiones. Probá de nuevo en un rato.'
            : r.mensaje,
        onReintentar: () => control.refrescar(forzar: true),
      );
    }
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Text(
          'Estás en ${r.local!.nombre}',
          style: Theme.of(context).textTheme.titleMedium,
        ),
        const SizedBox(height: 8),
        for (final m in r.misiones)
          Card(
            child: ListTile(
              title: Text(m.nombre),
              subtitle: Text(m.motivo),
              trailing: Text('+${m.karma}'),
            ),
          ),
      ],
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
