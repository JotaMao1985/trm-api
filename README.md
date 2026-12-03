# trm-api

Ejemplo trabajado del curso **Python para Desarrollo de APIs e IA** (Universidad Santo Tomás, Facultad de
Estadística). Es un servicio que crece un paso por semana sobre una sola serie: la **Tasa Representativa del
Mercado (TRM)** peso-dólar.

Cada etiqueta (`cap-01` … `cap-13`) es el estado del repositorio al terminar ese capítulo. En clase se sigue
este repositorio; en el trabajo autónomo se aplica el mismo paso al proyecto integrador.

```bash
git checkout cap-02
python3.14 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m pytest
```

Las pruebas **no usan la red**.

## Datos
Superintendencia Financiera de Colombia, *Tasa de Cambio Representativa del Mercado- TRM*, Portal de Datos
Abiertos de Colombia (datos.gov.co), conjunto `32sa-8pi3`. Licencia
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). La muestra de `tests/datos/` es un extracto de
ese conjunto, sin cambios, y se comparte con la misma licencia.
