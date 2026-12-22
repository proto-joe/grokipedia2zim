"""Landing page stored as index.html in the offline ZIM."""

import html as html_lib

from .zimurl import article_href


def href(slug: str) -> str:
    return html_lib.escape(article_href(slug, "index.html"))


def img(name: str) -> str:
    return f"./assets/img/{name}"


CATEGORIES = [
    ("Science", [("Earth", "Earth"), ("Moon", "Moon"), ("DNA", "DNA"), ("Gravity", "Gravity"), ("Atom", "Atom"), ("Evolution", "Evolution")]),
    ("Space", [("Sun", "Sun"), ("Mars", "Mars"), ("Solar_System", "Solar System"), ("Milky_Way", "Milky Way"), ("Black_hole", "Black hole"), ("Galaxy", "Galaxy")]),
    ("Mathematics", [("Mathematics", "Mathematics"), ("Algebra", "Algebra"), ("Geometry", "Geometry"), ("Calculus", "Calculus"), ("Pi", "Pi"), ("Prime_number", "Prime number")]),
    ("Physics", [("Physics", "Physics"), ("Electricity", "Electricity"), ("Magnetism", "Magnetism"), ("Light", "Light"), ("Energy", "Energy"), ("Quantum_mechanics", "Quantum mechanics")]),
    ("Chemistry", [("Chemistry", "Chemistry"), ("Periodic_table", "Periodic table"), ("Water", "Water"), ("Oxygen", "Oxygen"), ("Carbon", "Carbon"), ("Gold", "Gold")]),
    ("Biology", [("Biology", "Biology"), ("Cell_(biology)", "Cell"), ("Gene", "Gene"), ("Photosynthesis", "Photosynthesis"), ("Bacteria", "Bacteria"), ("Virus", "Virus")]),
    ("Earth", [("Climate", "Climate"), ("Ocean", "Ocean"), ("Volcano", "Volcano"), ("Earthquake", "Earthquake"), ("Mountain", "Mountain"), ("River", "River")]),
    ("Medicine", [("Medicine", "Medicine"), ("Heart", "Heart"), ("Brain", "Brain"), ("Cancer", "Cancer"), ("Vaccine", "Vaccine"), ("Surgery", "Surgery")]),
    ("Nature", [("Tree", "Tree"), ("Forest", "Forest"), ("Weather", "Weather"), ("Rain", "Rain"), ("Snow", "Snow"), ("Soil", "Soil")]),
    ("Animals", [("Human", "Human"), ("Cat", "Cat"), ("Dog", "Dog"), ("Lion", "Lion"), ("Elephant", "Elephant"), ("Whale", "Whale")]),
    ("Birds and insects", [("Bird", "Bird"), ("Eagle", "Eagle"), ("Penguin", "Penguin"), ("Bee", "Bee"), ("Butterfly", "Butterfly"), ("Ant", "Ant")]),
    ("Plants", [("Plant", "Plant"), ("Flower", "Flower"), ("Oak", "Oak"), ("Fern", "Fern"), ("Cactus", "Cactus"), ("Bamboo", "Bamboo")]),
    ("Countries", [("United_States", "United States"), ("India", "India"), ("China", "China"), ("Japan", "Japan"), ("Brazil", "Brazil"), ("Germany", "Germany")]),
    ("More countries", [("France", "France"), ("Canada", "Canada"), ("Australia", "Australia"), ("Mexico", "Mexico"), ("Italy", "Italy"), ("Egypt", "Egypt")]),
    ("Cities", [("London", "London"), ("Paris", "Paris"), ("New_York_City", "New York City"), ("Tokyo", "Tokyo"), ("Rome", "Rome"), ("Cairo", "Cairo")]),
    ("Regions", [("Africa", "Africa"), ("Europe", "Europe"), ("Asia", "Asia"), ("North_America", "North America"), ("South_America", "South America"), ("Antarctica", "Antarctica")]),
    ("History", [("World_War_II", "World War II"), ("World_War_I", "World War I"), ("Cold_War", "Cold War"), ("Industrial_Revolution", "Industrial Revolution"), ("American_Revolution", "American Revolution"), ("Renaissance", "Renaissance")]),
    ("Ancient world", [("Roman_Empire", "Roman Empire"), ("Ancient_Egypt", "Ancient Egypt"), ("Ancient_Greece", "Ancient Greece"), ("Mesopotamia", "Mesopotamia"), ("Maya_civilization", "Maya civilization"), ("Vikings", "Vikings")]),
    ("Recent history", [("Russian_invasion_of_Ukraine", "Russian invasion of Ukraine"), ("September_11_attacks", "September 11 attacks"), ("Fall_of_the_Berlin_Wall", "Fall of the Berlin Wall"), ("Moon_landing", "Moon landing"), ("COVID-19_pandemic", "COVID-19 pandemic"), ("Israel", "Israel")]),
    ("People", [("Albert_Einstein", "Albert Einstein"), ("Isaac_Newton", "Isaac Newton"), ("William_Shakespeare", "William Shakespeare"), ("Leonardo_da_Vinci", "Leonardo da Vinci"), ("Marie_Curie", "Marie Curie"), ("Ada_Lovelace", "Ada Lovelace")]),
    ("Leaders", [("Abraham_Lincoln", "Abraham Lincoln"), ("Mahatma_Gandhi", "Mahatma Gandhi"), ("Nelson_Mandela", "Nelson Mandela"), ("Martin_Luther_King_Jr.", "Martin Luther King Jr."), ("Winston_Churchill", "Winston Churchill"), ("Cleopatra", "Cleopatra")]),
    ("Scientists", [("Charles_Darwin", "Charles Darwin"), ("Galileo_Galilei", "Galileo Galilei"), ("Nikola_Tesla", "Nikola Tesla"), ("Stephen_Hawking", "Stephen Hawking"), ("Alan_Turing", "Alan Turing"), ("Rosalind_Franklin", "Rosalind Franklin")]),
    ("Technology", [("Computer", "Computer"), ("Internet", "Internet"), ("Smartphone", "Smartphone"), ("Electric_vehicle", "Electric vehicle"), ("Robot", "Robot"), ("3D_printing", "3D printing")]),
    ("Computing", [("Python_(programming_language)", "Python"), ("Linux", "Linux"), ("Artificial_intelligence", "Artificial intelligence"), ("Microsoft_Windows", "Microsoft Windows"), ("Google", "Google"), ("ChatGPT", "ChatGPT")]),
    ("Engineering", [("Engine", "Engine"), ("Suspension_bridge", "Suspension bridge"), ("Airplane", "Airplane"), ("Train", "Train"), ("Electricity_generation", "Electricity generation"), ("Nuclear_power", "Nuclear power")]),
    ("Arts", [("Art", "Art"), ("Painting", "Painting"), ("Sculpture", "Sculpture"), ("Architecture", "Architecture"), ("Photography", "Photography"), ("Design", "Design")]),
    ("Music", [("Music", "Music"), ("Jazz", "Jazz"), ("Classical_music", "Classical music"), ("Rock_music", "Rock music"), ("The_Beatles", "The Beatles"), ("Michael_Jackson", "Michael Jackson")]),
    ("Film and TV", [("Filmmaking", "Filmmaking"), ("Cinema_of_the_United_States", "Cinema of the United States"), ("Television", "Television"), ("Academy_Awards", "Academy Awards"), ("Animation", "Animation"), ("Documentary_film", "Documentary film")]),
    ("Literature", [("Literature", "Literature"), ("Novel", "Novel"), ("Poetry", "Poetry"), ("Drama", "Drama"), ("William_Shakespeare", "William Shakespeare"), ("Homer", "Homer")]),
    ("Sports", [("Association_football", "Association football"), ("Basketball", "Basketball"), ("Cricket", "Cricket"), ("Tennis", "Tennis"), ("Olympic_Games", "Olympic Games"), ("Baseball", "Baseball")]),
    ("Food", [("Food", "Food"), ("Coffee", "Coffee"), ("Tea", "Tea"), ("Bread", "Bread"), ("Rice", "Rice"), ("Chocolate", "Chocolate")]),
    ("Philosophy", [("Philosophy", "Philosophy"), ("Ethics", "Ethics"), ("Logic", "Logic"), ("Metaphysics", "Metaphysics"), ("Socrates", "Socrates"), ("Aristotle", "Aristotle")]),
    ("Religion", [("Religion", "Religion"), ("Christianity", "Christianity"), ("Islam", "Islam"), ("Hinduism", "Hinduism"), ("Buddhism", "Buddhism"), ("Judaism", "Judaism")]),
    ("Society", [("Democracy", "Democracy"), ("Law", "Law"), ("Psychology", "Psychology"), ("Education", "Education"), ("Language", "Language"), ("Family", "Family")]),
    ("Economics", [("Economics", "Economics"), ("Money", "Money"), ("Bank", "Bank"), ("Trade", "Trade"), ("Inflation", "Inflation"), ("Bitcoin", "Bitcoin")]),
    ("Everyday life", [("House", "House"), ("Clothing", "Clothing"), ("Transport", "Transport"), ("Agriculture", "Agriculture"), ("Writing", "Writing"), ("Time", "Time")]),
]

