# hash-verifier# Verificador de integridad

Aplicación de escritorio en Python que comprueba si dos archivos son idénticos comparando sus hashes MD5 y SHA-256.

## Características

- Dos zonas para arrastrar y soltar: archivo original y archivo a comprobar
- Botón **Explorar...** como alternativa
- Muestra el nombre, la ruta y el tamaño de cada archivo
- Admite cualquier tipo de archivo, también los de gran tamaño
- Barra de progreso durante el cálculo
- Resultado claro: **Íntegro** o **No íntegro**, indicando qué hash falla
- Botones para copiar cada hash y para limpiar

## Requisitos

- Python 3.8 o superior
- tkinter (incluido en el instalador de Python para Windows)
- tkinterdnd2

## Instalación

```
pip install tkinterdnd2
```

## Uso

```
python hash_verifier.py
```

1. Arrastra el archivo original a la primera zona.
2. Arrastra el archivo a comprobar a la segunda.
3. El resultado aparece automáticamente al terminar el cálculo.

## Cómo funciona

Los archivos se leen en bloques de 1 MB en un hilo secundario, por lo que la ventana no se bloquea. Si el contenido es idéntico, los hashes coinciden aunque los archivos tengan nombres distintos.

Los archivos no se modifican ni se envían a ningún sitio: todo se calcula en tu ordenador.

## Limitaciones

- No admite carpetas: comprímelas antes en un ZIP.
- Si sueltas varios archivos en una zona, solo se usa el primero.

## Autor

Gorka Gonzalez Cano
