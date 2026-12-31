"""Hybrid multilingual Vector RAG store strictly indexing provided CSV + live DB grievances."""

from __future__ import annotations

import csv
import hashlib
import logging
from pathlib import Path
import re
from typing import Any

import joblib
import numpy as np
from scipy import sparse
from sklearn.feature_extraction.text import TfidfVectorizer

from app.config import settings

logger = logging.getLogger(__name__)

# Lightweight offline Marathi / Hindi / Hinglish -> English civic query expansion
# Used ONLY to enrich search queries when matching against the 800 English historical records offline.
_QUERY_TRANSLATION_HINTS: tuple[tuple[str, str], ...] = (
    ("पाणी", "water supply irregular"),
    ("पाण्याची", "water supply quality"),
    ("पाईप", "pipeline leakage water pipe"),
    ("नल", "water tap pipeline"),
    ("गळती", "leakage leaking pipe"),
    ("खड्डे", "pothole potholes damaged road"),
    ("खड्डा", "pothole damaged road"),
    ("रस्ता", "road footpath damaged"),
    ("रस्ते", "roads damaged potholes"),
    ("फुटपाथ", "footpath sidewalk damaged"),
    ("वीज", "electricity streetlight power"),
    ("बत्ती", "streetlight light off"),
    ("दिवा", "streetlight lamp"),
    ("तार", "electrical wire hanging exposed cable hazard"),
    ("कचरा", "waste garbage litter dumping collection"),
    ("गटार", "drain drainage blocked overflowing"),
    ("नाली", "drain drainage blocked overflowing"),
    ("पूर", "flooding waterlogging storm heavy rain"),
    ("पाऊस", "storm heavy rain flooding"),
    ("महिला", "women safety harassment confidential"),
    ("छेडछाड", "women harassment safety concern"),
    ("मुल", "child safety protection concern"),
    ("मुले", "child safety protection concern"),
    ("बाल", "child safety protection"),
    ("धमकी", "public safety threat immediate"),
    ("शाळा", "government school infrastructure washroom"),
    ("रेशन", "ration shop food distribution"),
    ("शेत", "agriculture canal irrigation"),
    ("कालवा", "canal irrigation agriculture"),
    ("पशु", "veterinary animal livestock"),
    ("बस", "bus stop shelter transport"),
    ("उद्यान", "public park seating maintenance"),
    ("आरोग्य", "public health centre medical"),
    ("शौचालय", "public toilet sanitation cleaning"),
    ("प्रमाणपत्र", "certificate revenue record delayed"),
    ("जमीन", "land record correction revenue"),
    ("ग्रामपंचायत", "gram panchayat rural civic"),
    ("योजना", "welfare scheme application delay"),
    ("पानी", "water supply pipeline leakage"),
    ("सड़क", "road pothole damaged"),
    ("बिजली", "electricity streetlight wire hazard"),
    ("बच्चा", "child safety protection"),
    ("बच्चे", "child safety protection"),
    ("धोका", "threat safety hazard"),
    ("paani", "water supply irregular pipeline"),
    ("pani", "water supply irregular pipeline"),
    ("khadda", "pothole damaged road"),
    ("khadde", "potholes damaged road"),
    ("sadak", "road damaged pothole"),
    ("rasta", "road damaged pothole"),
    ("bijli", "electricity streetlight wire"),
    ("kachra", "garbage waste dumping collection"),
    ("gatar", "drain blocked overflowing"),
    ("nalli", "drain blocked overflowing"),
    ("nala", "drain blocked overflowing"),
    ("mahila", "women safety harassment"),
    ("baccha", "child safety protection"),
    ("rashan", "ration shop distribution"),
    ("bus", "bus stop shelter transport"),
    ("rastyavar", "road damaged pothole"),
    ("panyachi", "water supply pipeline leakage"),
    ("panyacha", "water supply problem"),
    ("takrar", "civic grievance complaint"),
    ("vij", "electricity streetlight wire hazard"),
    ("shala", "government school infrastructure"),
    ("chhedchhad", "women harassment safety confidential"),
    ("dhoka", "public safety threat hazard"),
    ("sheta", "agriculture canal irrigation"),
)


