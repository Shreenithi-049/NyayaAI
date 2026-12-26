"""Local IndicTrans2 translation for short text and bounded batches."""

import hashlib
import json
import os
import re
import sys
from pathlib import Path
from threading import Lock
from textwrap import wrap
from time import monotonic

from loguru import logger

from app.core.config import get_settings
from app.services.multilingual_indexing_service import detect_language

LANGUAGE_TAGS = {"en": "eng_Latn", "ta": "tam_Taml", "hi": "hin_Deva"}
CHECKPOINTS = {
    "en_indic": ("en-indic-dist-200M", "2cfd0a20057756d756bf3e53528f492afc52f91a"),
    "indic_en": ("indic-en-dist-200M", "d66a2122ad6d28184f3dc3797b652bd80ae3f65f"),
    "indic_indic": ("indic-indic-dist-320M", "ffb7582b6d43791f1fb26b2153fc065f2e9ea575"),
}


class TranslationUnavailable(RuntimeError):
    pass


class TranslationBusy(TranslationUnavailable):
    pass


class TranslationTimedOut(TranslationUnavailable):
    pass


def check_deadline(deadline):
    if deadline is not None and monotonic() >= deadline:
        raise TranslationTimedOut("Translation exceeded its time budget.")


_SENTENCE_BREAK = re.compile(
    r"(?<=[?!।॥])\s+|(?<!Mr\.)(?<!Mrs\.)(?<!Dr\.)(?<!Ms\.)(?<!No\.)(?<!vs\.)(?<!\b[A-Z]\.)(?<=\.)\s+"
    r"(?=[A-Z\u0900-\u097f\u0b80-\u0bff])"
)


def _has_target_prose(text, target):
    letters = [character for character in text if character.isalpha()]
    if target == "en":
        count = sum(character.isascii() for character in letters)
    else:
        low, high = (0x0B80, 0x0BFF) if target == "ta" else (0x0900, 0x097F)
        count = sum(low <= ord(character) <= high for character in letters)
    return bool(count) and count * 2 >= len(letters)


def _segments(line):
    return [piece for sentence in _SENTENCE_BREAK.split(line) for piece in wrap(
        sentence, width=420 if sentence.isascii() else 180, break_on_hyphens=False,
    )]


def resolve_sources(texts, target, source):
    if target not in LANGUAGE_TAGS or source not in {"auto", *LANGUAGE_TAGS}:
        raise ValueError("Unsupported translation language.")
    if not 1 <= len(texts) <= 16 or any(not text.strip() or len(text) > 4000 for text in texts):
        raise ValueError("Provide 1–16 nonblank texts of up to 4,000 characters each.")
    if sum(map(len, texts)) > 12000:
        raise ValueError("The batch cannot exceed 12,000 characters total.")
    return [detect_language(text) if source == "auto" else source for text in texts]


def direction_for(source, target):
    return "en_indic" if source == "en" else "indic_en" if target == "en" else "indic_indic"


def checkpoint_identity(direction):
    name, revision = CHECKPOINTS[direction]
    settings = get_settings()
    override = getattr(settings, f"TRANSLATION_{direction.upper()}_DIR")
    if override:
        directory = Path(override).resolve()
        try:
            artifacts = [
                (file.name, file.stat().st_size, file.stat().st_mtime_ns)
                for file in sorted(directory.iterdir())
                if file.is_file()
            ]
        except OSError:
            raise TranslationUnavailable("The configured translation checkpoint is unavailable.") from None
        name = f"local:{direction}"
        revision = hashlib.sha256(json.dumps([str(directory), artifacts]).encode()).hexdigest()
    return name, revision, override


