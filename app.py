"""ReviewLens: Streamlit app for the ОНМД МКР (група 7). Uses the Spark model and results saved by the notebook.
Run: streamlit run app.py   (after running MKR_Amazon_Sentiment_PySpark.ipynb once)"""
import html
import os
import string
from pathlib import Path

if Path("/opt/homebrew/opt/openjdk@17").exists():
    os.environ.setdefault("JAVA_HOME", "/opt/homebrew/opt/openjdk@17")

import pandas as pd
import plotly.express as px
import streamlit as st
from pyspark.ml import PipelineModel
from pyspark.ml.feature import StopWordsRemover
from pyspark.sql import SparkSession, functions as F

OUT = Path("results")
PUNCT = string.punctuation + "“”‘’—–…"  # same cleaning as in the notebook

NEG, POS, INK = "#c8433a", "#3e8e5a", "#1f1b16"
COLORS = {"позитивна": POS, "негативна": NEG}

st.set_page_config(page_title="ReviewLens: тональність відгуків", layout="wide")


@st.cache_resource(show_spinner="Запускаємо Spark і завантажуємо модель…")
def load_model():
    spark = (SparkSession.builder.master("local[*]").appName("ReviewLens")
             .config("spark.ui.showConsoleProgress", "false").getOrCreate())
    spark.sparkContext.setLogLevel("ERROR")
    model = PipelineModel.load(str(OUT / "lr_model"))
    stop = set(next(s for s in model.stages if isinstance(s, StopWordsRemover)).getStopWords())
    return spark, model, stop


def clean(col):
    return F.lower(F.translate(col, PUNCT, " " * len(PUNCT)))


def predict(spark, model, texts):
    df = spark.createDataFrame(pd.DataFrame({"raw": texts})).withColumn("text", clean(F.col("raw")))
    rows = model.transform(df).select("raw", "prediction", "probability").collect()
    return pd.DataFrame({"текст": [r.raw for r in rows],
                         "тональність": ["позитивна" if r.prediction == 1 else "негативна" for r in rows],
                         "ймовірність позитиву": [round(float(r.probability[1]), 3) for r in rows]})


def word_weights(model, stop, text):
    """Contribution of each token to the decision. A word pair's weight is split between its two words."""
    stage = {type(s).__name__: s for s in model.stages}
    tf, coef, idf = stage["HashingTF"], stage["LogisticRegressionModel"].coefficients, stage["IDFModel"].idf
    weight = lambda term: float(coef[tf.indexOf(term)] * idf[tf.indexOf(term)])
    tokens = text.split()
    # a token like "don't" becomes two words after cleaning, so remember which token each word came from
    words = [(w, k) for k, token in enumerate(tokens)
             for w in token.lower().translate(str.maketrans(PUNCT, " " * len(PUNCT))).split() if w not in stop]
    total, pairs = [0.0] * len(tokens), {}
    for w, k in words:
        total[k] += weight(w)
    for (a, i), (b, j) in zip(words, words[1:]):
        pairs[f"{a} {b}"] = weight(f"{a} {b}")
        total[i] += pairs[f"{a} {b}"] / 2
        total[j] += pairs[f"{a} {b}"] / 2
    return list(zip(tokens, total)), pairs


def highlight(weighted):
    scale = max([abs(w) for _, w in weighted] + [1e-9])
    out = []
    for token, w in weighted:
        share = abs(w) / scale
        sign = "" if share < 0.15 else "+" if w > 0 else "−"  # colour must not be the only cue
        rgb = "62,142,90" if w > 0 else "200,67,58"
        out.append(f'<span style="background:rgba({rgb},{share * 0.6:.2f});padding:4px;border-radius:4px;white-space:nowrap">'
                   f'{html.escape(token)}<sup>{sign}</sup></span>')
    return " ".join(out)


@st.cache_data
def table(name, **options):
    return pd.read_csv(OUT / name, **options)


def note(text):
    """Secondary text; st.caption is too pale for this background."""
    st.markdown(f'<p style="color:#5e554a;font-size:0.9rem">{html.escape(text)}</p>', unsafe_allow_html=True)


def ua(value, spec):
    """Ukrainian number format: 89,4 and 177 767."""
    return format(value, spec).replace(",", " ").replace(".", ",")


spark, model, stop = load_model()
st.title("ReviewLens: тональність відгуків Amazon")
note("МКР «Обробка надвеликих масивів даних» · КІ-61мп, команда №7 · PySpark, 4 млн відгуків, Logistic Regression на TF-IDF зі словами та парами слів")
demo, batch, dash, cloud = st.tabs(["Демо", "Пакетний аналіз", "Результати", "3D PCA"])

with demo:
    examples = ["Absolutely love it, works perfectly and arrived early!", "Broke after two days. Waste of money, do not buy.",
                "Not bad at all, I expected worse.", "The plot was boring but the acting was brilliant."]
    choice = st.selectbox("Приклад або власний текст", examples + ["(свій текст)"])
    text = st.text_area("Відгук англійською", "" if choice == "(свій текст)" else choice, height=110)
    if text.strip():
        res = predict(spark, model, [text]).iloc[0]
        p = res["ймовірність позитиву"]
        c1, c2 = st.columns([1, 3])
        c1.metric("Тональність", "позитивна" if p >= 0.5 else "негативна", f"впевненість {max(p, 1 - p):.0%}", delta_color="off", delta_arrow="off")
        c2.progress(p, text=f"Ймовірність позитиву: {p:.0%}")
        weighted, pairs = word_weights(model, stop, text)
        st.markdown("Зелені слова зі знаком + схиляють модель до позитиву, червоні зі знаком − до негативу")
        st.markdown(f'<div style="font-size:1.25rem;line-height:2.2">{highlight(weighted)}</div>', unsafe_allow_html=True)
        strongest = sorted(pairs, key=lambda k: -abs(pairs[k]))[:3]
        if strongest:
            note("Найвпливовіші пари слів: " + "; ".join(f"{k} ({ua(pairs[k], '+.2f')})" for k in strongest))

