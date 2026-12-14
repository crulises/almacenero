import 'package:almacenero/app_deps.dart';
import 'package:almacenero/data/api_client.dart';
import 'package:almacenero/data/local_repository.dart';
import 'package:almacenero/data/location_service.dart';
import 'package:almacenero/data/price_repository.dart';
import 'package:almacenero/data/user_repository.dart';
import 'package:almacenero/domain/mision.dart';
import 'package:almacenero/main.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

const _u = Ubicacion(lat: -34.6, lng: -58.4, precisionM: 10);
const _dia = LocalMision(id: 'l1', nombre: 'Día Sur');

const _nueva = Mision(
  id: 'm1',
  ean: '7790070000001',
  nombre: 'Yerba suave',
  tipo: TipoMision.sinPrecio,
  motivo: 'Nadie lo cargó acá todavía',
  karma: 5,
);
const _vieja = Mision(
  id: 'm2',
  ean: '7790070000002',
  nombre: 'Leche entera',
  tipo: TipoMision.refrescar,
  motivo: 'Precio de hace 30 días',
  karma: 3,
  precioActual: '1234.50',
  edadDias: 30,
);

class _Mundo {
  MisionesRespuesta respuesta = const MisionesRespuesta(
    estado: EstadoMisiones.ok,
    mensaje: '',
    local: _dia,
    misiones: [_nueva, _vieja],
  );
  Object? errorAlEnviar;
  bool cumpleLaMision = true;
  int pedidos = 0;
  final llamadas = <String>[];

  AppDeps deps() => AppDeps(
    loadMe: () async =>
        const Me(id: 'u1', alias: 'anon', karma: 0, ligada: true),
    obtenerUbicacion: () async => _u,
    loadMisiones: (_) async {
      pedidos++;
      return respuesta;
    },
    responderMision: (id, r) async => llamadas.add('responder:$id:${r.valor}'),
    sigueIgual:
        ({
          required ean,
          required localId,
          required ubicacion,
          misionId,
          precio,
        }) async {
          llamadas.add('sigue:$ean:$localId:$misionId');
          final e = errorAlEnviar;
          if (e != null) throw e;
          return const PrecioCargado(
            precioId: 'p',
            karma: 9,
            karmaSumado: 1,
            misionCumplida: true,
          );
        },
    cargarPrecioDeMision:
        ({
          required ean,
          required localId,
          required ubicacion,
          misionId,
          precio,
        }) async {
          llamadas.add('cargar:$ean:$localId:$misionId:$precio');
          return PrecioCargado(
            precioId: 'p',
            karma: 14,
            karmaSumado: cumpleLaMision ? 6 : 1,
            misionCumplida: cumpleLaMision,
          );
        },
    loadLocalesCerca: (_) async => const [Local(id: 'l1', nombre: 'Día Sur')],
    guardarInvitacion: (_) async {},
    loadProducto: (_) => throw UnimplementedError(),
    abrirAjustes: () async {},
    crearLocal: ({required nombre, direccion, required ubicacion}) =>
        throw UnimplementedError(),
    loadHistorial: (_) => throw UnimplementedError(),
    loadVigentes: (_, {ubicacion, referencia = false}) =>
        throw UnimplementedError(),
    cargarPrecio: ({
      required ean,
      required localId,
      required precio,
      required ubicacion,
    }) => throw UnimplementedError(),
  );
}

