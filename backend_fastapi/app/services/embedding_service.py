from sentence_transformers import SentenceTransformer

from threading import Lock

_lock = Lock()
_model = None


class EmbeddingService:

    def __init__(self):
        global _model
        with _lock:
            if _model is None:
                _model = SentenceTransformer("all-MiniLM-L6-v2")
            self.model = _model

    def embed(self, text: str):

        if not text:
            return []

        embedding = self.model.encode(text)

        return embedding.tolist()

    def build_index(self):
        # We'll implement this later after storing embeddings.
        pass