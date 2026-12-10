# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = ["nbformat"]
# ///
"""Builds MKR_Amazon_Sentiment_PySpark.ipynb (ОНМД МКР, група 7). Run: uv run build_notebook.py"""
import nbformat as nbf

md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = [
md("""# Аналіз тональності 4 млн відгуків Amazon із застосуванням PySpark

**МКР з дисципліни «Обробка надвеликих масивів даних»** · група КІ-61мп, команда №7: Євменов Кіріл, Пищик Софія, Трепалін Єгор

**Задача.** Автоматично визначати тональність (позитивна / негативна) мільйонів відгуків покупців, які неможливо прочитати вручну.

**Big data аспект.** Великий обсяг даних (≈4 млн текстів, ≈1,2 ГБ у Parquet, ≈1,7 млрд символів), неструктуровані дані (вільний текст), обробка в Apache Spark з паралельним виконанням.

План: 1) дані → 2) аналіз (Spark SQL) → 3) ознаки TF-IDF → 4) три моделі Spark ML → 5) помилки моделі → 6) PCA у 3D → 7) масштабування → 8) демо."""),
md("## 0. Середовище\nSpark працює локально на всіх ядрах (`local[*]`). Для запуску потрібні Java 17+ і `pip install pyspark numpy pandas matplotlib plotly`."),
code("""import os, time, string, warnings
from pathlib import Path
warnings.filterwarnings("ignore")

# Spark 4 потребує Java 17+; на macOS з Homebrew вона тут
if Path("/opt/homebrew/opt/openjdk@17").exists():
    os.environ.setdefault("JAVA_HOME", "/opt/homebrew/opt/openjdk@17")

import matplotlib.pyplot as plt
import pandas as pd
from pyspark.sql import SparkSession, functions as F
from pyspark.ml import Pipeline, PipelineModel
from pyspark.ml.feature import Tokenizer, StopWordsRemover, HashingTF, IDF, PCA, CountVectorizer, Normalizer, VectorSlicer
from pyspark.ml.functions import vector_to_array
from pyspark.ml.classification import LogisticRegression, NaiveBayes, LinearSVC
from pyspark.ml.evaluation import BinaryClassificationEvaluator, MulticlassClassificationEvaluator

DATA, OUT = Path("data/raw"), Path("results")
OUT.mkdir(exist_ok=True)

def make_spark(cores="*"):
    s = (SparkSession.builder.master(f"local[{cores}]").appName("Amazon-Sentiment")
         .config("spark.driver.memory", os.environ.get("SPARK_DRIVER_MEMORY", "10g")).config("spark.sql.shuffle.partitions", "32")
         .config("spark.ui.showConsoleProgress", "false")
         .config("spark.sql.execution.arrow.pyspark.enabled", "false").getOrCreate())
    s.sparkContext.setLogLevel("ERROR")
    return s

spark = make_spark()
print("Spark", spark.version, "| ядер:", spark.sparkContext.defaultParallelism)"""),
md("## 1. Дані\nДатасет **Amazon Reviews Polarity** (Zhang et al., 2015): 3,6 млн відгуків для навчання і 400 тис. для тесту. `label = 1` — позитивний відгук (4–5 зірок), `0` — негативний (1–2 зірки). Файли завантажуються з Hugging Face у форматі Parquet (стовпцевий, стиснений)."),
code("""import urllib.request
BASE = "https://huggingface.co/datasets/fancyzhx/amazon_polarity/resolve/refs%2Fconvert%2Fparquet/amazon_polarity"
DATA.mkdir(parents=True, exist_ok=True)
for split, n in [("train", 4), ("test", 1)]:
    for i in range(n):
        f = DATA / f"{split}_{i:04d}.parquet"
        if not f.exists():
            urllib.request.urlretrieve(f"{BASE}/{split}/{i:04d}.parquet", f)
for f in sorted(DATA.glob("*.parquet")):
    print(f"{f.name:22s} {f.stat().st_size / 1e6:7.1f} MB")
print(f"Разом: {sum(f.stat().st_size for f in DATA.glob('*.parquet')) / 1e9:.2f} GB")"""),
md("Очищення: заголовок + текст відгуку, нижній регістр, розділові знаки замінюються пробілами (`translate`, без регулярних виразів)."),
code("""PUNCT = string.punctuation + "“”‘’—–…"

def load(pattern):
    return (spark.read.parquet(str(DATA / pattern))
            .withColumn("text", F.lower(F.translate(F.concat_ws(" ", "title", "content"), PUNCT, " " * len(PUNCT))))
            .select("label", "title", "content", "text"))

t = time.time()
train, test = load("train_*.parquet").cache(), load("test_*.parquet").cache()
n_train, n_test = train.count(), test.count()
print(f"train: {n_train:,} | test: {n_test:,} | завантаження і кешування: {time.time() - t:.1f} с")
train.printSchema()
train.select("label", "title", "content").show(5, truncate=80)"""),
md("## 2. Аналіз даних (Spark SQL)"),
code("""train.createOrReplaceTempView("reviews")
balance = spark.sql("SELECT label, COUNT(*) AS n, ROUND(AVG(LENGTH(content))) AS avg_chars FROM reviews GROUP BY label ORDER BY label").toPandas()
print(balance)
stats = spark.sql("SELECT SUM(LENGTH(content)) AS chars, MIN(LENGTH(content)) AS min_len, MAX(LENGTH(content)) AS max_len, PERCENTILE_APPROX(LENGTH(content), 0.5) AS median_len FROM reviews").toPandas()
print(stats)

hist = (train.withColumn("bucket", (F.floor(F.length("content") / 100) * 100).cast("int"))
        .groupBy("bucket", "label").count().orderBy("bucket").toPandas())
fig, ax = plt.subplots(1, 2, figsize=(13, 4))
ax[0].bar(["негативні (0)", "позитивні (1)"], balance["n"], color=["#d9534f", "#5cb85c"])
ax[0].set_title("Баланс класів (train)")
for lbl, color in [(0, "#d9534f"), (1, "#5cb85c")]:
    h = hist[hist.label == lbl]
    ax[1].plot(h.bucket, h["count"], color=color, label=["негативні", "позитивні"][lbl])
ax[1].set_title("Довжина відгуку, символів"); ax[1].set_xlabel("символів"); ax[1].legend()
plt.tight_layout(); plt.savefig(OUT / "eda.png", dpi=150); plt.show()"""),
md("Які слова найбільше відрізняють позитивні й негативні відгуки? Рахуємо частоту кожного слова в обох класах (усі слова з 3,6 млн відгуків, після видалення стоп-слів) і беремо слова з найбільшим співвідношенням частот."),
code("""tok = Tokenizer(inputCol="text", outputCol="tokens")
sw = StopWordsRemover(inputCol="tokens", outputCol="words")
t = time.time()
counts = (sw.transform(tok.transform(train)).select("label", F.explode("words").alias("w")).where(F.length("w") > 2)
          .groupBy("w").agg(F.sum(F.when(F.col("label") == 1, 1).otherwise(0)).alias("pos"),
                            F.sum(F.when(F.col("label") == 0, 1).otherwise(0)).alias("neg"))
          .where("pos + neg >= 2000")
          .withColumn("ratio", F.log2((F.col("pos") + 1) / (F.col("neg") + 1))).cache())
total_words = counts.agg(F.sum(F.col("pos") + F.col("neg"))).first()[0]
print(f"Слів після очищення: {total_words:,} | унікальних (≥2000 входжень): {counts.count():,} | {time.time() - t:.1f} с")
top_pos = counts.orderBy(F.desc("ratio")).limit(15).toPandas()
top_neg = counts.orderBy("ratio").limit(15).toPandas()
fig, ax = plt.subplots(1, 2, figsize=(13, 5))
ax[0].barh(top_neg.w[::-1], -top_neg.ratio[::-1], color="#d9534f"); ax[0].set_title("Найхарактерніші слова негативних відгуків")
ax[1].barh(top_pos.w[::-1], top_pos.ratio[::-1], color="#5cb85c"); ax[1].set_title("Найхарактерніші слова позитивних відгуків")
for a in ax: a.set_xlabel("у скільки разів частіше (log2)")
top_pos.to_csv(OUT / "top_pos.csv", index=False); top_neg.to_csv(OUT / "top_neg.csv", index=False)
plt.tight_layout(); plt.savefig(OUT / "top_words.png", dpi=150); plt.show()"""),
md("## 3. Ознаки: TF-IDF\nКонвеєр Spark ML: `Tokenizer` → `StopWordsRemover` → `HashingTF` (2¹⁸ ознак) → `IDF`. Ознаки обчислюються один раз і кешуються, далі на них навчаються всі моделі."),
code("""featurizer = Pipeline(stages=[tok, sw, HashingTF(inputCol="words", outputCol="tf", numFeatures=1 << 18),
                              IDF(inputCol="tf", outputCol="features", minDocFreq=5)])
t = time.time()
feat_model = featurizer.fit(train)
train_f = feat_model.transform(train).select("label", "features").cache()
test_f = feat_model.transform(test).select("label", "content", "features").cache()
train_f.count(); test_f.count()
print(f"TF-IDF для {n_train + n_test:,} текстів: {time.time() - t:.1f} с")"""),
md("## 4. Три моделі класифікації (Spark ML)"),
code("""acc_ev = MulticlassClassificationEvaluator(labelCol="label", metricName="accuracy")
f1_ev = MulticlassClassificationEvaluator(labelCol="label", metricName="f1")
# AUC по різниці «сирих» оцінок класів: однаково коректно для всіх трьох моделей
auc_ev = BinaryClassificationEvaluator(labelCol="label", rawPredictionCol="score")
score = lambda df: df.withColumn("score", vector_to_array("rawPrediction")[1] - vector_to_array("rawPrediction")[0])
models = {"Logistic Regression": LogisticRegression(maxIter=20, regParam=0.01),
          "Naive Bayes": NaiveBayes(modelType="multinomial", smoothing=1.0),
          "Linear SVM": LinearSVC(maxIter=20, regParam=0.01)}
rows, fitted = [], {}
for name, est in models.items():
    t = time.time(); m = est.fit(train_f); fit_s = time.time() - t
    p = score(m.transform(test_f))
    rows.append({"модель": name, "accuracy": acc_ev.evaluate(p), "F1": f1_ev.evaluate(p), "AUC": auc_ev.evaluate(p), "навчання, с": round(fit_s, 1)})
    fitted[name] = m
results = pd.DataFrame(rows).round(4)
results.to_csv(OUT / "models.csv", index=False)
results"""),
code("""best = results.sort_values("accuracy").iloc[-1]["модель"]
pred = fitted[best].transform(test_f).cache()
cm = pred.groupBy("label", "prediction").count().toPandas().pivot(index="label", columns="prediction", values="count")
fig, ax = plt.subplots(1, 2, figsize=(13, 4))
x = range(len(results))
ax[0].bar(x, results.accuracy, color="#337ab7"); ax[0].set_xticks(list(x), results["модель"]); ax[0].set_ylim(0.75, 0.95)
ax[0].set_title("Accuracy на 400 тис. тестових відгуків")
for i, v in enumerate(results.accuracy): ax[0].text(i, v + 0.003, f"{v:.3f}", ha="center")
ax[1].imshow(cm.values, cmap="Blues")
for i in range(2):
    for j in range(2): ax[1].text(j, i, f"{int(cm.values[i, j]):,}", ha="center", va="center")
ax[1].set_xticks([0, 1], ["прогноз 0", "прогноз 1"]); ax[1].set_yticks([0, 1], ["факт 0", "факт 1"])
ax[1].set_title(f"Матриця помилок: {best}")
plt.tight_layout(); plt.savefig(OUT / "models.png", dpi=150); plt.show()"""),
md("## 5. Де модель помиляється\nВідгуки, у яких Logistic Regression найбільш упевнено помилилася: часто це сарказм, заперечення («not bad») або змішані відгуки."),
code("""lr_pred = fitted["Logistic Regression"].transform(test_f)
conf = F.udf(lambda v: float(max(v)), "double")
errors = (lr_pred.where(F.col("label") != F.col("prediction")).withColumn("confidence", conf("probability"))
          .orderBy(F.desc("confidence")).select("label", "prediction", F.round("confidence", 3).alias("confidence"), "content").limit(8).toPandas())
pd.set_option("display.max_colwidth", 220)
# вибірка прогнозів для застосунку Streamlit
p_pos = F.udf(lambda v: float(v[1]), "double")
(lr_pred.sample(fraction=5_000 / n_test, seed=3)
 .select("label", "prediction", p_pos("probability").alias("p_pos"), "content").toPandas()
 .to_csv(OUT / "predictions_sample.csv", index=False))
errors"""),
md("""## 6. PCA: відгуки у 3D
Звичайний PCA на всіх словах знаходить переважно **теми** (книги, електроніка, фільми), а не тональність: 3 компоненти розділяють класи слабко. Тому беремо 300 слів, які модель вважає найбільш «емоційними», і стискаємо простір цих слів до 3 вимірів (`CountVectorizer` → `IDF` → `VectorSlicer` → `PCA`). Вибірка: 20 тис. тестових відгуків."""),
code("""import plotly.express as px
sample = test.sample(fraction=20_000 / n_test, seed=7)
vocab_model = Pipeline(stages=[Tokenizer(inputCol="text", outputCol="tokens"), StopWordsRemover(inputCol="tokens", outputCol="words"),
                               CountVectorizer(inputCol="words", outputCol="tf", vocabSize=5000, minDF=20),
                               IDF(inputCol="tf", outputCol="idf"), Normalizer(inputCol="idf", outputCol="x")]).fit(sample)
sx = vocab_model.transform(sample)
coef = LogisticRegression(featuresCol="x", labelCol="label", regParam=0.01).fit(sx).coefficients.toArray()
vocab = vocab_model.stages[2].vocabulary
top_idx = sorted(range(len(coef)), key=lambda j: -abs(coef[j]))[:300]
print("Найсильніші позитивні слова:", [vocab[j] for j in sorted(top_idx, key=lambda j: -coef[j])[:12]])
print("Найсильніші негативні слова:", [vocab[j] for j in sorted(top_idx, key=lambda j: coef[j])[:12]])

sliced = VectorSlicer(inputCol="x", outputCol="s", indices=sorted(top_idx)).transform(sx)
pca_model = PCA(k=3, inputCol="s", outputCol="pca").fit(sliced)
print("Пояснена дисперсія 3 компонент:", [round(float(v), 3) for v in pca_model.explainedVariance.toArray()])
pts = pca_model.transform(sliced).select("label", "title", "pca").toPandas()
pts[["PC1", "PC2", "PC3"]] = pd.DataFrame(pts.pca.map(lambda v: v.toArray().tolist()).tolist(), index=pts.index)
pts["тональність"] = pts.label.map({0: "негативна", 1: "позитивна"})
fig = px.scatter_3d(pts, x="PC1", y="PC2", z="PC3", color="тональність", hover_name="title", opacity=0.55,
                    color_discrete_map={"негативна": "#d9534f", "позитивна": "#5cb85c"}, title="20 тис. відгуків Amazon у 3D (PCA)")
fig.update_traces(marker_size=2)
fig.write_html(OUT / "pca_3d.html")
pts[["label", "title", "PC1", "PC2", "PC3"]].to_csv(OUT / "pca_points.csv", index=False)
fig.show()

ax = plt.figure(figsize=(7, 6)).add_subplot(projection="3d")
for lbl, color in [(0, "#d9534f"), (1, "#5cb85c")]:
    d = pts[pts.label == lbl]
    ax.scatter(d.PC1, d.PC2, d.PC3, s=1, alpha=0.4, color=color, label=["негативні", "позитивні"][lbl])
ax.set_xlabel("PC1"); ax.set_ylabel("PC2"); ax.set_zlabel("PC3"); ax.legend(); ax.set_title("Відгуки у 3D (PCA)")
plt.tight_layout(); plt.savefig(OUT / "pca_3d.png", dpi=150); plt.show()"""),
md("## 7. Масштабування\nЧас навчання повного конвеєра (TF-IDF + Logistic Regression) залежно від обсягу даних і кількості ядер. Це показує, навіщо потрібен Spark: обробка розпаралелюється."),
code("""full_pipe = Pipeline(stages=[Tokenizer(inputCol="text", outputCol="tokens"), StopWordsRemover(inputCol="tokens", outputCol="words"),
                             HashingTF(inputCol="words", outputCol="tf", numFeatures=1 << 18), IDF(inputCol="tf", outputCol="features", minDocFreq=5),
                             LogisticRegression(maxIter=10, regParam=0.01)])
size_rows = []
for frac in [0.1, 0.25, 0.5, 1.0]:
    part = train.sample(fraction=frac, seed=1) if frac < 1 else train
    n = part.count(); t = time.time(); full_pipe.fit(part)
    size_rows.append({"відгуків": n, "секунд": round(time.time() - t, 1)})
by_size = pd.DataFrame(size_rows); by_size"""),
code("""# Для кожної кількості ядер перезапускаємо Spark; вибірка 1 млн відгуків, щоб тест тривав кілька хвилин
lr_full = PipelineModel(stages=feat_model.stages + [fitted["Logistic Regression"]])
lr_full.write().overwrite().save(str(OUT / "lr_model"))
core_rows = []
for cores in [1, 2, 4, 8]:
    spark.stop(); spark = make_spark(cores)
    part = load("train_*.parquet").sample(fraction=1_000_000 / n_train, seed=1).cache(); part.count()
    t = time.time(); full_pipe.fit(part)
    core_rows.append({"ядер": cores, "секунд": round(time.time() - t, 1)})
spark.stop(); spark = make_spark()
by_cores = pd.DataFrame(core_rows)
by_cores["прискорення"] = (by_cores["секунд"].iloc[0] / by_cores["секунд"]).round(2)
by_size.to_csv(OUT / "scaling_size.csv", index=False); by_cores.to_csv(OUT / "scaling_cores.csv", index=False)
fig, ax = plt.subplots(1, 2, figsize=(13, 4))
ax[0].plot(by_size["відгуків"] / 1e6, by_size["секунд"], "o-"); ax[0].set_xlabel("млн відгуків"); ax[0].set_ylabel("секунд"); ax[0].set_title("Час навчання vs обсяг даних")
ax[1].plot(by_cores["ядер"], by_cores["секунд"], "o-", color="#f0ad4e"); ax[1].set_xlabel("ядер"); ax[1].set_ylabel("секунд"); ax[1].set_title("Час навчання vs кількість ядер (1 млн відгуків)")
plt.tight_layout(); plt.savefig(OUT / "scaling.png", dpi=150); plt.show()
by_cores"""),
md("## 8. Демо: тональність нового відгуку\nЗбережена модель (TF-IDF + Logistic Regression) класифікує будь-який текст англійською."),
code("""model = PipelineModel.load(str(OUT / "lr_model"))

def sentiment(*texts):
    df = spark.createDataFrame([(t,) for t in texts], ["raw"]).withColumn("text", F.lower(F.translate("raw", PUNCT, " " * len(PUNCT))))
    for r in model.transform(df).select("raw", "prediction", "probability").collect():
        print(f"{'😊 позитивний' if r.prediction == 1 else '😞 негативний'} ({max(r.probability):.0%})  ←  {r.raw}")

sentiment("Absolutely love it, works perfectly and arrived early!",
          "Broke after two days. Waste of money, do not buy.",
          "Not bad at all, I expected worse.",
          "Great, another charger that stopped working in a week.")"""),
md("""## 9. Висновки
- Spark обробив ≈4 млн відгуків (≈1,2 ГБ Parquet) на одному ноутбуці: очищення, аналітика, TF-IDF і навчання моделей тривають хвилини, а не години.
- Logistic Regression і Linear SVM досягають точності ≈89 % (AUC ≈0,95) на 400 тис. тестових відгуків; Naive Bayes навчається найшвидше, але слабший (≈83 %).
- Час навчання зростає з обсягом даних, а зі збільшенням кількості ядер помітно скорочується (див. розділ 7): задача добре розпаралелюється.
- Основні помилки: сарказм, заперечення та змішані відгуки. Покращення: біграми, вбудовування слів (Word2Vec / трансформери), кластер Spark для ще більших даних."""),
]

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"}})
nbf.write(nb, "MKR_Amazon_Sentiment_PySpark.ipynb")
print(len(cells), "cells -> MKR_Amazon_Sentiment_PySpark.ipynb")
