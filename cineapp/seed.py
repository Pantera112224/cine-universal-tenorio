"""Cartelera incluida, para que la página funcione sin clave de TMDB.

Datos revisados el 30 de diciembre de 2026. Las fechas son las del estreno en
Estados Unidos. Cada imagen es la del tráiler oficial en YouTube y se carga desde
allí, sin copiarla al proyecto. Con una clave de TMDB esta lista se reemplaza sola.
"""


def _movie(id, video, title, original, date, runtime, genres, director, cast, overview, kind="movie"):
    image = f"https://i.ytimg.com/vi/{video}/maxresdefault.jpg"
    return {
        "id": "local-" + id, "kind": kind, "title": title, "original_title": original,
        "release_date": date, "runtime": runtime, "genres": genres, "director": director,
        "cast_names": cast, "overview": overview, "score": None, "poster": image, "backdrop": image,
        "trailer": "https://www.youtube.com/watch?v=" + video,
    }


MOVIES = [
    _movie("doomsday", "Wb8Tq_HD4E8", "Avengers: Doomsday", "Avengers: Doomsday", "2026-12-18", 150,
           "Acción, Ciencia ficción", "Anthony y Joe Russo", "Robert Downey Jr.",
           "Doctor Doom provoca el colapso del multiverso. Los Avengers, los Cuatro Fantásticos y los X-Men "
           "tendrán que unirse para intentar salvar sus tres universos."),
    _movie("jumanji", "6O8MxphAFIQ", "Jumanji: En el mundo real", "Jumanji: Open World", "2026-12-25", 121,
           "Aventura, Comedia", "Jake Kasdan", "Dwayne Johnson, Jack Black, Kevin Hart, Karen Gillan",
           "Un técnico activa por accidente la consola dañada de Jumanji y todo lo que había dentro del juego "
           "se escapa al mundo real, avatares incluidos."),
    _movie("dune3", "_k6RThkfv_c", "Dune: Parte Tres", "Dune: Part Three", "2026-12-18", 150,
           "Ciencia ficción, Drama", "Denis Villeneuve", "Timothée Chalamet, Zendaya, Florence Pugh, Robert Pattinson",
           "Paul Atreides gobierna como emperador en medio de una guerra santa devastadora, mientras una "
           "conspiración se organiza para quitarle el trono."),
    _movie("werwulf", "cmjpadVj-Vk", "Werwulf", "Werwulf", "2026-12-25", 120,
           "Terror", "Robert Eggers", "Aaron Taylor-Johnson, Willem Dafoe, Lily-Rose Depp",
           "Inglaterra, principios del siglo XIV. Una bestia acecha a una aldea y amenaza a un hombre y a su familia."),
    _movie("angrybirds3", "n1DBDfavlQo", "Angry Birds 3: La película", "The Angry Birds Movie 3", "2026-12-23", 98,
           "Animación, Comedia", "John Rice", "Jason Sudeikis, Josh Gad, Rachel Bloom, Danny McBride",
           "Red intenta adaptarse a ser papá en casa cuando una serie de catástrofes geológicas pone en peligro "
           "la isla de los pájaros."),
    _movie("irrelevant", "cwVE1qf6Ixs", "Mr. Irrelevant", "Mr. Irrelevant", "2026-12-25", 125,
           "Drama, Deportes", "Jonathan Levine", "David Corenswet, Isabel May, Michael Shannon",
           "La historia real de John Tuggle, el último jugador elegido en el draft de la NFL de 1983 por los "
           "New York Giants."),
    _movie("sunrise", "MPjxijuBuSo", "Los juegos del hambre: Amanecer en la cosecha",
           "The Hunger Games: Sunrise on the Reaping", "2026-11-20", 158,
           "Ciencia ficción, Acción", "Francis Lawrence", "Joseph Zada, Jesse Plemons, Ralph Fiennes, Elle Fanning",
           "Haymitch Abernathy compite en los quincuagésimos Juegos del Hambre, una edición especial con el doble "
           "de tributos."),
    _movie("focker", "vyISuWUWcFs", "Focker In-Law", "Focker In-Law", "2026-11-25", 105,
           "Comedia", "John Hamburg", "Robert De Niro, Ben Stiller, Owen Wilson, Ariana Grande",
           "La cuarta película de la saga La familia de mi novia reúne otra vez a los Byrnes y los Focker."),
    _movie("bloodbone", "HnWvg90lQt8", "Children of Blood and Bone", "Children of Blood and Bone", "2027-01-15", None,
           "Fantasía, Aventura", "Gina Prince-Bythewood", "",
           "Adaptación al cine de la novela fantástica de Tomi Adeyemi."),
    _movie("beekeeper2", "5HK3wimDxBI", "The Beekeeper 2", "The Beekeeper 2", "2027-01-15", None,
           "Acción, Suspenso", "Timo Tjahjanto", "Jason Statham",
           "Jason Statham vuelve en la secuela de Beekeeper: Sentencia de muerte."),
    _movie("lordsofwar", "0_zh0KzSAqg", "Lords of War", "Lords of War", "2027-01-22", None,
           "Drama, Suspenso", "Andrew Niccol", "Nicolas Cage, Bill Skarsgård, Laura Harrier",
           "Nicolas Cage regresa en la continuación de El señor de la guerra."),
    _movie("strangerthings", "PssKpzB0Ah0", "Stranger Things", "Stranger Things", "2016-07-15", None,
           "Ciencia ficción, Terror", "Hermanos Duffer",
           "Millie Bobby Brown, Finn Wolfhard, Winona Ryder, David Harbour",
           "En el pueblo de Hawkins, un grupo de amigos se enfrenta a fuerzas sobrenaturales y a experimentos "
           "secretos. La quinta y última temporada terminó el 31 de diciembre de 2025 y está en Netflix.",
           kind="series"),
]
