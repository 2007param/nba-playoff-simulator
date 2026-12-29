"""NBA Playoff Simulator: SQL (queries.sql) for the data, numpy (simulation.py) for the games."""
from urllib.parse import urlencode

import pandas as pd
import plotly.express as px
import streamlit as st

import accounts
import db
from data import BACKUP, COLUMNS, load_teams, parse_csv, to_csv
from i18n import LANGUAGES, translate

APP_URL = "https://param-nba-sim.streamlit.app"
SIZES = [1000, 5000, 10000, 20000]


def t(text):
    return translate(text, st.session_state.get("language", "en"))


# ---------- colors and styles (same palette as my Bioinformatics Tool) ----------

PAGE_COLORS = {
    "Title Page": "#D6EAF8", "Title Odds": "#FFC0CB", "Series Matchup": "#E0FFFF",
    "Single Game": "#FFE4AD", "Team Stats": "#E9E9E9", "Data Workspace": "#C4DBF1",
    "SQL Queries": "#FAD7A0", "Interactive Page": "#A7DBD8", "Chatbot": "#C5ADFA",
    "About Us": "#F4ECF7", "FAQs": "#F9E488", "Security": "#C0C0C0",
    "Privacy Policy": "#80DACB", "Terms of Service": "#B1A8DE", "Contact Us": "#F9B9DA",
    "Feedback": "#A0CAFC", "Newsletter": "#FDC89E", "Unsubscribe": "#DFC0FD",
    "Downloads": "#96CCC0", "Sign Up": "#FBB8B8", "Learn More": "#BECEA1", "Try for Free": "#9FE3CD",
}


def page_css(color):
    return f"""<style>
    .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"], [data-testid="stHeader"] {{
        background-color: {color} !important; color: #111111 !important; }}
    [data-testid="stSidebar"] {{ background-color: #f0f4f8 !important; color: #111111 !important; }}
    [data-testid="stMain"] :is(h1,h2,h3,h4,h5,h6,p,label),
    [data-testid="stSidebar"] :is(h1,h2,h3,h4,p,label),
    [data-testid="stMetricValue"], [data-testid="stMetricLabel"], [data-testid="stCaptionContainer"],
    [data-testid="stWidgetLabel"], [data-testid="stMarkdownContainer"] {{ color: #111111 !important; }}
    [data-testid="stTextInput"] input, [data-testid="stTextArea"] textarea {{
        background: #fff !important; color: #111 !important; }}
    [data-testid="stMain"] button[kind="primary"] {{
        background: #B8E6BC !important; color: #111 !important; border: 1px solid #176A54 !important; }}
    [data-testid="stMain"] :is(button[kind="secondary"], a[kind="secondary"]),
    [data-testid="stSidebar"] button[kind="secondary"] {{
        background: #fff !important; color: #111 !important; border: 1px solid #64748b !important; }}
    [data-testid="stMain"] button:hover, [data-testid="stSidebar"] button:hover {{
        border-color: #176A54 !important; }}
    [data-testid="stCode"] {{ background: #f8fafc !important; }}
    [data-testid="stCode"] pre, [data-testid="stCode"] code {{ color: #111 !important; }}
    .hero {{ background: #B8E6BC; text-align: center; padding: 38px 20px; border-radius: 8px;
             box-shadow: 0 3px 10px rgba(0,0,0,.15); }}
    .hero h1 {{ margin: 0; padding: 0 0 10px; }}
    .hero p {{ margin: 0; }}
    .feature {{ background: #F1F1F1; text-align: center; padding: 18px 16px; border-radius: 8px;
                min-height: 170px; box-shadow: 0 2px 4px rgba(0,0,0,.10); }}
    .feature h3 {{ padding-top: 0; }}
    </style>"""


# ---------- shared helpers ----------

@st.cache_data(ttl=3600)
def espn_teams():
    return load_teams()


def current_teams():
    """The visitor's uploaded table if there is one, otherwise ESPN's."""
    if "workspace" in st.session_state:
        st.info(t("Using your uploaded data."))
        return st.session_state["workspace"]
    rows, live = espn_teams()
    if not live:
        st.warning(t("Live stats could not be loaded, so this uses a saved snapshot."))
    return rows


@st.cache_data(max_entries=32, show_spinner="...")
def playoffs(rows, n, edge):
    return db.simulate_playoffs(rows, n=n, edge=edge)