with batch:
    st.write("Завантажте CSV з колонкою `text` або візьміть випадкові відгуки з тестової вибірки.")
    up = st.file_uploader("CSV з відгуками", type="csv")
    n = st.slider("Або випадкові тестові відгуки", 100, 2000, 500, step=100)
    labels = None
    if up is not None:
        try:
            table = pd.read_csv(up)
        except (ValueError, UnicodeDecodeError):  # pandas parser errors are ValueErrors
            table = pd.DataFrame()
        texts = table["text"].dropna().astype(str).tolist() if "text" in table else []
        if not texts:
            st.error("Не вдалося прочитати відгуки. Потрібен CSV у кодуванні UTF-8 з непорожньою колонкою text")
    elif st.button("Проаналізувати випадкові відгуки"):
        picked = table("predictions_sample.csv").sample(n)
        texts, labels = picked["content"].astype(str).tolist(), picked["label"].tolist()
    else:
        texts = []
    if texts:
        res = predict(spark, model, texts)
        share = (res["тональність"] == "позитивна").mean()
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Відгуків", len(res)); c2.metric("Позитивних", f"{share:.0%}"); c3.metric("Негативних", f"{1 - share:.0%}")
        if labels is not None:  # test reviews carry true labels, so show how often the model is right
            res["справжня"] = ["позитивна" if l == 1 else "негативна" for l in labels]
            c4.metric("Збіг зі справжньою міткою", f"{(res['справжня'] == res['тональність']).mean():.0%}")
        st.plotly_chart(px.histogram(res, x="ймовірність позитиву", color="тональність", nbins=30,
                                     color_discrete_map=COLORS).update_layout(yaxis_title="кількість відгуків"), width="stretch")
        st.dataframe(res, width="stretch", height=300)
        st.download_button("Завантажити результат (CSV)", res.to_csv(index=False).encode(), "reviewlens_results.csv", "text/csv")

with dash:
    models = table("models.csv")
    best = models.sort_values("accuracy").iloc[-1]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Відгуків оброблено", "4 000 000"); c2.metric("Найкраща точність", ua(best["accuracy"] * 100, ".1f") + " %", best["модель"], delta_color="off", delta_arrow="off")
    c3.metric("AUC", ua(best["AUC"], ".3f"))
    cores = table("scaling_cores.csv")
    c4.metric(f"Прискорення на {cores['ядер'].iloc[-1]} ядрах", ua(cores["прискорення"].iloc[-1], ".1f") + "×")
    st.header("Порівняння моделей (400 тис. тестових відгуків)")
    st.dataframe(models.style.format({"accuracy": "{:.4f}", "F1": "{:.4f}", "AUC": "{:.4f}", "навчання, с": "{:.1f}"}, decimal=","), width="stretch", hide_index=True)
    st.header(f"Помилки: {best['модель']}")
    cm = table("confusion.csv", index_col=0)
    named = cm.set_axis(["насправді негативні", "насправді позитивні"]).set_axis(["прогноз: негативний", "прогноз: позитивний"], axis=1)
    st.dataframe(named.style.format("{:,.0f}", thousands=" "), width="stretch")
    st.header("Найхарактерніші слова")
    note("У скільки разів частіше слово трапляється у відгуках свого класу")
    for col, name, label in zip(st.columns(2), ["top_neg", "top_pos"], ["негативна", "позитивна"]):
        words = table(f"{name}.csv").head(10)
        words["разів"] = (2 ** words.ratio.abs()).round(1)
        col.plotly_chart(px.bar(words, x="разів", y="w", orientation="h", height=360, title={"негативна": "Негативні відгуки", "позитивна": "Позитивні відгуки"}[label], color_discrete_sequence=[COLORS[label]])
                         .update_yaxes(autorange="reversed", title=None), width="stretch")
    st.header("Масштабування Spark")
    c1, c2 = st.columns(2)
    size = table("scaling_size.csv")
    c1.plotly_chart(px.line(size, x="відгуків", y="секунд", markers=True, height=320, title="Час навчання і обсяг даних, 10 ядер",
                            color_discrete_sequence=[INK]).update_yaxes(rangemode="tozero"), width="stretch")
    c2.plotly_chart(px.bar(cores, x=cores["ядер"].astype(str), y="секунд", text="секунд", height=320, title="Час навчання і кількість ядер, 1 млн відгуків",
                           color_discrete_sequence=[INK]).update_xaxes(title="ядер", type="category"), width="stretch")

with cloud:
    st.write("20 тис. тестових відгуків, стиснених методом PCA до 3 вимірів (простір 300 найбільш «емоційних» слів). Наведіть на точку, щоб побачити заголовок відгуку.")
    pts = table("pca_points.csv").copy()
    pts["тональність"] = pts.label.map({0: "негативна", 1: "позитивна"})
    fig = px.scatter_3d(pts, x="PC1", y="PC2", z="PC3", color="тональність", hover_name="title", opacity=0.55, height=700,
                        color_discrete_map=COLORS)
    fig.update_traces(marker_size=2)
    fig.update_layout( scene_camera=dict(eye=dict(x=1.4, y=1.4, z=0.9)),
                      legend=dict(itemsizing="constant", orientation="h", title=None))
    st.plotly_chart(fig, width="stretch")
