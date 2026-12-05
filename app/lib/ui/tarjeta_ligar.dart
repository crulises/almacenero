import 'package:material_ui/material_ui.dart';

import '../app_deps.dart';
import '../data/auth_repository.dart';
import 'google_logo.dart';

void _avisar(ScaffoldMessengerState mensajes, String texto) =>
    mensajes.showSnackBar(SnackBar(content: Text(texto)));

/// Un fallo de Google trae una explicación larga: se deja más tiempo en pantalla.
void avisarFalloGoogle(ScaffoldMessengerState mensajes, GoogleFallo e) =>
    mensajes.showSnackBar(
      SnackBar(
        content: Text('Google falló: ${e.detalle}'),
        duration: const Duration(seconds: 15),
        showCloseIcon: true,
      ),
    );

/// Liga la cuenta actual a un Google (el flujo que comparten la tarjeta y «Acerca de»).
/// Devuelve `true` si la sesión cambió (se ligó, o se entró a la cuenta que ese Google ya
/// tenía): quien llama refresca lo que muestra. Cerrar el selector no hace nada; un fallo
/// inesperado se avisa con un mensaje.
Future<bool> ligarCuentaConGoogle(BuildContext context, AppDeps deps) async {
  final mensajes = ScaffoldMessenger.of(context);
  try {
    await deps.ligarConGoogle();
    return true;
  } on GoogleCancelado {
    _avisar(mensajes, 'Se canceló el ingreso con Google.');
    return false;
  } on GoogleFallo catch (e) {
    avisarFalloGoogle(mensajes, e);
    return false;
  } on GoogleYaLigado {
    if (!context.mounted) return false;
    final entrar = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Ese Google ya tiene una cuenta'),
        content: const Text(
          'No se puede asociar a esta cuenta porque ese Google ya está asociado '
          'a otra. Podés entrar con esa cuenta: esta quedará aparte.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(false),
            child: const Text('Cancelar'),
          ),
          FilledButton(
            onPressed: () => Navigator.of(ctx).pop(true),
            child: const Text('Entrar con esa cuenta'),
          ),
        ],
      ),
    );
    if (entrar != true) return false;
    try {
      await deps.entrarConGoogle();
      return true;
    } on InvitacionRequerida catch (e) {
      // Ese Google existe en el proveedor de auth pero el servidor no lo conoce como
      // cuenta: entra como alta nueva y, con `solo_invitacion`, pide el código.
      if (!context.mounted) return false;
      final codigo = await _pedirCodigo(context, rechazado: e.rechazada);
      if (codigo == null || codigo.isEmpty) return false;
      try {
        await deps.entrarConGoogle(codigoInvitacion: codigo);
        return true;
      } on InvitacionRequerida {
        _avisar(
          mensajes,
          'Ese código no sirve: ya se usó, venció o está mal escrito.',
        );
        return false;
      } catch (_) {
        _avisar(mensajes, 'No pudimos entrar. Probá de nuevo.');
        return false;
      }
    } on GoogleCancelado {
      _avisar(mensajes, 'Se canceló el ingreso con Google.');
      return false;
    } on GoogleFallo catch (e) {
      avisarFalloGoogle(mensajes, e);
      return false;
    } catch (_) {
      mensajes.showSnackBar(
        const SnackBar(content: Text('No pudimos entrar. Probá de nuevo.')),
      );
      return false;
    }
  } catch (_) {
    mensajes.showSnackBar(
      const SnackBar(
        content: Text('No pudimos ligar la cuenta. Probá de nuevo.'),
      ),
    );
    return false;
  }
}

/// «Protegé tu cuenta»: se ofrece cuando el karma ya vale la pena cuidar (lo decide el
/// backend con `sugerir_ligar`). «Luego» la oculta unos días.
class TarjetaLigar extends StatefulWidget {
  const TarjetaLigar({
    super.key,
    required this.deps,
    required this.onLigada,
    required this.onLuego,
  });

  final AppDeps deps;

  /// La sesión cambió: refrescar `/me`.
  final VoidCallback onLigada;
  final VoidCallback onLuego;

  @override
  State<TarjetaLigar> createState() => _TarjetaLigarState();
}

class _TarjetaLigarState extends State<TarjetaLigar> {
  bool _ocupada = false;

  Future<void> _ligar() async {
    if (_ocupada) return;
    setState(() => _ocupada = true);
    final cambio = await ligarCuentaConGoogle(context, widget.deps);
    if (!mounted) return;
    setState(() => _ocupada = false);
    if (cambio) widget.onLigada();
  }

  @override
  Widget build(BuildContext context) {
    final tema = Theme.of(context);
    return Card(
      color: tema.colorScheme.secondaryContainer,
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('Protegé tu cuenta', style: tema.textTheme.titleMedium),
            const SizedBox(height: 8),
            const Text(
              'Asociá una cuenta de Google para poder iniciar sesión en esta '
              'cuenta desde otro celular o después de reinstalar la app.',
            ),
            const SizedBox(height: 12),
            // Wrap, no Row: en pantallas angostas los botones pasan a otra línea
            // en vez de desbordar.
            Wrap(
              alignment: WrapAlignment.end,
              crossAxisAlignment: WrapCrossAlignment.center,
              spacing: 8,
              runSpacing: 4,
              children: [
                TextButton(
                  onPressed: _ocupada ? null : widget.onLuego,
                  child: const Text('Luego'),
                ),
                FilledButton.icon(
                  onPressed: _ocupada ? null : _ligar,
                  icon: const GoogleLogo(),
                  label: const Text('Asociar cuenta de Google'),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

Future<String?> _pedirCodigo(BuildContext context, {bool rechazado = false}) {
  final controller = TextEditingController();
  return showDialog<String>(
    context: context,
    builder: (ctx) => AlertDialog(
      title: const Text('Hace falta un código de invitación'),
      content: TextField(
        controller: controller,
        autofocus: true,
        autocorrect: false,
        decoration: InputDecoration(
          labelText: 'Código de invitación',
          errorText: rechazado ? 'Ese código no sirve' : null,
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.of(ctx).pop(),
          child: const Text('Cancelar'),
        ),
        FilledButton(
          onPressed: () => Navigator.of(ctx).pop(controller.text.trim()),
          child: const Text('Entrar'),
        ),
      ],
    ),
  );
}