class TranslationService:
    def __init__(self):
        self._lock = Lock()
        self._loaded = None
        self._identity = None

    def _load(self, direction):
        identity = checkpoint_identity(direction)
        if self._identity == identity:
            return self._loaded

        import torch
        from huggingface_hub import snapshot_download
        from IndicTransToolkit.processor import IndicProcessor
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer, __version__ as transformers_version

        settings = get_settings()
        device = settings.TRANSLATION_DEVICE
        if device == "auto":
            device = "cuda" if torch.cuda.is_available() else "cpu"
        if device == "cuda" and not torch.cuda.is_available():
            raise TranslationUnavailable("CUDA is unavailable")

        self._loaded = None
        self._identity = None
        if device == "cuda":
            torch.cuda.empty_cache()

        name, revision, directory = identity
        use_legacy_cache = not directory and transformers_version == "4.57.6"
        if not directory:
            directory = snapshot_download(
                "ai4bharat/indictrans2-" + name, revision=revision, local_files_only=True,
            )
        directory = os.fspath(directory)
        tokenizer = AutoTokenizer.from_pretrained(directory, local_files_only=True, trust_remote_code=True)
        if sys.platform == "win32" and use_legacy_cache:
            model = self._load_windows_checkpoint(directory)
        else:
            model = AutoModelForSeq2SeqLM.from_pretrained(
                directory, local_files_only=True, trust_remote_code=True,
                use_safetensors=True, attn_implementation="eager",
            )
        model = model.to(device).eval()
        if use_legacy_cache:
            # The pinned IndicTrans2 models expect tuple caches. Transformers otherwise creates
            # an empty dynamic cache which these checkpoints cannot read.
            model._supports_default_dynamic_cache = lambda: False
        model.generation_config.use_cache = use_legacy_cache
        self._loaded = (torch, IndicProcessor, tokenizer, model, device)
        self._identity = identity
        return self._loaded

    @staticmethod
    def _load_windows_checkpoint(directory):
        import torch
        from transformers import AutoConfig, GenerationConfig
        from transformers.dynamic_module_utils import get_class_from_dynamic_module
        from transformers.models.auto.auto_factory import add_generation_mixin_to_remote_model

        config = AutoConfig.from_pretrained(directory, local_files_only=True, trust_remote_code=True)
        model_class = get_class_from_dynamic_module(
            config.auto_map["AutoModelForSeq2SeqLM"], directory, local_files_only=True,
        )
        # Read the pinned weights into tensor-owned buffers. Mapping the file caused
        # native Windows faults, and reading the entire file twice exceeded available memory.
        dtypes = {"F32": torch.float32, "F16": torch.float16, "BF16": torch.bfloat16,
                  "I64": torch.int64, "I32": torch.int32, "BOOL": torch.bool}
        path = Path(directory) / "model.safetensors"
        state_dict = {}
        with path.open("rb") as weights:
            header_size = int.from_bytes(weights.read(8), "little")
            if not 0 < header_size <= 100_000_000:
                raise TranslationUnavailable("Invalid checkpoint header.")
            header = json.loads(weights.read(header_size))
            data_start = weights.tell()
            data_size = path.stat().st_size - data_start
            for name, tensor in header.items():
                if name == "__metadata__":
                    continue
                dtype = dtypes[tensor["dtype"]]
                shape = tensor["shape"]
                start, end = tensor["data_offsets"]
                if not 0 <= start <= end <= data_size:
                    raise TranslationUnavailable("Invalid checkpoint tensor offsets.")
                if start == end:
                    state_dict[name] = torch.empty(shape, dtype=dtype)
                    continue
                weights.seek(data_start + start)
                buffer = bytearray(end - start)
                if weights.readinto(buffer) != len(buffer):
                    raise TranslationUnavailable("Incomplete checkpoint tensor.")
                state_dict[name] = torch.frombuffer(buffer, dtype=dtype).reshape(shape)
        model = add_generation_mixin_to_remote_model(model_class).from_pretrained(
            None, config=config, state_dict=state_dict, attn_implementation="eager",
        )
        if (path.parent / "generation_config.json").exists():
            model.generation_config = GenerationConfig.from_pretrained(directory, local_files_only=True)
        return model

    def translate(self, text, target, source="auto"):
        return self.translate_batch([text], target, source)[0]

    def translate_batch(self, texts, target, source="auto", *, deadline=None, search_query=False):
        check_deadline(deadline)
        sources = resolve_sources(texts, target, source)
        output = list(texts)
        if all(language == target for language in sources):
            return output

        if not self._lock.acquire(blocking=False):
            raise TranslationBusy("Translation is already running.")
        try:
            for language in LANGUAGE_TAGS:
                if language == target:
                    continue
                indices = [index for index, code in enumerate(sources) if code == language]
                if not indices:
                    continue
                group = [texts[i] for i in indices]
                options = {"search_query": True} if search_query else {}
                translated = self._translate_group(group, language, target, deadline, **options)
                for index, text in zip(indices, translated):
                    output[index] = text
            return output
        except TranslationUnavailable:
            raise
        except Exception as error:
            logger.warning("Local IndicTrans2 inference failed ({})", type(error).__name__)
            raise TranslationUnavailable("Local translation could not run.") from None
        finally:
            self._lock.release()

    def _translate_group(self, texts, source, target, deadline, search_query=False):
        from transformers import StoppingCriteria, StoppingCriteriaList

        class DeadlineCriteria(StoppingCriteria):
            def __call__(self, input_ids, scores, **kwargs):
                check_deadline(deadline)
                return False

        check_deadline(deadline)
        direction = direction_for(source, target)
        try:
            torch, processor_type, tokenizer, model, device = self._load(direction)
        except OSError as error:
            logger.warning("Local checkpoint load failed ({}): {}", direction, error)
            raise
        plans = []
        segments = []
        for text in texts:
            plan = []
            for part in re.split(r"(\r\n|\r|\n)", text):
                if not part.strip():
                    plan.append(part)
                    continue
                start = len(segments)
                segments.extend(_segments(part))
                plan.append(slice(start, len(segments)))
            plans.append(plan)

        # Deduplicate identical sentences and group lengths to reduce padded decoder work.
        # Sentence splitting can isolate a paragraph number (e.g. "18.").
        # It is a literal, never model prose subject to script validation.
        results = {part: part for part in segments if not any(c.isalpha() for c in part)}
        order = sorted((part for part in dict.fromkeys(segments) if part not in results), key=len)
        for start in range(0, len(order), 4):
            check_deadline(deadline)
            sentences = order[start:start + 4]
            processor = processor_type(inference=True)
            batch = processor.preprocess_batch(
                sentences,
                src_lang=LANGUAGE_TAGS[source], tgt_lang=LANGUAGE_TAGS[target],
            )
            inputs = tokenizer(batch, padding=True, return_tensors="pt").to(device)
            if inputs.input_ids.shape[-1] > 256:
                raise TranslationUnavailable("A translation segment exceeded the model input limit.")
            # Bound decoder work for short Indic retrieval phrases on CPU.
            compact_input = search_query and target == "en" and device == "cpu" and max(map(len,sentences)) <= 100
            token_limit = 80 if compact_input else 256
            with torch.inference_mode():
                output = model.generate(
                    **inputs, max_new_tokens=token_limit, num_beams=2 if compact_input else 5,
                    stopping_criteria=StoppingCriteriaList([DeadlineCriteria()]),
                )
            check_deadline(deadline)
            decoded = tokenizer.batch_decode(output, skip_special_tokens=True)
            translated = processor.postprocess_batch(decoded, lang=LANGUAGE_TAGS[target])
            if len(translated) != len(batch) or any(not text.strip() for text in translated):
                raise TranslationUnavailable("The model returned an incomplete translation.")
            if any(not _has_target_prose(text, target) for text in translated):
                raise TranslationUnavailable("The model did not return prose in the requested language.")
            if output.shape[-1] >= token_limit + 1:
                raise TranslationUnavailable("The model reached its translation output limit.")
            results.update(zip(sentences, translated))

        return [
            "".join(part if isinstance(part, str) else " ".join(results[item] for item in segments[part])
                    for part in plan)
            for plan in plans
        ]


translation_service = TranslationService()
