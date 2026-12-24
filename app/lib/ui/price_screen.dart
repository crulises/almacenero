import 'package:material_ui/material_ui.dart';

import '../app_deps.dart';
import '../data/api_client.dart';
import '../data/local_repository.dart';
import '../data/location_service.dart';
import '../data/price_repository.dart';
import '../data/product_repository.dart';
import '../domain/precio.dart';
import 'create_local_dialog.dart';
import 'moderacion.dart';

/// Carga el precio de un producto en el local. Al guardar vuelve a la ficha del producto
/// (`pop` con el [PrecioCargado]); la ficha avisa y se recarga. No hay pantalla de éxito.
class PriceScreen extends StatefulWidget {
  const PriceScreen({
    super.key,
    required this.producto,
    required this.deps,
    this.localId,
    this.misionId,
    this.corrigePrecioId,
  });

  final Producto producto;
  final AppDeps deps;

  /// Si viene (desde una misión), se elige ese local en vez del más cercano.
  final String? localId;

  /// La misión que cumple esta carga (suma su bonus de karma).
  final String? misionId;

  /// El «No» de la ficha: el precio que esta carga reemplaza (junto con [localId]).
  final String? corrigePrecioId;

  @override
  State<PriceScreen> createState() => _PriceScreenState();
}

class _PriceScreenState extends State<PriceScreen> {
  late Future<void> _contexto = _cargarContexto();
  final _precioController = TextEditingController();
  Ubicacion? _ubicacion;
  List<Local> _locales = [];
  Local? _elegido;
  String? _errorCampo;
  String? _errorEnvio;
  bool _enviando = false;

  /// Ubicación del usuario y locales a su alrededor (el más cercano, elegido).
  Future<void> _cargarContexto() async {
    final ubicacion = await widget.deps.obtenerUbicacion();
    final locales = await widget.deps.loadLocalesCerca(ubicacion);
    _ubicacion = ubicacion;
    _locales = locales;
    _elegido = locales.isEmpty
        ? null
        : locales.firstWhere(
            (l) => l.id == widget.localId,
            orElse: () => locales.first,
          );
  }

  @override
  void dispose() {
    _precioController.dispose();
    super.dispose();
  }

  void _reintentarContexto() {
    setState(() {
      _contexto = _cargarContexto();
    });
  }

  Future<void> _crearLocal() async {
    final local = await mostrarCrearLocal(
      context,
      deps: widget.deps,
      ubicacion: _ubicacion!,
    );
    if (local == null || !mounted) return;
    setState(() {
      _locales = [local, ..._locales];
      _elegido = local;
    });
  }

  Future<void> _cambiarLocal() async {
    final elegido = await showModalBottomSheet<Object>(
      context: context,
      builder: (context) => SafeArea(
        child: ListView(
          shrinkWrap: true,
          children: [
            const ListTile(title: Text('¿En qué local estás?')),
            for (final l in _locales)
              ListTile(
                title: Text(l.nombre),
                subtitle: Text(_detalleLocal(l)),
                selected: l.id == _elegido?.id,
                onTap: () => Navigator.of(context).pop(l),
              ),
            ListTile(
              leading: const Icon(Icons.add_location_alt),
              title: const Text('Es otro local: crear uno nuevo aquí'),
              onTap: () => Navigator.of(context).pop('crear'),
            ),
          ],
        ),
      ),
    );
    if (!mounted) return;
    if (elegido is Local) {
      setState(() => _elegido = elegido);
    } else if (elegido == 'crear') {
      await _crearLocal();
    }
  }

  String _detalleLocal(Local l) => [
    if (l.distanciaM != null) 'a ${l.distanciaM!.round()} m',
    if (!l.verificado) 'sin verificar',
  ].join(' · ');

