import os
import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification
from app.core.config import settings

class PhoBERTService:
    _instance = None

    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            cls._instance = super(PhoBERTService, cls).__new__(cls, *args, **kwargs)
            cls._instance._model = None
            cls._instance._tokenizer = None
            cls._instance._device = None
            cls._instance.label_mapping = {0: "negative", 1: "neutral", 2: "positive"}
        return cls._instance

    def _init_model(self):
        """
        Lazily initialize and load the PhoBERT tokenizer and model weights.
        Loads once and keeps it in memory (Singleton).
        """
        if self._model is not None:
            return

        weights_path = os.path.abspath(settings.PHOBERT_WEIGHTS_PATH)
        print(f"Loading PhoBERT model weights from: {weights_path}")
        
        if not os.path.exists(weights_path):
            raise FileNotFoundError(
                f"PhoBERT weights directory not found at: {weights_path}. "
                "Make sure you download the model checkpoint files and place them in this folder."
            )
            
        self._device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        print(f"Running PhoBERT inference on device: {self._device}")

        # Load tokenizer and sequence classification model
        self._tokenizer = AutoTokenizer.from_pretrained(weights_path)
        # Enable output_hidden_states=True so we can retrieve CLS token embeddings
        self._model = AutoModelForSequenceClassification.from_pretrained(
            weights_path,
            num_labels=3,
            output_hidden_states=True
        )
        self._model.to(self._device)
        self._model.eval()
        print("PhoBERT model loaded successfully.")

    def predict(self, clean_text: str) -> dict:
        """
        Predict sentiment label ("negative", "neutral", "positive") and confidence score.
        Input: clean_text (preprocessed and word-segmented).
        """
        if not clean_text or clean_text.strip() == "":
            return {"label": "neutral", "confidence": 0.0}

        self._init_model()

        inputs = self._tokenizer(
            clean_text,
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=256
        )
        
        # Send inputs to GPU/CPU device
        inputs = {k: v.to(self._device) for k, v in inputs.items()}

        with torch.no_grad():
            outputs = self._model(**inputs)
            logits = outputs.logits
            probs = torch.softmax(logits, dim=-1)
            pred_id = torch.argmax(logits, dim=-1).item()
            confidence = probs[0][pred_id].item()

        return {
            "label": self.label_mapping[pred_id],
            "confidence": float(confidence)
        }

    def get_embedding(self, clean_text: str) -> list:
        """
        Extract the 768-dimensional CLS token embedding vector from PhoBERT's last hidden state.
        Input: clean_text (preprocessed and word-segmented).
        """
        if not clean_text or clean_text.strip() == "":
            return [0.0] * 768

        self._init_model()

        inputs = self._tokenizer(
            clean_text,
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=256
        )
        inputs = {k: v.to(self._device) for k, v in inputs.items()}

        with torch.no_grad():
            outputs = self._model(**inputs)
            # outputs.hidden_states is a tuple of shape [layers, batch, seq_len, hidden_size]
            last_hidden_state = outputs.hidden_states[-1]
            # Retrieve CLS vector at token index 0 of sequence length
            cls_vector = last_hidden_state[:, 0, :]
            # Convert to a flat list of Python floats
            embedding = cls_vector.squeeze().cpu().numpy().tolist()

        return embedding

# Single shared singleton instance
phobert_service = PhoBERTService()