void main() {
  late _Mundo m;
  setUp(() => m = _Mundo());

  Future<void> abrirMisiones(WidgetTester tester) async {
    await tester.pumpWidget(AlmaceneroApp(deps: m.deps()));
    await tester.pumpAndSettle();
    await tester.tap(
      find.descendant(
        of: find.byType(NavigationBar),
        matching: find.text('Misiones'),
      ),
    );
    await tester.pumpAndSettle();
  }

  Finder boton(String texto, String producto) => find.descendant(
    of: find.ancestor(of: find.text(producto), matching: find.byType(Card)),
    matching: find.text(texto),
  );

  testWidgets('«Sigue igual» solo aparece en las de refrescar', (tester) async {
    await abrirMisiones(tester);
    expect(boton('Sigue igual', 'Leche entera'), findsOneWidget);
    expect(boton('Sigue igual', 'Yerba suave'), findsNothing);
    expect(find.text('Precio de hace 30 días'), findsOneWidget);
    expect(find.textContaining(r'1.234,50'), findsOneWidget);
  });

  testWidgets('«Sigue igual» llama al servidor, quita la tarjeta y avisa', (
    tester,
  ) async {
    await abrirMisiones(tester);
    await tester.tap(boton('Sigue igual', 'Leche entera'));
    await tester.pumpAndSettle();
    expect(m.llamadas, ['sigue:7790070000002:l1:m2']);
    expect(find.text('Leche entera'), findsNothing);
    expect(find.textContaining('+1 karma'), findsOneWidget);
  });

  testWidgets('«No lo encuentro» y «Ahora no» responden y quitan la tarjeta', (
    tester,
  ) async {
    await abrirMisiones(tester);
    await tester.tap(boton('No lo encuentro', 'Yerba suave'));
    await tester.pumpAndSettle();
    await tester.tap(boton('Ahora no', 'Leche entera'));
    await tester.pumpAndSettle();
    expect(m.llamadas, [
      'responder:m1:no_encontrado',
      'responder:m2:rechazada',
    ]);
    expect(find.text('Yerba suave'), findsNothing);
    expect(find.text('Leche entera'), findsNothing);
    expect(
      find.text('Por ahora no hay nada para refrescar acá.'),
      findsOneWidget,
    );
  });

  testWidgets('«No lo encuentro» aclara que no suma karma', (tester) async {
    await abrirMisiones(tester);
    expect(find.textContaining('no suman karma'), findsWidgets);
  });

  testWidgets('«Cargar» abre el precio con la misión y la quita al cumplirse', (
    tester,
  ) async {
    await abrirMisiones(tester);
    await tester.tap(boton('Cargar', 'Yerba suave'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField), '2500');
    await tester.tap(find.widgetWithText(FilledButton, 'Cargar precio'));
    await tester.pumpAndSettle();
    expect(m.llamadas.single, startsWith('cargar:7790070000001:l1:m1:'));
    expect(find.text('Yerba suave'), findsNothing);
    expect(find.textContaining('+6 karma'), findsOneWidget);
  });

  testWidgets('un error al enviar deja la tarjeta y lo explica', (
    tester,
  ) async {
    m.errorAlEnviar = ApiException(
      'x',
      statusCode: 403,
      detail: {
        'codigo': 'fuera_de_rango',
        'mensaje': 'estás a 400 m del local',
      },
    );
    await abrirMisiones(tester);
    await tester.tap(boton('Sigue igual', 'Leche entera'));
    await tester.pumpAndSettle();
    expect(find.text('Leche entera'), findsOneWidget);
    expect(find.textContaining('Acercate'), findsOneWidget);
  });

  testWidgets('fuera de un local explica por qué, nunca queda vacío', (
    tester,
  ) async {
    m.respuesta = MisionesRespuesta.sinDatos;
    await abrirMisiones(tester);
    expect(
      find.text('Acercate a un supermercado o despensa para ver misiones.'),
      findsOneWidget,
    );
    expect(find.text('Reintentar'), findsOneWidget);
  });

  testWidgets(
    'si el servidor no dio la misión por cumplida, no se la saca como cumplida',
    (tester) async {
      m.cumpleLaMision =
          false; // por ejemplo, la reserva venció o cargó en otro local
      await abrirMisiones(tester);
      final antes = m.pedidos;
      await tester.tap(boton('Cargar', 'Yerba suave'));
      await tester.pumpAndSettle();
      await tester.enterText(find.byType(TextField), '2500');
      await tester.tap(find.widgetWithText(FilledButton, 'Cargar precio'));
      await tester.pumpAndSettle();
      expect(find.textContaining('Precio cargado'), findsOneWidget);
      expect(find.textContaining('+6 karma'), findsNothing);
      expect(m.pedidos, greaterThan(antes)); // se vuelve a pedir la lista real
    },
  );
}