  Future<bool> _confirmarDesvio(String precio, String anterior) async =>
      await showDialog<bool>(
        context: context,
        builder: (context) => AlertDialog(
          title: Text('¿Está bien ${formatearPrecio(precio)}?'),
          content: Text(
            'El último precio cargado en este local fue '
            '${formatearPrecio(anterior)}.',
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(context).pop(false),
              child: const Text('Corregir'),
            ),
            FilledButton(
              onPressed: () => Navigator.of(context).pop(true),
              child: const Text('Sí, guardar'),
            ),
          ],
        ),
      ) ??
      false;

  Future<void> _enviar(Local local, {bool desvioVisto = false}) async {
    final precio = parsearPrecio(_precioController.text);
    if (precio == null) {
      setState(() {
        _errorCampo = 'Ingresá un precio mayor a 0 (ej. 1234,50)';
        _errorEnvio = null;
      });
      return;
    }
    setState(() {
      _errorCampo = null;
      _errorEnvio = null;
      _enviando = true;
    });
    try {
      // Ubicación fresca: el usuario pudo moverse desde que abrió la pantalla.
      final ubicacion = await widget.deps.obtenerUbicacion().catchError(
        (Object _) => _ubicacion!,
      );
      final misionId = widget.misionId;
      final corrige = widget.corrigePrecioId;
      // Si cambió de local, ya no está corrigiendo aquel precio.
      final corrigiendo = local.id == widget.localId ? corrige : null;
      final resultado = desvioVisto
          ? await widget.deps.cargarPrecioDesviado(
              ean: widget.producto.ean,
              localId: local.id,
              precio: precio,
              ubicacion: ubicacion,
              misionId: misionId,
              corrigePrecioId: corrigiendo,
            )
          : corrigiendo != null
          ? await widget.deps.corregirPrecio(
              ean: widget.producto.ean,
              localId: local.id,
              precio: precio,
              ubicacion: ubicacion,
              corrigePrecioId: corrigiendo,
            )
          : misionId == null
          ? await widget.deps.cargarPrecio(
              ean: widget.producto.ean,
              localId: local.id,
              precio: precio,
              ubicacion: ubicacion,
            )
          : await widget.deps.cargarPrecioDeMision(
              ean: widget.producto.ean,
              localId: local.id,
              precio: precio,
              ubicacion: ubicacion,
              misionId: misionId,
            );
      if (!mounted) return;
      Navigator.of(context).pop(resultado);
    } on Object catch (e) {
      if (!mounted) return;
      if (clasificarErrorCarga(e) == CargaError.desvio && !desvioVisto) {
        final anterior = (e as ApiException).detail as Map;
        // Sin spinner detrás del diálogo: todavía no se está enviando nada.
        setState(() => _enviando = false);
        final guardar = await _confirmarDesvio(
          precio,
          anterior['anterior'] as String,
        );
        if (!mounted) return;
        if (guardar) await _enviar(local, desvioVisto: true);
        return;
      }
      setState(() {
        _enviando = false;
        _errorEnvio = switch (clasificarErrorCarga(e)) {
          CargaError.noEncontrado =>
            'No encontramos el producto o el local. Probá de nuevo más tarde.',
          CargaError.precioInvalido => 'El servidor rechazó ese precio.',
          CargaError.fueraDeRango =>
            'Estás a ${distanciaFueraDeRango(e) ?? '?'} m de ${local.nombre}. '
                'Acercate al local para cargar el precio.',
          CargaError.precisionBaja =>
            'Tu ubicación es muy imprecisa. Esperá unos segundos a que '
                'mejore el GPS y probá de nuevo.',
          CargaError.limite => 'Cargaste muchos precios seguidos. Esperá un rato y probá de nuevo.',
          CargaError.cuentaRestringida => mensajeRestringido(),
          CargaError.cuentaBaja => mensajeBaja,
          CargaError.desvio => 'Revisá el precio y probá de nuevo.',
          CargaError.precioCambio =>
            'Ese precio ya cambió. Volvé a la ficha para ver el nuevo.',
          CargaError.otro => 'No pudimos cargar el precio. Probá de nuevo.',
        };
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Cargar precio')),
      body: Padding(
        padding: const EdgeInsets.all(24),
        child: FutureBuilder<void>(
          future: _contexto,
          builder: (context, snapshot) {
            if (snapshot.connectionState != ConnectionState.done) {
              return const Center(child: CircularProgressIndicator());
            }
            if (snapshot.hasError) return _errorContexto(snapshot.error!);
            final local = _elegido;
            if (local == null) return _sinLocales();
            return _formulario(context, local);
          },
        ),
      ),
    );
  }

  Widget _formulario(BuildContext context, Local local) {
    final texto = Theme.of(context).textTheme;
    final p = widget.producto;
    return ListView(
      children: [
        Text(p.nombre, style: texto.headlineSmall),
        if (p.tamano != null) Text(p.tamano!, style: texto.bodyLarge),
        const SizedBox(height: 4),
        Row(
          children: [
            Expanded(
              child: Text(
                'en ${local.nombre}'
                '${local.verificado ? '' : ' (sin verificar)'}',
                style: texto.bodyMedium,
              ),
            ),
            TextButton(
              onPressed: _enviando ? null : _cambiarLocal,
              child: const Text('Cambiar'),
            ),
          ],
        ),
        const SizedBox(height: 24),
        TextField(
          controller: _precioController,
          autofocus: true,
          enabled: !_enviando,
          keyboardType: const TextInputType.numberWithOptions(decimal: true),
          textInputAction: TextInputAction.done,
          onSubmitted: (_) => _enviar(local),
          decoration: InputDecoration(
            labelText: 'Precio de góndola',
            prefixText: r'$ ',
            errorText: _errorCampo,
          ),
        ),
        if (_errorEnvio != null) ...[
          const SizedBox(height: 12),
          Text(
            _errorEnvio!,
            style: TextStyle(color: Theme.of(context).colorScheme.error),
          ),
        ],
        const SizedBox(height: 24),
        FilledButton(
          onPressed: _enviando ? null : () => _enviar(local),
          child: _enviando
              ? const SizedBox(
                  height: 20,
                  width: 20,
                  child: CircularProgressIndicator(strokeWidth: 2),
                )
              : const Text('Cargar precio'),
        ),
      ],
    );
  }

  Widget _errorContexto(Object error) {
    final tipo = clasificarErrorUbicacion(error);
    final mensaje = switch (tipo) {
      UbicacionError.permisoDenegado =>
        'Necesitamos tu ubicación para saber en qué local estás.',
      UbicacionError.permisoDenegadoParaSiempre => 'Negaste el permiso de ubicación. Activalo desde los ajustes de la app.',
      UbicacionError.servicioApagado =>
        'Prendé la ubicación (GPS) del teléfono para continuar.',
      UbicacionError.otro =>
        'No pudimos obtener tu ubicación ni los locales cerca.',
    };
    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(mensaje, textAlign: TextAlign.center),
          const SizedBox(height: 12),
          if (tipo == UbicacionError.permisoDenegadoParaSiempre) ...[
            FilledButton(
              onPressed: widget.deps.abrirAjustes,
              child: const Text('Abrir ajustes'),
            ),
            const SizedBox(height: 8),
          ],
          FilledButton(
            onPressed: _reintentarContexto,
            child: const Text('Reintentar'),
          ),
        ],
      ),
    );
  }

  Widget _sinLocales() {
    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          const Text(
            'No hay locales registrados cerca de acá.',
            textAlign: TextAlign.center,
          ),
          const SizedBox(height: 12),
          FilledButton.icon(
            onPressed: _crearLocal,
            icon: const Icon(Icons.add_location_alt),
            label: const Text('Crear local aquí'),
          ),
        ],
      ),
    );
  }
}