@st.cache_data(max_entries=64, show_spinner="...")
def series(rows, a, b, n, edge):
    return db.simulate_series(rows, a, b, n=n, edge=edge)


def controls():
    left, right = st.columns(2)
    n = left.select_slider(t("Simulations"), SIZES, value=5000, key="sims")
    edge = right.slider(t("Home-court edge (points)"), 0.0, 6.0, db.HOME_EDGE, 0.5, key="edge")
    return n, edge


def plot(fig):
    fig.update_layout(paper_bgcolor="#FFFFFF", plot_bgcolor="#FFFFFF", font_color="#111111")
    fig.update_xaxes(automargin=True)
    fig.update_yaxes(automargin=True)
    st.plotly_chart(fig, theme=None)


def go_to(page):
    st.session_state["page"] = page


def load_example(page):
    names = sorted(r["team"] for r in current_rows_quietly())
    for key, value in {"a": "Boston Celtics", "b": "Oklahoma City Thunder",
                       "home": "San Antonio Spurs", "away": "Houston Rockets"}.items():
        if value in names:
            st.session_state[key] = value
    go_to(page)


def current_rows_quietly():
    return st.session_state.get("workspace") or espn_teams()[0]


def team_picker(label, key, options, default):
    if st.session_state.get(key) not in options:
        st.session_state[key] = default if default in options else options[0]
    return st.selectbox(t(label), options, key=key)


# ---------- pages ----------

def home_page():
    st.markdown(f'<div class="hero"><h1>{t("Welcome to the NBA Playoff Simulator")} 🏀</h1>'
                f'<p>{t("Monte Carlo odds for series and titles, simulated in Python with data from SQL.")}</p></div>',
                unsafe_allow_html=True)
    a, b, c = st.columns(3)
    a.button(t("Get Started"), type="primary", on_click=go_to, args=("Title Odds",), width="stretch")
    b.button(t("Try for Free"), key="home_try", on_click=go_to, args=("Try for Free",), width="stretch")
    c.button(t("Learn More"), key="home_learn", on_click=go_to, args=("Learn More",), width="stretch")
    features = [("Playoff odds", "Simulate the play-in and playoffs thousands of times."),
                ("Compare teams", "Pick any two teams and play their best-of-7."),
                ("Explore the data", "Upload stats, write your own SQL and see the queries behind each page.")]
    for column, (heading, body) in zip(st.columns(3), features):
        column.markdown(f'<div class="feature"><h3>{t(heading)}</h3><p>{t(body)}</p></div>',
                        unsafe_allow_html=True)


def title_odds_page():
    st.title(t("Title Odds"))
    st.write(t("Seeds come from the current standings. Includes the play-in."))
    rows = current_teams()
    n, edge = controls()
    result = pd.DataFrame(playoffs(rows, n, edge))
    fig = px.bar(result.head(10), x="title", y="team", orientation="h",
                 color_discrete_sequence=["#176A54"],
                 labels={"title": t("Chance of winning the title"), "team": ""})
    fig.update_layout(yaxis={"autorange": "reversed"}, xaxis_tickformat=".0%", margin={"l": 190})
    plot(fig)
    percent = {c: st.column_config.NumberColumn(format="percent")
               for c in ("playoffs", "win_conference", "title")}
    st.dataframe(result, hide_index=True, column_config=percent)
    st.download_button(t("Download CSV"), result.to_csv(index=False), "title_odds.csv", "text/csv")


def series_page():
    st.title(t("Series Matchup"))
    st.caption(t("The team with the better record hosts Game 1."))
    rows = current_teams()
    n, edge = controls()
    names = sorted(r["team"] for r in rows)
    left, right = st.columns(2)
    with left:
        a = team_picker("Team", "a", names, "Boston Celtics")
    with right:
        b = team_picker("Opponent", "b", [x for x in names if x != a], "Oklahoma City Thunder")
    result = pd.DataFrame(series(rows, a, b, n, edge))
    share = result.loc[result["winner"] == a, "chance"].sum()
    left.metric(f"{a} {t('wins the series')}", f"{share:.1%}")
    right.metric(f"{b} {t('wins the series')}", f"{1 - share:.1%}")
    fig = px.bar(result, x="games", y="chance", color="winner", barmode="group",
                 color_discrete_map={a: "#176A54", b: "#FFC107"},
                 labels={"games": t("Series length (games)"), "chance": t("Chance"), "winner": t("Team")})
    fig.update_layout(yaxis_tickformat=".0%", xaxis_dtick=1)
    plot(fig)
    report = (f"{a} vs {b}\n{n} simulations, home edge {edge}\n"
              f"{a}: {share:.1%}\n{b}: {1 - share:.1%}\n\n{result.to_csv(index=False)}")
    st.download_button(t("Download analysis report"), report, "series_report.txt", "text/plain")


