import 'dart:convert';

import 'package:almacenero/data/api_client.dart';
import 'package:almacenero/data/auth_repository.dart';
import 'package:almacenero/data/authed_api.dart';
import 'package:almacenero/data/local_repository.dart';
import 'package:almacenero/data/location_service.dart';
import 'package:almacenero/data/price_repository.dart';
import 'package:almacenero/data/session.dart';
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

void main() {
  late List<http.Request> pedidos;
  late int Function(http.Request) estado;
  late Object cuerpo;

  AuthedApi build() {
    final client = MockClient((request) async {
      pedidos.add(request);
      if (request.url.path.startsWith('/v1/auth/')) {
        return http.Response(
          jsonEncode({
            'access_token': 'acc${pedidos.length}',
            'refresh_token': 'ref',
            'expires_in': 3600,
          }),
          200,
        );
      }
      final status = estado(request);
      return http.Response(status < 300 ? jsonEncode(cuerpo) : '{}', status);
    });
    final api = ApiClient(baseUrl: 'http://x', httpClient: client);
    return AuthedApi(
      api: api,
      auth: AuthRepository(api: api, store: _MemoryStore()),
    );
  }

  setUp(() {
    pedidos = [];
    estado = (_) => 201;
    cuerpo = {'precio_id': 'pr1', 'karma': 4};
  });

  group('PriceRepository', () {
    test('cargar: manda el JSON con el token y devuelve el karma', () async {
      final r = await PriceRepository(api: build()).cargar(
        ean: '7790070411112',
        localId: 'l1',
        precio: '1234.50',
        ubicacion: const Ubicacion(lat: -34.6, lng: -58.4, precisionM: 12),
      );

      final post = pedidos.last;
      expect(post.method, 'POST');
      expect(post.url.path, '/v1/precios');
      expect(post.headers['Authorization'], startsWith('Bearer acc'));
      expect(jsonDecode(post.body), {
        'ean': '7790070411112',
        'local_id': 'l1',
        // string, no número: el precio nunca pasa por double
        'precio': '1234.50',
        // el backend valida que esté cerca del local (geofence)
        'lat': -34.6,
        'lng': -58.4,
        'precision_m': 12,
      });
      expect(r.precioId, 'pr1');
      expect(r.karma, 4);
    });

    test('cargar con misión manda mision_id', () async {
      await PriceRepository(api: build()).cargar(
        ean: '7790070411112',
        localId: 'l1',
        precio: '10.00',
        ubicacion: const Ubicacion(lat: 0, lng: 0),
        misionId: 'm1',
      );
      expect(jsonDecode(pedidos.last.body)['mision_id'], 'm1');
      expect(jsonDecode(pedidos.last.body).containsKey('sigue_igual'), false);
    });

    test('sigueIgual: sin precio y con sigue_igual', () async {
      cuerpo = {
        'precio_id': 'pr2',
        'karma': 5,
        'karma_sumado': 1,
        'mision_cumplida': true,
      };
      final r = await PriceRepository(api: build()).sigueIgual(
        ean: '7790070411112',
        localId: 'l1',
        ubicacion: const Ubicacion(lat: -34.6, lng: -58.4, precisionM: 9),
        misionId: 'm1',
      );
      final body = jsonDecode(pedidos.last.body) as Map<String, dynamic>;
      expect(body.containsKey('precio'), false);
      expect(body['sigue_igual'], true);
      expect(body['mision_id'], 'm1');
      expect(r.karmaSumado, 1);
      expect(r.misionCumplida, true);
    });

    test('clasifica los errores de carga', () async {
      Future<Object> falla(int status) async {
        estado = (_) => status;
        return PriceRepository(api: build())
            .cargar(
              ean: '1',
              localId: 'l',
              precio: '1.00',
              ubicacion: const Ubicacion(lat: 0, lng: 0),
            )
            .then<Object>((_) => 'ok', onError: (Object e) => e);
      }

      expect(clasificarErrorCarga(await falla(404)), CargaError.noEncontrado);
      expect(clasificarErrorCarga(await falla(422)), CargaError.precioInvalido);
      expect(clasificarErrorCarga(await falla(500)), CargaError.otro);
      expect(clasificarErrorCarga(Exception('x')), CargaError.otro);
    });

    test('clasifica el rechazo del geofence y la distancia', () {
      final lejos = ApiException(
        'x',
        statusCode: 403,
        detail: {'codigo': 'fuera_de_rango', 'distancia_m': 480},
      );
      final impreciso = ApiException(
        'x',
        statusCode: 403,
        detail: {'codigo': 'precision_baja'},
      );
      expect(clasificarErrorCarga(lejos), CargaError.fueraDeRango);
      expect(distanciaFueraDeRango(lejos), 480);
      expect(clasificarErrorCarga(impreciso), CargaError.precisionBaja);
      expect(
        clasificarErrorCarga(ApiException('x', statusCode: 403)),
        CargaError.otro,
      );
    });

    test('clasifica la restricción por karma y la baja', () {
      ApiException e(String codigo) =>
          ApiException('x', statusCode: 403, detail: {'codigo': codigo});
      expect(
        clasificarErrorCarga(e('cuenta_restringida')),
        CargaError.cuentaRestringida,
      );
      expect(clasificarErrorCarga(e('cuenta_baja')), CargaError.cuentaBaja);
      expect(
        clasificarErrorAltaLocal(e('cuenta_restringida')),
        AltaLocalError.cuentaRestringida,
      );
      expect(e('cuenta_baja').isCuentaBaja, isTrue);
      expect(e('cuenta_restringida').isCuentaRestringida, isTrue);
    });

    test('un 401 renueva la sesión y reintenta una vez', () async {
      var intentos = 0;
      estado = (_) => ++intentos == 1 ? 401 : 201;

      final r = await PriceRepository(api: build()).cargar(
        ean: '7790070411112',
        localId: 'l1',
        precio: '10.00',
        ubicacion: const Ubicacion(lat: 0, lng: 0),
      );

      expect(r.karma, 4);
      expect(intentos, 2);
    });
  });

  group('historial', () {
    test('parsea precios, locales y fechas', () async {
      estado = (_) => 200;
      cuerpo = [
        {
          'id': 'a',
          'local_id': 'l1',
          'local_nombre': 'Local del admin',
          'precio': '1234.50',
          'fecha': '2026-11-15T13:45:00.123456Z',
          'user_id': 'u',
        },
      ];

      final h = await PriceRepository(api: build()).historial('7790070411112');

      expect(pedidos.last.url.path, '/v1/productos/7790070411112/precios');
      expect(h.single.precio, '1234.50');
      expect(h.single.localNombre, 'Local del admin');
      expect(h.single.localId, 'l1');
      expect(h.single.fecha.toUtc().hour, 13);
    });

    test('historialDeLocal filtra por local_id', () async {
      estado = (_) => 200;
      cuerpo = [];

      await PriceRepository(api: build()).historialDeLocal('779', 'l1');

      expect(pedidos.last.url.path, '/v1/productos/779/precios');
      expect(pedidos.last.url.queryParameters, {'local_id': 'l1'});
    });
  });

  group('acontecimientosDelProducto', () {
    test('pide la ruta del producto y parsea la lista', () async {
      estado = (_) => 200;
      cuerpo = [
        {'fecha': '2026-11-20', 'texto': 'Suba de combustibles'},
        {'fecha': '2026-10-01', 'texto': 'Otro'},
      ];

      final r = await PriceRepository(api: build())
          .acontecimientosDelProducto('779');

      expect(pedidos.last.url.path, '/v1/productos/779/acontecimientos');
      expect(r.map((a) => a.texto), ['Suba de combustibles', 'Otro']);
      expect(r.first.fecha, DateTime(2026, 11, 20));
    });
  });

  group('localesDelProducto', () {
    final conPrecio = {
      'local_id': 'l1',
      'local_nombre': 'Super Uno',
      'lat': -34.6,
      'lng': -58.4,
      'distancia_m': 120.5,
      'ultimo_precio': '1500.00',
      'fecha': '2026-11-15T13:45:00Z',
    };
    final sinPrecio = {
      'local_id': 'l2',
      'local_nombre': 'Kiosco',
      'lat': -34.61,
      'lng': -58.41,
      'distancia_m': 300,
      'ultimo_precio': null,
      'fecha': null,
    };

    test('parsea con y sin precio', () async {
      estado = (_) => 200;
      cuerpo = [conPrecio, sinPrecio];

      final r = await PriceRepository(api: build()).localesDelProducto('779');

      expect(pedidos.last.url.path, '/v1/productos/779/locales');
      expect(pedidos.last.url.queryParameters, isEmpty);
      expect(r.first.tienePrecios, isTrue);
      expect(r.first.ultimoPrecio, '1500.00');
      expect(r.first.distanciaM, 120.5);
      expect(r.last.tienePrecios, isFalse);
      expect(r.last.fecha, isNull);
      expect(r.last.distanciaM, 300);
    });

    test('con ubicación manda lat y lng', () async {
      estado = (_) => 200;
      cuerpo = [];

      await PriceRepository(api: build()).localesDelProducto(
        '779',
        ubicacion: const Ubicacion(lat: -34.6, lng: -58.4),
      );

      expect(pedidos.last.url.queryParameters, {
        'lat': '-34.6',
        'lng': '-58.4',
      });
    });
  });

  group('vigentes', () {
    test('parsea precio, local, ubicación y frescura', () async {
      estado = (_) => 200;
      cuerpo = [
        {
          'local_id': 'l1',
          'local_nombre': 'Local del admin',
          'local_verificado': true,
          'lat': -34.6,
          'lng': -58.4,
          'precio': '1234.50',
          'fecha': '2026-11-15T13:45:00.123456Z',
          'edad_dias': 3,
          'frescura': 'verde',
          'vencido': false,
        },
        {
          'local_id': 'l2',
          'local_nombre': 'Otro',
          'local_verificado': false,
          'lat': -34.7,
          'lng': -58.5,
          'precio': '2000.00',
          'fecha': '2026-09-01T10:00:00Z',
          'edad_dias': 75,
          'frescura': 'rojo',
          'vencido': true,
        },
      ];

      final v = await PriceRepository(api: build()).vigentes('7790070411112');

      expect(
        pedidos.last.url.path,
        '/v1/productos/7790070411112/precios/vigentes',
      );
      expect(v.map((p) => p.precio), ['1234.50', '2000.00']);
      expect(v.first.lat, -34.6);
      expect(v.first.frescura, 'verde');
      expect(v.first.edadDias, 3);
      expect(v.last.localVerificado, isFalse);
      expect(v.last.vencido, isTrue);
    });
  });

  test('vigentes con ubicación: la manda y parsea la distancia', () async {
    estado = (_) => 200;
    cuerpo = [
      {
        'local_id': 'l1',
        'local_nombre': 'Cerca',
        'local_verificado': true,
        'lat': -34.6,
        'lng': -58.4,
        'precio': '10.00',
        'fecha': '2026-11-15T13:45:00Z',
        'edad_dias': 1,
        'frescura': 'verde',
        'vencido': false,
        'distancia_m': 350.5,
      },
    ];

    final v = await PriceRepository(api: build())
        .vigentes('1', ubicacion: const Ubicacion(lat: -34.6, lng: -58.4));

    expect(pedidos.last.url.queryParameters, {'lat': '-34.6', 'lng': '-58.4'});
    expect(v.single.distanciaM, 350.5);
  });

  group('LocalRepository', () {
    const aca = Ubicacion(lat: -34.6, lng: -58.4);

    test('cerca: manda la ubicación y parsea distancia y verificado', () async {
      estado = (_) => 200;
      cuerpo = [
        {
          'id': 'l1',
          'nombre': 'Local del admin',
          'direccion': 'Calle 1',
          'lat': -34.6,
          'lng': -58.4,
          'verificado': true,
          'distancia_m': 12.5,
        },
        {
          'id': 'l2',
          'nombre': 'Otro',
          'direccion': null,
          'verificado': false,
          'distancia_m': 80,
        },
      ];

      final locales = await LocalRepository(api: build()).cerca(aca);

      expect(pedidos.last.url.path, '/v1/locales/cerca');
      expect(pedidos.last.url.queryParameters, {
        'lat': '-34.6',
        'lng': '-58.4',
      });
      expect(locales.map((l) => l.nombre), ['Local del admin', 'Otro']);
      expect(locales.first.distanciaM, 12.5);
      expect(locales.last.direccion, isNull);
      expect(locales.last.verificado, isFalse);
      expect(locales.last.distanciaM, 80);
    });

    test('crear: manda nombre y coordenadas, sin dirección vacía', () async {
      cuerpo = {
        'id': 'n1',
        'nombre': 'Kiosco',
        'direccion': null,
        'lat': -34.6,
        'lng': -58.4,
        'verificado': false,
      };

      final l = await LocalRepository(api: build())
          .crear(nombre: 'Kiosco', direccion: '', ubicacion: aca);

      final post = pedidos.last;
      expect(post.method, 'POST');
      expect(post.url.path, '/v1/locales');
      expect(jsonDecode(post.body), {
        'nombre': 'Kiosco',
        'lat': -34.6,
        'lng': -58.4,
      });
      expect(l.verificado, isFalse);
    });

    test('clasifica los errores del alta', () {
      AltaLocalError c(int status) =>
          clasificarErrorAltaLocal(ApiException('x', statusCode: status));
      expect(c(409), AltaLocalError.duplicado);
      expect(c(403), AltaLocalError.sinPermiso);
      expect(c(429), AltaLocalError.limiteDiario);
      expect(c(422), AltaLocalError.datosInvalidos);
      expect(c(500), AltaLocalError.otro);
      expect(clasificarErrorAltaLocal(Exception('x')), AltaLocalError.otro);
    });
  });

  test('clasifica los errores de ubicación', () {
    expect(
      clasificarErrorUbicacion(
        const UbicacionException(UbicacionError.servicioApagado),
      ),
      UbicacionError.servicioApagado,
    );
    expect(clasificarErrorUbicacion(Exception('x')), UbicacionError.otro);
  });
}
