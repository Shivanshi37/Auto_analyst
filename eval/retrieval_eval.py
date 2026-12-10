"""
retrieval_eval.py

Measures how often retrieval finds the chunk that answers a question.

    python eval/retrieval_eval.py          compare configurations
    python eval/retrieval_eval.py --app    measure the application's retriever

For each configuration the three documents in eval/corpus/ are split
with the application's TextSplitter and embedded with the
application's embedding model. Each question in
eval/retrieval_questions.json is embedded and the chunks are ranked by
cosine similarity, which is what ChromaDB does in the application
(the collection uses cosine distance).

A retrieved chunk is correct if it contains the question's gold
phrase, so the same questions work for every chunk size.

Metrics
-------
Hit@K   share of questions whose correct chunk is in the top K
MRR     mean of 1 / rank of the correct chunk (0 if not in top 10)
refs@3  share of questions with a reference-list chunk in the top 3

The cutoff table uses the unanswerable questions: for a similarity
threshold, how many of them would get no chunk at all (good), and how
many answerable questions would lose their correct chunk (bad).
"""

import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(ROOT))

from app.layer3_rag.embeddings import get_embedding_model  # noqa: E402
from app.layer3_rag.keyword_search import (  # noqa: E402
    BM25Index,
    reciprocal_rank_fusion,
)
from app.layer3_rag.layer3a_retriever import Retriever  # noqa: E402
from app.utils.text_splitter import TextSplitter  # noqa: E402

CORPUS = ROOT / "eval" / "corpus"

# (label, chunk_size, overlap, drop reference-list chunks)
CONFIGURATIONS = [
    ("1000 chars, no overlap (before)", 1000, 0, False),
    ("1000 chars, no overlap, no refs", 1000, 0, True),
    ("1000 chars, overlap 200, no refs", 1000, 200, True),
    ("700 chars, overlap 150, no refs", 700, 150, True),
    ("500 chars, overlap 100, no refs", 500, 100, True),
    ("350 chars, overlap 100, no refs", 350, 100, True),
]

CUTOFFS = [0.20, 0.25, 0.30, 0.35, 0.40, 0.45]


def normalise(text: str) -> str:
    return " ".join(text.split())


def build_index(chunk_size, overlap, drop_references):
    """Return (chunk texts, chunk vectors) for the whole corpus."""

    chunks = []

    for path in sorted(CORPUS.glob("*.txt")):

        for chunk in TextSplitter.split_text(
            path.read_text(encoding="utf-8"),
            chunk_size=chunk_size,
            overlap=overlap,
        ):
            if drop_references and Retriever._looks_like_references(chunk):
                continue

            chunks.append(normalise(chunk))

    vectors = np.array(get_embedding_model().generate_embeddings(chunks))

    return chunks, vectors


def embed_questions(questions):
    return np.array(get_embedding_model().generate_embeddings(questions))


RERANKER = "cross-encoder/ms-marco-MiniLM-L-6-v2"

# Candidates taken from each ranking before fusion / reranking.
CANDIDATES = 20


def rank_chunks(search, question, similarity_row, chunks, bm25, reranker):
    """Chunk indexes for one question, best first (top 10)."""

    vector_order = list(np.argsort(-similarity_row)[:CANDIDATES])

    if search == "vector":
        return vector_order[:10]

    keyword_order = bm25.rank(question, CANDIDATES)

    if search == "bm25":
        return keyword_order[:10]

    fused = reciprocal_rank_fusion([vector_order, keyword_order])

    if search == "hybrid":
        return fused[:10]

    # hybrid + rerank: a cross-encoder reads question and chunk
    # together and re-orders the fused candidates.
    candidates = fused[:CANDIDATES]

    scores = reranker.predict(
        [(question, chunks[index]) for index in candidates],
        show_progress_bar=False,
    )

    return [candidates[i] for i in np.argsort(-np.array(scores))][:10]


def evaluate(
    chunks, vectors, items, question_vectors, search="vector", bm25=None, reranker=None
):
    """Rank chunks for every question and collect the metrics."""

    similarity = question_vectors @ vectors.T

    ranks = []
    references_in_top3 = 0
    gold_scores = []

    started = time.time()

    for row, item in enumerate(items):

        order = rank_chunks(search, item["q"], similarity[row], chunks, bm25, reranker)

        rank = None

        for position, index in enumerate(order, start=1):
            if item["gold"] in chunks[index]:
                rank = position
                gold_scores.append(float(similarity[row][index]))
                break

        ranks.append(rank)

        if any(Retriever._looks_like_references(chunks[index]) for index in order[:3]):
            references_in_top3 += 1

    total = len(items)

    def hit(k):
        return sum(1 for rank in ranks if rank and rank <= k) / total

    return {
        "hit1": hit(1),
        "hit3": hit(3),
        "hit5": hit(5),
        "mrr": sum(1 / rank for rank in ranks if rank) / total,
        "refs3": references_in_top3 / total,
        "ranks": ranks,
        "gold_scores": gold_scores,
        "top1": similarity.max(axis=1),
        "ms_per_query": (time.time() - started) / total * 1000,
    }


