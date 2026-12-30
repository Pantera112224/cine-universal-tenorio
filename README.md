# Cine Universal Tenorio 🎬

Aplicación web de cine: cartelera, cuentas de usuario, elección de asientos y compra de entradas con un cobro simulado.

Espero que les guste. Acepto consejos: recién estoy empezando.

> Proyecto de portafolio. Los horarios, las salas y los pagos son de demostración.

## Qué hace

- **Cuentas:** registro e inicio de sesión con correo y contraseña.
- **Cartelera:** películas en cartelera, próximos estrenos y series, con búsqueda, filtro por género y favoritas.
- **Actualización automática:** con una clave de TMDB, la cartelera se renueva cada 6 horas. Sin clave usa una lista incluida.
- **Asientos:** mapa de la sala; los asientos elegidos se apartan 10 minutos.
- **Cobro de prueba:** dulcería, resumen, tarjetas de prueba aprobadas y rechazadas, y reembolso.
- **Entradas:** código de barras Code 39, impresión y cancelación hasta 2 horas antes.

## Tecnologías

Python, Flask, SQLite en local y Postgres en internet, JavaScript sin librerías, HTML y CSS. API de The Movie Database (TMDB).

## Cómo ejecutarla

En Windows, con Python instalado, basta con hacer doble clic en `iniciar.bat`. A mano:

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Después abre http://localhost:5000.

Tarjetas de prueba (cualquier vencimiento futuro y 3 números de código):

| Número | Resultado |
|---|---|
| 4242 4242 4242 4242 | Aprobada |
| 4000 0000 0000 0002 | Rechazada |
| 4000 0000 0000 9995 | Sin fondos |

### Películas siempre al día

1. Crea una cuenta en [TMDB](https://www.themoviedb.org/signup) y pide una clave en [Ajustes → API](https://www.themoviedb.org/settings/api).
2. Copia `.env.example` con el nombre `.env` y pega la clave en `TMDB_API_KEY`.
3. Reinicia la página.

## Publicarla en Vercel

1. Sube esta carpeta a GitHub.
2. En [Vercel](https://vercel.com/new) importa el repositorio y pulsa **Deploy**. Vercel detecta Flask solo.
3. En el proyecto abre **Storage**, crea una base de datos **Neon** y conéctala. Así se crea la variable `DATABASE_URL`.
4. En **Deployments** vuelve a publicar con **Redeploy**.

Hasta conectar la base de datos, la página muestra un aviso con ese paso. Variables opcionales: `TMDB_API_KEY`, `TMDB_REGION` y `APP_TIMEZONE` (por defecto `America/Guayaquil`).

## Decisiones técnicas

- **Un asiento no se vende dos veces.** La clave primaria `(función, asiento)` y las transacciones `BEGIN IMMEDIATE` (en Postgres, un bloqueo equivalente) lo garantizan. Hay una prueba con seis compras simultáneas.
- **No se cobra dos veces.** Cada compra lleva un identificador único; repetir el envío devuelve la misma compra.
- **El precio se calcula en el servidor,** nunca se confía en el navegador.
- **Seguridad:** contraseñas cifradas con scrypt, límite de intentos de acceso, cookies `HttpOnly` y `SameSite`, comprobación de origen y política de contenido (CSP).
- **Tolerancia a fallos:** si TMDB no responde, se conserva la última cartelera.

## Pruebas

```
python -m unittest
```

## Estructura

```
cineapp/
  auth.py       cuentas y sesiones
  catalog.py    cartelera y conexión con TMDB
  booking.py    funciones, asientos y compras
  payments.py   pasarela de pago simulada
  db.py         esquema y transacciones
  clock.py      hora del cine
public/static/  pantallas, estilos e ilustraciones
tests/          pruebas automáticas
```

## Créditos

Este producto usa la API de TMDB, pero no está avalado ni certificado por TMDB. Los títulos pertenecen a sus respectivos dueños; las imágenes incluidas por defecto se cargan desde los tráilers publicados en YouTube y son de sus dueños. Las ilustraciones de respaldo son originales.
