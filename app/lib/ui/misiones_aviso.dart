import 'package:material_ui/material_ui.dart';

import '../data/misiones_control.dart';

/// Aviso arriba del inicio: «Estás en Día Sur · 3 misiones». Se cierra y no vuelve a salir
/// para ese local en esta sesión.
class MisionesAviso extends StatelessWidget {
  const MisionesAviso({super.key, required this.control, required this.onVer});

  final MisionesControl control;
  final VoidCallback onVer;

  @override
  Widget build(BuildContext context) {
    final local = control.respuesta.local;
    final n = control.cantidad;
    return Card(
      color: Theme.of(context).colorScheme.secondaryContainer,
      child: ListTile(
        leading: const Icon(Icons.flag_outlined),
        title: Text(
          'Estás en ${local!.nombre} · $n ${n == 1 ? 'misión' : 'misiones'}',
        ),
        subtitle: const Text('Tocá para verlas'),
        onTap: onVer,
        trailing: IconButton(
          tooltip: 'Cerrar aviso',
          icon: const Icon(Icons.close),
          onPressed: control.cerrarAviso,
        ),
      ),
    );
  }
}