def main():
    data = json.loads(
        (ROOT / "eval" / "retrieval_questions.json").read_text(encoding="utf-8")
    )

    items = data["answerable"]

    question_vectors = embed_questions([item["q"] for item in items])

    unanswerable_vectors = embed_questions(data["unanswerable"])

    print(
        f"{len(items)} answerable questions, "
        f"{len(data['unanswerable'])} unanswerable\n"
    )

    print(
        f"{'configuration':<36}{'chunks':>7}{'Hit@1':>7}{'Hit@3':>7}"
        f"{'Hit@5':>7}{'MRR':>7}{'refs@3':>8}"
    )

    results = {}

    for label, chunk_size, overlap, drop_references in CONFIGURATIONS:

        started = time.time()

        chunks, vectors = build_index(chunk_size, overlap, drop_references)

        result = evaluate(chunks, vectors, items, question_vectors)

        result["chunks"] = chunks
        result["vectors"] = vectors

        results[label] = result

        print(
            f"{label:<36}{len(chunks):>7}{result['hit1']:>7.2f}"
            f"{result['hit3']:>7.2f}{result['hit5']:>7.2f}"
            f"{result['mrr']:>7.2f}{result['refs3']:>8.2f}"
            f"   ({time.time() - started:.0f} s)"
        )

    # Search methods, on the chunking named on the command line
    # (default: the third configuration).
    chosen = sys.argv[1] if len(sys.argv) > 1 else CONFIGURATIONS[2][0]

    chunks = results[chosen]["chunks"]
    vectors = results[chosen]["vectors"]

    bm25 = BM25Index(chunks)

    from sentence_transformers import CrossEncoder

    reranker = CrossEncoder(RERANKER, device="cpu", max_length=512)

    print(f"\nSearch methods on: {chosen}")

    print(
        f"{'search':<36}{'':>7}{'Hit@1':>7}{'Hit@3':>7}{'Hit@5':>7}"
        f"{'MRR':>7}{'ms/query':>10}"
    )

    searches = {}

    for search in ("vector", "bm25", "hybrid", "hybrid + rerank"):

        searches[search] = evaluate(
            chunks,
            vectors,
            items,
            question_vectors,
            search=search,
            bm25=bm25,
            reranker=reranker,
        )

        r = searches[search]

        print(
            f"{search:<36}{'':>7}{r['hit1']:>7.2f}{r['hit3']:>7.2f}"
            f"{r['hit5']:>7.2f}{r['mrr']:>7.2f}{r['ms_per_query']:>10.0f}"
        )

    shown = sys.argv[2] if len(sys.argv) > 2 else "vector"

    result = searches[shown]

    result["vectors"] = vectors

    chosen = f"{chosen}, {shown}"

    print(f"\nQuestions not answered in the top 3 ({chosen}):")

    for item, rank in zip(items, result["ranks"]):
        if not rank or rank > 3:
            print(f"  rank {rank or '>10':<4} [{item['doc'][:5]}] {item['q']}")

    unanswerable_top1 = (unanswerable_vectors @ result["vectors"].T).max(axis=1)

    print(
        "\nSimilarity of the best chunk: "
        f"answerable median {np.median(result['top1']):.2f} "
        f"(min {result['top1'].min():.2f}), "
        f"unanswerable median {np.median(unanswerable_top1):.2f} "
        f"(max {unanswerable_top1.max():.2f})"
    )

    print(f"\n{'cutoff':>7}{'unanswerable blocked':>23}{'correct chunks lost':>22}")

    gold_scores = np.array(result["gold_scores"])

    for cutoff in CUTOFFS:
        blocked = float((unanswerable_top1 < cutoff).mean())
        lost = float((gold_scores < cutoff).mean())
        print(f"{cutoff:>7.2f}{blocked:>23.2f}{lost:>22.2f}")


def evaluate_application(data):
    """
    The same questions through the application's own code: the files
    are ingested with DocumentIngestionService into a temporary
    ChromaDB index and searched with Retriever.retrieve.
    """

    import os
    import tempfile

    os.chdir(tempfile.mkdtemp(prefix="auto_analyst_eval_"))

    from app.service.document_ingestion import DocumentIngestionService

    for path in sorted(CORPUS.glob("*.txt")):
        DocumentIngestionService().ingest(str(path))

    retriever = Retriever()

    items = data["answerable"]

    ranks = []

    started = time.time()

    for item in items:

        results = retriever.retrieve(item["q"], top_k=5)

        ranks.append(
            next(
                (
                    position
                    for position, result in enumerate(results, start=1)
                    if item["gold"] in normalise(result["document"])
                ),
                None,
            )
        )

    milliseconds = (time.time() - started) / len(items) * 1000

    blocked = sum(
        1
        for question in data["unanswerable"]
        if not retriever.retrieve(question, top_k=5)
    )

    def hit(k):
        return sum(1 for rank in ranks if rank and rank <= k) / len(items)

    print(
        "\nApplication retriever "
        f"(chunks {DocumentIngestionService.CHUNK_SIZE}, "
        f"overlap {DocumentIngestionService.CHUNK_OVERLAP}, "
        f"cutoff {Retriever.MIN_RELEVANCE}):"
    )

    print(
        f"  Hit@1 {hit(1):.2f}   Hit@3 {hit(3):.2f}   Hit@5 {hit(5):.2f}   "
        f"{milliseconds:.0f} ms per question"
    )

    print(
        f"  answerable questions that got no chunks: "
        f"{sum(1 for item in items if not retriever.retrieve(item['q'], top_k=1))}"
        f" of {len(items)}"
    )

    print(
        f"  unanswerable questions that got no chunks: "
        f"{blocked} of {len(data['unanswerable'])}"
    )


if __name__ == "__main__":

    if "--app" in sys.argv:
        evaluate_application(
            json.loads(
                (ROOT / "eval" / "retrieval_questions.json").read_text(encoding="utf-8")
            )
        )
    else:
        main()
