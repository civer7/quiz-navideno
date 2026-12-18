# Quiz Navideño con Ruleta del Grinch

Juego de preguntas en vivo con salas de 6 dígitos y QR. Hasta 100 jugadores por sala.

- 20 segundos por pregunta, con puntos extra por responder rápido.
- Preguntas con valor especial (doble, triple y gran final).
- Tres ruletas del Grinch por partida, en momentos al azar.
- Pantalla gigante para el anfitrión, caras navideñas y aplausos.

## Probar en local

    pip install -r requirements.txt
    python app.py

Abre http://localhost:5000. Para probar con celulares, entra desde el computador usando su IP de red, no localhost, para que el QR funcione.

## Desplegar en Render (gratis)

1. Sube el repositorio a GitHub.
2. En render.com elige New > Blueprint y conecta el repositorio.
3. Render lee render.yaml y publica la app.

Importante: el estado vive en memoria, así que debe haber un solo worker. Si el servicio gratuito se suspende o se reinicia, las partidas en curso se pierden.
