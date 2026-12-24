"""ModelArts real-time inference (Phase 3). Not implemented: use SCORING_BACKEND=local."""


class ModelArtsScoringBackend:
    def model(self):
        raise NotImplementedError("ModelArts scoring is Phase 3; use SCORING_BACKEND=local")

    def score(self, df):
        raise NotImplementedError("ModelArts scoring is Phase 3; use SCORING_BACKEND=local")