def single_game_page():
    st.title(t("Single Game"))
    rows = current_teams()
    edge = st.slider(t("Home-court edge (points)"), 0.0, 6.0, db.HOME_EDGE, 0.5, key="edge_game")
    names = sorted(r["team"] for r in rows)
    left, right = st.columns(2)
    with left:
        home = team_picker("Home team", "home", names, "San Antonio Spurs")
    with right:
        away = team_picker("Away team", "away", [x for x in names if x != home], "Houston Rockets")
    p_home, _ = db.single_game(rows, home, away, edge)
    left.metric(f"{home}: {t('chance to win')}", f"{p_home:.1%}")
    right.metric(f"{away}: {t('chance to win')}", f"{1 - p_home:.1%}")
    st.code(db.SQL["single_game"], language="sql")
    st.download_button(t("Download analysis report"),
                       f"{away} at {home}\nhome edge {edge}\n{home}: {p_home:.1%}\n{away}: {1 - p_home:.1%}\n",
                       "game_report.txt", "text/plain")


def team_stats_page():
    st.title(t("Team Stats"))
    table = pd.DataFrame(db.team_table(current_teams()))
    st.dataframe(table, hide_index=True)
    st.download_button(t("Download CSV"), table.to_csv(index=False), "team_stats.csv", "text/csv")
    st.caption(t("Source: ESPN standings."))


EXAMPLE_QUERIES = {
    "Top 10 ratings": "SELECT team, conference, ROUND(rating, 2) AS rating\nFROM team_ratings\nORDER BY rating DESC\nLIMIT 10;",
    "Wins by conference": "SELECT conference, SUM(wins) AS wins, ROUND(AVG(points_for), 1) AS avg_points\nFROM teams\nGROUP BY conference\nHAVING SUM(wins) > 0;",
    "Play-in teams": "SELECT conference, seed, team,\n       CASE WHEN seed <= 8 THEN '7 vs 8' ELSE '9 vs 10' END AS game\nFROM standings\nWHERE seed BETWEEN 7 AND 10\nORDER BY conference, seed;",
    "Best home win chances": "SELECT x.team AS home, y.team AS away, ROUND(p.p_home, 3) AS chance\nFROM win_prob AS p\nJOIN teams AS x ON x.team_id = p.a\nJOIN teams AS y ON y.team_id = p.b\nWHERE p.a <> p.b\nORDER BY chance DESC\nLIMIT 10;",
}


def workspace_page():
    st.title(t("Data Workspace"))
    upload_tab, espn_tab = st.tabs([t("Upload CSV"), t("Fetch from ESPN")])
    with upload_tab:
        st.download_button(t("Download sample CSV"), BACKUP.read_text(encoding="utf-8"),
                           "sample_team_stats.csv", "text/csv")
        upload = st.file_uploader(t("Choose a team-stats CSV file"), type=["csv"])
        if st.button(t("Import CSV"), type="primary", disabled=upload is None):
            try:
                if upload.size > 100_000:
                    raise ValueError("Limit: 100 KB")
                st.session_state["workspace"] = parse_csv(upload.getvalue().decode("utf-8-sig"))
                st.success(t("Teams imported."))
            except (ValueError, TypeError, KeyError) as error:
                st.error(str(error))
    with espn_tab:
        if st.button(t("Fetch latest standings")):
            espn_teams.clear()
            st.session_state.pop("workspace", None)
            st.rerun()
    st.button(t("Clear workspace"), on_click=st.session_state.pop, args=("workspace", None))
    rows = current_teams()
    st.dataframe(pd.DataFrame(rows, columns=COLUMNS), hide_index=True, height=240)

    st.subheader("SQL")
    st.write(t("Run your own SQL (read-only). Tables: teams, team_ratings, standings, win_prob."))

    def fill():
        st.session_state["user_sql"] = EXAMPLE_QUERIES[st.session_state["example"]]

    st.selectbox(t("Choose an example"), list(EXAMPLE_QUERIES), key="example", on_change=fill)
    st.session_state.setdefault("user_sql", EXAMPLE_QUERIES["Top 10 ratings"])
    sql = st.text_area(t("SQL query"), key="user_sql", height=180, max_chars=2000)
    st.button(t("Run query"), type="primary")
    try:
        names, result = db.run_user_query(rows, sql)
        frame = pd.DataFrame(result, columns=names)
        st.dataframe(frame, hide_index=True)
        st.download_button(t("Download CSV"), frame.to_csv(index=False), "query_result.csv", "text/csv")
    except Exception as error:  # show the database's message for any bad query
        st.error(str(error))


