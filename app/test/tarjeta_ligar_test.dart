import 'package:almacenero/app_deps.dart';
import 'package:almacenero/data/api_client.dart';
import 'package:almacenero/data/auth_repository.dart';
import 'package:almacenero/data/user_repository.dart';
import 'package:almacenero/main.dart';
import 'package:almacenero/ui/google_logo.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

/// Estado de mentira del backend + del celular para probar los flujos de Google.
class _Mundo {
  bool ligada = false;
  bool sugerir = true;
  bool oculto = false;
  Object? errorAlLigar;
  Object? errorAlEntrar;
  final llamadas = <String>[];
  bool sinSesion = false;
  bool fusionada = false;

  AppDeps deps() => AppDeps(
    loadMe: () async {
      if (sinSesion) throw const InvitacionRequerida();
      if (fusionada) {
        throw ApiException(
          'Error 403',
          statusCode: 403,
          detail: {'codigo': 'cuenta_fusionada'},
        );
      }
      return Me(
        id: 'u1',
        alias: 'anon-abc123',
        karma: 5,
        ligada: ligada,
        sugerirLigar: sugerir && !ligada,
      );
    },
    ligarConGoogle: () async {
      llamadas.add('ligar');
      final e = errorAlLigar;
      if (e != null) throw e;
      ligada = true;
    },
    entrarConGoogle: ({String? codigoInvitacion}) async {
      llamadas.add('entrar:${codigoInvitacion ?? '-'}');
      final e = errorAlEntrar;
      if (e != null) {
        errorAlEntrar = null;
        throw e;
      }
      sinSesion = false;
      fusionada = false;
    },
    descartarGooglePendiente: () => llamadas.add('descartar'),
    leerAvisoLigarOculto: () async => oculto,
    ocultarAvisoLigar: () async {
      llamadas.add('ocultar');
      oculto = true;
    },
    guardarInvitacion: (_) async {},
    loadProducto: (_) => throw UnimplementedError(),
    obtenerUbicacion: () => throw UnimplementedError(),
    abrirAjustes: () async {},
    loadLocalesCerca: (_) => throw UnimplementedError(),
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

  Future<void> abrir(WidgetTester tester) async {
    await tester.pumpWidget(AlmaceneroApp(deps: m.deps()));
    await tester.pumpAndSettle();
  }

  group('tarjeta «Protegé tu cuenta»', () {
    testWidgets('aparece cuando el backend lo sugiere', (tester) async {
      await abrir(tester);
      expect(find.text('Protegé tu cuenta'), findsOneWidget);
      expect(
        find.textContaining('Asociá una cuenta de Google'),
        findsOneWidget,
      );
      expect(find.textContaining('ligar'), findsNothing);
      expect(find.byType(GoogleLogo), findsOneWidget);
    });

    testWidgets('no aparece si no se sugiere', (tester) async {
      m.sugerir = false;
      await abrir(tester);
      expect(find.text('Protegé tu cuenta'), findsNothing);
    });

    testWidgets('no aparece si se la ocultó con «Luego»', (tester) async {
      m.oculto = true;
      await abrir(tester);
      expect(find.text('Protegé tu cuenta'), findsNothing);
    });

    testWidgets('«Luego» la oculta y lo recuerda', (tester) async {
      await abrir(tester);
      await tester.tap(find.text('Luego'));
      await tester.pumpAndSettle();
      expect(find.text('Protegé tu cuenta'), findsNothing);
      expect(m.llamadas, ['ocultar']);
    });

    testWidgets(
      '«Asociar cuenta de Google» asocia, refresca /me y desaparece',
      (tester) async {
        await abrir(tester);
        await tester.tap(find.text('Asociar cuenta de Google'));
        await tester.pumpAndSettle();
        expect(m.llamadas, ['ligar']);
        expect(find.text('Protegé tu cuenta'), findsNothing);
      },
    );

    testWidgets('si se cierra el selector de Google lo avisa y sigue', (
      tester,
    ) async {
      m.errorAlLigar = const GoogleCancelado();
      await abrir(tester);
      await tester.tap(find.text('Asociar cuenta de Google'));
      await tester.pumpAndSettle();
      expect(find.text('Protegé tu cuenta'), findsOneWidget);
      expect(find.textContaining('canceló'), findsOneWidget);
    });

    testWidgets(
      'un error de Google muestra el detalle para poder diagnosticar',
      (tester) async {
        m.errorAlLigar = const GoogleFallo('falta GOOGLE_WEB_CLIENT_ID');
        await abrir(tester);
        await tester.tap(find.text('Asociar cuenta de Google'));
        await tester.pumpAndSettle();
        expect(
          find.textContaining('falta GOOGLE_WEB_CLIENT_ID'),
          findsOneWidget,
        );
      },
    );

    testWidgets('si ese Google ya tiene cuenta, ofrece entrar con ella', (
      tester,
    ) async {
      m.errorAlLigar = const GoogleYaLigado();
      await abrir(tester);
      await tester.tap(find.text('Asociar cuenta de Google'));
      await tester.pumpAndSettle();
      expect(find.text('Ese Google ya tiene una cuenta'), findsOneWidget);
      await tester.tap(find.text('Entrar con esa cuenta'));
      await tester.pumpAndSettle();
      expect(m.llamadas, ['ligar', 'entrar:-']);
    });

    testWidgets(
      'ese Google no es cuenta del servidor: pide el código y entra',
      (tester) async {
        m.errorAlLigar = const GoogleYaLigado();
        m.errorAlEntrar = const InvitacionRequerida();
        await abrir(tester);
        await tester.tap(find.text('Asociar cuenta de Google'));
        await tester.pumpAndSettle();
        await tester.tap(find.text('Entrar con esa cuenta'));
        await tester.pumpAndSettle();
        expect(find.text('Hace falta un código de invitación'), findsOneWidget);
        await tester.enterText(
          find.descendant(
            of: find.byType(AlertDialog),
            matching: find.byType(TextField),
          ),
          'bueno',
        );
        await tester.tap(find.text('Entrar'));
        await tester.pumpAndSettle();
        expect(m.llamadas, ['ligar', 'entrar:-', 'entrar:bueno']);
      },
    );

    testWidgets('un error inesperado se avisa sin romper', (tester) async {
      m.errorAlLigar = Exception('boom');
      await abrir(tester);
      await tester.tap(find.text('Asociar cuenta de Google'));
      await tester.pumpAndSettle();
      expect(find.byType(SnackBar), findsOneWidget);
      expect(find.text('Protegé tu cuenta'), findsOneWidget);
    });
  });

  group('Acerca de › Cuenta', () {
    Future<void> irAAcerca(WidgetTester tester) async {
      await abrir(tester);
      await tester.tap(find.byTooltip('Acerca de'));
      await tester.pumpAndSettle();
    }

    testWidgets('cuenta anónima: ofrece ligarla', (tester) async {
      m.sugerir = false; // aunque no haya tarjeta, desde Acerca se puede
      await irAAcerca(tester);
      expect(find.text('Asociar cuenta de Google'), findsOneWidget);
      expect(find.byType(GoogleLogo), findsOneWidget);
      await tester.tap(find.text('Asociar cuenta de Google'));
      await tester.pumpAndSettle();
      expect(m.llamadas, ['ligar']);
      expect(find.text('Tu cuenta está asociada a Google'), findsOneWidget);
    });

    testWidgets('cuenta ligada: lo dice y no ofrece nada', (tester) async {
      m.ligada = true;
      await irAAcerca(tester);
      expect(find.text('Tu cuenta está asociada a Google'), findsOneWidget);
      expect(find.text('Asociar cuenta de Google'), findsNothing);
    });
  });

  group('pantalla de invitación › Iniciar sesión con Google', () {
    setUp(() => m.sinSesion = true);

    testWidgets('cuenta ya ligada: entra y carga la app', (tester) async {
      await abrir(tester);
      expect(find.text('Código de invitación'), findsOneWidget);
      expect(find.byType(GoogleLogo), findsOneWidget);
      await tester.tap(find.text('Iniciar sesión con Google'));
      await tester.pumpAndSettle();
      expect(m.llamadas, ['entrar:-']);
      expect(find.text('anon-abc123'), findsOneWidget);
    });

    testWidgets('Google nuevo con invitación: pide el código y reintenta', (
      tester,
    ) async {
      m.errorAlEntrar = const InvitacionRequerida();
      await abrir(tester);
      await tester.tap(find.text('Iniciar sesión con Google'));
      await tester.pumpAndSettle();
      expect(find.text('Código de invitación'), findsOneWidget);
      await tester.enterText(find.byType(TextField).first, 'bueno');
      await tester.tap(find.text('Entrar'));
      await tester.pumpAndSettle();
      expect(m.llamadas, ['entrar:-', 'entrar:bueno']);
      expect(find.text('anon-abc123'), findsOneWidget);
    });

    testWidgets('«Volver» descarta el Google y el código va al alta anónima', (
      tester,
    ) async {
      m.errorAlEntrar = const InvitacionRequerida();
      await abrir(tester);
      await tester.tap(find.text('Iniciar sesión con Google'));
      await tester.pumpAndSettle();
      expect(find.text('Volver'), findsOneWidget);
      await tester.tap(find.text('Volver'));
      await tester.pumpAndSettle();
      expect(m.llamadas, ['entrar:-', 'descartar']);
      expect(find.text('Volver'), findsNothing);
      expect(find.text('Iniciar sesión con Google'), findsOneWidget);
      m.sinSesion = false;
      await tester.enterText(find.byType(TextField).first, 'bueno');
      await tester.tap(find.text('Entrar'));
      await tester.pumpAndSettle();
      expect(m.llamadas, ['entrar:-', 'descartar']); // no pasó por Google
    });

    testWidgets('código rechazado: lo avisa y sigue en la pantalla', (
      tester,
    ) async {
      m.errorAlEntrar = const InvitacionRequerida();
      await abrir(tester);
      await tester.tap(find.text('Iniciar sesión con Google'));
      await tester.pumpAndSettle();
      m.errorAlEntrar = const InvitacionRequerida(rechazada: true);
      await tester.enterText(find.byType(TextField).first, 'malo');
      await tester.tap(find.text('Entrar'));
      await tester.pumpAndSettle();
      expect(find.textContaining('Ese código no sirve'), findsOneWidget);
    });

    testWidgets('si se cierra el selector de Google lo avisa y sigue', (
      tester,
    ) async {
      m.errorAlEntrar = const GoogleCancelado();
      await abrir(tester);
      await tester.tap(find.text('Iniciar sesión con Google'));
      await tester.pumpAndSettle();
      expect(find.text('Código de invitación'), findsOneWidget);
      expect(find.textContaining('canceló'), findsOneWidget);
    });
  });

  group('cuenta fusionada (403 cuenta_fusionada)', () {
    testWidgets('muestra una salida: entrar con Google', (tester) async {
      m.fusionada = true;
      await abrir(tester);
      expect(find.byKey(const Key('cuenta-fusionada')), findsOneWidget);
      expect(find.text('Iniciar sesión con Google'), findsOneWidget);
      await tester.tap(find.text('Iniciar sesión con Google'));
      await tester.pumpAndSettle();
      expect(m.llamadas, ['entrar:-']);
      expect(find.byKey(const Key('cuenta-fusionada')), findsNothing);
      expect(find.text('anon-abc123'), findsOneWidget);
    });
  });
}
