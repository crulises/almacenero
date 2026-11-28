import 'package:almacenero/domain/acontecimiento.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('fromJson: la fecha es el día calendario local, no un instante UTC', () {
    final a = Acontecimiento.fromJson({
      'fecha': '2026-11-20',
      'texto': 'Aumento de combustibles 30%',
    });

    expect(a.fecha, DateTime(2026, 11, 20));
    expect(a.fecha.isUtc, isFalse);
    expect(a.texto, 'Aumento de combustibles 30%');
  });
}