MOST_READ = [
    ("Barack_Obama", "Barack Obama", "", "44th President of the United States, 2009–2017."),
    ("ChatGPT", "ChatGPT", "7270a614ccb4.jpg", "Generative chatbot from OpenAI, released in 2022."),
    ("Indian_Premier_League", "Indian Premier League", "", "Professional Twenty20 cricket league founded in 2008."),
    ("J._Robert_Oppenheimer", "J. Robert Oppenheimer", "", "Physicist who directed Los Alamos during the Manhattan Project."),
    ("Taylor_Swift", "Taylor Swift", "", "American singer-songwriter, from country to pop."),
    ("United_States", "United States", "f4a80bd706d6.jpg", "Federal republic; capital Washington, largest city New York."),
    ("Lionel_Messi", "Lionel Messi", "9c1b38ca7337.jpg", "Argentine footballer and World Cup winner."),
    ("Wikipedia", "Wikipedia", "613f2bf941de.png", "Free online encyclopedia."),
    ("Elon_Musk", "Elon Musk", "4234bcccfdc3.jpg", "Engineer and chief executive of Tesla, SpaceX, and xAI."),
    ("India", "India", "e9cc41ef5cfe.jpg", "Federal parliamentary republic; capital New Delhi."),
    ("Russian_invasion_of_Ukraine", "Russian invasion of Ukraine", "89e4e09fe1c5.jpg", "Full-scale invasion that began in February 2022."),
    ("Google", "Google", "", "Search, advertising, Android, and cloud company."),
    ("Israel", "Israel", "8a8e669f527a.jpg", "Country in Western Asia on the Mediterranean."),
    ("Donald_Trump", "Donald Trump", "", "47th president of the United States."),
    ("Microsoft_Windows", "Microsoft Windows", "", "Desktop operating system family from Microsoft."),
    ("World_War_II", "World War II", "2be895eec1e0.jpg", "Global war from 1939 to 1945."),
    ("United_Kingdom", "United Kingdom", "9e03143fa7cf.jpg", "Country of England, Scotland, Wales, and Northern Ireland."),
    ("Albert_Einstein", "Albert Einstein", "ebc2f4568b6a.jpg", "Theoretical physicist; relativity and the photoelectric effect."),
]


