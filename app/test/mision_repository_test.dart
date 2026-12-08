import 'dart:convert';

import 'package:almacenero/data/api_client.dart';
import 'package:almacenero/data/auth_repository.dart';
import 'package:almacenero/data/authed_api.dart';
import 'package:almacenero/data/location_service.dart';
import 'package:almacenero/data/mision_repository.dart';
import 'package:almacenero/data/session.dart';
import 'package:almacenero/domain/mision.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

class _MemoryStore implements SessionStore {
  Session? session;

  @override
  Future<Session?> read() async => session;

  @override
  Future<void> write(Session s) async => session = s;

  @override
  Future<void> clear() async => session = null;
}

const _mision = {
  'id': 'm1',
  'ean': '7790070411112',
  'nombre': 'Leche entera',
  'marca': 'La Serenísima',
  'tipo': 'refrescar',
  'motivo': 'Precio de hace 30 días',
  'karma': 3,
  'precio_actual': '1234.50',
  'edad_dias': 30,
  'vence_en': '2026-12-08T18:00:00Z',
};

void main() {
  late List<http.Request> pedidos;
  late int estado;
  late String cuerpo;

  MisionRepository build() {
    final client = MockClient((request) async {
      pedidos.add(request);
      if (request.url.path.startsWith('/v1/auth/')) {
        return http.Response(
          jsonEncode({
            'access_token': 'acc',
            'refresh_token': 'ref',
            'expires_in': 3600,
          }),
          200,
        );
      }
      return http.Response(
        cuerpo,
        estado,
        headers: {'content-type': 'application/json; charset=utf-8'},
      );
    });
    final api = ApiClient(baseUrl: 'http://x', httpClient: client);
    return MisionRepository(
      api: AuthedApi(
        api: api,
        auth: AuthRepository(api: api, store: _MemoryStore()),
      ),
    );
  }

  setUp(() {
    pedidos = [];
    estado = 200;
    cuerpo = '{}';
  });

  test('pedir: manda la ubicación y parsea las misiones', () async {
    cuerpo = jsonEncode({
      'estado': 'ok',
      'mensaje': '',
      'local': {'id': 'l1', 'nombre': 'Día Sur'},
      'cantidad': 1,
      'misiones': [_mision],
    });
    final r = await build().pedir(
      const Ubicacion(lat: -34.6, lng: -58.4, precisionM: 12),
    );

    final get = pedidos.last;
    expect(get.method, 'GET');
    expect(get.url.path, '/v1/misiones');
    expect(get.url.queryParameters, {
      'lat': '-34.6',
      'lng': '-58.4',
      'precision_m': '12.0',
    });
    expect(r.estado, EstadoMisiones.ok);
    expect(r.local!.nombre, 'Día Sur');
    expect(r.cantidad, 1);
    final m = r.misiones.single;
    expect(m.id, 'm1');
    expect(m.tipo, TipoMision.refrescar);
    expect(m.precioActual, '1234.50');
    expect(m.karma, 3);
    expect(m.motivo, 'Precio de hace 30 días');
  });

  test('parsea los cuatro estados', () async {
    final esperados = {
      'ok': EstadoMisiones.ok,
      'sin_ubicacion_precisa': EstadoMisiones.sinUbicacionPrecisa,
      'fuera_de_local': EstadoMisiones.fueraDeLocal,
      'local_no_habilitado': EstadoMisiones.localNoHabilitado,
    };
    for (final e in esperados.entries) {
      cuerpo = jsonEncode({
        'estado': e.key,
        'mensaje': 'texto',
        'local': null,
        'cantidad': 0,
        'misiones': <Object>[],
      });
      final r = await build().pedir(const Ubicacion(lat: 0, lng: 0));
      expect(r.estado, e.value, reason: e.key);
      expect(r.mensaje, 'texto');
      expect(r.local, isNull);
    }
  });

  test('responder: POST al endpoint de la misión (204 sin cuerpo)', () async {
    estado = 204;
    cuerpo = '';
    await build().responder('m1', RespuestaMision.noEncontrado);

    final post = pedidos.last;
    expect(post.method, 'POST');
    expect(post.url.path, '/v1/misiones/m1/responder');
    expect(jsonDecode(post.body), {'respuesta': 'no_encontrado'});
  });
}
