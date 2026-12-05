import 'package:material_ui/material_ui.dart';

import '../data/app_info.dart';
import 'google_logo.dart';

/// Primer arranque: la ÚNICA opción es escribir el código (PIN) de invitación.
/// Mientras no haya sesión no se muestra nada más de la app.
class InvitacionScreen extends StatefulWidget {
  const InvitacionScreen({
    super.key,
    required this.onEnviar,
    this.rechazada = false,
    this.onGoogle,
    this.onVolver,
  });

  /// «Iniciar sesión con Google»: para quien ya asoció su cuenta (reinstalación u otro celular).
  /// Sin esto el botón no se muestra.
  final Future<void> Function()? onGoogle;

  /// «Volver»: solo cuando el código que se pide es para un Google nuevo; deja el Google y
  /// vuelve al alta anónima con invitación.
  final VoidCallback? onVolver;

  /// Guarda el código y reintenta el alta. La pantalla la reemplaza el home.
  final Future<void> Function(String codigo) onEnviar;

  /// El backend rechazó el último código (inválido, vencido o ya usado).
  final bool rechazada;

  @override
  State<InvitacionScreen> createState() => _InvitacionScreenState();
}

class _InvitacionScreenState extends State<InvitacionScreen> {
  final _controller = TextEditingController();
  bool _enviando = false;

  Future<void> _google() async {
    if (_enviando) return;
    setState(() => _enviando = true);
    try {
      await widget.onGoogle!();
    } finally {
      if (mounted) setState(() => _enviando = false);
    }
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  Future<void> _enviar() async {
    final codigo = _controller.text.trim();
    if (codigo.isEmpty || _enviando) return;
    setState(() => _enviando = true);
    try {
      await widget.onEnviar(codigo);
    } finally {
      if (mounted) setState(() => _enviando = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final tema = Theme.of(context);
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(32),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 360),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Text(
                    'Almacenero',
                    textAlign: TextAlign.center,
                    style: tema.textTheme.headlineMedium,
                  ),
                  const SizedBox(height: 12),
                  Text(
                    widget.onVolver == null
                        ? 'Para entrar, ingresá el código de invitación '
                              'que te dieron.'
                        : 'Esa cuenta de Google es nueva: ingresá el código de '
                              'invitación que te dieron para crearla.',
                    textAlign: TextAlign.center,
                  ),
                  const SizedBox(height: 32),
                  TextField(
                    controller: _controller,
                    autofocus: true,
                    autocorrect: false,
                    enableSuggestions: false,
                    maxLength: 64,
                    textAlign: TextAlign.center,
                    textInputAction: TextInputAction.done,
                    onSubmitted: (_) => _enviar(),
                    style: tema.textTheme.headlineSmall?.copyWith(
                      letterSpacing: 4,
                    ),
                    decoration: InputDecoration(
                      labelText: 'Código de invitación',
                      counterText: '',
                      errorText: widget.rechazada
                          ? 'Ese código no sirve: ya se usó, venció o está '
                                'mal escrito. Pedí uno nuevo.'
                          : null,
                      errorMaxLines: 3,
                    ),
                  ),
                  const SizedBox(height: 16),
                  FilledButton(
                    onPressed: _enviando ? null : _enviar,
                    child: const Text('Entrar'),
                  ),
                  if (widget.onVolver != null) ...[
                    const SizedBox(height: 8),
                    TextButton(
                      onPressed: _enviando ? null : widget.onVolver,
                      child: const Text('Volver'),
                    ),
                  ],
                  if (widget.onGoogle != null && widget.onVolver == null) ...[
                    const SizedBox(height: 24),
                    const Text(
                      '¿Ya tenés cuenta?',
                      textAlign: TextAlign.center,
                    ),
                    const SizedBox(height: 8),
                    OutlinedButton.icon(
                      onPressed: _enviando ? null : _google,
                      icon: const GoogleLogo(),
                      label: const Text('Iniciar sesión con Google'),
                    ),
                  ],
                  const SizedBox(height: 32),
                  Text(
                    'Versión ${BuildInfo.actual.version}',
                    textAlign: TextAlign.center,
                    style: tema.textTheme.bodySmall,
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

/// 403 `cuenta_fusionada`: un admin unió esta cuenta anónima a otra ligada a Google. No es una baja:
/// se sale entrando con esa cuenta de Google.
class CuentaFusionadaScreen extends StatefulWidget {
  const CuentaFusionadaScreen({super.key, required this.onGoogle});

  final Future<void> Function() onGoogle;

  @override
  State<CuentaFusionadaScreen> createState() => _CuentaFusionadaScreenState();
}

class _CuentaFusionadaScreenState extends State<CuentaFusionadaScreen> {
  bool _enviando = false;

  Future<void> _google() async {
    if (_enviando) return;
    setState(() => _enviando = true);
    try {
      await widget.onGoogle();
    } finally {
      if (mounted) setState(() => _enviando = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Almacenero')),
      body: Center(
        child: Padding(
          padding: const EdgeInsets.all(32),
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 360),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                const Icon(Icons.merge_type, size: 56),
                const SizedBox(height: 16),
                const Text(
                  'Esta cuenta se unió a otra',
                  key: Key('cuenta-fusionada'),
                  textAlign: TextAlign.center,
                  style: TextStyle(fontSize: 22),
                ),
                const SizedBox(height: 12),
                const Text(
                  'Tus precios y tu karma pasaron a tu cuenta de Google. '
                  'Entrá con ella para seguir.',
                  textAlign: TextAlign.center,
                ),
                const SizedBox(height: 24),
                FilledButton.icon(
                  onPressed: _enviando ? null : _google,
                  icon: const GoogleLogo(),
                  label: const Text('Iniciar sesión con Google'),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