def thumb(name: str) -> str:
    if name:
        return f'<img src="{img(name)}" alt="">'
    return '<span class="ph"></span>'


def render_homepage(total_articles: int, build_date: str) -> str:
    cats = []
    for heading, links in CATEGORIES:
        items = "".join(f'<a href="{href(slug)}">{html_lib.escape(label)}</a>' for slug, label in links)
        cats.append(f'<div class="cat"><h3>{heading}</h3>{items}</div>')
    reads = []
    for i, (slug, label, image, blurb) in enumerate(MOST_READ, start=1):
        reads.append(
            f'<a href="{href(slug)}"><span class="n">{i}</span>{thumb(image)}'
            f"<div><strong>{html_lib.escape(label)}</strong><span>{html_lib.escape(blurb)}</span></div></a>"
        )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Grokipedia</title>
  <style>
    :root {{ --bg:#f4f1ea; --ink:#1b1814; --muted:#6a635a; --line:#e2d9cc; --card:#fffdf8; --accent:#1d4a38; --chip:#efe8dc; }}
    * {{ box-sizing:border-box; }}
    body {{ margin:0; background:var(--bg); color:var(--ink); font:17px/1.5 "Iowan Old Style", Palatino, Georgia, serif; }}
    a {{ color:inherit; text-decoration:none; }}
    a:hover {{ text-decoration:underline; }}
    main {{ max-width:1120px; margin:0 auto; padding:28px 22px 72px; }}
    .top {{ display:flex; justify-content:space-between; gap:16px; align-items:end; margin-bottom:18px; }}
    .kicker {{ margin:0; color:var(--accent); font:650 12px/1.2 ui-sans-serif, system-ui, sans-serif; letter-spacing:.14em; text-transform:uppercase; }}
    h1 {{ margin:4px 0 0; font-size:52px; letter-spacing:-.035em; font-weight:600; }}
    .meta {{ margin:0; color:var(--muted); text-align:right; font:14px/1.4 ui-sans-serif, system-ui, sans-serif; }}
    .search {{ margin:0 0 28px; padding:15px 18px; border:1px solid var(--line); border-radius:999px; background:#fff; color:var(--muted); font:16px/1.2 ui-sans-serif, system-ui, sans-serif; }}
    h2 {{ margin:0 0 6px; font-size:26px; font-weight:600; }}
    .sub {{ margin:0 0 14px; color:var(--muted); font:14px/1.4 ui-sans-serif, system-ui, sans-serif; }}
    .featured {{ display:grid; grid-template-columns:1.2fr 1fr; background:var(--card); border:1px solid var(--line); border-radius:20px; overflow:hidden; margin-bottom:16px; }}
    .featured img {{ width:100%; height:100%; min-height:320px; object-fit:cover; }}
    .featured .copy {{ padding:28px; }}
    .featured h2 {{ font-size:40px; margin:8px 0 12px; }}
    .featured p {{ margin:0; color:#3c3731; }}
    .featured-row {{ display:grid; grid-template-columns:repeat(4,1fr); gap:12px; margin-bottom:36px; }}
    .mini {{ background:var(--card); border:1px solid var(--line); border-radius:16px; overflow:hidden; }}
    .mini img {{ display:block; width:100%; height:120px; object-fit:cover; background:var(--chip); }}
    .mini div {{ padding:10px 12px 12px; }}
    .mini strong {{ display:block; font:600 15px/1.3 ui-sans-serif, system-ui, sans-serif; }}
    .mini span {{ color:var(--muted); font:13px/1.35 ui-sans-serif, system-ui, sans-serif; }}
    .read {{ display:grid; grid-template-columns:1fr 1fr; gap:10px 18px; margin-bottom:36px; }}
    .read a {{ display:grid; grid-template-columns:28px 64px 1fr; gap:12px; align-items:center; padding:8px; background:var(--card); border:1px solid var(--line); border-radius:14px; }}
    .read .n {{ color:var(--muted); font:650 13px/1 ui-sans-serif, system-ui, sans-serif; text-align:right; }}
    .read img, .read .ph {{ width:64px; height:64px; object-fit:cover; border-radius:10px; background:var(--chip); }}
    .read strong {{ display:block; font:600 15px/1.25 ui-sans-serif, system-ui, sans-serif; }}
    .read span {{ color:var(--muted); font:13px/1.35 ui-sans-serif, system-ui, sans-serif; }}
    .browse {{ display:grid; grid-template-columns:repeat(3,1fr); gap:12px; margin-bottom:36px; }}
    .place {{ position:relative; min-height:180px; border-radius:16px; overflow:hidden; color:#fff; }}
    .place img {{ width:100%; height:180px; object-fit:cover; display:block; }}
    .place b {{ position:absolute; left:12px; bottom:10px; font:650 18px/1 ui-sans-serif, system-ui, sans-serif; text-shadow:0 1px 8px rgba(0,0,0,.55); }}
    .cats {{ display:grid; grid-template-columns:repeat(4,1fr); gap:12px; }}
    .cat {{ background:var(--card); border:1px solid var(--line); border-radius:16px; padding:14px 14px 12px; }}
    .cat h3 {{ margin:0 0 8px; font-size:17px; }}
    .cat a {{ display:block; padding:3px 0; font:14px/1.3 ui-sans-serif, system-ui, sans-serif; }}
    .credit {{ margin-top:28px; padding-top:16px; border-top:1px solid var(--line); color:var(--muted); font:13px/1.45 ui-sans-serif, system-ui, sans-serif; }}
    .credit p {{ margin:0 0 6px; }}
    .credit a {{ text-decoration:underline; }}
    @media (max-width:860px) {{
      .top, .featured, .featured-row, .read, .browse {{ grid-template-columns:1fr; }}
      .cats {{ grid-template-columns:1fr 1fr; }}
      .featured .copy {{ padding:18px; }}
      .meta {{ text-align:left; }}
      h1 {{ font-size:40px; }}
    }}
  </style>
</head>
<body>
<main>
  <div class="top">
    <div>
      <p class="kicker">Offline archive</p>
      <h1>Grokipedia</h1>
    </div>
    <p class="meta">{total_articles:,} articles<br>saved {html_lib.escape(build_date)}</p>
  </div>
  <div class="search">Search from the bar above</div>

  <p class="kicker">Featured</p>
  <section class="featured">
    <img src="{img("f4a80bd706d6.jpg")}" alt="United States Capitol">
    <div class="copy">
      <p class="kicker">Article</p>
      <h2><a href="{href("United_States")}">United States</a></h2>
      <p>The United States of America is a constitutional federal republic founded on principles of individual liberty, limited government, separation of powers, and the rule of law. It is the world’s third- or fourth-largest country by area and the third-most populous.</p>
    </div>
  </section>
  <div class="featured-row">
    <a class="mini" href="{href("Lionel_Messi")}"><img src="{img("9c1b38ca7337.jpg")}" alt=""><div><strong>Lionel Messi</strong><span>Featured</span></div></a>
    <a class="mini" href="{href("Wikipedia")}"><img src="{img("613f2bf941de.png")}" alt=""><div><strong>Wikipedia</strong><span>Featured</span></div></a>
    <a class="mini" href="{href("Elon_Musk")}"><img src="{img("4234bcccfdc3.jpg")}" alt=""><div><strong>Elon Musk</strong><span>Featured</span></div></a>
    <a class="mini" href="{href("India")}"><img src="{img("e9cc41ef5cfe.jpg")}" alt=""><div><strong>India</strong><span>Featured</span></div></a>
  </div>

  <h2>Most read</h2>
  <p class="sub">A gray square means that article has no picture in this archive.</p>
  <div class="read">
    {"".join(reads)}
  </div>

  <h2>Places</h2>
  <div class="browse">
    <a class="place" href="{href("London")}"><img src="{img("5203d7a05527.jpg")}" alt="London"><b>London</b></a>
    <a class="place" href="{href("Paris")}"><img src="{img("6d897eda913e.jpg")}" alt="Paris"><b>Paris</b></a>
    <a class="place" href="{href("Japan")}"><img src="{img("dca979050138.jpg")}" alt="Japan"><b>Japan</b></a>
    <a class="place" href="{href("United_Kingdom")}"><img src="{img("9e03143fa7cf.jpg")}" alt="United Kingdom"><b>United Kingdom</b></a>
    <a class="place" href="{href("India")}"><img src="{img("e9cc41ef5cfe.jpg")}" alt="India"><b>India</b></a>
    <a class="place" href="{href("United_States")}"><img src="{img("f4a80bd706d6.jpg")}" alt="United States"><b>United States</b></a>
  </div>

  <h2>People and ideas</h2>
  <div class="featured-row">
    <a class="mini" href="{href("Albert_Einstein")}"><img src="{img("ebc2f4568b6a.jpg")}" alt=""><div><strong>Albert Einstein</strong><span>Science</span></div></a>
    <a class="mini" href="{href("Isaac_Newton")}"><img src="{img("7ba6362bfc0d.jpg")}" alt=""><div><strong>Isaac Newton</strong><span>History</span></div></a>
    <a class="mini" href="{href("Michael_Jackson")}"><img src="{img("e2bae60d7447.jpg")}" alt=""><div><strong>Michael Jackson</strong><span>Music</span></div></a>
    <a class="mini" href="{href("Philosophy")}"><img src="{img("c75581960b1c.jpg")}" alt=""><div><strong>Philosophy</strong><span>Ideas</span></div></a>
  </div>

  <h2>Categories</h2>
  <p class="sub">36 groups, each with a handful of articles.</p>
  <div class="cats">
    {"".join(cats)}
  </div>
  <footer class="credit">
    <p>Articles come from <a href="https://grokipedia.com/">Grokipedia</a>, written by <a href="https://grok.com/">Grok</a> at <a href="https://spacexsi.com/">SpaceXSI</a>.</p>
    <p>This offline archive was packed with <a href="https://github.com/proto-joe/grokipedia2zim">grokipedia2zim</a>.</p>
  </footer>
</main>
</body>
</html>
"""

