from pyspark.sql import SparkSession
from pyspark.sql.functions import explode, split

from redis_data_source import export_text_source, load_text_source, save_results_hash, set_status

source_name = "wordcount"
export_text_source(source_name, "input.txt")
set_status(source_name, "running")

spark = SparkSession.builder \
    .appName("WordCount") \
    .getOrCreate()

lines = load_text_source(source_name)
df = spark.createDataFrame([(line,) for line in lines], ["value"])

# разбиваем на слова
words = df.select(explode(split(df.value, " ")).alias("word"))

# считаем
word_counts = words.groupBy("word").count()

result = {row["word"]: int(row["count"]) for row in word_counts.collect()}
save_results_hash(source_name, result)

print("WordCount results saved to Redis.")
word_counts.show()

spark.stop()