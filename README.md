# FigureOne - Study Area Maps

Plugin de QGIS (3.28 o superior) que hace el mapa de la zona de estudio de un paper. Interfaz en español e inglés. Sin dependencias extra.

Autor: Daniel Ibarra-Marinas (Universidad Autónoma de Tamaulipas).

## Uso

1. Complementos, Administrar e instalar, Instalar a partir de ZIP.
2. Abre FigureOne desde su botón o su menú.
3. Elige la capa de tu zona de estudio y pulsa «Crear figura».
4. Exporta, o abre la figura en el compositor de QGIS para retocarla.

## Qué se puede elegir

- Ocho formatos: clásico, tres escalas, costa larga, costa ancha, vertical, tira, cuadrícula y recuadro. El plugin marca el que mejor encaja con la forma de la zona.
- 24 flechas de norte, las de QGIS o tu propio SVG, con su tamaño.
- Giro del mapa principal, a mano o alineado con la zona. El norte, las coordenadas y el recuadro de los localizadores giran con él.
- Posición del norte, de la escala y de la leyenda.
- Tips: criterios cartográficos con sus fuentes, en la última pestaña.

## Capas

| Capa | Licencia | Internet |
|---|---|---|
| Países, regiones y lagos: Natural Earth 5.2 | Dominio público | No |
| Costa detallada y lagunas: OpenStreetMap (Overpass API) | ODbL | Sí |
| Límites administrativos: geoBoundaries (gbOpen) | La de cada país | Sí |
| Satélite: EOxCloudless 2016 | CC BY 4.0 | Sí |

El botón «Copiar fuentes» da el texto de las capas usadas.

## Límites

- La costa detallada solo se usa en zonas de hasta 4 grados de lado. Por encima, Natural Earth.
- Natural Earth dibuja las fronteras según quién controla cada territorio. El plugin avisa si hay territorios reclamados por varios países.
- Natural Earth está hecho para escala 1:10 millones: no sirve como costa de una zona pequeña.

Licencia del código: GPL-2.0 o posterior.
