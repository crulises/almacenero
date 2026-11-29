-- Las categorías son atómicas (una sola idea por categoría): «Lácteos y refrigerados», la que
-- sembró la migración anterior para probar, pasa a llamarse «Lácteos». «Refrigerados» es otra
-- categoría, aparte, que se crea desde el panel cuando haga falta. Si ya hubiera una «Lácteos»
-- (sin distinguir mayúsculas), no se toca nada.
update categorias
   set nombre = 'Lácteos'
 where lower(nombre) = lower('Lácteos y refrigerados')
   and not exists (select 1 from categorias where lower(nombre) = lower('Lácteos'));