def _safe_scrub(text: str) -> str:
    if not text:
        return ""
    try:
        from app.security.pii_vault import scrub_pii_text

        res = scrub_pii_text(text)
        return res[0] if isinstance(res, tuple) else str(res)
    except Exception:
        cleaned = re.sub(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", "[REDACTED_EMAIL]", text)
        cleaned = re.sub(r"(?<!\d)(?:(?:\+91|91|0)[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)", "[REDACTED_PHONE]", cleaned)
        return cleaned


def _expand_multilingual_query(query_text: str) -> str:
    """Append bilingual English civic equivalents when Devanagari or Hinglish tokens appear."""
    raw = (query_text or "").strip()
    if not raw:
        return ""
    lowered = raw.lower()
    hints: list[str] = []
    for token, english_hint in _QUERY_TRANSLATION_HINTS:
        if token in lowered and english_hint not in hints:
            hints.append(english_hint)
    if not hints:
        return raw
    return f"{raw} {' '.join(hints)}"


def _to_bool(val: Any) -> bool:
    if isinstance(val, bool):
        return val
    return str(val).strip().lower() in {"true", "1", "yes"}


class GrievanceVectorStore:
    """Hybrid char-ngram + word TF-IDF (plus optional Gemini dense embedding) Case Memory store."""

    def __init__(self, index_path: Path | None = None) -> None:
        self.index_path: Path = index_path or (settings.MODEL_ARTIFACT_DIR / "vector_index.joblib")
        self.chroma_dir: Path = (
            (index_path.parent / "chroma_db") if index_path is not None else settings.CHROMA_DIR
        )
        self.char_vectorizer = TfidfVectorizer(
            analyzer="char_wb",
            ngram_range=(3, 5),
            max_features=20000,
            sublinear_tf=True,
        )
        self.word_vectorizer = TfidfVectorizer(
            analyzer="word",
            ngram_range=(1, 2),
            max_features=20000,
            lowercase=True,
            sublinear_tf=True,
        )
        self.documents: list[dict[str, Any]] = []
        self.doc_ids: list[str] = []
        self._id_to_pos: dict[str, int] = {}
        self.char_matrix: sparse.csr_matrix | None = None
        self.word_matrix: sparse.csr_matrix | None = None
        self.dense_matrix: np.ndarray | None = None
        self._fitted: bool = False
        self._chroma_client: Any = None
        self._chroma_collection: Any = None

    @staticmethod
    def _stable_index(prefix: str, item: str, dim: int) -> int:
        digest = hashlib.blake2b(f"{prefix}:{item}".encode("utf-8"), digest_size=8).digest()
        return int.from_bytes(digest, "big") % dim

    @staticmethod
    def _hash_embed_texts(texts: list[str], dim: int = 384) -> list[list[float]]:
        """Deterministic cross-process 384-d multilingual char-ngram projection for ChromaDB."""
        vectors: list[list[float]] = []
        for raw in texts:
            expanded = _expand_multilingual_query(raw).lower()
            vec = np.zeros(dim, dtype=np.float32)
            tokens = re.findall(r"[\w\u0900-\u097f]+", expanded)
            for tok in tokens:
                idx_w = GrievanceVectorStore._stable_index("w", tok, dim)
                vec[idx_w] += 1.5
                padded = f"<{tok}>"
                for n in (3, 4):
                    for i in range(max(0, len(padded) - n + 1)):
                        gram = padded[i : i + n]
                        idx_g = GrievanceVectorStore._stable_index("c", gram, dim)
                        vec[idx_g] += 1.0
            norm = float(np.linalg.norm(vec))
            if norm > 0:
                vec = vec / norm
            else:
                vec[0] = 1.0
            vectors.append(vec.astype(float).tolist())
        return vectors

    def _init_chroma(self) -> Any | None:
        if settings.VECTOR_DB_MODE not in {"chroma", "hybrid"}:
            return None
        if self._chroma_collection is not None:
            return self._chroma_collection
        try:
            import chromadb

            self.chroma_dir.mkdir(parents=True, exist_ok=True)
            self._chroma_client = chromadb.PersistentClient(path=str(self.chroma_dir))
            self._chroma_collection = self._chroma_client.get_or_create_collection(
                name="newnivaran_grievance_history",
                metadata={"hnsw:space": "cosine", "source": "district_civic_dataset"},
            )
            return self._chroma_collection
        except Exception as exc:
            logger.debug("ChromaDB unavailable, falling back to local vector matrix: %s", exc)
            self._chroma_collection = None
            return None

    def _sync_chroma_batch(self, docs: list[dict[str, Any]], texts: list[str]) -> None:
        col = self._init_chroma()
        if col is None or not docs:
            return
        try:
            embeddings = self._hash_embed_texts(texts)
            batch_size = 200
            for start in range(0, len(docs), batch_size):
                end = start + batch_size
                b_docs = docs[start:end]
                col.upsert(
                    ids=[d["grievance_id"] for d in b_docs],
                    embeddings=embeddings[start:end],
                    documents=texts[start:end],
                    metadatas=[
                        {
                            "category_id": d.get("category_id", ""),
                            "department_id": d.get("department_id", ""),
                            "taluka": d.get("broad_location_taluka", ""),
                            "sensitive": bool(d.get("sensitive", False)),
                        }
                        for d in b_docs
                    ],
                )
        except Exception as exc:
            logger.debug("ChromaDB upsert skipped: %s", exc)

    def get_backend_info(self) -> dict[str, Any]:
        col = self._init_chroma()
        chroma_count = 0
        if col is not None:
            try:
                chroma_count = int(col.count())
            except Exception:
                chroma_count = 0
        return {
            "vector_backend": "chromadb+hybrid" if col is not None else "hybrid_tfidf",
            "chroma_collection": "newnivaran_grievance_history" if col is not None else None,
            "chroma_count": chroma_count,
            "index_count": self.count,
        }

    @property
    def count(self) -> int:
        return len(self.documents)

    @staticmethod
    def _normalize_row(row: dict[str, Any]) -> dict[str, Any]:
        # Strip accidental UTF-8 BOM (\ufeff) from CSV header keys if caller used encoding="utf-8"
        if any(str(k).startswith("\ufeff") for k in row):
            row = {str(k).lstrip("\ufeff"): v for k, v in row.items()}
        is_protected = _to_bool(row.get("identity_hiding")) or _to_bool(row.get("sensitive"))
        complaint_text = str(row.get("complaint_text") or "").strip()
        translated_text = str(row.get("translated_english_text") or "").strip()
        if is_protected:
            complaint_text = _safe_scrub(complaint_text)
            translated_text = _safe_scrub(translated_text)

        return {
            "grievance_id": str(row.get("grievance_id") or "").strip(),
            "complaint_text": complaint_text,
            "translated_english_text": translated_text,
            "category_id": str(row.get("category_id") or "").strip(),
            "category": str(row.get("category") or "").strip(),
            "subcategory": str(row.get("subcategory") or "").strip(),
            "department_id": str(row.get("department_id") or "").strip(),
            "broad_location_taluka": str(row.get("broad_location_taluka") or "").strip(),
            "broad_location_locality": "" if is_protected else str(row.get("broad_location_locality") or "").strip(),
            "status": str(row.get("status") or "").strip(),
            "resolution_text": str(row.get("resolution_text") or "").strip(),
            "resolution_actor": str(row.get("resolution_actor") or "").strip(),
            "citizen_feedback": str(row.get("citizen_feedback") or "").strip(),
            "priority": str(row.get("priority") or "").strip(),
            "sla_days": int(row["sla_days"]) if str(row.get("sla_days") or "").isdigit() else 5,
            "sensitive": _to_bool(row.get("sensitive")),
            "identity_hiding": _to_bool(row.get("identity_hiding")),
            "submission_date": str(row.get("submission_date") or "").strip(),
        }

    @staticmethod
    def _index_text(doc: dict[str, Any]) -> str:
        parts = [
            doc.get("complaint_text", ""),
            doc.get("translated_english_text", ""),
            doc.get("subcategory", ""),
        ]
        joined = " ".join(p.strip() for p in parts if p and p.strip())
        return joined or doc.get("category", "") or doc.get("grievance_id", "grievance")

    def _save(self) -> None:
        try:
            self.index_path.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "documents": self.documents,
                "doc_ids": self.doc_ids,
                "char_vectorizer": self.char_vectorizer,
                "word_vectorizer": self.word_vectorizer,
                "char_matrix": self.char_matrix,
                "word_matrix": self.word_matrix,
                "dense_matrix": self.dense_matrix,
                "fitted": self._fitted,
            }
            tmp_path = self.index_path.with_suffix(".joblib.tmp")
            joblib.dump(payload, tmp_path)
            tmp_path.replace(self.index_path)
        except Exception as exc:
            logger.warning("Could not persist vector index to %s: %s", self.index_path, exc)

    def _embed_gemini_batch(self, texts: list[str]) -> np.ndarray | None:
        """Optional Gemini dense embeddings when GEMINI_API_KEY is configured and enabled."""
        if not settings.GEMINI_API_KEY or not texts:
            return None
        try:
            from google import genai

            client = genai.Client(api_key=settings.GEMINI_API_KEY)
            vectors: list[np.ndarray] = []
            for start in range(0, len(texts), 50):
                batch = texts[start : start + 50]
                resp = client.models.embed_content(
                    model="text-embedding-004",
                    contents=batch,
                )
                embeddings = getattr(resp, "embeddings", None) or []
                for emb in embeddings:
                    vals = np.asarray(getattr(emb, "values", []), dtype=np.float32)
                    norm = float(np.linalg.norm(vals))
                    vectors.append(vals / norm if norm > 0 else vals)
            if len(vectors) == len(texts) and len(vectors) > 0:
                return np.vstack(vectors)
        except Exception as exc:
            logger.debug("Gemini dense embedding skipped; using hybrid TF-IDF: %s", exc)
        return None

    def build_from_rows(
        self,
        rows: list[dict[str, Any]],
        *,
        persist: bool = True,
        with_dense: bool = False,
    ) -> int:
        """Build hybrid vector index strictly from provided dataset / live DB rows."""
        normalized: list[dict[str, Any]] = []
        seen: set[str] = set()
        for raw in rows:
            doc = self._normalize_row(raw)
            gid = doc["grievance_id"]
            if not gid or gid in seen:
                continue
            seen.add(gid)
            normalized.append(doc)

        self.documents = normalized
        self.doc_ids = [d["grievance_id"] for d in normalized]
        self._id_to_pos = {gid: idx for idx, gid in enumerate(self.doc_ids)}

        if not normalized:
            self.char_matrix = None
            self.word_matrix = None
            self.dense_matrix = None
            self._fitted = False
            if persist:
                self._save()
            return 0

        corpus = [self._index_text(doc) for doc in normalized]
        self.char_matrix = self.char_vectorizer.fit_transform(corpus)
        # Ensure single-character or non-ASCII queries still work gracefully if word vocab is small
        try:
            self.word_matrix = self.word_vectorizer.fit_transform(corpus)
        except ValueError:
            self.word_vectorizer = TfidfVectorizer(
                analyzer="char_wb",
                ngram_range=(2, 4),
                max_features=20000,
                sublinear_tf=True,
            )
            self.word_matrix = self.word_vectorizer.fit_transform(corpus)

        self.dense_matrix = self._embed_gemini_batch(corpus) if with_dense else None
        self._fitted = True
        self._sync_chroma_batch(normalized, corpus)
        if persist:
            self._save()
        return len(self.documents)

    def load_if_exists(self) -> bool:
        """Load saved vector index from disk if present."""
        if not self.index_path.exists():
            return False
        try:
            payload = joblib.load(self.index_path)
            self.documents = list(payload.get("documents") or [])
            self.doc_ids = list(payload.get("doc_ids") or [])
            self._id_to_pos = {gid: idx for idx, gid in enumerate(self.doc_ids)}
            self.char_vectorizer = payload["char_vectorizer"]
            self.word_vectorizer = payload["word_vectorizer"]
            self.char_matrix = payload.get("char_matrix")
            self.word_matrix = payload.get("word_matrix")
            self.dense_matrix = payload.get("dense_matrix")
            self._fitted = bool(payload.get("fitted") and self.documents)
            if self._fitted:
                col = self._init_chroma()
                if col is not None and col.count() == 0:
                    self._sync_chroma_batch(self.documents, [self._index_text(d) for d in self.documents])
            return self._fitted
        except Exception as exc:
            logger.warning("Failed to load vector index (%s): %s", self.index_path, exc)
            return False

    def ensure_ready(self) -> int:
        """Ensure vector store is populated from saved index or strictly from HISTORY_CSV."""
        if self._fitted and self.documents:
            return len(self.documents)
        if self.load_if_exists():
            return len(self.documents)
        if settings.HISTORY_CSV.exists():
            with settings.HISTORY_CSV.open("r", encoding="utf-8-sig") as fh:
                rows = list(csv.DictReader(fh))
            return self.build_from_rows(rows, persist=True, with_dense=False)
        return 0

    def add_document(self, row: dict[str, Any], *, persist: bool = True) -> None:
        """Insert or update a single grievance document in the vector index."""
        doc = self._normalize_row(row)
        gid = doc["grievance_id"]
        if not gid:
            return

        if not self._fitted or self.char_matrix is None or self.word_matrix is None:
            self.build_from_rows([doc], persist=persist)
            return

        text = self._index_text(doc)
        c_vec = self.char_vectorizer.transform([text])
        w_vec = self.word_vectorizer.transform([text])

        if gid in self._id_to_pos:
            pos = self._id_to_pos[gid]
            self.documents[pos] = doc
            # Rebuild sparse rows cleanly only on in-place update
            corpus = [self._index_text(d) for d in self.documents]
            self.char_matrix = self.char_vectorizer.transform(corpus)
            self.word_matrix = self.word_vectorizer.transform(corpus)
            self.dense_matrix = None
        else:
            pos = len(self.documents)
            self.documents.append(doc)
            self.doc_ids.append(gid)
            self._id_to_pos[gid] = pos
            self.char_matrix = sparse.vstack([self.char_matrix, c_vec], format="csr")
            self.word_matrix = sparse.vstack([self.word_matrix, w_vec], format="csr")
            if self.dense_matrix is not None:
                emb = self._embed_gemini_batch([text])
                if emb is not None:
                    self.dense_matrix = np.vstack([self.dense_matrix, emb])
                else:
                    self.dense_matrix = None

        self._sync_chroma_batch([doc], [text])
        if persist:
            self._save()

    def remove_grievances(self, grievance_ids: list[str] | set[str], *, persist: bool = True) -> int:
        """Delete a user's grievance vectors cleanly from both ChromaDB and hybrid memory index."""
        target_ids = {str(g).strip() for g in (grievance_ids or []) if str(g).strip()}
        if not target_ids:
            return 0
        col = self._init_chroma()
        if col is not None:
            try:
                col.delete(ids=list(target_ids))
            except Exception as exc:
                logger.debug("ChromaDB delete skipped: %s", exc)
        if not self.documents:
            return 0
        before = len(self.documents)
        self.documents = [d for d in self.documents if d.get("grievance_id") not in target_ids]
        removed = before - len(self.documents)
        if removed <= 0:
            return 0
        self.doc_ids = [d["grievance_id"] for d in self.documents]
        self._id_to_pos = {gid: i for i, gid in enumerate(self.doc_ids)}
        self.dense_matrix = None
        if self.documents:
            corpus = [self._index_text(d) for d in self.documents]
            self.char_matrix = self.char_vectorizer.transform(corpus)
            self.word_matrix = self.word_vectorizer.transform(corpus)
        else:
            self._fitted = False
            self.char_matrix = None
            self.word_matrix = None
        if persist:
            self._save()
        return removed

    def search_similar(
        self,
        query_text: str,
        top_k: int = 4,
        exclude_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """Retrieve top-k semantically similar historical/live cases via ChromaDB + hybrid fusion."""
        if not query_text or not query_text.strip():
            return []

        if not self._fitted or not self.documents:
            self.ensure_ready()
        if not self._fitted or self.char_matrix is None or self.word_matrix is None:
            return []

        expanded_query = _expand_multilingual_query(query_text)
        q_char = self.char_vectorizer.transform([expanded_query])
        q_word = self.word_vectorizer.transform([expanded_query])

        # TF-IDF matrices from sklearn are L2-normalized -> dot product equals cosine similarity.
        char_sims = (self.char_matrix @ q_char.T).toarray().ravel()
        word_sims = (self.word_matrix @ q_word.T).toarray().ravel()
        scores = 0.55 * word_sims + 0.45 * char_sims

        # Fuse ChromaDB cosine retrieval when active
        col = self._init_chroma()
        if col is not None and col.count() > 0:
            try:
                q_emb = self._hash_embed_texts([query_text])
                chroma_res = col.query(
                    query_embeddings=q_emb,
                    n_results=min(max(10, top_k * 4), col.count()),
                )
                c_ids = (chroma_res.get("ids") or [[]])[0]
                c_dists = (chroma_res.get("distances") or [[]])[0]
                chroma_bonus = np.zeros(len(self.documents), dtype=np.float32)
                for cid, dist in zip(c_ids, c_dists):
                    pos = self._id_to_pos.get(cid)
                    if pos is not None:
                        chroma_bonus[pos] = max(0.0, min(1.0, 1.0 - float(dist)))
                scores = 0.72 * scores + 0.28 * chroma_bonus
            except Exception as exc:
                logger.debug("ChromaDB query skipped: %s", exc)

        if self.dense_matrix is not None and len(self.dense_matrix) == len(self.documents):
            q_dense = self._embed_gemini_batch([query_text])
            if q_dense is not None:
                dense_sims = np.clip((self.dense_matrix @ q_dense[0]).ravel(), 0.0, 1.0)
                scores = 0.55 * dense_sims + 0.45 * scores

        order = np.argsort(scores)[::-1]
        results: list[dict[str, Any]] = []
        for idx in order:
            doc = self.documents[int(idx)]
            if exclude_id and doc["grievance_id"] == exclude_id:
                continue
            sim = float(np.clip(scores[int(idx)], 0.0, 1.0))
            if sim <= 0.01 and len(results) > 0:
                continue
            item = dict(doc)
            item["similarity_score"] = round(sim, 4)
            results.append(item)
            if len(results) >= max(1, top_k):
                break
        return results


vector_store = GrievanceVectorStore()