def queries_page():
    st.title(t("SQL Queries"))
    st.write(t("These are the queries the app runs, read straight from queries.sql."))
    for name, sql in db.SQL.items():
        with st.expander(name, expanded=name == "lesson1_conferences"):
            st.code(sql, language="sql")
            if name.startswith("lesson"):
                st.dataframe(pd.DataFrame(db.lesson_result(current_teams(), name)), hide_index=True)
    st.download_button(t("Download the SQL file"), "\n\n".join(f"-- name: {k}\n{v}" for k, v in db.SQL.items()),
                       "queries.sql", "text/plain")


def interactive_page():
    st.title(t("Interactive Page"))
    rows = current_teams()
    names = sorted(r["team"] for r in rows)

    st.header(t("How home-court edge changes a series"))
    left, right = st.columns(2)
    with left:
        a = team_picker("Team with home court", "ia", names, "Boston Celtics")
    with right:
        b = team_picker("Opponent", "ib", [x for x in names if x != a], "Oklahoma City Thunder")
    points = [(edge, sum(r["chance"] for r in series(rows, a, b, 5000, float(edge)) if r["winner"] == a))
              for edge in range(0, 7)]
    fig = px.line(pd.DataFrame(points, columns=["edge", "chance"]), x="edge", y="chance", markers=True,
                  color_discrete_sequence=["#176A54"],
                  labels={"edge": t("Home-court edge (points)"), "chance": f"{a} {t('wins the series')}"})
    fig.update_layout(yaxis_tickformat=".0%")
    plot(fig)

    st.header(t("Offense vs defense"))
    table = pd.DataFrame(db.team_table(rows))
    fig = px.scatter(table, x="points_for", y="points_against", color="conference", hover_name="team",
                     color_discrete_map={"Eastern": "#176A54", "Western": "#C2410C"},
                     labels={"points_for": t("Points scored"), "points_against": t("Points allowed")})
    fig.update_layout(yaxis={"autorange": "reversed"})
    plot(fig)

    st.header(t("Conference strength"))
    st.dataframe(pd.DataFrame(db.conference_summary(rows)), hide_index=True)
    st.code(db.SQL["conference_summary"], language="sql")


TOPICS = {
    "Rating": "Rating: average point margin, pulled toward 0 early in the season.",
    "Single Game": "One game: the margin is modeled as a normal curve around the rating gap plus home edge (SD 13).",
    "Series Matchup": "Series: up to 7 random games in the 2-2-1-1-1 pattern, first to 4 wins.",
    "Title Odds": "Playoffs: seed by win percentage, play the play-in and bracket, repeat, and count champions.",
    "Limitations": "No injuries, trades or schedule strength. The home edge and spread are assumed, not fitted.",
}


def chatbot_page():
    st.title(t("Chatbot"))
    st.caption(t("Rule-based helper, not a generative AI model."))
    messages = st.session_state.setdefault("messages", [])
    for role, text in messages:
        with st.chat_message(role):
            st.write(t(text) if role == "assistant" else text)
    topic = st.selectbox(t("Choose a topic"), list(TOPICS), format_func=t)
    if st.button(t("Explain topic")):
        messages.extend([("user", t(topic)), ("assistant", TOPICS[topic])])
        st.rerun()
    if query := st.chat_input(t("Ask about the simulator")):
        words = {"Rating": ["rating"], "Single Game": ["game", "probab"], "Series Matchup": ["series", "7"],
                 "Title Odds": ["title", "playoff", "champ"], "Limitations": ["injur", "limit", "trade"]}
        match = next((k for k, keys in words.items() if any(w in query.lower() for w in keys)), None)
        messages.extend([("user", query[:300]),
                         ("assistant", TOPICS[match] if match else "Choose a topic above for an explanation.")])
        st.rerun()
    st.button(t("Clear chat"), on_click=messages.clear)


