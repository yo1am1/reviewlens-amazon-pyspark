# ReviewLens: аналіз тональності 4 млн відгуків Amazon із застосуванням PySpark

МКР з дисципліни «Обробка надвеликих масивів даних», КПІ ім. Ігоря Сікорського, ННІ ІПСА.
Група КІ-61мп, команда №7: Євменов Кіріл, Пищик Софія, Трепалін Єгор.

## Запуск

```bash
git clone https://github.com/yo1am1/reviewlens-amazon-pyspark.git
cd reviewlens-amazon-pyspark
docker compose up --build
```

Застосунок відкриється на http://localhost:8501. Модель уже навчена і лежить у `results/`, датасет завантажувати не треба.

Без Docker потрібні Java 17+ і [uv](https://docs.astral.sh/uv/):

```bash
uv run --python 3.12 --with-requirements requirements.txt streamlit run app.py
```

Або через pip (Python 3.11 чи 3.12):

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Ноутбук

Виходи в `MKR_Amazon_Sentiment_PySpark.ipynb` збережені, його можна просто переглянути на GitHub. Щоб виконати все заново:

```bash
docker compose --profile notebook up --build notebook
```

Потім відкрити http://localhost:8888 і натиснути Run All. Ноутбук завантажить 1,15 ГБ даних, для Docker потрібно щонайменше 8 ГБ пам'яті.

## Результати

Точність на 400 тис. тестових відгуків:

| Модель | Accuracy | AUC |
|---|---|---|
| Logistic Regression | 92,8 % | 0,976 |
| Linear SVM | 92,7 % | 0,975 |
| Naive Bayes | 88,2 % | 0,943 |

Стандартний список стоп-слів Spark містить «not» і «no». Без них точність була 89,3 %, тому ми залишили їх у тексті й додали пари слів.

## Файли

- `MKR_Amazon_Sentiment_PySpark.ipynb`: дані, Spark SQL, TF-IDF, три моделі, вплив заперечень, PCA, масштабування
- `app.py`: застосунок на Streamlit
- `results/`: збережена модель і таблиці
- `Група7_ОНМД_МКР_Amazon_PySpark.pdf` і `.pptx`: презентація

Датасет: [Amazon Reviews Polarity](https://huggingface.co/datasets/fancyzhx/amazon_polarity) (Zhang et al., 2015).
