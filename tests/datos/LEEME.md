Tres respuestas de `https://www.datos.gov.co/resource/32sa-8pi3.json`, guardadas sin cambios. Las dos primeras usan la
consulta `$where=vigenciahasta >= '<desde>' AND vigenciadesde <= '<hasta>'` y `$order=vigenciadesde`; la tercera, la
historia completa, `$select=valor,vigenciadesde,vigenciahasta&$order=vigenciadesde&$limit=20000` (capítulo 7: es la
referencia del umbral de saltos).

| Archivo | `desde` | `hasta` | Guardada | Observaciones |
|---|---|---|---|---|
| `trm_2026_11.json` | 2026-11-01 | 2026-11-30 | 2026-12-03 | 17 |
| `trm_2026.json` | 2026-01-01 | 2026-11-30 | 2026-12-08 | 214 |
| `trm_historia.json` | (todas) | (todas) | 2026-12-08 | 8401, de 1991-12-02 a 2026-12-08 |

Las 17 filas de noviembre aparecen idénticas en las dos primeras. En la historia no hay huecos entre vigencias y el
mayor log-rendimiento entre observaciones seguidas es 0,0593 (2020-03-10).

Superintendencia Financiera de Colombia, *Tasa de Cambio Representativa del Mercado- TRM*, datos.gov.co.
Licencia CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/).