def guide():
    return t("NBA Playoff Simulator") + "\n\n" + "\n".join(f"- {t(v)}" for v in TOPICS.values()) + "\n"


def try_page():
    st.title(t("Try for Free"))
    st.write(t("All tools are free to use without an account."))
    tool = st.selectbox(t("Choose a tool"), ["Title Odds", "Series Matchup", "Single Game", "Data Workspace"],
                        format_func=t)
    st.button(t("Run sample"), type="primary", on_click=load_example, args=(tool,))


def learn_page():
    st.title(t("Learn More"))
    for name, text in TOPICS.items():
        st.write("• " + t(text))
    for page in ["Title Odds", "Series Matchup", "Single Game"]:
        left, right = st.columns([3, 1])
        left.markdown(f"**{t(page)}**")
        right.button(t("Try example"), key="learn_" + page, on_click=load_example, args=(page,))
    st.download_button(t("Download guide"), guide(), "nba_simulator_guide.txt", "text/plain")


def downloads_page():
    st.title(t("Downloads"))
    st.download_button(t("Download guide"), guide(), "nba_simulator_guide.txt", "text/plain")
    st.download_button(t("Download CSV"), to_csv(current_teams(), COLUMNS), "team_stats.csv", "text/csv")
    st.download_button(t("Download the SQL file"), "\n\n".join(f"-- name: {k}\n{v}" for k, v in db.SQL.items()),
                       "queries.sql", "text/plain")


def text_page(title, *paragraphs):
    def page():
        st.title(t(title))
        for paragraph in paragraphs:
            st.write(t(paragraph))
    return page


def form_page(title, kind, with_message=True):
    def page():
        st.title(t(title))
        with st.form(kind, clear_on_submit=True):
            name = st.text_input(t("Name"), max_chars=100)
            email = st.text_input(t("Email"), max_chars=254)
            message = st.text_area(t("Message"), max_chars=2000) if with_message else ""
            if st.form_submit_button(t("Submit")):
                if not name.strip() or (with_message and not message.strip()):
                    st.error(t("Fill in every field."))
                elif not accounts.is_valid_email(email):
                    st.error(t("Enter a valid email address."))
                else:
                    accounts.save(kind, name, email, message)
                    st.success(t("Saved. Nothing is emailed from this demo."))
    return page


def unsubscribe_page():
    st.title(t("Unsubscribe"))
    with st.form("unsubscribe", clear_on_submit=True):
        email = st.text_input(t("Email"), max_chars=254)
        if st.form_submit_button(t("Unsubscribe")):
            if accounts.is_valid_email(email):
                accounts.unsubscribe(email)
                st.success("✓")
            else:
                st.error(t("Enter a valid email address."))


def signup_page():
    st.title(t("Sign Up"))
    st.caption(t("Local demo accounts. Do not reuse a real password."))
    with st.form("signup", clear_on_submit=True):
        username = st.text_input(t("Username"), max_chars=40)
        password = st.text_input(t("Password"), type="password", max_chars=128)
        if st.form_submit_button(t("Create an account")):
            if not username.strip():
                st.error(t("Fill in every field."))
            elif len(password) < 8:
                st.error(t("Password needs 8 to 128 characters."))
            elif accounts.register(username.strip(), password):
                st.success(t("Account created. You can log in from the sidebar."))
            else:
                st.error(t("That username is taken."))


PAGES = {
    "Title Page": home_page, "Title Odds": title_odds_page, "Series Matchup": series_page,
    "Single Game": single_game_page, "Team Stats": team_stats_page, "Data Workspace": workspace_page,
    "SQL Queries": queries_page, "Interactive Page": interactive_page, "Chatbot": chatbot_page,
    "About Us": text_page("About Us", "A student project by Param Patel that estimates NBA playoff odds with Monte Carlo simulation in Python and SQL."),
    "FAQs": text_page("FAQs", *TOPICS.values()),
    "Security": text_page("Security", "Passwords are stored only as salted hashes. The SQL box is read-only, so it cannot change any data."),
    "Privacy Policy": text_page("Privacy Policy", "Uploaded files stay in your browser session. Accounts and forms are saved in the app's local database, which can reset at any time."),
    "Terms of Service": text_page("Terms of Service", "Free for learning. No warranty, and not betting advice."),
    "Contact Us": form_page("Contact Us", "contact"),
    "Feedback": form_page("Feedback", "feedback"),
    "Newsletter": form_page("Newsletter", "newsletter", with_message=False),
    "Unsubscribe": unsubscribe_page, "Downloads": downloads_page, "Sign Up": signup_page,
    "Learn More": learn_page, "Try for Free": try_page,
}


