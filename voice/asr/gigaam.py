import tempfile

import gigaam


class GigaAMRecognizer:
    def __init__(self, model_name: str) -> None:
        self.model = gigaam.load_model(model_name)

    def transcribe(self, wav: bytes) -> str:
        with tempfile.NamedTemporaryFile(suffix=".wav") as file:
            file.write(wav)
            file.flush()
            return self.model.transcribe(file.name)["e2e"].text
