"""MindSpore autoencoder: planned for Phase 5. Same interface as the Isolation Forest."""
from .model import AnomalyModel

MESSAGE = "MindSpore autoencoder is planned for Phase 5; use Isolation Forest (AI_MODEL=iforest)"


class AutoencoderModel(AnomalyModel):
    name = "autoencoder"

    def fit(self, df, threshold_quantile):
        raise NotImplementedError(MESSAGE)

    def score(self, df):
        raise NotImplementedError(MESSAGE)

    def save(self, directory):
        raise NotImplementedError(MESSAGE)

    @classmethod
    def load(cls, directory):
        raise NotImplementedError(MESSAGE)