# ---------- layout ----------

def sidebar():
    side = st.sidebar
    side.selectbox("Language / भाषा / 语言", list(LANGUAGES), key="language", format_func=LANGUAGES.get)
    side.title(t("NBA Playoff Simulator"))
    side.caption(t("Choose a language for the entire interface."))
    query = side.text_input(t("Search pages"), placeholder=t("e.g. title odds")).casefold().strip()
    if query:
        hits = [p for p in PAGES if query in p.casefold() or query in t(p).casefold()]
        if not hits:
            side.caption(t("No matching pages."))
        for hit in hits:
            side.button(t(hit), key="search_" + hit, on_click=go_to, args=(hit,))
    side.radio(t("Select a page:"), list(PAGES), key="page", format_func=t)
    with side.expander(t("Accessibility Settings")):
        contrast = st.checkbox(t("Enable High Contrast Mode"))
        if st.checkbox(t("Enable Larger Text")):
            st.markdown("<style>.stApp p, .stApp label, .stApp button {font-size: 1.2rem !important;}</style>",
                        unsafe_allow_html=True)
        if st.checkbox(t("Enable Grayscale Mode")):
            st.markdown("<style>.stApp {filter: grayscale(1);}</style>", unsafe_allow_html=True)
    side.header(t("Account (optional)"))
    side.caption(t("Local demo accounts. Do not reuse a real password."))
    if st.session_state.get("user"):
        side.success(f"{t('Signed in as')} {st.session_state['user']}")
        side.button(t("Log out"), on_click=st.session_state.pop, args=("user", None))
    else:
        with side.form("login", clear_on_submit=True):
            username = st.text_input(t("Username"))
            password = st.text_input(t("Password"), type="password")
            if st.form_submit_button(t("Login")):
                if accounts.authenticate(username.strip(), password):
                    st.session_state["user"] = username.strip()
                    st.rerun()
                st.error(t("Invalid username or password."))
        side.button(t("Create an account"), key="side_signup", on_click=go_to, args=("Sign Up",))
    return contrast


def share_buttons():
    st.subheader(t("Share this app"))
    links = {
        "X / Twitter": "https://twitter.com/intent/tweet?" + urlencode({"url": APP_URL}),
        "Facebook": "https://www.facebook.com/sharer/sharer.php?" + urlencode({"u": APP_URL}),
        "LinkedIn": "https://www.linkedin.com/sharing/share-offsite/?" + urlencode({"url": APP_URL}),
        "Instagram": "https://www.instagram.com/",
    }
    for column, (name, url) in zip(st.columns(4), links.items()):
        column.link_button(name, url, width="stretch")
    st.caption(t("Copy the link below to share it anywhere else."))
    st.code(APP_URL, language=None)


def main():
    st.set_page_config(page_title="NBA Playoff Simulator", page_icon="🏀", layout="wide")
    st.session_state.setdefault("page", "Title Page")
    contrast = sidebar()
    page = st.session_state["page"]
    st.markdown(page_css("#FFFFFF" if contrast else PAGE_COLORS.get(page, "#F8D7DA")), unsafe_allow_html=True)
    nav = [("Home", "Title Page"), ("Title Odds", "Title Odds"), ("Series Matchup", "Series Matchup"),
           ("Data Workspace", "Data Workspace"), ("Learn More", "Learn More"), ("Try for Free", "Try for Free")]
    for column, (label, target) in zip(st.columns(6), nav):
        column.button(t(label), key="nav_" + target, on_click=go_to, args=(target,), width="stretch")
    PAGES.get(page, lambda: st.error(t("Page not found.")))()
    share_buttons()
    st.divider()
    st.caption(f"{t('NBA Playoff Simulator')} • {t('Educational project. Simulated odds are not betting advice.')}")


main()
